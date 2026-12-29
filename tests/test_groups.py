import base64
from io import BytesIO
import json
from pathlib import Path
import secrets
import tempfile
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import groups
from relay import Relay
from workspace import Problem, digest


class Groups(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='relay-groups-'))
        self.app = Relay(self.root/'state')
        self.main = next(iter(self.app.files))
        self.paths = [self.root/'title.md', self.root/'copy.txt', self.root/'ui.json']
        self.original = [b'old title\nmiddle\nold footer\n', b'\xef\xbb\xbfold description\r\n', b'{"title":"old"}']
        for path, data in zip(self.paths, self.original):
            path.write_bytes(data)
        self.keys = self.app.add_files(self.paths)
        self.a, self.b, self.c = self.keys
        self.picks = {k:[0] for k in self.keys}
        self.app.tools = {'codex': 'test'}

    def tearDown(self):
        self.app.db.close()

    def action(self, op, actor='desk', **kwargs):
        p = dict(file=self.a, op=op)
        p.update(kwargs)
        return self.app.handle(p, actor)

    def phone(self, keys, write=True, ai=False):
        ticket = self.action('pair', files=keys, write=write, ai=ai)
        return digest(self.app.login(ticket['code'], ''), False)

    def request(self, keys=None, actor='desk', **kw):
        keys = keys or self.keys
        versions = self.action('versions', actor)['versions']
        p = dict(tool='local', mode='replace', prompt='old', other='new', request=secrets.token_hex(16),
                 files=keys, versions={k:versions.get(k) for k in keys}, version=versions[self.a])
        p.update(kw)
        return p

    def submit(self, actor='desk', **kw):
        p = self.request(actor=actor, **kw)
        key = self.action('submit',actor,**p)['id']
        for _ in range(300):
            if key not in self.app.active:
                return key
            time.sleep(.01)
        self.fail('task timeout')

    def assert_originals(self):
        self.assertEqual([p.read_bytes() for p in self.paths],self.original)

    def test_partial_export_then_reverse(self):
        k=self.submit()
        picks={self.a:[1],self.b:[0]}
        selected=self.action('preview',task=k,picks=picks)['files']
        self.assertEqual(len(selected),2)
        self.assertEqual(selected[0]['content'],'old title\nmiddle\nnew footer\n')
        data=self.action('archive',task=k,picks=picks)['zip']
        with ZipFile(BytesIO(base64.b64decode(data))) as z:
            self.assertEqual(z.namelist(),['title.md','copy.txt'])
            self.assertEqual(z.read('copy.txt'),self.original[1].replace(b'old',b'new'))
        self.assert_originals()
        self.action('apply',task=k,picks=picks)
        self.assertEqual(self.paths[0].read_text(), selected[0]['content'])
        self.assertEqual(self.paths[2].read_bytes(),self.original[2])
        self.action('undo',task=k)
        self.assert_originals()

    def test_bad_file_blocks_every_write(self):
        k=self.submit(other='"')
        with self.assertRaisesRegex(Problem, 'invalid_json'):
            self.action('apply',task=k,picks=self.picks)
        self.assert_originals()

    def test_change_after_preview(self):
        k=self.submit()
        self.action('preview',task=k,picks=self.picks)
        self.paths[-1].write_bytes(b'{}')
        with self.assertRaisesRegex(Problem, 'changed'):
            self.action('apply',task=k,picks=self.picks)
        self.assertEqual(self.paths[0].read_bytes(),self.original[0])
        self.assertEqual(self.paths[-1].read_bytes(),b'{}')

    def test_second_write_fails(self):
        k=self.submit()
        real=groups.replace
        def fail(path,*args):
            if path==self.paths[1]:
                raise OSError('simulated')
            real(path,*args)
        with patch('groups.replace',side_effect=fail):
            with self.assertRaisesRegex(Problem, 'write'):
                self.action('apply',task=k,picks=self.picks)
        self.assertEqual(self.app.jobs[k]['status'],'review')
        self.assert_originals()

    def test_rollback_keeps_external_edit(self):
        k=self.submit()
        real=groups.replace
        def fail(path,*args):
            if path==self.paths[1]:
                self.paths[0].write_bytes(b'foreign')
                raise OSError('simulated')
            real(path,*args)
        with patch('groups.replace',side_effect=fail):
            with self.assertRaisesRegex(Problem,'partial'):
                self.action('apply',task=k,picks=self.picks)
        self.assertEqual(self.app.jobs[k]['status'],'partial')
        self.assertEqual(self.paths[0].read_bytes(),b'foreign')
        self.assertEqual(self.paths[2].read_bytes(),self.original[2])

    def test_no_partial_undo(self):
        k=self.submit()
        self.action('apply',task=k,picks=self.picks)
        self.paths[1].write_bytes(b'newer')
        with self.assertRaisesRegex(Problem,'changed'):
            self.action('undo',task=k)
        self.assertTrue(self.paths[0].read_bytes().startswith(b'new'))
        self.assertEqual(self.paths[1].read_bytes(),b'newer')

    def test_scope_never_projects_unapproved_file(self):
        dev=self.phone([self.a,self.b])
        k=self.submit()
        s=self.action('state',dev,task=k)
        for key in ('details','tasks','inbox'):
            self.assertFalse(s[key])
        self.assertNotIn('ui.json',json.dumps(s))
        for op in ('preview','apply','archive','reject','undo'):
            with self.assertRaisesRegex(Problem,'denied'):
                self.action(op,dev,task=k,picks=self.picks)
        with self.assertRaisesRegex(Problem,'denied'):
            self.submit(dev)
        with self.assertRaises(Problem):
            self.submit(dev,keys=[self.a],parent=k)

    def test_selection_permissions(self):
        actor=self.phone(self.keys,write=False)
        k=self.submit(actor)
        s=self.action('state',actor,file=self.c,task=k)
        self.assertEqual(len(s['details'][0]['parts']),3)
        self.assertEqual(len(s['inbox']),1)
        self.assertTrue(self.action('archive',actor,task=k,picks=self.picks)['zip'])
        with self.assertRaisesRegex(Problem,'denied'):
            self.action('apply',actor,task=k,picks=self.picks)
        self.assert_originals()

    def test_versions_and_deduplication(self):
        p=self.request()
        self.paths[2].write_bytes(b'{}')
        with self.assertRaisesRegex(Problem,'changed'):
            self.action('submit',**p)
        p=self.request()
        k=self.submit(**p)
        self.assertEqual(k,self.action('submit',**p)['id'])
        self.assertEqual(k,self.action('receipt',request=p['request'])['id'])
        self.assertFalse(self.action('receipt',self.phone(self.keys),request=p['request'])['id'])

    def test_recover_journal(self):
        k=self.submit()
        self.action('apply',task=k,picks=self.picks)
        job=self.app.jobs[k]
        job['status']='writing'
        self.app.save(job)
        self.app.db.close()
        self.app=Relay(self.root/'state')
        self.assertEqual(self.app.jobs[k]['status'],'applied')
        self.action('undo',task=k)
        self.assert_originals()

    def test_assistant_single_request(self):
        def reply(number):
            obj=dict(summary='ok',files=[dict(number=number,content='fresh')])
            return json.dumps(dict(type='item.completed',item=dict(type='agent_message',text=json.dumps(obj)))).encode()
        with patch('assistants.invoke',return_value=reply(2)) as call:
            k=self.submit(tool='codex',mode='edit',consent=True)
            self.assertEqual(call.call_count,1)
            self.assertEqual(len(json.loads(call.call_args.args[1].split(b'\n',1)[1])['files']),3)
            self.assertNotIn(str(self.root).encode(),call.call_args.args[1])
            self.assertEqual(self.app.jobs[k]['status'],'review')
            self.assert_originals()
        with patch('assistants.invoke',return_value=reply(9)):
            k=self.submit(tool='codex',mode='edit',consent=True)
            self.assertEqual(self.app.jobs[k]['error'],'reply')
            self.assert_originals()

    def test_notes_and_multi_add_validation(self):
        f=self.action('note',name='one',text='contents')['file']
        self.assertEqual(self.app.files[f].read_bytes(),b'contents')
        with self.assertRaises(Problem):
            self.action('note',name='one',text='overwrite')
        other=self.root/'new.md'
        other.write_bytes(b'new')
        with self.assertRaises(Problem):
            self.action('add',paths=[str(other),str(self.paths[1])])
        self.assertNotIn(other,self.app.files.values())
        with self.assertRaises(Problem):
            self.action('note',name='../bad',text='')

    def test_remove_revokes_all_references(self):
        device=self.phone(self.keys)
        k=self.submit()
        self.action('remove',file=self.b,revision=self.action('state',file=self.b)['revision'])
        self.assertNotIn(k,self.app.jobs)
        self.assertNotIn(device,self.app.devices)
        self.assert_originals()

    def test_ambiguous_names(self):
        encoded=groups.archive([dict(content=str(i),bom=False,name='title.md') for i in range(2)])
        with ZipFile(BytesIO(base64.b64decode(encoded))) as z:
            self.assertEqual(z.namelist(),['1/title.md','2/title.md'])
            self.assertEqual(z.read('2/title.md'),b'1')
