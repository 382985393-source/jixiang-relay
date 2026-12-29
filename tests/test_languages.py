import json
from pathlib import Path
import secrets
import tempfile
import time
import unittest
from unittest.mock import patch

from languages import asset
from relay import Relay
from workspace import local_action


class LanguageTests(unittest.TestCase):
    def setUp(self):
        home = Path(tempfile.mkdtemp(prefix='relay-i18n-'))
        self.app = Relay(home)
        self.addCleanup(self.app.db.close)

    def test_static_languages(self):
        for file in ('index.html', 'groups.js', 'app.js', 'manifest.json'):
            en = asset(file, True).decode()
            self.assertNotRegex(en, '[\u3400-\u9fff]')
            self.assertRegex(asset(file, False).decode(), '[\u3400-\u9fff]')
        self.assertIn('lang="en"', asset('index.html', True).decode())
        self.assertIn('/en/groups.js', asset('index.html', True).decode())
        self.assertIn('href="/en/"', asset('index.html').decode())
        self.assertEqual(json.loads(asset('manifest.json', True))['start_url'], '/en/')
        self.assertEqual(json.loads(asset('manifest.json'))['start_url'], '/')
        self.assertIn('Charges may apply.', asset('groups.js', True).decode())
        self.assertIn('Incorrect code', asset('app.js', True).decode())

    def test_default_notes_share_one_store(self):
        a = self.app.state({}, 'desk')
        b = self.app.state({'lang': 'en'}, 'desk')
        self.assertEqual(a['files'], b['files'])
        self.assertNotEqual(a['file'], b['file'])
        self.assertIn('随行便笺', a['text'])
        self.assertIn('Daily notes', b['text'])
        c = self.app.state(dict(lang='en', file=a['file'], tag=a['tag']), 'desk')
        self.assertEqual(c['text'], a['text'])

    def task(self, mode, group=False, **extra):
        keys = list(self.app.files)
        params = dict(op='submit', file=keys[0], tool='local', mode=mode,
                      request=secrets.token_hex(16), version=self.app.state({}, 'desk')['version'])
        if group:
            params.update(files=keys, versions=self.app.handle(dict(op='versions',file=keys[0]),'desk')['versions'])
        params.update(extra)
        key = self.app.handle(params, 'desk')['id']
        for _ in range(300):
            if key not in self.app.active:
                break
            time.sleep(.01)
        self.assertNotIn(key, self.app.active)
        return [self.app.state(dict(file=keys[0], task=key, lang=lang), 'desk')['details'][0]
                for lang in ('zh', 'en')]

    def test_change_language_keeps_content(self):
        zh, en = self.task('replace', prompt='今天', other='明天')
        self.assertIn('找到', zh['answer'])
        self.assertEqual('Matches: 1', en['answer'])
        for field in ('id', 'prompt', 'other', 'changes'):
            self.assertEqual(zh[field], en[field])
        self.assertEqual(en['prompt'], '今天')

    def test_batch_inspection_and_edit(self):
        zh, en = self.task('inspect', True)
        self.assertIn('待办', zh['answer'])
        self.assertIn('Open items:', en['answer'])
        self.assertIn('整理想法', en['answer'])
        a, b = self.task('format', True)
        self.assertEqual(a['parts'], b['parts'])
        self.assertIn('Files changed: 2', b['answer'])

    def test_assistant_answer_untouched(self):
        self.app.tools = {'codex':'mock'}
        with patch('assistants.run', return_value=('请保留「检查文件」这几个字。', None)):
            zh, en = self.task('ask', tool='codex', prompt='问题', consent=True)
        self.assertEqual(zh['answer'], en['answer'])
        self.assertIn('检查文件', en['answer'])

    def test_local_results_identical(self):
        for mode in ('inspect', 'format', 'append', 'replace'):
            args = mode, 'foo  \n', 'foo', '内容', '.md'
            zh = local_action(*args)
            en = local_action(*args, True)
            self.assertNotEqual(zh[0], en[0])
            self.assertEqual(zh[1], en[1])
