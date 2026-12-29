import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults
from io import BytesIO

import assistants
from relay import Relay, endpoint
from server import handler
from workspace import Problem, chunks, clean, digest, local_action, read, selected


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='relay-test-'))
        self.app = Relay(self.root / 'store')
        self.file = next(iter(self.app.files))
        self.path = self.app.files[self.file]
        self.original = self.path.read_bytes()
        self.app.tools = {'codex': 'invalid', 'claude': 'invalid', 'dsh': 'invalid'}

    def tearDown(self):
        for ev in list(self.app.active.values()):
            ev.set()
        self.wait()
        self.app.db.close()

    def wait(self):
        for _ in range(400):
            if not self.app.active:
                return
            time.sleep(0.01)
        self.fail('worker did not finish')

    def op(self, op, actor='desk', **p):
        obj = dict(op=op, file=self.file)
        obj.update(p)
        return self.app.handle(obj, actor)

    def phone(self, **kw):
        ticket = self.op('pair', **kw)
        return digest(self.app.login(ticket['proof'], ticket['url']), False)

    def task(self, mode='format', actor='desk', **kw):
        args = dict(mode=mode, tool='local', request=secrets.token_hex(16),
                    version=self.op('state', actor)['version'])
        args.update(kw)
        result = self.op('submit', actor, **args)
        self.wait()
        return result['id']

    def test_select_apply_and_reverse(self):
        device = self.phone(write=True)
        key = self.task(actor=device)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(len(self.op('state', task=key)['details'][0]['changes']), 2)
        self.op('apply', device, task=key, picks=[0])
        self.assertEqual(self.path.read_bytes(), self.original.replace(b'  \n', b'\n', 1))
        with self.assertRaisesRegex(Problem, 'changed'):
            self.op('apply', task=key, picks=[1])
        self.op('undo', task=key)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_invalid_selection(self):
        key = self.task()
        for picks in ([], [-1], [False], [0, 0], [222], ['0']):
            with self.assertRaises(Problem):
                self.op('apply', task=key, picks=picks)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_conflict_from_original(self):
        k1 = self.task()
        k2 = self.task('append', prompt='next')
        self.op('apply', task=k2, picks=[0])
        updated = self.path.read_bytes()
        with self.assertRaisesRegex(Problem, 'changed'):
            self.op('apply', task=k1, picks=[0])
        self.assertEqual(updated, self.path.read_bytes())

    def test_newer_change_prevents_undo(self):
        k = self.task()
        self.op('apply', task=k, picks=[0])
        self.path.write_bytes(b'new work')
        with self.assertRaisesRegex(Problem, 'changed'):
            self.op('undo', task=k)
        self.assertEqual(self.path.read_bytes(), b'new work')

    def test_duplicate_request(self):
        p = dict(request=secrets.token_hex(16))
        self.assertEqual(self.task(**p), self.task(**p))
        self.assertEqual(len(self.app.jobs), 1)

    def test_single_use_and_revocation(self):
        p = self.op('pair')
        actor = digest(self.app.login(p['code'], ''), False)
        with self.assertRaisesRegex(Problem, 'expired'):
            self.app.login(p['proof'], '')
        self.op('revoke', device=self.app.devices[actor]['id'])
        with self.assertRaisesRegex(Problem, 'denied'):
            self.op('state', actor)

    def test_expiry(self):
        p = self.op('pair')
        self.app.pairing['until'] = 1
        with self.assertRaisesRegex(Problem, 'expired'):
            self.app.login(p['code'], '')
        actor = self.phone()
        self.app.devices[actor]['until'] = 1
        with self.assertRaisesRegex(Problem, 'denied'):
            self.op('state', actor)

    def test_attempt_limit(self):
        p = self.op('pair')
        for _ in range(5):
            with self.assertRaisesRegex(Problem, 'wrong'):
                self.app.login('wrong', '')
        with self.assertRaisesRegex(Problem, 'expired'):
            self.app.login(p['code'], '')

    def test_device_permissions(self):
        actor = self.phone()
        k = self.task(actor=actor)
        for op in ('pair', 'clear', 'remove', 'add', 'apply', 'undo', 'revoke'):
            with self.assertRaisesRegex(Problem, 'denied'):
                self.op(op, actor, task=k, picks=[0])
        with self.assertRaisesRegex(Problem, 'denied'):
            self.task('ask', actor, tool='codex', consent=True, prompt='test')
        self.op('reject', actor, task=k)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_file_scope(self):
        actor = self.phone()
        other = self.root / 'other.txt'
        other.write_text('OTHER_DEVICE')
        key = self.op('add', path=str(other))['file']
        s = self.op('state', actor, file=key)
        self.assertEqual([f['id'] for f in s['files']], [self.file])
        self.assertNotIn('OTHER_DEVICE', str(s))
        self.assertNotIn(str(self.path), str(s))
        with self.assertRaisesRegex(Problem, 'denied'):
            self.op('submit', actor, file=key)
        self.op('remove', file=key, revision=self.op('state',file=key)['revision'])
        self.assertEqual(other.read_text(), 'OTHER_DEVICE')

    def test_sensitive_files(self):
        for name in ('credentials.json', '.hidden.py', 'evil.exe', 'key.md'):
            q = self.root / name
            q.write_text('unreadable')
            with self.assertRaises(Problem):
                self.op('add', path=str(q))
        for value in ('password' + ' = ' + 'abcdefgh', 'gh'+'p_'+'x'*24, 'Traceback (most recent call last)'):
            with self.assertRaisesRegex(Problem, 'sensitive'):
                clean(value)
        with self.assertRaises(Problem):
            clean('0'*32769)

    def test_non_utf8_and_links(self):
        p = self.root / 'source.txt'
        p.write_bytes(b'\xff\xfe')
        with self.assertRaisesRegex(Problem, 'encoding'):
            read(p)
        p.write_bytes(b'hello')
        try:
            os.link(p, self.root / 'linked.txt')
        except OSError:
            self.skipTest('hardlink unavailable')
        with self.assertRaisesRegex(Problem, 'path'):
            read(p)

    def test_replace_crlf_bom(self):
        data = b'\xef\xbb\xbfA\r\nB\r\nA\r\n'
        self.path.write_bytes(data)
        k = self.task('replace', prompt='A', other='Z')
        self.op('apply', task=k, picks=[1])
        self.assertEqual(self.path.read_bytes(), data[:-3]+b'Z\r\n')
        self.op('undo', task=k)
        self.assertEqual(self.path.read_bytes(), data)

    def test_json_duplicate_and_partial(self):
        with self.assertRaisesRegex(Problem, 'invalid_json'):
            local_action('format', '{"a":1,"a":2}', '', '', '.json')
        doc = self.root/'one.json'
        doc.write_text('{"a":1}')
        self.file = self.op('add', path=str(doc))['file']
        k = self.task('replace', prompt='}', other='')
        with self.assertRaisesRegex(Problem, 'invalid_json'):
            self.op('apply', task=k, picks=[0])
        self.assertEqual(doc.read_text(), '{"a":1}')

    def test_no_replay_and_persistence(self):
        self.task('inspect')
        k = self.task('append', prompt='go')
        self.app.jobs[k]['status'] = 'running'
        self.app.save(self.app.jobs[k])
        self.app.db.close()
        self.app = Relay(self.root / 'store')
        self.assertEqual(self.app.jobs[k]['status'], 'interrupted')
        self.assertEqual(len(self.op('state')['tasks']), 2)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_atomic_replace_failure(self):
        k = self.task()
        with patch('workspace.os.replace', side_effect=OSError('private diagnostic')):
            with self.assertRaisesRegex(Problem, '^write$'):
                self.op('apply', task=k, picks=[0])
        self.assertEqual(self.app.jobs[k]['status'], 'review')
        self.assertEqual(self.original, self.path.read_bytes())

    def test_empty_and_rejected(self):
        k = self.task('replace', prompt='nothing matches')
        self.assertEqual(self.app.jobs[k]['error'], 'nomatch')
        with self.assertRaises(Problem):
            self.task('append', prompt=' ')
        with self.assertRaises(Problem):
            self.task('ask', tool='unlisted', consent=True, prompt='x')
        with self.assertRaises(Problem):
            self.task('ask', tool='codex', prompt='x')

    def test_switch_assistants(self):
        actor = self.phone(ai=True)
        with patch('assistants.invoke', return_value=b'{"type":"item.completed","item":{"type":"agent_message","text":"OK"}}') as call:
            a = self.task('ask', actor, tool='codex', prompt='question', consent=True)
            self.assertIn('read-only', call.call_args.args[0])
            self.assertNotIn('question', call.call_args.args[0])
            self.assertIn(b'question', call.call_args.args[1])
        obj = dict(summary='summary', content='new text')
        with patch('assistants.invoke', return_value=json.dumps(dict(type='result', result=json.dumps(obj))).encode()) as call:
            b = self.task('edit', actor, tool='claude', prompt='revise', consent=True, parent=a)
            self.assertIn(b'question', call.call_args.args[1])
            self.assertIn('--safe-mode', call.call_args.args[0])
        self.assertEqual(len(self.op('state', task=b)['details']), 2)
        self.assertEqual(self.app.jobs[b]['status'], 'review')
        self.assertEqual(self.original, self.path.read_bytes())
        self.op('apply', task=b, picks=[0])
        self.assertEqual(self.path.read_text(), 'new text')
        with self.assertRaises(Problem):
            self.task('ask', actor, tool='dsh', prompt='x', consent=True)

    def test_bad_reply(self):
        for tool, text in [('claude', b'{"is_error":true,"result":"private"}'),
                           ('codex', b'{"type":"error","message":"private"}'),
                           ('dsh', b'not an edit')]:
            with self.assertRaises(Problem):
                assistants.parse_reply(tool, 'edit', text, '')
        with patch('assistants.invoke', side_effect=RuntimeError('PRIVATE_DETAIL')):
            k = self.task('ask', tool='dsh', prompt='question', consent=True)
        self.assertNotIn('PRIVATE_DETAIL', str(self.op('state', task=k)))

    def test_subprocess(self):
        data = b'hello'
        res = assistants.invoke([sys.executable, '-B', '-c', 'import sys;print(sys.stdin.read())'],
                                data, self.app.work, threading.Event(), 6)
        self.assertEqual(res.strip(), data)
        with self.assertRaisesRegex(Problem, 'timeout'):
            assistants.invoke([sys.executable, '-B', '-c', 'import time;time.sleep(2)'],
                              data, self.app.work, threading.Event(), .12)

    def test_cancel_revoke(self):
        actor = self.phone(ai=True)
        def fake(*args):
            args[-1].wait(2)
            return 'late output', None
        with patch('assistants.run', side_effect=fake):
            k = self.op('submit', actor, tool='codex', mode='ask', prompt='question', consent=True,
                        request=secrets.token_hex(16), version=self.op('state')['version'])['id']
            with self.assertRaisesRegex(Problem, 'busy'):
                self.task()
            self.op('logout', actor)
            self.wait()
            self.assertEqual(self.app.jobs[k]['status'], 'cancelled')
            self.assertNotIn('late output', str(self.op('state', task=k)))

    def test_origin(self):
        self.assertEqual(endpoint('https://example.org/'), 'https://example.org')
        for url in ['http://example.org', 'https://x.org/sub', 'https://user@example.org', 'https://x.org:99999']:
            with self.assertRaisesRegex(Problem, 'origin'):
                endpoint(url)

    def test_hunks(self):
        for a, b in [('a\nb\nc\n', 'x\nb\ny\n'), ('hello', ''), ('', 'new'), ('same', 'same\n')]:
            items = chunks(a, b)
            self.assertEqual(selected(a, items, list(range(len(items)))), b)

    def test_document_with_links(self):
        text = 'See https://example.org/docs for more information'
        self.assertEqual(clean(text), text)
        with self.assertRaisesRegex(Problem, 'sensitive'):
            clean('Q' + ':/folder/example.txt')

    def test_preflight_does_not_execute(self):
        path = self.root / 'mod.py'
        path.write_text('raise RuntimeError()\n')
        self.file = self.op('add', path=str(path))['file']
        k = self.task('append', prompt='print(1)')
        self.assertEqual(self.op('preview', task=k, picks=[0])['check'], 'python')
        self.assertEqual(path.read_text(), 'raise RuntimeError()\n')
        k = self.task('append', prompt='print(')
        for op in ['preview', 'apply']:
            with self.assertRaisesRegex(Problem, 'invalid_python'):
                self.op(op, task=k, picks=[0])

    def request(self, admin, params, host=None, origin=None, cookie=''):
        port = 18764 if admin else 18765
        name = host or f'127.0.0.1:{port}'
        env, meta = {}, []
        setup_testing_defaults(env)
        payload = json.dumps(params).encode()
        env.update(HTTP_HOST=name, REQUEST_METHOD='POST', HTTP_ORIGIN=origin or 'http://'+name,
                   HTTP_X_RELAY='1', HTTP_COOKIE=cookie, CONTENT_TYPE='application/json',
                   CONTENT_LENGTH=str(len(payload)), PATH_INFO='/api')
        env['wsgi.input'] = BytesIO(payload)
        data = handler(self.app, port, admin, threading.Event())(env, lambda *args: meta.extend(args))
        return meta[0], dict(meta[1]), json.loads(data[0])

    def test_pairing_route_and_pending_revocation(self):
        origin = 'https://relay.example.org'
        for lang, route in (('en', '/en/'), ('zh', '/')):
            with patch('server.qr', return_value='image') as encoder:
                request = dict(op='pair', selectionStamp=self.app.selection_stamp(), file=self.file, url=origin, lang=lang)
                status, _, ticket = self.request(True, request)
                self.assertEqual(status, '200 OK')
                self.assertEqual(encoder.call_args.args[0].split('#')[0], origin+route)
            self.assertTrue(self.op('state')['pending'])
            self.op('revoke', device='pending')
            self.assertFalse(self.op('state')['pending'])
            with self.assertRaisesRegex(Problem, 'expired'):
                self.app.login(ticket['code'], origin)

    def test_api_private_https(self):
        origin = 'https://relay.example.org'
        p = self.request(True, dict(op='pair', selectionStamp=self.app.selection_stamp(), file=self.file, url=origin))[2]
        self.assertTrue(p['qr'].startswith('data:image/png'))
        self.assertNotIn('proof', p)
        host = origin[8:]
        status, headers, _ = self.request(False, dict(op='login', code=p['code']), host, origin)
        self.assertEqual(status, '200 OK')
        cookie = headers['Set-Cookie']
        for attr in ('Secure', 'SameSite=Strict', 'HttpOnly'):
            self.assertIn(attr, cookie)
        session = cookie.split(';')[0]
        self.assertFalse(self.request(False, dict(op='state'), host, origin, session)[2]['desk'])
        self.assertEqual(self.request(False, dict(op='state'), cookie=session)[0], '403 Forbidden')
        self.assertEqual(self.request(False, dict(op='shutdown'), host, origin, session)[0], '403 Forbidden')

    def test_api_cross_site(self):
        for kwargs in ({'origin':'https://example.org'}, {'host':'example.org'}):
            self.assertEqual(self.request(True, dict(op='state'), **kwargs)[0], '403 Forbidden')
        self.assertEqual(self.request(False, dict(op='state'))[0], '403 Forbidden')
        for bad in [None, [], dict(op='submit', task={}), dict(op='unknown')]:
            response = self.request(True, bad)
            self.assertIn('error', response[2])
            self.assertEqual(len(response[2]), 1)
