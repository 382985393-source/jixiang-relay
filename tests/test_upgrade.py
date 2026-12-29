"""Offline failure cases. All inputs and assistant replies are synthetic."""
import ast
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from relay import Relay
from workspace import digest, local_action, Problem, verify_format, replace


class Upgrade(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.home=Path(self.dir.name)/'state'
        self.app=Relay(self.home)
        self.app.tools={'codex':'fake'}
        self.file,self.second=list(self.app.files)
        self.go=threading.Event()
        self.calls=[]

    def tearDown(self):
        self.go.set()
        self.wait()
        self.app.db.close()
        self.dir.cleanup()

    def wait(self):
        for _ in range(600):
            with self.app.lock:
                if not self.app.active and not self.app.waiting():
                    return
            time.sleep(.01)
        self.fail('queue did not settle')

    def op(self,op,actor='desk',**args):
        return self.app.handle(dict({'file':self.file,'op':op},**args),actor)

    def phone(self,**grant):
        t=self.op('pair',**grant)
        return digest(self.app.login(t['proof'],''),False)

    def submit(self,prompt='A',actor='desk',**kw):
        k=kw.get('file',self.file)
        data=dict(tool='codex',mode='ask',consent=True,prompt=prompt,enqueue=True,
                  version=self.op('state',actor,file=k)['version'],request=secrets.token_hex(16))
        data.update(kw)
        return self.op('submit',actor,**data)['id']

    def fake(self,tool,path,mode,name,before,prompt,history,work,event):
        self.calls.append((prompt,[a['user'] for a in history]))
        if prompt=='hold':
            self.go.wait(3)
        return prompt+'-result',None

    def test_exact_numbers_and_strings(self):
        raw='{"c":0.1234567890123456789,"a":[-0.01E+6,{"x":"[]:,\\\""}]}'
        out=local_action('format',raw,'','','.json')[1]
        self.assertIn('0.1234567890123456789',out)
        self.assertIn('-0.01E+6',out)
        with self.assertRaises(Problem):
            verify_format(raw,out.replace('6789','678'),'.json')

    def test_literals_and_breaks(self):
        raw='v="""abc   \r\n def"""   \r\nprint(v)  \n'
        out=local_action('format',raw,'','','.py')[1]
        self.assertEqual(ast.dump(ast.parse(raw)),ast.dump(ast.parse(out)))
        self.assertIn('abc   \r\n',out)
        with self.assertRaises(Problem):
            verify_format(raw,out.replace('abc   ','abc'),'.py')
        for md in ('one  \ntwo\n','```\n## hi  \n```\n','    test  \n','# Heading\r\ntext  \r\nnext\n'):
            self.assertEqual(local_action('format',md,'','','.md')[1],md)
        with self.assertRaisesRegex(Problem,'no_format'):
            local_action('format','a  \n','','','.js')

    def test_old_format_is_rechecked(self):
        self.app.files[self.file].write_text('one  \ntwo\n',newline='')
        k=self.submit(tool='local',mode='format')
        self.wait()
        self.app.jobs[k].update(status='review',after='one\ntwo\n')
        with self.assertRaisesRegex(Problem,'no_format'):
            self.op('apply',task=k,picks=[0])

    def test_distinct_labels_and_no_directory(self):
        keys=[]
        for n in ('dept-a','dept-b'):
            path=self.home.parent/n/'notes.md'
            path.parent.mkdir()
            path.write_text('example')
            keys.append(self.app.add_file(path))
        self.op('alias',file=keys[0],alias='Alpha')
        phone=self.phone(file=keys[0],files=keys)
        labels=self.op('state',phone)['files']
        self.assertIn('Alpha',labels[0]['name'])
        self.assertNotIn('dept-',str(labels))
        self.assertNotEqual(labels[0]['name'],labels[1]['name'])
        self.assertEqual(labels,self.op('state',phone,lang='en')['files'])

    def test_same_name_export_keeps_id_for_a_subset(self):
        import base64, io, zipfile
        keys=[]
        for label in ('one','two'):
            path=self.home.parent/label/'file.md'
            path.parent.mkdir()
            path.write_bytes(b'## example  \n')
            keys.append(self.app.add_file(path))
        versions=self.op('versions')['versions']
        k=self.submit(file=keys[0],files=keys,tool='local',mode='format',versions={i:versions[i] for i in keys})
        self.wait()
        for key in keys:
            encoded=self.op('archive',task=k,file=keys[0],picks={key:[0]})['zip']
            with zipfile.ZipFile(io.BytesIO(base64.b64decode(encoded))) as z:
                self.assertEqual(z.namelist(),[key[:8]+'/file.md'])

    def test_legacy_source_preview_opens_in_english(self):
        path=self.home.parent/'file.js'
        path.write_text('let a=1;  ')
        key=self.app.add_file(path)
        k=self.submit(file=key,mode='inspect',tool='local')
        self.wait()
        self.app.jobs[k].update(mode='format',status='review',after='let a=1;\n')
        self.assertEqual(self.op('state',file=key,task=k,lang='en')['details'][0]['status'],'review')
        with self.assertRaisesRegex(Problem,'no_format'):
            self.op('apply',file=key,task=k,picks=[0])

    def test_branch_is_explicit_and_survives_restart(self):
        with patch('assistants.run',side_effect=self.fake):
            a=self.submit();self.wait()
            self.submit('B',parent=a);self.wait()
            c=self.submit('C',parent=a);self.wait()
            self.app.db.close()
            self.app=Relay(self.home)
            self.app.tools={'codex':'fake'}
            d=self.submit('D',parent=c);self.wait()
        self.assertEqual(self.calls[-2:], [('C',['A']),('D',['A','C'])])
        self.assertEqual([t['prompt'] for t in self.op('state',task=d)['details']],['A','C','D'])

    def test_failed_storage_retry_is_not_a_second_call(self):
        with patch('assistants.run',side_effect=self.fake):
            k=self.submit('hold')
            with patch.object(self.app,'save',side_effect=sqlite3.OperationalError('storage')):
                self.go.set();self.wait()
            self.assertFalse(self.app.active)
            self.assertEqual(self.app.jobs[k]['status'],'unsaved')
            with self.assertRaisesRegex(Problem,'check_first'):
                self.submit('again')
            self.op('retrySave',task=k)
            self.assertEqual(self.app.jobs[k]['status'],'done')
            self.assertEqual(len(self.calls),1)
            self.submit('next');self.wait()
            self.assertEqual(len(self.calls),2)

    def test_queue_and_follow_up(self):
        with patch('assistants.run',side_effect=self.fake):
            first=self.submit('hold')
            second=self.submit('second',parent=first)
            self.assertEqual(self.op('state')['queue'][0]['id'],second)
            self.go.set();self.wait()
        self.assertEqual(self.calls,[('hold',[]),('second',['hold'])])

    def test_cancel_waiting_and_revoke(self):
        phone=self.phone(ai=True)
        with patch('assistants.run',side_effect=self.fake):
            self.submit('hold')
            k=self.submit('cancel',phone)
            self.op('cancel',phone,task=k)
            m=self.submit('will be revoked',phone)
            self.op('logout',phone)
            self.go.set();self.wait()
        self.assertEqual([self.app.jobs[i]['status'] for i in (k,m)],['cancelled','cancelled'])
        self.assertEqual(len(self.calls),1)

    def test_queue_refreshes_versions(self):
        with patch('assistants.run',side_effect=self.fake):
            self.submit('hold')
            k=self.submit('stale')
            self.app.files[self.file].write_bytes(b'external')
            self.go.set();self.wait()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.app.jobs[k]['error'],'changed')

    def test_denied_actions_keep_session(self):
        phone=self.phone()
        with patch('assistants.run',side_effect=self.fake):
            k=self.submit('hold')
            self.assertFalse(self.op('state',phone,task=k)['details'][0]['canCancel'])
            with self.assertRaisesRegex(Problem,'denied'):
                self.op('cancel',phone,task=k)
            self.go.set();self.wait()
        key=self.submit(mode='format',tool='local')
        self.wait()
        self.assertFalse(self.op('state',phone,task=key)['details'][0]['canReject'])

    def test_ticket_result_is_specific(self):
        old=self.op('pair');new=self.op('pair')
        self.app.login(new['proof'],'')
        verdict=self.op('state')['tickets']
        self.assertEqual(verdict[old['ticket']],'replaced')
        self.assertEqual(verdict[new['ticket']],'paired')

    def test_result_signals_are_scoped(self):
        plain=self.phone(remember=True)
        self.assertFalse(self.op('state',plain)['remember'])
        with self.assertRaisesRegex(Problem,'denied'):
            self.op('updates',plain)
        base='https://127.0.0.1:12345'
        t=self.app.pair(dict(file=self.file,remember=True),base)
        mobile=digest(self.app.login(t['proof'],base),False)
        self.assertTrue(self.op('state',mobile)['remember'])
        self.submit('inspect',file=self.second,tool='local',mode='inspect')
        self.wait()
        self.assertEqual(self.op('updates',mobile),{'latest':''})
        k=self.submit('inspect',tool='local',mode='inspect')
        self.wait()
        self.assertEqual(self.op('updates',mobile),{'latest':k})
        self.op('logout',mobile)
        with self.assertRaisesRegex(Problem,'denied'):
            self.op('updates',mobile)

    def test_paired_ticket_list_is_bounded(self):
        for _ in range(52):
            self.op('logout',self.phone())
        self.assertLessEqual(len(self.op('state')['tickets']),48)

    def test_manual_reconciliation(self):
        keys=list(self.app.files)
        k=self.submit(mode='format',tool='local',files=keys,versions=self.op('versions')['versions'])
        self.wait()
        self.op('apply',task=k,picks={x:[0] for x in keys})
        job=self.app.jobs[k]
        job['status']='partial'
        self.app.save(job)
        self.app.files[self.second].write_bytes(b'external')
        with self.assertRaisesRegex(Problem,'changed'):
            self.op('restorePart',task=k,part=self.second)
        old=self.op('state',task=k)['details'][0]
        self.assertEqual([x['disposition'] for x in old['parts']],['saved','external'])
        self.op('restorePart',task=k,part=self.file)
        with self.assertRaisesRegex(Problem,'changed'):
            self.op('resolve',task=k,versions=old['versions'],confirm=True)
        versions=self.op('state',task=k)['details'][0]['versions']
        self.op('resolve',task=k,versions=versions,confirm=True)
        self.assertEqual(self.app.files[self.second].read_bytes(),b'external')
        self.assertFalse(self.op('state')['inbox'])

