import json
from io import BytesIO
from pathlib import Path
import secrets
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

import jwt
from connection import diagnose, destination, Signal
from workspace import Problem, digest
from relay import Relay
from server import handler


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.status = dict(BackendState='Running', Self=dict(DNSName='node.sample.ts.net.'))
        self.rules = {'TCP':{'443':{'HTTPS':True}},
                      'Web':{'node.sample.ts.net:443':{'Handlers':{'/':{'Proxy':'http://127.0.0.1:18765'}}}}}
        self.config = dict(Foreground={'session':self.rules})

    def read(self, args):
        return self.config if args[0]=='serve' else self.status

    def test_foreground_and_background(self):
        for self.config in [self.config,self.rules]:
            self.assertEqual(diagnose(18765,self.read),dict(status='ready',url='https://node.sample.ts.net'))
            self.assertEqual(diagnose(18764,self.read),dict(status='forward'))

    def test_never_autofill_public_or_wrong_route(self):
        self.rules['AllowFunnel']={'node.sample.ts.net:443': True}
        self.assertEqual(diagnose(18765,self.read),dict(status='public'))
        self.rules['AllowFunnel']={}
        self.rules['TCP']['443']['HTTPS']=False
        self.assertEqual(diagnose(18765,self.read),dict(status='forward'))

    def test_stopped_offline_and_unavailable(self):
        self.status['Self']['Online']=True
        self.config={}
        self.assertEqual(diagnose(18765,self.read),{'status':'certificate'})
        self.status['Self']['Online']=False
        self.assertEqual(diagnose(18765,self.read),{'status':'offline'})
        self.status['BackendState']='Stopped'
        self.assertEqual(diagnose(18765,self.read),{'status':'stopped'})
        for error,code in [(FileNotFoundError,'missing'),(OSError,'manual'),(ValueError,'manual')]:
            def failed(args):
                raise error('private diagnostics')
            self.assertEqual(diagnose(18765,failed),{'status':code})

    def test_signals_for_known_push_services_only(self):
        token='A'*27
        for base in ['https://fcm.googleapis.com/fcm/send/', 'https://updates.push.services.mozilla.com/wpush/v2/',
                     'https://web.push.apple.com/']:
            self.assertTrue(destination(base+token))
            for suffix in ('#frag', '?key=abc', '/path', '\n'):
                with self.assertRaises(Problem):
                    destination(base+token+suffix)
        for base in ['https://example.org/', 'http://fcm.googleapis.com/fcm/send/',
                     'https://web.push.apple.com.example.org/', 'https://127.0.0.1/', 'https://web.push.apple.com:443/']:
            with self.assertRaises(Problem):
                destination(base+token)

    def test_send_empty_never_follow_redirects(self):
        sig=Signal()
        with patch('connection.HTTPSConnection') as https:
            c=https.return_value
            for status,expected in [(201,'accepted'),(410,'expired'),(429,'failed'),(303,'failed')]:
                c.getresponse.return_value.status=status
                self.assertEqual(sig.send('https://web.push.apple.com/'+'a'*24),expected)
                args=c.request.call_args.kwargs
                self.assertEqual(args['body'],b'')
                self.assertEqual(set(args['headers']),{'Authorization','TTL','Urgency','Content-Length'})
                signed=args['headers']['Authorization'].split('t=',1)[1].split(',')[0]
                claims=jwt.decode(signed,sig.key.public_key(),algorithms=['ES256'],audience='https://web.push.apple.com')
                self.assertEqual(set(claims),{'exp','aud'})
            self.assertEqual(c.request.call_count,4)
            self.assertEqual(c.close.call_count,4)


class Alerts(unittest.TestCase):
    def setUp(self):
        self.app=Relay(Path(tempfile.mkdtemp(prefix='relay-notices-'))/'state')
        self.addCleanup(self.app.db.close)
        self.a,self.b=self.app.files
        self.address='https://fcm.googleapis.com/fcm/send/'+'x'*40
        self.send=patch('connection.Signal.send',return_value='accepted').start()
        self.addCleanup(patch.stopall)

    def request(self,op,actor='desk',**kw):
        return self.app.handle(dict(op=op,**kw),actor)

    def pair(self,keys,**kw):
        r=self.request('pair',file=keys[0],files=keys,**kw)
        return digest(self.app.login(r['code'],''),False)

    def wait(self):
        for _ in range(250):
            with self.app.lock:
                if not self.app.active and not any(n.get('sending') for n in self.app.devices.values()):
                    return
            time.sleep(.01)
        self.fail('Timed out')

    def submit(self,keys,mode='inspect'):
        v=self.request('versions',file=keys[0])['versions']
        job=self.request('submit',file=keys[0],files=keys,mode=mode,tool='local',
                         versions={k:v[k] for k in keys},version=v[keys[0]],
                         request=secrets.token_hex(16),prompt='unmatched')
        self.wait()
        return job['id']

    def test_notification_scope_and_revoke(self):
        actor=self.pair([self.a],push=True)
        self.assertIn('key',self.request('pushKey',actor))
        self.request('subscribe',actor,endpoint=self.address)
        self.wait()
        self.assertEqual(self.send.call_count,1)
        self.submit([self.a,self.b])
        self.submit([self.b])
        self.assertEqual(self.request('state',actor)['alerts'],[])
        self.assertEqual(self.send.call_count,1)
        key=self.submit([self.a],'format')
        self.assertEqual(self.send.call_count,2)
        state=self.request('state',actor)
        self.assertEqual(state['alerts'][0]['id'],key)
        self.assertEqual(state['signal'],'accepted')
        self.assertNotIn(self.address,json.dumps(state))
        self.assertNotIn(self.address,json.dumps(self.request('state')))
        self.assertNotIn(self.address,''.join(self.app.db.iterdump()))
        self.request('revoke',device=self.app.devices[actor]['id'])
        self.submit([self.a])
        self.assertEqual(self.send.call_count,2)
        with self.assertRaises(Problem):
            self.request('pushKey',actor)

    def test_explicit_permissions_and_unsubscribe(self):
        restricted=self.pair([self.a])
        actor=self.pair([self.a],push=True)
        for key in (restricted,'desk'):
            for op in ('pushKey','subscribe','unsubscribe'):
                with self.assertRaisesRegex(Problem,'denied'):
                    self.request(op,key,endpoint=self.address)
        self.request('subscribe',actor,endpoint=self.address)
        self.wait()
        self.request('unsubscribe',actor)
        self.submit([self.a])
        self.assertEqual(self.send.call_count,1)
        self.assertEqual(self.request('state',actor)['signal'],'off')

    def test_expired_and_provider_failure(self):
        actor=self.pair([self.a],push=True)
        self.send.side_effect=OSError('provider diagnostics')
        self.request('subscribe',actor,endpoint=self.address)
        self.wait()
        self.assertEqual(self.request('state',actor)['signal'],'failed')
        self.send.side_effect=None
        self.send.return_value='expired'
        self.submit([self.a],'replace')
        state=self.request('state',actor)
        self.assertEqual(state['alerts'][0]['status'],'failed')
        self.assertEqual(state['signal'],'expired')
        self.assertNotIn('address',self.app.devices[actor])

    def test_bounded_alert_history_survives_restart(self):
        for _ in range(31):
            key=self.submit([self.b])
        app=Relay(self.app.home)
        self.addCleanup(app.db.close)
        view=app.state({},'desk')
        self.assertEqual(30,len(view['alerts']))
        self.assertEqual(view['alerts'][0]['id'],key)
        self.assertNotIn('prompt',view['alerts'][0])
        self.assertFalse(view['devices'])

    def test_one_shot_ssh_qr(self):
        env={}
        setup_testing_defaults(env)
        data=json.dumps(dict(op='pair',ssh=True,file=self.a,lang='en',selectionStamp=self.app.selection_stamp())).encode()
        env.update(HTTP_HOST='127.0.0.1:18764',HTTP_ORIGIN='http://127.0.0.1:18764',
                   HTTP_X_RELAY='1',PATH_INFO='/api',REQUEST_METHOD='POST',CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(data)))
        env['wsgi.input']=BytesIO(data)
        with patch('server.qr',return_value='png') as code:
            r=handler(self.app,18764,True,threading.Event())(env,lambda *args:None)
            self.assertEqual(json.loads(r[0])['qr'],'png')
            target,secret=code.call_args.args[0].split('#')
            self.assertEqual(target,'http://127.0.0.1:18765/en/')
            self.app.login(secret,'')
            with self.assertRaises(Problem):
                self.app.login(secret,'')

