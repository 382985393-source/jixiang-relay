"""Localize only static assets from the installed distribution. Never process file contents."""
import json
import re
from pathlib import Path
from functools import lru_cache

WEB = Path(__file__).resolve().parent / 'web'
MESSAGES = json.loads((WEB/'en.json').read_text(encoding='utf8'))
COPY = re.compile(r'[\u3400-\u9fff，。？！「」：、（）…；]+')


@lru_cache(maxsize=20)
def asset(name, english=False):
    raw = (WEB / name).read_bytes()
    if not english or name not in ('app.js', 'groups.js', 'manifest.json', 'index.html'):
        return raw
    source = raw.decode('utf8')
    if name == 'index.html':
        source = (source.replace('lang="zh-CN"', 'lang="en"')
                  .replace('/app.js', '/en/app.js').replace('/groups.js','/en/groups.js')
                  .replace('/manifest.json','/en/manifest.json')
                  .replace('href="/en/" lang="en">EN', 'href="/" lang="zh-CN">ZH')
                  .replace('即象随行 · Jixiang Relay', 'Jixiang Relay')
                  .replace('JIXIANG RELAY</small>', '0.9.0</small>'))
    if name == 'manifest.json':
        source = (source.replace('即象随行 · Jixiang Relay', 'Jixiang Relay')
                  .replace('"start_url": "/"', '"start_url": "/en/"'))
    if name == 'app.js':
        source = (source.replace('即象随行 · Jixiang Relay', 'Jixiang Relay')
                  .replace('已连接 ${S.devices.length}', 'Paired · ${S.devices.length}')
                  .replace('已连接 \'+S.devices.length+\' 台手机', 'Devices: \'+S.devices.length+\'')
                  .replace('${esc(r.url)}</p>', '${esc(r.url)}/en/</p>')
                  .replace('可查看所选文件和对应历史，最多 6 个文件，12 小时后到期。',
                           'Share up to 6 files and their history for 12 hours.')
                  .replace('和常见代码文件。UTF-8', 'and common code files. UTF-8')
                  .replace('${picks.length} 处改动', "${picks.length===1?'1 change':picks.length+' changes'}")
                  .replace('每行粘贴一个本机文件路径，最多 6 个。确认修改后会写回原件。',
                           'Paste up to 6 local paths, one per line. Saving changes updates the originals.'))
    if name == 'groups.js':
        source = (source.replace('全选 / 取消', 'Toggle all')
                  .replace("f.changes.length+' 处改动'", "(f.changes.length===1?'1 change':f.changes.length+' changes')")
                  .replace("'已选 '+f.picks.length+' 处'", "'Selected: '+f.picks.length")
                  .replace("'已写入 '+files.length+' 个文件'", "'Files saved: '+files.length")
                  .replace("'预览所选 · '+files.length+' 个文件'", "'Preview · '+files.length+(files.length===1?' file':' files')"))
    source = source.replace('输入电脑上显示的 8 位配对码','Enter the 8-digit code shown on your computer')
    return COPY.sub(lambda m: MESSAGES[m.group()], source).encode('utf8')
