"""Simulated status reader, time-limited sharing and independent host scopes."""
from io import BytesIO
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import companion
import server
from activity import VERSION
from relay import Relay
from workspace import Problem, digest

REF='thr_demo_only'


class ProtocolTest(unittest.TestCase):
    def packets(self,status='idle',ref=REF):
        return BytesIO(b'\n'.join(json.dumps(row).encode() for row in [
            dict(id=1,result={}),dict(method='notice'),
            dict(id=2,result=dict(thread=dict(id=ref,status=dict(type=status),cwd='private',preview='private')))]))

    def test_read_one_status_only(self):
        for value in companion.ALLOWED:
            out=BytesIO()
            self.assertEqual(companion.exchange(out,self.packets(value),REF),value)
            rows=[json.loads(x) for x in out.getvalue().splitlines()]
            self.assertEqual([x['method'] for x in rows],['initialize','initialized','thread/read'])
            self.assertEqual(rows[-1]['params'],dict(threadId=REF))
            self.assertNotIn(b'private',out.getvalue())

    def test_refuse_unknown_status_or_mismatched_reply(self):
        for wire in (self.packets('secret'),self.packets(ref='other'),BytesIO(b'x'*131073),
                     BytesIO(b'{"id":1,"error":{"message":"private"}}\n'),
                     BytesIO(b'{"id":1,"method":"approve"}\n'),BytesIO(b'{}\n'*33)):
            with self.assertRaisesRegex(Problem,'^snapshot$'):
                companion.exchange(BytesIO(),wire,REF)

    def child(self,code,timeout=4):
        start=subprocess.Popen
        def simulated(argv,**k):
            self.assertEqual(argv,['fixture','app-server'])
            self.assertFalse(k['shell'])
            self.assertNotIn('OPENAI_API_KEY',k['env'])
            process=start([sys.executable,'-B','-c',code],**k)
            self.addCleanup(lambda:self.assertIsNotNone(process.poll()))
            return process
        runner=SimpleNamespace(Popen=simulated,PIPE=subprocess.PIPE,DEVNULL=subprocess.DEVNULL,
                               TimeoutExpired=subprocess.TimeoutExpired)
        with tempfile.TemporaryDirectory() as work, patch.object(companion,'subprocess',runner):
            return companion.read_status('fixture',work,REF,timeout)

    def test_simulated_pipes(self):
        code="""import json
assert json.loads(input())['method']=='initialize'
print(json.dumps(dict(id=1,result={})),flush=True)
assert json.loads(input())['method']=='initialized'
q=json.loads(input())
print(json.dumps(dict(id=2,result=dict(thread=dict(id=q['params']['threadId'],status=dict(type='active'))))),flush=True)
"""
        self.assertEqual(self.child(code),'active')

    def test_timeout_and_faults_stop_reader(self):
        with self.assertRaisesRegex(Problem,'^timeout$'):
            self.child('import time;time.sleep(10)',.12)
        with self.assertRaisesRegex(Problem,'^snapshot$'):
            self.child('print("private error")')


class CompanionTest(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.app=self.host('alpha')
        self.one,self.two=list(self.app.files)
        self.payload=dict(op='previewThread',consent=True,client=VERSION,title='Only title',reference=REF)

    def host(self,name):
        with patch('assistants.detect',return_value={'codex':'fixture'}):
            app=Relay(self.root/name)
        self.addCleanup(app.db.close)
        return app

    def pair(self,app=None,direct=False):
        app=app or self.app
        origin='https://example.invalid' if direct else ''
        code=app.pair(dict(file=next(iter(app.files)),remember=True,write=True),origin)
        return digest(app.login(code['proof'],origin),False)

    def preview(self):
        with patch('companion.read_status',return_value='idle') as read:
            result=self.app.handle(self.payload,'desk')
        read.assert_called_once_with('fixture',self.app.work,REF)
        return result

    def share(self,key,ticket,previous=''):
        args=dict(op='shareCard',device=self.app.devices[key]['id'],ticket=ticket,confirm=True,previous=previous)
        return self.app.handle(args,'desk')

    def test_explicit_consent_desktop_and_single_reader(self):
        actor=self.pair()
        with patch('companion.read_status') as reader:
            for user,kw in [(actor,{}),('desk',dict(client='old')),('desk',dict(reference='../file')),
                            ('desk',dict(consent=1)),('desk',dict(title='invalid/path'))]:
                with self.assertRaises(Problem):
                    self.app.handle(dict(self.payload,**kw),user)
            self.app.reading_card=True
            with self.assertRaisesRegex(Problem,'busy'):
                self.app.handle(self.payload,'desk')
            self.app.reading_card=False
            reader.assert_not_called()
            reader.side_effect=Problem('timeout')
            with self.assertRaisesRegex(Problem,'timeout'):
                self.app.handle(self.payload,'desk')
            self.assertFalse(self.app.reading_card)

    def test_preview_ticket_is_private_and_single_use(self):
        a,b=self.pair(),self.pair()
        pending=self.preview()
        self.assertNotIn('Only title',json.dumps(self.app.state({},a)))
        self.assertNotIn(REF,json.dumps(pending))
        with self.assertRaises(Problem):
            self.app.handle(dict(op='shareCard',device=self.app.devices[a]['id'],ticket=pending['ticket'],confirm=True),b)
        self.share(a,pending['ticket'])
        with self.assertRaises(Problem):
            self.share(b,pending['ticket'])
        self.assertIsNone(self.app.state({},b)['shared'])
        shared=self.app.state({},a)['shared']
        self.assertEqual(set(shared),{'title','at','status','until'})
        self.assertEqual(shared['title'],'Only title')
        self.assertNotIn(REF,json.dumps(self.app.devices))
        stored=''.join(x[0] for x in self.app.db.execute('SELECT body FROM objects'))
        self.assertNotIn(REF,stored)
        self.assertNotIn('Only title',stored)
        self.app.handle(dict(op='logout'),a)
        self.assertIsNone(self.app.state({},self.pair())['shared'])

    def test_expiration_for_ticket_and_phone_refresh(self):
        a=self.pair()
        first=self.preview()
        with patch('companion.time.time',return_value=first['card']['at']+91),self.assertRaises(Problem):
            self.share(a,first['ticket'])
        self.share(a,self.preview()['ticket'])
        state=self.app.handle(dict(op='state'),a)
        with patch('companion.time.time',return_value=state['shared']['until']):
            self.assertIsNone(self.app.handle(dict(op='state',tag=state['tag']),a)['shared'])

    def test_stale_replacement_and_withdrawal(self):
        key=self.pair()
        self.share(key,self.preview()['ticket'])
        node=self.app.devices[key]
        revision=node['card']['revision']
        ticket=self.preview()['ticket']
        with self.assertRaises(Problem):
            self.share(key,ticket)
        self.share(key,ticket,revision)
        cmd=dict(op='withdrawCard',device=node['id'],revision=revision)
        with self.assertRaises(Problem):
            self.app.handle(cmd,'desk')
        cmd['revision']=node['card']['revision']
        with self.assertRaises(Problem):
            self.app.handle(cmd,key)
        self.app.handle(cmd,'desk')
        self.assertIsNone(self.app.state({},key)['shared'])

    def test_alias_requires_desktop_and_latest_value(self):
        key=self.pair()
        p=dict(op='machine',title='Studio',previous='')
        with self.assertRaises(Problem):
            self.app.handle(p,key)
        self.app.handle(p,'desk')
        self.assertEqual(self.app.state({},key)['machine'],'Studio')
        with self.assertRaises(Problem):
            self.app.handle(p,'desk')
        self.app.handle(dict(p,title='',previous='Studio'),'desk')
        self.assertEqual(self.app.machine(),'')

    def submit(self,app,f):
        args=dict(op='submit',mode='append',prompt='fixture',file=f,tool='local',
                  version=app.state(dict(file=f),'desk')['version'],request=secrets.token_hex(16))
        task=app.handle(args,'desk')['id']
        for _ in range(500):
            with app.lock:
                if not app.active:
                    return task
            time.sleep(.01)
        self.fail('timeout')

    def test_matching_machine_names_keep_approvals_independent(self):
        pairs=[]
        for app in (self.app,self.host('beta')):
            f=next(iter(app.files))
            app.handle(dict(op='machine',title='Studio',previous=''),'desk')
            app.handle(dict(op='saveProject',file=f,files=[f],name='Sample',selectionStamp=app.selection_stamp()),'desk')
            key=self.pair(app,True)
            task=self.submit(app,f)
            proof=app.handle(dict(op='preview',file=f,task=task,picks=[0]),key)['approval']
            info=app.handle(dict(op='overview',initial=True),key)
            self.assertEqual(info['waiting'],1)
            self.assertEqual(info['unread'],1)
            self.assertEqual(set(info),{'server','channel','host','machine','unread','waiting','repairs','running'})
            pairs.append((app,key,f,task,proof,info))
        app,key,f,task,proof,info=pairs[1]
        self.assertNotEqual(info['host'],pairs[0][-1]['host'])
        with self.assertRaises(Problem):
            app.handle(dict(op='overview',channel=pairs[0][-1]['channel']),key)
        original=app.files[f].read_bytes()
        with self.assertRaises(Problem):
            app.handle(dict(op='apply',file=f,task=task,picks=[0],approval=pairs[0][4]),key)
        self.assertEqual(app.files[f].read_bytes(),original)
        app.handle(dict(op='apply',file=f,task=task,picks=[0],approval=proof),key)
        self.assertEqual(app.handle(dict(op='overview',channel=info['channel']),key)['waiting'],0)
        self.assertEqual(self.app.files[self.one].read_bytes(),original)

    def test_unread_behind_newest_read_and_hidden_file(self):
        a=self.pair(direct=True)
        self.submit(self.app,self.one)
        self.submit(self.app,self.one)
        self.submit(self.app,self.two)
        info=self.app.handle(dict(op='overview',initial=True),a)
        self.assertEqual(info['unread'],2)
        latest,earlier=self.app.handle(dict(op='state',client=VERSION),a)['activity']
        self.app.handle(dict(op='readActivity',channel=info['channel'],token=latest['token'],task=latest['id']),a)
        self.assertEqual(self.app.handle(dict(op='updates',brief=True),a)['latest'],earlier['token'])
        web=self.pair()
        with self.assertRaises(Problem):
            self.app.handle(dict(op='overview',initial=True),web)

    def test_old_notification_cannot_mark_new_pairing_read(self):
        first=self.pair()
        task=self.submit(self.app,self.one)
        state=dict(op='state',client=VERSION)
        marker=self.app.handle(state,first)['activity'][0]['token']
        self.app.handle(dict(op='logout'),first)
        second=self.pair()
        current=self.app.handle(state,second)
        self.assertNotEqual(current['activity'][0]['token'],marker)
        with self.assertRaisesRegex(Problem,'changed'):
            self.app.handle(dict(op='readActivity',task=task,channel=current['channel'],token=marker),second)
        self.assertFalse(self.app.handle(state,second)['activity'][0]['read'])

    def test_wsgi_port_names_and_old_client(self):
        def post(port,app,op,cookie=''):
            base=f'127.0.0.1:{port}'
            endpoint=server.handler(app,port,False,threading.Event())
            data=json.dumps(op).encode()
            env=dict(HTTP_HOST=base,HTTP_ORIGIN='http://'+base,REQUEST_METHOD='POST',PATH_INFO='/api',
                     CONTENT_TYPE='application/json',HTTP_COOKIE=cookie,HTTP_X_RELAY='1',CONTENT_LENGTH=len(data))
            env['wsgi.input']=BytesIO(data)
            meta={}
            result=b''.join(endpoint(env,lambda s,h:meta.update(dict(h))))
            return json.loads(result),meta.get('Set-Cookie','').split(';')[0]
        rows=[]
        for port,app in [(19001,self.app),(19002,self.host('beta'))]:
            code=app.pair(dict(file=next(iter(app.files))))
            response,cookie=post(port,app,dict(op='login',code=code['code']))
            self.assertEqual(response,{})
            rows.append((port,app,cookie))
        self.assertNotEqual(rows[0][2].split('=')[0],rows[1][2].split('=')[0])
        for port,app,_ in rows:
            jar='; '.join(x[2] for x in rows)
            self.assertEqual(post(port,app,dict(op='state'),jar)[0]['host'],app.session[:6])
            self.assertEqual(post(port,app,dict(op='shareCard'),jar)[0],{'error':'upgrade'})
