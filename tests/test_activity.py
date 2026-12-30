"""Authorized samples only. No assistant process or external service."""
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from activity import VERSION
from relay import Relay
from workspace import Problem, digest


class ActivityTest(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)
        self.app=Relay(self.path/'test')
        self.addCleanup(lambda:self.app.db.close())
        self.first,self.second=list(self.app.files)
        self.app.files[self.first].write_bytes(b'line\nmatch\nmiddle\nmatch\nend\n')
        self.app.files[self.second].write_bytes(b'\xef\xbb\xbfmatch\r\nend\r\n')
        self.app.tools={'codex':'fixture'}

    def op(self,operation,actor='desk',**kw):
        return self.app.handle(dict(dict(op=operation,file=self.first,client=VERSION),**kw),actor)

    def connect(self,files=None,**kw):
        t=self.op('pair',files=files or [self.first],**kw)
        return digest(self.app.login(t['proof'],''),False)

    def idle(self):
        for _ in range(1000):
            with self.app.lock:
                if not self.app.active and not self.app.waiting():return
            time.sleep(.005)
        self.fail('unexpected queue delay')

    def submit(self,group=False,actor='desk',**kw):
        f=kw.get('file',self.first)
        payload=dict(version=self.op('state',actor,file=f)['version'],tool='local',mode='replace',
                     prompt='match',other='changed',request=secrets.token_hex(16))
        if group:
            payload.update(files=list(self.app.files),versions=self.op('versions',actor)['versions'])
        payload.update(kw)
        key=self.op('submit',actor,**payload)['id']
        self.idle()
        return key

    def amend(self,old,group=False,actor='desk',keep=None,**kw):
        spec=dict(task=old,proposal=old,part=self.first,index=0,confirm=True,keep=keep or {self.first:[0]})
        spec.update(kw.pop('spec',{}))
        params=dict(prompt='only first block',other='fixed',revise=spec)
        params.update(kw)
        return self.submit(group,actor,**params)

    def test_full_snapshot_same_millisecond_and_visibility(self):
        phone=self.connect()
        with patch('relay.time.time_ns',return_value=1234000000000):
            ids=[self.submit(mode='inspect') for _ in range(35)]
            self.submit(file=self.second,mode='inspect')
        data=self.op('state',phone)
        self.assertEqual(len(data['alerts']),30)
        self.assertEqual({a['id'] for a in data['activity']},set(ids))
        self.assertEqual([a['rank'] for a in data['activity']],list(range(35,0,-1)))
        self.assertTrue(all(a['mode']=='inspect' for a in data['activity']))
        self.assertTrue(all('prompt' not in r and 'name' not in r for r in data['activity']))
        self.op('readActivity',phone,all=True,channel=data['channel'],stamp=data['activityStamp'])
        self.assertTrue(all(a['read'] for a in self.op('state',phone)['activity']))
        self.assertFalse(any(a['read'] for a in self.op('state')['activity']))
        self.assertFalse(any(a['read'] for a in self.op('state',self.connect())['activity']))

    def test_marking_read_does_not_dismiss_proposal(self):
        task=self.submit()
        first=self.op('state')
        item=first['activity'][0]
        self.op('readActivity',task=task,token=item['token'],channel=first['channel'])
        self.assertEqual(self.op('state')['inbox'][0]['id'],task)
        self.op('reject',task=task)
        self.assertFalse(self.op('state')['activity'][0]['read'])
        with self.assertRaisesRegex(Problem,'changed'):
            self.op('readActivity',all=True,channel=first['channel'],stamp=first['activityStamp'])
        with self.assertRaisesRegex(Problem,'changed'):
            self.op('readActivity',task=task,token=item['token'],channel=first['channel'])

    def test_revocation_and_clearing_remove_access(self):
        phone=self.connect()
        key=self.submit()
        info=self.op('state',phone)
        self.op('clear',revision=self.op('state')['revision'])
        self.assertEqual(self.op('state')['activity'],[])
        self.assertNotIn(key,self.app.jobs)
        with self.assertRaisesRegex(Problem,'denied'):
            self.op('readActivity',phone,all=True,stamp=info['activityStamp'],channel=info['channel'])

    def test_approval_device_picks_replay_and_undo(self):
        phone=self.connect(write=True)
        key=self.submit()
        preview=self.op('preview',phone,task=key,picks=[0])
        proof=preview['approval']
        for actor,picks in [('desk',[0]),(phone,[1])]:
            with self.assertRaisesRegex(Problem,'changed'):
                self.op('apply',actor,task=key,picks=picks,approval=proof)
        args=dict(task=key,picks=[0],approval=proof)
        self.op('apply',phone,**args)
        self.assertTrue(self.op('apply',phone,**args)['already'])
        self.assertEqual(self.app.files[self.first].read_text(),preview['content'])
        report=self.op('state',task=key)['details'][0]
        self.assertGreater(report['saved'],0)
        self.assertEqual(report['checks'],{self.first:'text'})
        self.op('undo',phone,task=key)
        with self.assertRaisesRegex(Problem,'handled'):
            self.op('apply',phone,**args)
        self.assertGreater(self.op('state',task=key)['details'][0]['restored'],0)

    def test_concurrent_decisions(self):
        phone=self.connect(write=True)
        key=self.submit()
        args=[(actor,self.op('preview',actor,task=key,picks=[i])['approval']) for i,actor in enumerate(['desk',phone])]
        gate=threading.Barrier(2)
        results=[]
        def run(i):
            actor,proof=args[i]
            gate.wait(timeout=3)
            try:
                self.op('apply',actor,task=key,approval=proof,picks=[i])
                results.append('saved')
            except Problem as ex:results.append(str(ex))
        threads=[threading.Thread(target=run,args=(i,)) for i in range(2)]
        for t in threads:t.start()
        for t in threads:t.join(5)
        self.assertCountEqual(results,['saved','handled'])
        self.assertEqual(self.app.files[self.first].read_text().count('changed'),1)

    def test_revoked_preview_and_tampered_bytes(self):
        phone=self.connect(write=True)
        task=self.submit()
        args=dict(task=task,picks=[0])
        phoneproof=self.op('preview',phone,**args)['approval']
        proof=self.op('preview',**args)['approval']
        self.op('revoke',device=self.app.devices[phone]['id'])
        with self.assertRaisesRegex(Problem,'denied'):self.op('apply',phone,**args,approval=phoneproof)
        self.app.files[self.first].write_text('edited elsewhere')
        with self.assertRaisesRegex(Problem,'changed'):self.op('apply',**args,approval=proof)
        self.assertEqual(self.app.files[self.first].read_text(),'edited elsewhere')

    def test_single_block_preserves_proposal_and_old_version(self):
        original=self.app.files[self.first].read_bytes()
        first=self.submit()
        key=self.amend(first)
        old=self.op('state',task=first)['details'][0]
        new=self.op('state',task=key)['details'][0]
        self.assertEqual(old['replacedBy'],key)
        self.assertEqual(old['status'],'superseded')
        self.assertEqual(new['status'],'review')
        self.assertEqual(new['changes'][0]['new'],['fixed\n'])
        self.assertEqual(old['changes'][1],new['changes'][1])
        self.assertEqual(new['defaults'][self.first],[0])
        self.assertEqual(original,self.app.files[self.first].read_bytes())
        with self.assertRaisesRegex(Problem,'changed'):self.op('preview',task=first,picks=[0])
        self.app.db.close()
        self.app=Relay(self.path/'test')
        self.assertEqual(self.op('state',task=first)['details'][0]['replacedBy'],key)
        self.assertEqual(len(self.op('state')['inbox']),1)

    def test_group_rework_preserves_picks_and_bom(self):
        first=self.submit(True)
        selected={self.first:[0],self.second:[0]}
        task=self.amend(first,True,keep=selected)
        data=self.op('state',task=task)['details'][0]
        self.assertEqual(data['status'],'review')
        self.assertEqual(data['defaults'],selected)
        preview=self.op('preview',task=task,picks=selected)
        self.op('apply',task=task,picks=selected,approval=preview['approval'])
        for f in preview['files']:
            self.assertEqual(self.app.files[f['key']].read_bytes(),f['content'].encode('utf-8-sig' if f['bom'] else 'utf8'))
        self.assertIn('match',self.app.files[self.first].read_text())
        self.op('undo',task=task)
        self.assertEqual(self.app.files[self.second].read_bytes(),b'\xef\xbb\xbfmatch\r\nend\r\n')

    def test_failed_rework_leaves_current_proposal(self):
        key=self.submit()
        failed=self.amend(key,other='match')
        self.assertEqual(self.app.jobs[failed]['error'],'conflict')
        self.assertEqual(self.app.jobs[key]['status'],'review')
        phone=self.connect()
        with self.assertRaisesRegex(Problem,'denied'):self.amend(key,actor=phone)
        with self.assertRaisesRegex(Problem,'changed'):self.amend(key,spec={'proposal':'older'})
        with self.assertRaisesRegex(Problem,'selection'):self.amend(key,keep={self.first:[20]})

    def test_simulated_assistant_receives_only_block(self):
        key=self.submit()
        with patch('assistants.run',return_value=('fixture','new line')) as fake:
            with self.assertRaisesRegex(Problem,'denied'):
                self.amend(key,tool='codex',other='',mode='edit')
            self.assertFalse(fake.called)
            task=self.amend(key,tool='codex',other='',mode='edit',consent=True)
        self.assertEqual(fake.call_count,1)
        self.assertEqual(fake.call_args.args[4],'changed\n')
        self.assertNotIn('middle',fake.call_args.args[5])
        self.assertEqual(self.app.jobs[task]['status'],'review')

    def test_project_visibility_pin_remove(self):
        self.submit()
        keys=list(self.app.files)
        stamp=self.app.selection_stamp()
        ref=self.op('saveProject',files=keys,name='Sample',selectionStamp=stamp)['project']
        phone=self.connect()
        self.assertEqual(self.op('state',phone)['projects'],[])
        both=self.connect(keys)
        self.assertTrue(self.op('state',both)['projects'][0]['last'])
        self.op('pinProject',project=ref,pin=True,selectionStamp=stamp)
        self.assertTrue(self.op('state',both)['projects'][0]['pin'])
        with self.assertRaisesRegex(Problem,'denied'):self.op('forgetProject',both,project=ref,selectionStamp=stamp)
        with self.assertRaisesRegex(Problem,'denied'):self.op('gitInfo',both,project=ref,confirm=True)
        self.op('remove',revision=self.op('state')['revision'])
        self.assertEqual(self.op('state')['projects'],[])

    @unittest.skipUnless(shutil.which('git'),'Git unavailable')
    def test_explicit_git_snapshot(self):
        root=self.path/'sample'
        root.mkdir()
        sample=root/'one.txt'
        sample.write_bytes(b'one\n')
        def git(*args):
            subprocess.run(['git','-c','core.hooksPath='+str(root/'no-hooks'),'-c','core.autocrlf=false','-c','commit.gpgsign=false',*args],
                           cwd=root,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        git('init','-b','sample')
        git('add','one.txt')
        git('-c','user.name=Sample','-c','user.email=test@example.invalid','commit','-m','sample')
        key=self.app.add_file(sample)
        ref=self.op('saveProject',file=key,files=[key],name='Example',selectionStamp=self.app.selection_stamp())['project']
        self.assertEqual(self.op('gitInfo',project=ref,confirm=True)['rows'],[dict(file=key,status='clean',branch='sample')])
        sample.write_bytes(b'modified\n')
        self.assertEqual(self.op('gitInfo',project=ref,confirm=True)['rows'][0]['status'],'changed')
        git('add','one.txt')
        self.assertEqual(self.op('gitInfo',project=ref,confirm=True)['rows'][0]['status'],'staged')
        with patch('gitview.shutil.which',return_value=None):
            self.assertEqual(self.op('gitInfo',project=ref,confirm=True)['rows'][0]['status'],'missing')

    def test_inline_markdown_images_are_local_and_bounded(self):
        from workspace import inline_pictures
        png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='
        good='![sample](data:image/png;base64,'+png+')\n'
        self.assertEqual(inline_pictures(good),[dict(alt='sample',line=0,content=png)])
        self.assertEqual(len(inline_pictures(good*6)),4)
        import base64,binascii
        data=bytearray(base64.b64decode(png))
        data[16:20]=(1025).to_bytes(4,'big')
        data[29:33]=binascii.crc32(data[12:29]).to_bytes(4,'big')
        self.assertEqual(inline_pictures(good.replace(png,base64.b64encode(data).decode())),[])
        self.assertEqual(inline_pictures('![sample](../other.png)\n![file](https://example.invalid/file)\n'+
            good.replace('png','svg+xml')+good.replace('AAAAEAAAAB','AAAgEAAAAB')),[])

    def test_old_service_detected_before_start(self):
        from server import serve
        with patch('server.running_version',return_value='0.6.2'),patch('server.webbrowser.open') as browser:
            with self.assertRaisesRegex(Problem,'upgrade'):
                serve(self.path,12345,12346,True)
            browser.assert_not_called()
        with self.assertRaisesRegex(Problem,'upgrade'):
            self.op('state',client='0.6.2')

    def test_rework_affected_by_simultaneous_decision(self):
        key=self.submit()
        def response(*args):
            self.op('reject',task=key)
            return 'sample','revised'
        with patch('assistants.run',side_effect=response):
            new=self.amend(key,tool='codex',mode='edit',other='',consent=True)
        self.assertEqual(self.app.jobs[new]['status'],'interrupted')
        self.assertEqual(self.app.jobs[key]['status'],'rejected')
        self.assertFalse(self.op('state')['inbox'])
