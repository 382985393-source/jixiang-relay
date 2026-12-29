"""On-demand HTTPS for the Android client. Bind exactly one selected private IPv4."""
import base64
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import ssl
import tempfile
import threading
import time

from workspace import Problem, require

LAN = tuple(map(ipaddress.ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
OVERLAY = ipaddress.ip_network('100.64.0.0/10')


def interfaces():
    import connection
    local = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM):
            ip = ipaddress.ip_address(info[4][0])
            if any(ip in r for r in LAN):
                local.add(str(ip))
    except (ValueError, OSError):
        pass
    overlay = []
    try:
        status = connection._tailscale(['status'])
        if status.get('BackendState') == 'Running' and status['Self'].get('Online') is True:
            for raw in status['Self'].get('TailscaleIPs', []):
                ip = ipaddress.ip_address(raw)
                if ip.version == 4 and ip in OVERLAY:
                    overlay.append(str(ip))
    except Exception:
        pass
    return ([dict(ip=x, kind='private') for x in sorted(set(overlay))] +
            [dict(ip=x, kind='lan') for x in sorted(local)])


def credentials(ip, folder):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Jixiang Relay')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
            .not_valid_after(now+datetime.timedelta(hours=25))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .sign(key, hashes.SHA256()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    # CPython loads the chain from a file. Only a randomly encrypted key ever touches disk.
    password = secrets.token_bytes(32).hex().encode('ascii')
    with tempfile.TemporaryDirectory(dir=folder, prefix='tls-') as work:
        pem = Path(work)/'identity.pem'
        with pem.open('xb') as stream:
            stream.write(cert.public_bytes(ser.Encoding.PEM))
            stream.write(key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.BestAvailableEncryption(password)))
        ctx.load_cert_chain(str(pem), password=password)
    return ctx, base64.b64encode(cert.public_bytes(ser.Encoding.DER)).decode('ascii')


class PhoneRequest(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args):
        self.send_response_only(code)
        self.send_header('Content-Length', '0')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True

    def do_POST(self):
        lengths = self.headers.get_all('Content-Length', [])
        if (self.path != '/api' or self.headers.get('Transfer-Encoding') or
                len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdecimal()
                or len(lengths[0]) > 5 or not 0 < int(lengths[0]) <= 24000):
            return self.send_error(400)
        fields = ('Host', 'Origin', 'Cookie', 'X-Relay', 'X-Relay-Origin', 'Content-Type')
        if any(len(self.headers.get_all(field, []))>1 for field in fields):
            return self.send_error(400)
        # Consume only a bounded, unambiguous frame before replying. Closing a TLS socket
        # with a body still arriving can discard an otherwise valid denial on Windows.
        size = int(lengths[0])
        body = self.rfile.read(size)
        if len(body) != size:
            return self.send_error(400)
        native_origin = self.headers.get('X-Relay-Origin')
        if not native_origin or self.headers.get('Origin',native_origin) != native_origin:
            return self.send_error(403)
        env = dict(REQUEST_METHOD='POST', PATH_INFO='/api', HTTP_HOST=self.headers.get('Host'),
                   HTTP_ORIGIN=native_origin, HTTP_X_RELAY=self.headers.get('X-Relay'),
                   HTTP_COOKIE=self.headers.get('Cookie',''), CONTENT_TYPE=self.headers.get('Content-Type'),
                   CONTENT_LENGTH=lengths[0])
        env['wsgi.input'] = BytesIO(body)
        def respond(status, headers):
            self.send_response_only(int(status.split()[0]))
            for key,value in headers:
                self.send_header(key, value)
            self.send_header('Connection','close')
            self.end_headers()
        for block in self.server.application(env, respond):
            self.wfile.write(block)
        self.close_connection = True


class PhoneServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()

    def get_request(self):
        raw, addr = self.socket.accept()
        raw.settimeout(7)
        try:
            return self.context.wrap_socket(raw, server_side=True, do_handshake_on_connect=False),addr
        except Exception:
            raw.close()
            raise

    def process_request(self, request, addr):
        if not self.slots.acquire(blocking=False):
            self.close_request(request)
            return
        try:
            super().process_request(request, addr)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, addr):
        try:
            super().process_request_thread(request, addr)
        finally:
            self.slots.release()

    def handle_error(self, *args):
        pass


class Direct:
    def __init__(self, address, app, make_handler, stop):
        self.ip = address
        self.created = time.monotonic()
        context, self.certificate = credentials(address, app.home)
        server = self.server = PhoneServer((address, 0), PhoneRequest)
        self.port = server.server_address[1]
        self.origin = f'https://{address}:{self.port}'
        server.context = context
        server.slots = threading.BoundedSemaphore(8)
        server.application = make_handler(app, self.port, False, stop, self.origin)
        self.thread = threading.Thread(target=server.serve_forever, args=(.12,), daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def packet(self, proof):
        return '|'.join(['JXR1',self.ip,str(self.port),proof,self.certificate])


def pair(app, p, make_handler, stop, encode):
    address = p.get('address')
    require(address in [a['ip'] for a in interfaces()], 'no_interface')
    with app.lock:
        app.expire()
        require(not stop.is_set(), 'busy')
        require(p.get('file') in app.files,'file')
        live=app.direct
        previous=app.pairing
        if live:
            require(address==live.ip,'disconnect')
            require(time.monotonic()-live.created<43200,'disconnect')
        try:
            if not live:
                live=Direct(address,app,make_handler,stop)
                app.direct=live
            ticket=app.pair(dict(p, push=False),direct_origin=live.origin)
            image=encode(live.packet(ticket['proof']))
            return dict(qr=image,ticket=ticket['ticket'],until=ticket['until'])
        except Exception as err:
            still_pending = live and previous and app.pairing is previous and previous['origin']==live.origin
            if live and not still_pending and not any(d['origin']==live.origin for d in app.devices.values()):
                if app.pairing and app.pairing.get('origin')==live.origin:
                    app.pairing=None
                live.close()
                app.direct=None
            if isinstance(err,Problem):
                raise
            raise Problem('direct') from None
