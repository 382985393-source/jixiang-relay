"""One explicitly selected UTF-8 file per workspace. Never evaluate its contents."""
import ast
import difflib
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path

LIMIT = 32768
TYPES = {'.txt', '.md', '.py', '.js', '.ts', '.jsx', '.tsx', '.html', '.css',
         '.go', '.rs', '.dart', '.json', '.vue', '.swift', '.kt', '.java'}
SENSITIVE = re.compile(
    r'(?i)-----BEGIN [A-Z ]*PRIVATE KEY|(?:github_pat_|gh[pousr]_|sk-|xox[baprs]-)[\w-]{12,}'
    r'|(?:password|passwd|api[_-]?key|access[_-]?token|secret|authorization)["\x27 ]*[:=]\s*["\x27]?[^\s"\x27]{5,}'
    r'|bearer\s+[\w.+/=-]{12,}|://[^\s/]+:[^\s/]+@|(?<![\w/])(?:[a-z]:[\\/]|/(?:home|Users|root)/)[^\s]+'
    r'|(?:traceback \(most recent call last\)|\bat [\w.]+ \([^)\n]+:\d+:\d+\))')
FORBIDDEN = {'auth', 'credentials', 'secrets', 'config', 'settings', 'agents', 'claude',
             'id_rsa', 'package-lock', 'package', 'token', 'password', 'key', 'private'}


class Problem(Exception):
    """Only a fixed code may cross the HTTP boundary."""


def require(value, code='input'):
    if not value:
        raise Problem(code)


def clean(value, limit=LIMIT):
    require(isinstance(value, str) and len(value) <= limit, 'size')
    try:
        require(len(value.encode('utf-8')) <= LIMIT, 'size')
    except UnicodeError:
        raise Problem('encoding')
    require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069]', value), 'encoding')
    require(not SENSITIVE.search(value), 'sensitive')
    return value


def check_name(path):
    require(path.is_absolute() and not str(path).startswith(('\\\\', '//')), 'path')
    require(path.suffix.lower() in TYPES and not any(p.startswith('.') or p.endswith((' ', '.'))
            or ':' in p for p in path.parts[1:]), 'path')
    require(not set(re.split(r'[\W_]+', path.stem.lower())) & FORBIDDEN, 'path')
    require(not getattr(os.path, 'isreserved', lambda _: False)(path), 'path')
    clean(path.name, 120)


def check_path(path):
    check_name(path)
    try:
        for p in [*reversed(path.parents), path]:
            s = p.lstat()
            require(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 1024, 'path')
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'path')
        require(s.st_size <= LIMIT, 'size')
        require(path.resolve() == path, 'path')
    except (OSError, ValueError, RuntimeError):
        raise Problem('file')


def read(path):
    check_path(path)
    try:
        with path.open('rb') as f:
            raw = f.read(LIMIT + 1)
        require(len(raw) <= LIMIT, 'size')
        text = raw.decode('utf-8-sig')
        clean(text)
        require(len(text.splitlines()) <= 1600, 'size')
        return text, raw.startswith(b'\xef\xbb\xbf')
    except UnicodeError:
        raise Problem('encoding')
    except OSError:
        raise Problem('file')


def digest(text, bom):
    return hashlib.sha256(bytes([bom]) + text.encode('utf8')).hexdigest()


def written_digest(text, bom):
    """Match read() when pasted text itself starts with a UTF-8 signature."""
    if not bom and text.startswith('\ufeff'):
        return digest(text[1:], True)
    return digest(text, bom)


def replace(path, expected, content, bom):
    clean(content)
    require(len(content.splitlines()) <= 1600 and len(content.encode()) + 3 * bom <= LIMIT, 'size')
    require(digest(*read(path)) == expected, 'changed')
    temp = path.with_name('.relay-' + secrets.token_hex(12))
    owned = None
    try:
        with temp.open('xb') as f:
            owned = os.fstat(f.fileno())
            f.write(content.encode('utf-8-sig' if bom else 'utf-8'))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp, stat.S_IMODE(path.stat().st_mode))
        require(digest(*read(path)) == expected, 'changed')
        os.replace(temp, path)
        owned = None
    except OSError:
        raise Problem('write') from None
    finally:
        if owned is not None:
            try:
                # Never remove an existing file or a different object substituted at this name.
                require(os.path.samestat(owned, temp.lstat()), 'cleanup')
                temp.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                raise Problem('cleanup') from None


def linesep(text):
    return '\r\n' if '\r\n' in text else '\n'


def chunks(before, after):
    a, b = before.splitlines(True), after.splitlines(True)
    diff = difflib.SequenceMatcher(None, a, b)
    return [dict(n=i + 1, old=a[i:j], new=b[k:l]) for op, i, j, k, l in diff.get_opcodes()
            if op != 'equal']


def selected(before, changes, picks):
    require(isinstance(picks, list) and picks and all(type(i) is int and 0 <= i < len(changes)
            for i in picks) and len(set(picks)) == len(picks))
    lines = before.splitlines(True)
    for i in sorted(picks, reverse=True):
        part = changes[i]
        start = part['n'] - 1
        lines[start:start + len(part['old'])] = part['new']
    return ''.join(lines)


def parse_json(text):
    def unique(items):
        require(len(dict(items)) == len(items), 'invalid_json')
        return dict(items)
    try:
        return json.loads(text, object_pairs_hook=unique,
                          parse_constant=lambda _: require(False, 'invalid_json'))
    except (RecursionError, ValueError):
        raise Problem('invalid_json')


def preflight(content, suffix):
    clean(content)
    if suffix == '.json':
        parse_json(content)
        return 'json'
    if suffix == '.py':
        try:
            ast.parse(content)
        except (SyntaxError, ValueError, RecursionError):
            raise Problem('invalid_python')
        return 'python'
    return 'text'


def json_tokens(text):
    # Preserve numbers verbatim, including exponents, negative zero and long decimals.
    parse_json(text)
    return re.findall(r'"(?:\\.|[^"\\])*"|[^\s{}[\],:"]+|[{}\[\],:]', text)


def format_json(before, nl):
    tokens = json_tokens(before)
    out = []
    depth = size = 0
    for i, token in enumerate(tokens):
        prev = tokens[i-1] if i else ''
        close = token in ('}', ']')
        opening = prev in ('{', '[')
        if close:
            depth -= 1
        if i and (close or opening or prev == ',') and not (close and opening):
            piece = nl + '  '*depth + token
        else:
            piece = (' ' if prev == ':' else '') + token
        size += len(piece)
        require(size <= LIMIT, 'size')
        out.append(piece)
        if token in ('{', '['):
            depth += 1
    return ''.join(out) + nl


def safe_format(before, suffix):
    nl = linesep(before)
    if suffix == '.json':
        return format_json(before, nl)
    require(suffix in ('.md', '.py', '.txt'), 'no_format')
    # Retain per-line endings. Only unambiguous ATX headings can be trimmed in Markdown.
    if suffix == '.md' and re.search(r'(?m)^[ \t>]*(?:`{3,}|~{3,}|<|:[:]|(?:[-+*]|\d+[.)])\s+(?:`{3,}|~{3,}))', before):
        return before
    keep = set()
    if suffix == '.py':
        import io
        import tokenize
        try:
            for t in tokenize.generate_tokens(io.StringIO(before).readline):
                if t.type == tokenize.STRING or 'STRING' in tokenize.tok_name[t.type]:
                    keep.update(range(t.start[0], t.end[0]+1))
        except (ValueError, SyntaxError, tokenize.TokenError):
            raise Problem('no_format')
    out = []
    for i, line in enumerate(before.splitlines(True), 1):
        body = line.rstrip('\r\n')
        ending = line[len(body):]
        if i not in keep and (suffix != '.md' or re.match(r'^ {0,3}#{1,6}[ \t]+', body)):
            body = body.rstrip(' \t')
        out.append(body + ending)
    result = ''.join(out)
    if result and suffix != '.md' and not result.endswith(('\n','\r')):
        result += nl
    return result


def verify_format(before, content, suffix):
    if suffix == '.json':
        require(json_tokens(before) == json_tokens(content), 'no_format')
    elif suffix == '.py':
        try:
            def tree(s):
                return ast.dump(ast.parse(s, type_comments=True))
            require(tree(before) == tree(content), 'no_format')
        except (SyntaxError, ValueError, RecursionError):
            raise Problem('no_format')
    elif suffix == '.md':
        # Reject ambiguous partial changes in legacy proposals too.
        allowed = safe_format(before, suffix)
        old = before.splitlines(True)
        new = content.splitlines(True)
        require(len(old) == len(new) and all(c in (a,b) for a,b,c in
                zip(old, allowed.splitlines(True), new, strict=True)), 'no_format')
    else:
        require(suffix == '.txt','no_format')


def local_action(mode, before, prompt, other, suffix, english=False):
    nl = linesep(before)
    lines = before.splitlines()
    if mode == 'inspect':
        todo = [(i, line) for i, line in enumerate(lines, 1)
                if re.search(r'\b(?:TODO|FIXME)\b|^\s*[-*] \[ \]', line, re.I)]
        trailing = [i for i, line in enumerate(lines, 1) if line.rstrip() != line]
        msg = [f'{len(lines)} 行 · {len(before)} 个字符 · {len(before.encode())} 字节']
        if suffix == '.json':
            parse_json(before)
            msg.append('JSON 语法正确')
        msg.append(f'行末空白 {len(trailing)} 处' + ('，第 ' + '、'.join(map(str, trailing[:8])) + ' 行' if trailing else ''))
        msg.append(f'待办 {len(todo)} 项')
        if english:
            msg = [f'{len(lines)} lines · {len(before)} characters · {len(before.encode())} bytes']
            if suffix == '.json':
                msg.append('Valid JSON')
            msg.append(f'Lines with trailing spaces: {len(trailing)}' +
                       (' (' + ', '.join(map(str,trailing[:8])) + ')' if trailing else ''))
            msg.append(f'Open items: {len(todo)}')
        return '\n'.join(msg + [f'L{i}  {line[:100]}' for i, line in todo[:10]]), None
    if mode == 'format':
        candidate = safe_format(before, suffix)
        verify_format(before, candidate, suffix)
        msg = '已整理缩进和换行' if suffix == '.json' else '已检查可安全整理的空白。'
    elif mode == 'replace':
        require(prompt and prompt in before, 'nomatch')
        candidate = before.replace(prompt, other)
        msg = f'找到 {before.count(prompt)} 处匹配'
    elif mode == 'append':
        require(prompt.strip())
        candidate = before + (nl if before and not before.endswith('\n') else '') + prompt.replace('\r\n', '\n').replace('\n', nl) + nl
        msg = '在文件末尾追加内容'
    else:
        raise Problem('input')
    if english:
        msg = {'format': 'Formatted JSON.' if suffix=='.json' else 'Checked whitespace that can be safely formatted.',
               'replace': f'Matches: {before.count(prompt)}', 'append': 'Append text to the end of the file.'}[mode]
    return msg, candidate


def inline_pictures(text):
    """Standalone Markdown PNG data URIs only, never resolve links or file paths."""
    import base64
    import binascii
    import struct
    images=[]
    for n,line in enumerate(text.splitlines()):
        match=re.fullmatch(r'!\[([^\]\r\n]{0,80})\]\(data:image/png;base64,([A-Za-z0-9+/=]{40,32000})\)',line)
        if not match:
            continue
        alt,encoded=match.groups()
        try:
            data=base64.b64decode(encoded,validate=True)
            if (not data.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR') or b'acTL' in data
                    or not data.endswith(b'\0\0\0\0IEND\xaeB`\x82')):
                continue
            if binascii.crc32(data[12:29])!=int.from_bytes(data[29:33],'big'):
                continue
            width,height=struct.unpack('>II',data[16:24])
            if 0<width<=1024 and 0<height<=1024:
                images.append(dict(line=n,alt=alt,content=encoded))
                if len(images)==4:
                    break
        except (ValueError,binascii.Error,struct.error):
            continue
    return images
