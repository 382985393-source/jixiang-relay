"""Pairing diagnostics and content-free Web Push. Nothing changes the network setup."""
from base64 import urlsafe_b64encode
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import time
from urllib.parse import urlsplit

from workspace import Problem, require


def _tailscale(args):
    if os.name == 'nt':
        path = Path(os.environ.get('ProgramFiles', '')) / 'Tailscale' / 'tailscale.exe'
    else:
        path = next((p for p in map(Path, ('/usr/bin/tailscale', '/usr/local/bin/tailscale'))
                     if p.is_file()), None)
    if not path or not path.is_absolute() or not path.is_file():
        raise FileNotFoundError
    result = subprocess.run([str(path), *args, '--json'], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode or len(result.stdout) > 4_000_000:
        raise ValueError
    return json.loads(result.stdout)


def diagnose(port, read=None):
    """Read just the local CLI. Never visit a user-specified URL or return device lists."""
    read = read or _tailscale
    try:
        status = read(['status'])
        if status.get('BackendState') != 'Running':
            return dict(status='stopped')
        domain = status['Self']['DNSName'].rstrip('.').lower()
        if not re.fullmatch(r'[a-z0-9-]+(?:\.[a-z0-9-]+)+\.ts\.net', domain):
            return dict(status='manual')
        config = read(['serve', 'status']) or {}
        layers = [config, *(config.get('Foreground') or {}).values()]
        if any(any((item.get('AllowFunnel') or {}).values()) for item in layers):
            return dict(status='public')
        for layer in layers:
            url = _matching_route(layer, domain, port)
            if url:
                return dict(status='ready', url=url)
        if status['Self'].get('Online') is False:
            return dict(status='offline')
        if not status.get('CertDomains') and status['Self'].get('Online'):
            return dict(status='certificate')
        return dict(status='forward')
    except FileNotFoundError:
        return dict(status='missing')
    except (ValueError, KeyError, AttributeError, TypeError, OSError, subprocess.SubprocessError):
        return dict(status='manual')


def _matching_route(config, domain, port):
    for addr, rules in (config.get('Web') or {}).items():
        host, _, n = addr.rpartition(':')
        if host.lower() != domain or not n.isdigit() or not 0 < int(n) < 65536:
            continue
        if (config.get('TCP') or {}).get(n, {}).get('HTTPS') is not True:
            continue
        handlers = rules.get('Handlers') or {}
        target = handlers.get('/', {}).get('Proxy', '').rstrip('/')
        if set(handlers) == {'/'} and target == f'http://127.0.0.1:{port}':
            return 'https://' + (domain if n=='443' else addr)


# Only accept dedicated browser push services. Do not forward cookies or follow redirects.
_ROUTES = {
    'fcm.googleapis.com': r'/(?:fcm/send|wp)/[a-zA-Z0-9_:-]{16,1600}',
    'updates.push.services.mozilla.com': r'/wpush/v[12]/[a-zA-Z0-9_-]{16,1600}={0,2}',
    'web.push.apple.com': r'/[a-zA-Z0-9_-]{16,1600}',
}


def destination(value):
    require(isinstance(value, str) and 1 < len(value) <= 1800 and value.isascii()
            and value.isprintable() and value.startswith('https://'), 'push_host')
    try:
        parts = urlsplit(value)
    except ValueError:
        raise Problem('push_host')
    host, path = parts.netloc, parts.path
    require(host in _ROUTES and re.fullmatch(_ROUTES[host], path)
            and value == 'https://' + host + path, 'push_host')
    return host, path


class Signal:
    """A per-run VAPID signing key. No subscription keys or app payload needed."""
    def __init__(self):
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        self.key = ec.generate_private_key(ec.SECP256R1())
        raw = self.key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.public = urlsafe_b64encode(raw).decode().rstrip('=')

    def send(self, address):
        import jwt
        host, path = destination(address)
        # RFC 8292. Use only the audience and expiry. Do not disclose a private origin.
        claims = {'aud': 'https://' + host, 'exp': int(time.time()) + 3600}
        signed = jwt.encode(claims, self.key, algorithm='ES256')
        headers = {'Authorization': f'vapid t={signed}, k={self.public}',
                   'TTL':'120', 'Content-Length':'0', 'Urgency':'normal'}
        conn = HTTPSConnection(host, timeout=6, context=ssl.create_default_context())
        try:
            conn.request('POST', path, body=b'', headers=headers)
            status = conn.getresponse().status
        finally:
            conn.close()
        if status in (404,410):
            return 'expired'
        return 'accepted' if status in (200,201,202,204) else 'failed'
