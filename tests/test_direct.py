"""On-demand Android HTTPS tests. All network activity stays on loopback."""
import base64
from http.client import HTTPSConnection, HTTPMessage
from io import BytesIO
import json
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import unittest
from unittest.mock import patch

import direct
from relay import Relay
from server import handler
from workspace import Problem


class DirectTests(unittest.TestCase):
    def setUp(self):
        self.app=Relay(Path(tempfile.mkdtemp(prefix='android-direct-'))/'store')
        self.file=next(iter(self.app.files))
        self.stop=threading.Event()

    def tearDown(self):
        if self.app.direct:
            self.app.direct.close()
        self.app.db.close()

    def ticket(self, **kw):
        params=dict(file=self.file,address='127.0.0.1')
        params.update(kw)
        with patch('direct.interfaces',return_value=[dict(ip='127.0.0.1',kind='lan')]):
            r=direct.pair(self.app,params,handler,self.stop,lambda v:v)
        self.assertNotIn('code',r)
        code,ip,port,self.proof,cert=r['qr'].split('|')
        self.assertEqual((code,ip),('JXR1','127.0.0.1'))
        self.port=int(port)
        self.origin='https://127.0.0.1:'+port
        self.ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.ctx.load_verify_locations(cadata=ssl.DER_cert_to_PEM_cert(base64.b64decode(cert)))

    def request(self,op,session='',headers=None,**kw):
        conn=HTTPSConnection('127.0.0.1',self.port,context=self.ctx,timeout=3)
        values={'X-Relay-Origin':self.origin,'X-Relay':'1','Content-Type':'application/json','Cookie':session}
        values.update(headers or {})
        try:
            conn.request('POST','/api',json.dumps(dict(op=op,**kw)),headers=values)
            response=conn.getresponse()
            return response.status, response.getheader('Set-Cookie','').split(';')[0],json.loads(response.read() or b'{}')
        finally:
            conn.close()

    def test_explicit_interface_only(self):
        with patch('direct.interfaces',return_value=[]):
            for ip in ('127.0.0.1','0.0.0.0','192.168.11.2','192.0.2.9'):
                with self.assertRaisesRegex(Problem,'no_interface'):
                    direct.pair(self.app,dict(file=self.file,address=ip),handler,self.stop,lambda x:x)
        self.assertIsNone(self.app.direct)

    def test_local_candidates(self):
        network={'BackendState':'Running','Self':{'Online':True,'TailscaleIPs':['100.69.9.20','2001:db8::1']}}
        rows=[(0,0,0,'',(a,0)) for a in ['0.0.0.0','127.0.0.1','192.168.2.3','203.0.113.1','169.254.2.4','100.90.0.1']]
        with patch('socket.getaddrinfo',return_value=rows),patch('connection._tailscale',return_value=network):
            self.assertEqual(direct.interfaces(),[dict(ip='100.69.9.20',kind='private'),dict(ip='192.168.2.3',kind='lan')])
            network.update(BackendState='Stopped')
            self.assertEqual(direct.interfaces(),[dict(ip='192.168.2.3',kind='lan')])

    def test_tls_and_replay(self):
        self.ticket(push=True)
        self.assertFalse(list(self.app.home.glob('tls-*')))
        with self.assertRaises(ssl.SSLCertVerificationError):
            c=HTTPSConnection('127.0.0.1',self.port,timeout=3)
            try:c.request('GET','/health')
            finally:c.close()
        self.assertEqual(self.request('state')[0],403)
        self.assertEqual(self.request('login',code=self.app.pairing['code'])[0],400)
        status,cookie,_=self.request('login',code=self.proof)
        self.assertEqual(status,200)
        self.assertTrue(cookie.startswith('__Host-relay='))
        self.assertEqual(self.request('login',code=self.proof)[0],400)
        state=self.request('state',cookie)[2]
        self.assertFalse(state['desk'] or state['write'] or state['ai'] or state['push'])
        self.assertEqual(len(state['files']),1)
        for op in ('interfaces','direct','diagnose','shutdown','pair','add','pushKey'):
            self.assertEqual(self.request(op,cookie,file=self.file)[0],403)
        self.assertFalse(self.stop.is_set())
        self.assertEqual(self.request('logout',cookie)[0],200)
        self.app.expire()
        self.assertIsNone(self.app.direct)

    def test_other_origins_denied(self):
        self.ticket()
        for extra in [{'Host':'example.org'},{'X-Relay-Origin':'https://example.org'},{'Origin':'https://example.org'}]:
            self.assertEqual(self.request('login',headers=extra,code=self.proof)[0],403)
        with self.assertRaisesRegex(Problem,'expired'):
            self.app.login(self.proof,'')
        self.assertEqual(self.request('login',code=self.proof)[0],200)

    def test_complete_frame_before_origin_denial(self):
        # Emulate the request stream without reading from an external device.
        for size,read,status in [('2',2,403),('8',2,400),('24001',0,400)]:
            req=object.__new__(direct.PhoneRequest)
            req.path='/api'
            req.headers=HTTPMessage()
            req.headers['Content-Length']=size
            req.rfile=BytesIO(b'{}')
            errors=[]
            req.send_error=errors.append
            req.do_POST()
            self.assertEqual(errors,[status])
            self.assertEqual(req.rfile.tell(),read)

    def test_stale_pair_dialog_preserves_another_pending_code(self):
        stamp=self.app.selection_stamp()
        self.app.handle(dict(file=self.file,op='alias',alias='updated'),'desk')
        self.ticket(selectionStamp=self.app.selection_stamp())
        with self.assertRaisesRegex(Problem,'changed'):
            self.ticket(selectionStamp=stamp)
        self.assertEqual(self.request('login',code=self.proof)[0],200)

    def test_expiry_releases_address(self):
        self.ticket()
        self.app.pairing['until']=1
        self.app.expire()
        self.assertIsNone(self.app.direct)
        with socket.socket() as sock:
            sock.settimeout(1)
            self.assertNotEqual(sock.connect_ex(('127.0.0.1',self.port)),0)

    def test_revoke_preserves_browser_session(self):
        r=self.app.handle(dict(op='pair',file=self.file),'desk')
        self.app.login(r['proof'],'')
        self.ticket()
        self.app.login(self.proof,self.origin)
        device=next(d for d in self.app.devices.values() if d.get('direct'))
        self.app.handle(dict(op='revoke',device=device['id']),'desk')
        self.app.expire()
        self.assertIsNone(self.app.direct)
        self.assertEqual(len(self.app.devices),1)

    def test_direct_off_after_denied_request(self):
        with self.assertRaises(Problem):
            self.ticket(files=['other'])
        self.assertIsNone(self.app.direct)

