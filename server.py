"""Two loopback listeners. Forward only the phone listener through private HTTPS."""
import argparse
import base64
from http.client import HTTPConnection
from http.cookies import SimpleCookie
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import threading
import time
import webbrowser

import segno
import languages
import connection
import direct
from waitress import create_server
from relay import Relay, VERSION
from workspace import Problem, digest, require

ROOT = Path(__file__).resolve().parent
ASSETS = {'/companion.js': ('companion.js','text/javascript'), '/hub.js': ('hub.js','text/javascript'), '/actions.js': ('actions.js','text/javascript'), '/sw.js': ('sw.js', 'text/javascript'), '/link.js': ('link.js','text/javascript'),
          '/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
          '/groups.js': ('groups.js', 'text/javascript'),
          '/style.css': ('style.css', 'text/css'), '/sail.svg': ('sail.svg', 'image/svg+xml'),
          '/icon.svg': ('icon.svg', 'image/svg+xml'), '/manifest.json': ('manifest.json', 'application/manifest+json')}
HEADERS = [('Cache-Control', 'no-store'), ('Referrer-Policy', 'no-referrer'),
           ('X-Content-Type-Options', 'nosniff'), ('X-Frame-Options', 'DENY'),
           ('Cross-Origin-Resource-Policy', 'same-origin'),
           ('Permissions-Policy', 'camera=(), microphone=(), geolocation=()'),
           ('Content-Security-Policy', "default-src 'self'; base-uri 'none'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'none'; img-src 'self' data:; connect-src 'self'")]
CODES = set('input size encoding sensitive path file write invalid_json nomatch reply timeout assistant '
            'cancelled missing origin limit exists expired wrong denied changed busy last disconnect invalid_python '
            'partial selection group_size push push_host busy_push no_interface direct storage no_format check_first '
            'snapshot handled conflict cleanup orphan stored_apply stored_undo stored_partial upgrade'.split())


def qr(url):
    buf = io.BytesIO()
    segno.make_qr(url, error='m').save(buf, kind='png', scale=6, border=4)
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


def handler(app, port, desk, shutting_down, bound=''):
    local = f'http://127.0.0.1:{port}'

    def wsgi(env, start):
        def send(data, status='200 OK', mime='application/json', headers=()):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode('utf-8')
            all_headers = HEADERS + [('Content-Type', mime + '; charset=utf-8'), ('Content-Length', str(len(data)))]
            start(status, all_headers + list(headers))
            return [data]
        try:
            host, path = env.get('HTTP_HOST'), env['PATH_INFO']
            base = bound or ('' if host == local[7:] else app.remote)
            if bound:
                require(not desk and host==bound[8:] and env['REQUEST_METHOD']=='POST' and path=='/api','denied')
            else:
                require(host == local[7:] or (not desk and base and host == base[8:]), 'denied')
            if desk:
                require(not any(env.get(h) for h in ('HTTP_FORWARDED', 'HTTP_X_FORWARDED_FOR',
                        'HTTP_X_FORWARDED_HOST', 'HTTP_X_REAL_IP', 'HTTP_TAILSCALE_USER_LOGIN')), 'denied')
            if env['REQUEST_METHOD'] == 'GET':
                if path == '/health':
                    return send(dict(relay=1, desk=desk, version=VERSION))
                english = path.startswith('/en/')
                if english:
                    path = path[3:]
                if path in ASSETS:
                    name, mime = ASSETS[path]
                    return send(languages.asset(name, english), mime=mime)
                return send({}, '404 Not Found')
            require(path == '/api' and env['REQUEST_METHOD'] == 'POST'
                    and env.get('HTTP_ORIGIN') == (base or local)
                    and env.get('HTTP_X_RELAY') == '1'
                    and env.get('CONTENT_TYPE') == 'application/json', 'denied')
            size = int(env.get('CONTENT_LENGTH') or '0')
            require(0 < size <= 24000, 'size')
            params = json.loads(env['wsgi.input'].read(size))
            require(isinstance(params, dict))
            op = params.get('op')
            # Cookies share a host across ports. A second loopback tunnel needs a distinct slot.
            name = '__Host-relay' if bound else ('__Host-relay-' + base.rsplit(':',1)[-1]
                if base and ':' in base[8:] else '__Host-relay-443' if base else 'relay_phone_'+str(port))
            suffix = '; Path=/; HttpOnly; SameSite=Strict' + ('; Secure' if base else '')
            if op == 'login':
                require(not desk, 'denied')
                key = app.login(params.get('code'), base)
                return send({}, headers=[('Set-Cookie', name+'='+key+'; Max-Age=43200'+suffix)])
            actor = 'desk'
            if not desk:
                cookies = SimpleCookie(env.get('HTTP_COOKIE', ''))
                raw = cookies[name].value if name in cookies else ''
                require(re.fullmatch(r'[A-Za-z0-9_-]{40,50}', raw), 'denied')
                actor = digest(raw, False)
                with app.lock:
                    require(actor in app.devices and app.devices[actor]['origin'] == base, 'denied')
            if op in ('machine','overview','previewThread','shareCard','withdrawCard','apply','undo','reject','saveProject','pinProject','forgetProject','readActivity','gitInfo') or params.get('revise'):
                require(params.get('client')==VERSION, 'upgrade')
            if op == 'shutdown':
                require(desk, 'denied')
                with app.lock:
                    require(not app.active and not app.waiting() and not app.reading_card, 'busy')
                    require(not app.unstored, 'storage')
                    shutting_down.set()
                return send({})
            require(not shutting_down.is_set(), 'busy')
            if desk and op in ('pair','direct'):
                require(params.get('selectionStamp'), 'upgrade')
            if op == 'submit' and params.get('tool') in ('codex','claude','dsh','local'):
                require(params.get('reservation') and params.get('client')==VERSION, 'upgrade')
            if op == 'diagnose':
                require(desk, 'denied')
                return send(connection.diagnose(app.guest_port))
            if op == 'interfaces':
                require(desk,'denied')
                return send(dict(items=direct.interfaces()))
            if op == 'direct':
                require(desk,'denied')
                return send(direct.pair(app,params,handler,shutting_down,qr))
            result = app.handle(params, actor)
            if op == 'pair':
                proof = result.pop('proof')
                if result['url'] or params.get('ssh') is True:
                    route = '/en/' if params.get('lang')=='en' else '/'
                    target = result['url'] or f'http://127.0.0.1:{app.guest_port}'
                    result['qr'] = qr(target + route + '#' + proof)
            if op == 'logout':
                return send(result, headers=[('Set-Cookie', name+'=; Max-Age=0'+suffix)])
            return send(result)
        except Problem as e:
            code = str(e)
            status = '403 Forbidden' if code == 'denied' else '400 Bad Request'
            return send({'error': code if code in CODES else 'input'}, status)
        except Exception:
            return send({'error': 'input'}, '400 Bad Request')
    return wsgi


def running_version(port):
    try:
        conn = HTTPConnection('127.0.0.1', port, timeout=1.5)
        conn.request('GET', '/health')
        result = json.loads(conn.getresponse().read(100))
        conn.close()
        if isinstance(result,dict) and result.get('relay') == 1 and result.get('desk') is True:
            return result.get('version') or 'unknown'
    except Exception:
        return None


def serve(home, port, guest, show, lang='zh'):
    url = f'http://127.0.0.1:{port}/' + ('en/' if lang=='en' else '')
    active_version=running_version(port)
    if active_version:
        if active_version!=VERSION:
            raise Problem('upgrade')
        if show:
            webbrowser.open(url)
        return
    stop = threading.Event()
    # Bind both sockets before opening the task store, including during concurrent launches.
    servers = []
    apps = {}
    relay = None
    try:
        for p, admin in ((port, True), (guest, False)):
            def route(env, start, k=p):
                return apps[k](env, start)
            server = create_server(route, host='127.0.0.1', port=p, threads=4, connection_limit=64,
                                   channel_timeout=30, max_request_header_size=8192,
                                   max_request_body_size=24576, expose_tracebacks=False,
                                   clear_untrusted_proxy_headers=False, ident='Relay')
            servers.append(server)
        relay = Relay(home, guest)
        apps[port] = handler(relay, port, True, stop)
        apps[guest] = handler(relay, guest, False, stop)
        for server in servers:
            threading.Thread(target=server.run, daemon=True).start()
        if show:
            webbrowser.open(url)
        while not stop.wait(2):
            with relay.lock:
                relay.expire()
        time.sleep(0.45)
    finally:
        if relay and relay.direct:
            relay.direct.close()
        for server in servers:
            server.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--open', action='store_true')
    parser.add_argument('--port', type=int, default=18764)
    parser.add_argument('--phone-port', type=int, default=18765)
    parser.add_argument('--lang',choices=('zh','en'),default='zh')
    parser.add_argument('--home', type=Path, default=Path(os.getenv('JIXIANG_RELAY_HOME') or ROOT.parent / 'JixiangRelayData'))
    args = parser.parse_args()
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull, 'w')
    try:
        if os.name == 'nt' and args.home.resolve().drive.lower() == 'c:':
            raise Problem('path')
        scratch = args.home.resolve() / 'temp'
        scratch.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.environ['TMP'] = os.environ['TEMP'] = str(scratch)
        serve(args.home, args.port, args.phone_port, args.open, args.lang)
    except (OSError, Problem, sqlite3.Error) as exc:
        if isinstance(exc,Problem) and str(exc)=='upgrade':
            message=('Another version is running. Finish open tasks and stop it in Settings before starting '+VERSION+'.'
                     if args.lang=='en' else '已有其他版本在运行。请先处理未完成任务，在设置中停止旧服务后再启动 '+VERSION+'。')
        else:
            message=('Could not start. Check the ports and choose a non-system data drive.' if args.lang=='en'
                     else '无法启动，请检查端口和数据目录，数据请放在非系统盘。')
        if os.name=='nt' and args.open:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0,message,'Jixiang Relay' if args.lang=='en' else '即象随行',48)
        else:
            print(message)
        sys.exit(1)
