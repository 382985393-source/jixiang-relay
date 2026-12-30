"""Durable task queue, scoped pairing and explicit review."""
import json
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlsplit

from companion import Companion
from activity import Activity, VERSION, approval
import assistants
import connection
import revision
import groups
from scheduler import Scheduling, branch
from workspace import (Problem, chunks, clean, digest, local_action, preflight,
                       read, replace, require, selected, verify_format, written_digest, inline_pictures)


def uid():
    return secrets.token_hex(12)


def now():
    return int(time.time())


def endpoint(value):
    if not value:
        return ''
    require(isinstance(value, str) and len(value) < 180, 'origin')
    origin = value.strip().lower().rstrip('/')
    require(re.fullmatch(r'https://[a-z0-9][a-z0-9.-]*\.[a-z]{2,}(?::[1-9]\d{0,4})?', origin), 'origin')
    try:
        urlsplit(origin).port
    except ValueError:
        raise Problem('origin')
    return origin


class Relay(Scheduling, Activity, Companion):
    def __init__(self, home, guest_port=18765):
        self.home = Path(home).resolve()
        self.home.mkdir(exist_ok=True, parents=True, mode=0o700)
        self.work = self.home / 'empty'
        self.work.mkdir(exist_ok=True, mode=0o700)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.home / 'relay.sqlite3', check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS objects (id TEXT PRIMARY KEY, body TEXT NOT NULL)')
        self.items = {k: json.loads(v) for k, v in self.db.execute('SELECT * FROM objects')}
        self.files = {k: Path(v['path']) for k, v in self.items.items() if v['kind'] == 'file'}
        self.jobs = {k: v for k, v in self.items.items() if v['kind'] == 'job'}
        self.rev = uid()
        self.guest_port = guest_port
        self.tools = assistants.detect()
        self.pairing = None
        self.seen = {}
        self.devices = {}
        self.active = {}
        self.unstored = {}
        self.reservations = {}
        self.tickets = {}
        self.remote = ''
        self.direct = None
        self.signal = None
        self.push_slots = threading.BoundedSemaphore(4)
        self.push_requests = []
        self.session = uid()
        self.init_companion()
        if not self.files:
            path = self.home / '随行便笺.md'
            if not path.exists():
                path.write_bytes('# 随行便笺\n\n## 今天  \n\n- [ ] 整理想法\n- [ ] 写下下一步\n\n## 以后  \n\n'.encode())
            self.add_file(path, True)
            note = self.home / 'Daily notes.md'
            if not note.exists():
                note.write_bytes(b'# Daily notes\n\n## Today  \n\n- [ ] Organize ideas\n- [ ] Set a next step\n\n## Later  \n\n')
            self.add_file(note, True)
        for job in self.jobs.values():
            if job['status'] in ('running', 'queued', 'writing', 'undoing'):
                self.recover(job)

    def save(self, item):
        self.update_time(item)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO objects VALUES (?,?)',
                            (item['id'], json.dumps(item, ensure_ascii=False)))
        self.rev = uid()

    def recover(self, task):
        if 'parts' in task:
            task['status'] = groups.recover(self.files, task)
            self.save(task)
            return
        status = 'interrupted'
        try:
            current = digest(*read(self.files[task['file']]))
            if task['status'] in ('writing', 'undoing'):
                if current == task['written']:
                    status = 'applied'
                elif current == task['base']:
                    status = 'undone' if task['status'] == 'undoing' else 'review'
        except Problem:
            pass
        task.update(status=status)
        self.save(task)

    def add_file(self, path, own=False):
        return self.add_files([path], own)[0]

    def add_files(self, values, own=False):
        require(isinstance(values, list) and 1 <= len(values) <= 6, 'selection')
        require(len(self.files) + len(values) <= 20, 'limit')
        pending = {}
        for value in values:
            path = Path(clean_path(value))
            require(own or (not path.is_relative_to(self.home)
                            and not path.is_relative_to(Path(__file__).resolve().parent)), 'path')
            read(path)
            require(path not in self.files.values() and path not in pending.values(), 'exists')
            pending[uid()] = path
        with self.db:
            self.db.executemany('INSERT INTO objects VALUES (?,?)',
                                [(k, json.dumps(dict(kind='file', id=k, path=str(p)))) for k,p in pending.items()])
        self.files.update(pending)
        self.rev = uid()
        return list(pending)

    def selection_stamp(self):
        # Pairing consent is bound to this service instance and the exact file labels shown.
        return digest(json.dumps([self.session, [(k,self.filename(k)) for k in self.files]]), False)

    def history_stamp(self, file):
        return digest(self.rev + ':' + file, False)

    def pair(self, p, direct_origin=''):
        if 'selectionStamp' in p:
            require(p['selectionStamp'] == self.selection_stamp(), 'changed')
        keys = groups.choices(p.get('files', [p['file']]), p['file'], self.files)
        for k in keys:
            read(self.files[k])
        url = direct_origin or endpoint(p.get('url', ''))
        if not direct_origin:
            other = [d for d in self.devices.values() if not d.get('direct')]
            require(not other or self.remote == url, 'disconnect')
            self.remote = url
        ttl = now() + 120
        code = f'{secrets.randbelow(100000000):08}'
        proof = secrets.token_urlsafe(25)
        self.record_pairing('replaced')
        self.pairing = dict(remember=bool(direct_origin and p.get("remember") is True), ticket=uid(), origin=url, direct=bool(direct_origin),
                            push=p.get('push') is True, file=p['file'], files=keys, code=code, proof=proof, until=ttl, tries=5,
                            write=p.get('write') is True, ai=p.get('ai') is True)
        self.rev = uid()
        return dict(code=code, proof=proof, until=ttl, url=url, ticket=self.pairing['ticket'])

    def login(self, value, base):
        with self.lock:
            self.expire()
            ticket = self.pairing
            require(ticket and ticket['origin'] == base, 'expired')
            ticket['tries'] -= 1
            if ticket['tries'] <= 0:
                self.record_pairing('expired')
                self.rev = uid()
            require(isinstance(value, str) and value.isascii() and
                    (secrets.compare_digest(value, ticket['proof']) or
                     (not ticket['direct'] and secrets.compare_digest(value, ticket['code']))), 'wrong')
            if self.pairing:
                self.record_pairing('paired')
            else:
                self.tickets[ticket['ticket']] = 'paired'
            raw = secrets.token_urlsafe(32)
            key = digest(raw, False)
            self.devices[key] = dict(id=uid(), file=ticket['file'], files=ticket['files'], write=ticket['write'],
                                     direct=ticket['direct'], remember=ticket.get('remember',False), push=ticket.get('push', False), signal='off',
                                     ai=ticket['ai'], until=now()+43200, origin=base, since=now())
            self.rev = uid()
            return raw

    def expire(self):
        self.expire_cards()
        clock = time.monotonic()
        for key, (_, _, until) in list(self.reservations.items()):
            if until <= clock:
                del self.reservations[key]
        if self.pairing and self.pairing['until'] <= now():
            self.record_pairing('expired')
            self.rev = uid()
        for key in list(self.devices):
            if self.devices[key]['until'] <= now():
                self.disconnect(key)
        if self.direct and not (self.pairing and self.pairing['direct']) and not any(
                d.get('direct') for d in self.devices.values()):
            self.direct.close()
            self.direct = None

    def disconnect(self, key):
        node = self.devices.pop(key)
        self.seen.pop(node['id'], None)
        for token in list(self.reservations):
            if token[0] == node['id']:
                del self.reservations[token]
        released = False
        for job in self.waiting():
            if job['actor']==node['id']:
                self.finish_waiting(job, 'cancelled')
                released = True
        for jid, event in self.active.items():
            if self.jobs[jid]['actor'] == node['id']:
                event.set()
        self.rev = uid()
        if released:
            self.dispatch()

    def subscribe(self, p, actor):
        device = self.devices.get(actor)
        require(device and device['push'], 'denied')
        if p['op'] == 'unsubscribe':
            device.pop('address', None)
            device.pop('generation', None)
            device['signal'] = 'off'
            self.rev = uid()
            return {}
        if self.signal is None:
            try:
                self.signal = connection.Signal()
            except (ImportError, OSError):
                raise Problem('push')
        if p['op'] == 'pushKey':
            return dict(key=self.signal.public)
        address = p.get('endpoint')
        connection.destination(address)
        require(not any(d is not device and d.get('address')==address
                        for d in self.devices.values()), 'push')
        stamp = time.monotonic()
        self.push_requests = [x for x in self.push_requests if stamp-x < 60]
        require(len(self.push_requests) < 10 and stamp-device.get('last_request', -100) > 5, 'busy_push')
        self.push_requests.append(stamp)
        device.update(address=address, generation=uid(), last_request=stamp)
        self.notify(actor)
        return {}

    def notify(self, actor):
        # All subscription records, queues and signing material are memory-only.
        device = self.devices.get(actor)
        if not device or not device.get('address') or not self.signal:
            return
        generation = device['generation']
        if device.get('sending') == generation:
            device['again'] = True
            return
        self.rev = uid()
        if not self.push_slots.acquire(blocking=False):
            device['signal'] = 'failed'
            return
        device.update(sending=generation, signal='sending', again=False)
        def send():
            result = 'failed'
            try:
                with self.lock:
                    current = self.devices.get(actor)
                    if not current or current.get('generation') != generation or current['until'] <= now():
                        return
                    target = current['address']
                result = self.signal.send(target)
            except Exception:
                pass
            finally:
                self.push_slots.release()
                with self.lock:
                    item = self.devices.get(actor)
                    if item and item.get('generation') == generation:
                        item.pop('sending', None)
                        item['signal'] = result
                        if result == 'expired':
                            item.pop('address', None)
                        self.rev = uid()
                        if item.pop('again', False) and result=='accepted':
                            self.notify(actor)
        threading.Thread(target=send, daemon=True).start()

    def permissions(self, actor, file):
        if actor == 'desk':
            return dict(id='desk', write=True, ai=True)
        device = self.devices.get(actor)
        require(device and file in device['files'], 'denied')
        return device

    def state(self, p, actor):
        desk = actor == 'desk'
        access = self.devices.get(actor)
        require(desk or access, 'denied')
        scope = list(self.files) if desk else access['files']
        english = p.get('lang') == 'en'
        preferred = next((k for k in scope if self.files[k] == self.home/'Daily notes.md'),scope[0]) if desk and english else scope[0]
        file = p.get('file') if p.get('file') in scope else preferred
        grant = self.permissions(actor, file)
        task_id = p.get('task')
        path = self.files[file]
        text, error, version, bom = '', '', '', False
        try:
            text, bom = read(path)
            version = digest(text, bom)
        except Problem as ex:
            error = str(ex)
        task = self.jobs.get(task_id)
        relevant = task and file in groups.members(task) and groups.visible(task, scope)
        stamps = {k: groups.version(self.files[k]) for k in task['parts']} if relevant and 'parts' in task else {}
        tag = digest(f'{self.rev}-{file}-{task_id}-{version}-{error}-{stamps}-{english}', False)
        if p.get('tag') == tag:
            return dict(same=True)
        allowed = [t for t in self.jobs.values() if groups.visible(t, scope)]
        jobs = [t for t in allowed if file in groups.members(t)]
        jobs.sort(key=lambda x: x['order'], reverse=True)
        details = []
        if relevant:
            for j in branch(self.jobs, task):
                data = self.summary(j)
                data.update(self.controls(j,grant,desk), **self.result_card(j))
                if english and j.get('answer'):
                    if 'answer_en' in j:
                        data['answer'] = j['answer_en']
                    elif j.get('after') == j.get('before') and 'parts' not in j:
                        data['answer'] = 'No changes needed.'
                    elif j['tool'] == 'local' and j['mode']=='format' and 'parts' not in j:
                        data['answer'] = 'Formatting proposal. Review the selected changes before saving.'
                    elif j['tool'] == 'local' and 'parts' not in j:
                        answer, proposed = local_action(j['mode'], j['before'], j['prompt'], j['other'],
                                                        self.files[j['file']].suffix.lower(), True)
                        data['answer'] = 'No changes needed.' if proposed == j['before'] else answer
                if 'parts' in j:
                    data['parts'] = groups.detail(j, self.files, stamps)
                    for part in data['parts']:
                        part['name'] = self.filename(part['key'])
                    if desk and j['status']=='partial':
                        data['versions'] = stamps
                    data['current'] = all(x['current'] for x in data['parts'] if x['picks'] or (j['status']=='review' and x['changes']))
                elif j['status'] in ('review', 'applied', 'undone') or j.get('replacedBy'):
                    data['changes'] = chunks(j['before'], j['after'])
                    data['current'] = version == (j['written'] if j['status'] == 'applied' else j['base'])
                    data['picks'] = j.get('picks', [])
                details.append(data)
        inbox = [dict(self.summary(t, True), name=self.filename(t['file']))
                 for t in sorted(allowed,key=lambda x: x['order'],reverse=True)
                 if t['status'] in ('review','partial','unsaved')]
        completed = sorted((j for j in allowed if j.get('finished')),
                           key=lambda t: t['finished'], reverse=True)[:30]
        alerts = [dict(id=j['id'], file=j['file'], name=self.filename(j['file']),
                       at=j['finished']//1000, status=j['status'], count=len(groups.members(j)))
                  for j in completed]
        queue = [dict(self.summary(t,True),name=self.filename(t['file']))
                 for t in self.waiting() if groups.visible(t,scope)]
        processing = [dict(self.summary(t,True),name=self.filename(t['file'])) for t in allowed if t['status']=='running']
        activity = self.feed(allowed, grant) if p.get('client')==VERSION else []
        return dict(activity=activity, activityStamp=self.feed_stamp(activity), server=VERSION,
                    now=now(), host=self.session[:6], machine=self.machine(), shared=self.card_info(grant),
                    projects=self.collections_for(scope, allowed),
                    alerts=alerts, processing=processing, queue=queue, remember=grant.get('remember',False),
                    tickets=self.tickets.copy() if desk else {}, channel=self.session if desk else grant['id'],
                    ticket=self.pairing['ticket'] if desk and self.pairing else '',
                    push=grant.get('push',False), signal=grant.get('signal','off'),
                    selectionStamp=self.selection_stamp() if desk else '',
                    revision=self.history_stamp(file) if desk else '',
                    tag=tag, desk=desk, write=grant['write'], ai=grant['ai'], file=file, inbox=inbox,
                    files=[dict(id=k, name=self.filename(k), original=self.files[k].name,
                                code=k[:8],alias=self.items.get(k,{}).get('alias','')) for k in scope],
                    pictures=inline_pictures(text) if path.suffix.lower()=='.md' else [],
                    text=text, bom=bom, error=error, version=version,
                    tools=[x for x in self.tools if desk or x != 'dsh'],
                    tasks=[self.summary(t, True) for t in jobs], details=details,
                    devices=[dict(id=d['id'], card=d.get('card'), direct=d.get('direct',False), since=d['since'], until=d['until'],
                                  file=(', ' if english else '、').join(self.filename(k) for k in d['files']),
                                  write=d['write'], ai=d['ai'])
                             for d in self.devices.values()] if desk else [],
                    until=grant.get('until'), pending=bool(self.pairing) if desk else False,
                    url=self.remote if desk else '', guest=self.guest_port if desk else None)

    @staticmethod
    def summary(job, short=False):
        data = {k: job[k] for k in ('id', 'root', 'tool', 'mode', 'status', 'at', 'mobile')}
        data.update(file=job['file'], count=len(groups.members(job)), members=list(groups.members(job)), parent=job.get('parent',''))
        data['revised']=bool(job.get('source'))
        data['prompt'] = job['prompt'][:64] if short else job['prompt']
        if job['status']=='unsaved':
            data['effect'] = job.get('effect','')
        if not short:
            data.update(answer=job.get('answer', ''), error=job.get('error', ''), other=job['other'])
        return data

    def submit(self, p, actor, grant):
        file, tool, mode = p['file'], p.get('tool'), p.get('mode')
        scope = grant.get('files', self.files)
        keys = groups.choices(p.get('files', [file]), file, scope)
        request = p.get('request')
        require(isinstance(request, str) and re.fullmatch('[a-f0-9]{32}', request))
        for j in self.jobs.values():
            if j['request'] == request and j['actor'] == grant['id']:
                require(j['file'] == file and groups.members(j) == keys)
                return dict(id=j['id'])
        # The receipt lookup, closing an unclaimed reservation and consuming one for a
        # submission all run under the same lock. A late packet can never revive a closed slot.
        if 'reservation' in p:
            slot = (grant['id'], request)
            record = self.reservations.get(slot)
            require(record and record[:2]==(file,p['reservation']), 'changed')
            del self.reservations[slot]
        require(not set(keys).intersection(self.blocked_files()), 'check_first')
        waiting = self.waiting()
        busy = (len(self.active)>=4 or any(set(keys).intersection(groups.members(t))
                for t in [self.jobs[k] for k in self.active]+waiting))
        if busy:
            require(p.get('enqueue') is True, 'busy')
            require(len(waiting)<24,'limit')
        for k in keys:
            require(sum(k in groups.members(j) for j in self.jobs.values()) < 160, 'limit')
        if tool == 'local':
            require(mode in ('inspect', 'format', 'append', 'replace'))
        else:
            require(grant['ai'] and (actor == 'desk' or tool != 'dsh') and p.get('consent') is True, 'denied')
            require(tool in self.tools, 'missing')
            require(mode in ('ask', 'edit'))
        prompt = clean(p.get('prompt', ''), 3500)
        other = clean(p.get('other', ''), 3500)
        require(mode in ('inspect', 'format') or prompt.strip())
        before, bom = read(self.files[file])
        base = digest(before, bom)
        require(p.get('version') == base, 'changed')
        key = uid()
        parent = self.jobs.get(p.get('parent'))
        if p.get('parent'):
            require(not p.get('revise'))
            require(parent and parent['file'] == file and 'parts' not in parent and len(keys) == 1)
            require(parent['status'] not in ('unsaved','queued','interrupted','failed','cancelled'), 'check_first')
        job = dict(kind='job', id=key, file=file, at=now(), order=time.time_ns(), status='queued' if busy else 'running',
                   parent=parent['id'] if parent else '',
                   mobile=actor != 'desk', actor=grant['id'], root=parent['root'] if parent else key,
                   prompt=prompt, other=other, tool=tool, mode=mode, request=request,
                   base=base, before=before, bom=bom)
        if len(keys)>1:
            require(mode in ('inspect','format','replace','edit','ask'), 'selection')
            job['parts'] = groups.capture(self.files, keys, p.get('versions'))
            require(job['parts'][file]['base'] == base, 'changed')
        if p.get('revise'):
            revision.prepare(self,job,p['revise'],grant)
        try:
            self.save(job)
        except (sqlite3.Error, OSError):
            raise Problem('storage') from None
        self.jobs[key] = job
        if not busy:
            self.launch(job)
        return dict(id=key)

    def work_one(self, job, cancel, history):
        tool, mode, before = job['tool'], job['mode'], job['before']
        path = self.files[job['file']]
        try:
            if job.get('source'):
                result = revision.propose(self,job,cancel)
            elif 'parts' in job:
                result = groups.propose(job, self.tools, self.work, cancel)
            else:
                if tool == 'local':
                    msg, proposed = local_action(mode, before, job['prompt'], job['other'], path.suffix.lower())
                else:
                    msg, proposed = assistants.run(tool, self.tools[tool], mode, path.name, before,
                                                  job['prompt'], history, self.work, cancel)
                review = proposed is not None and proposed != before
                if review:
                    clean(proposed)
                    require(len(proposed.splitlines()) <= 1600 and len(chunks(before, proposed)) <= 150, 'size')
                if proposed == before:
                    msg = '文件无需修改。'
                result = dict(status='review' if review else 'done', answer=clean(msg), after=proposed)
        except Problem as ex:
            result = dict(status='failed', error=str(ex))
        except Exception:
            result = dict(status='failed', error='assistant')
        with self.lock:
            self.expire()
            if cancel.is_set():
                result = dict(status='cancelled')
            job.update(result, finished=time.time_ns()//1_000_000)
            try:
                if job.get('source') and job['status']=='review':
                    revision.finish(self,job)
                else:
                    self.checkpoint(job)
            finally:
                self.active.pop(job['id'], None)
            self.dispatch()
            for actor, device in self.devices.items():
                if device.get('address') and groups.visible(job, device['files']):
                    self.notify(actor)

    def preview(self, job, picks):
        require(job['status'] == 'review', 'changed')
        path = self.files[job['file']]
        require(digest(*read(path)) == job['base'], 'changed')
        content = selected(job['before'], chunks(job['before'], job['after']), picks)
        if job['mode']=='format' or job.get('formatOnly'):
            verify_format(job['before'], content, path.suffix.lower())
        require(len(content.encode())+3*job['bom']<=32768 and len(content.splitlines())<=1600,'size')
        return dict(content=content, check=preflight(content, path.suffix.lower()))

    def change(self, job, p):
        apply = p['op'] == 'apply'
        require(job['status'] == ('review' if apply else 'applied'), 'changed')
        path = self.files[job['file']]
        if apply:
            picks = p.get('picks')
            reviewed = self.preview(job, picks)
            content = reviewed['content']
            self.remember_checks(job, [dict(key=job['file'],check=reviewed['check'])])
            expected = job['base']
            job.update(picks=picks, written=written_digest(content, job['bom']))
        else:
            content = job['before']
            expected = job['written']
        require(digest(*read(path)) == expected, 'changed')
        old = job['status']
        job.update(status='writing' if apply else 'undoing')
        self.journal(job,old)
        try:
            replace(path, expected, content, job['bom'])
        except Problem:
            job.update(status=old)
            self.checkpoint(job)
            raise
        job.update(status='applied' if apply else 'undone')
        require(self.checkpoint(job), 'stored_apply' if apply else 'stored_undo')

    def handle(self, p, actor):
        if p.get('op')=='previewThread':
            return self.preview_thread(p,actor)
        if p.get('op')=='gitInfo':
            from gitview import inspect_files
            with self.lock:
                require(actor=='desk' and p.get('confirm') is True,'denied')
                project=self.items.get(p.get('project'))
                require(project and project['kind']=='collection','changed')
                files={k:self.files[k] for k in project['files']}
            report=inspect_files(files)
            with self.lock:
                require(self.items.get(project['id'])==project,'changed')
            return dict(rows=report)
        with self.lock:
            self.expire()
            op, file = p.get('op'), p.get('file')
            if p.get('client') and op!='logout':
                require(p['client']==VERSION,'upgrade')
            desk = actor == 'desk'
            if op=='overview':
                return self.overview(p,actor)
            if op=='machine':
                return self.rename_machine(p,actor)
            if op in ('shareCard','withdrawCard'):
                return self.card_action(p,actor)
            if op in ('subscribe', 'unsubscribe', 'pushKey'):
                return self.subscribe(p, actor)
            if op=='readActivity':
                return self.acknowledge(p,actor)
            if op=='updates':
                access = self.devices.get(actor)
                require(access and access.get('remember') and access.get('direct'), 'denied')
                if p.get('brief') is True:
                    rows = self.feed([j for j in self.jobs.values() if groups.visible(j,access['files'])],access)
                    return dict(latest=next((r['token'] for r in rows if not r['read']),''))
                completed = (j for j in self.jobs.values() if j.get('finished') and groups.visible(j,access['files']))
                last = max(completed, key=lambda j:(j['finished'],j['order']), default={})
                return dict(latest=last.get('id',''))
            if op == 'state':
                return self.state(p, actor)
            if op == 'add':
                require(desk, 'denied')
                if 'paths' in p:
                    added = self.add_files(p['paths'])
                    return dict(file=added[0], files=added)
                return dict(file=self.add_file(p.get('path')))
            if op == 'note':
                require(desk, 'denied')
                require(len(self.files) < 20, 'limit')
                name = clean(p.get('name'), 64).strip()
                require(re.fullmatch(r'[\w\u4e00-\u9fff][\w\u4e00-\u9fff -]{0,60}', name), 'path')
                path = self.home/(name+'.md')
                from workspace import check_name
                check_name(path)
                require(path not in self.files.values() and not path.is_symlink(), 'exists')
                if p.get('registerExisting') is True:
                    read(path)
                else:
                    require(not path.exists(), 'orphan')
                    body = clean(p.get('text',''), 8000)
                    require(len(body.splitlines()) <= 1600, 'size')
                    try:
                        with path.open('xb') as out:
                            out.write(body.encode('utf8'))
                    except OSError:
                        raise Problem('write') from None
                try:
                    return dict(file=self.add_file(path, True))
                except (sqlite3.Error, OSError):
                    raise Problem('orphan') from None
            if op == 'revoke':
                require(desk, 'denied')
                if p.get('device') == 'pending':
                    require(not p.get('ticket') or (self.pairing and self.pairing['ticket']==p['ticket']),'changed')
                    self.record_pairing('revoked')
                    self.rev = uid()
                for key, d in list(self.devices.items()):
                    if d['id'] == p.get('device'):
                        self.disconnect(key)
                return {}
            if op == 'logout':
                require(actor in self.devices, 'denied')
                self.disconnect(actor)
                return {}
            require(file in self.files, 'file')
            grant = self.permissions(actor, file)
            if op in ('saveProject','pinProject','forgetProject'):
                require(desk, 'denied')
                return self.collection(p)
            if op == 'alias':
                require(desk, 'denied')
                alias = clean(p.get('alias'), 26).strip()
                require(not alias or re.fullmatch(r'[\w\u4e00-\u9fff .-]+',alias), 'input')
                item = dict(kind='file',id=file,path=str(self.files[file]),alias=alias)
                self.save(item)
                self.items[file] = item
                return {}
            if op == 'versions':
                return dict(versions={k:groups.version(self.files[k]) for k in grant.get('files', self.files)})
            if op in ('prepare','receipt','settle'):
                request = p.get('request')
                require(isinstance(request,str) and re.fullmatch('[a-f0-9]{32}',request))
                slot = (grant['id'],request)
                found = next((j['id'] for j in self.jobs.values()
                              if j['actor']==grant['id'] and j['request']==request and file==j['file']
                              and groups.visible(j, grant.get('files',self.files))), '')
                if op == 'prepare':
                    require(not found and slot not in self.reservations, 'changed')
                    require(len(self.reservations)<256, 'busy')
                    ticket = uid()
                    self.reservations[slot] = (file, ticket, time.monotonic()+90)
                    return dict(reservation=ticket)
                if op == 'settle' and not found:
                    record = self.reservations.get(slot)
                    if record:
                        require(record[0]==file, 'changed')
                        del self.reservations[slot]
                return dict(id=found)
            if op == 'pair':
                require(desk, 'denied')
                return self.pair(p)
            if op == 'submit':
                return self.submit(p, actor, grant)
            if op in ('clear', 'remove'):
                require(desk, 'denied')
                require(p.get('revision')==self.history_stamp(file), 'changed')
                require(not any(file in groups.members(self.jobs[k]) for k in self.active), 'busy')
                require(not any(file in groups.members(j) for j in self.waiting()), 'busy')
                require(file not in self.blocked_files(), 'check_first')
                require(op == 'clear' or len(self.files) > 1, 'last')
                if self.pairing and file in self.pairing['files']:
                    self.record_pairing('revoked')
                for key, dev in list(self.devices.items()):
                    if file in dev['files']:
                        self.disconnect(key)
                ids = [k for k, j in self.jobs.items() if file in groups.members(j)]
                obsolete = [k for k,v in self.items.items() if op=='remove' and
                            v['kind']=='collection' and file in v['files']]
                with self.db:
                    self.db.executemany('DELETE FROM objects WHERE id=?',[(k,) for k in obsolete])
                    self.db.executemany('DELETE FROM objects WHERE id=?', [(k,) for k in ids])
                    if op == 'remove':
                        self.db.execute('DELETE FROM objects WHERE id=?', (file,))
                if op=='remove':
                    self.files.pop(file)
                    self.items.pop(file,None)
                    for k in obsolete:
                        self.items.pop(k)
                for k in ids:
                    for seen in self.seen.values():
                        seen.pop(k,None)
                    self.jobs.pop(k)
                self.rev = uid()
                return {}
            job = self.jobs.get(p.get('task'))
            require(job and file in groups.members(job) and groups.visible(job, grant.get('files', self.files)), 'denied')
            if op == 'retrySave':
                require(desk,'denied')
                self.retry_save(job)
                return {}
            if op in ('restorePart','original','resolve'):
                require(desk,'denied')
                return self.recovery(job,p)
            if op=='apply' and self.apply_once(p, job, grant):
                return dict(already=True)
            if op in ('apply','undo'):
                require(not set(groups.members(job)).intersection(self.blocked_files()), 'check_first')
            if 'parts' in job:
                if op in ('preview','archive'):
                    files = groups.preview(self.files, job, p.get('picks'))
                    if op=='archive':
                        for f in files:
                            if sum(p.name.casefold()==f['name'].casefold() for p in self.files.values())>1:
                                f['folder'] = f['key'][:8]
                        return dict(zip=groups.archive(files))
                    for f in files:
                        f['name'] = self.filename(f['key'])
                    return dict(files=files, approval=approval(job,p.get('picks'),grant))
                if op in ('apply','undo'):
                    require(grant['write'], 'denied')
                    groups.change(self, job, p)
                    return {}
            if op == 'preview':
                return dict(self.preview(job, p.get('picks')),bom=job['bom'],approval=approval(job,p.get('picks'),grant))
            if op == 'cancel':
                require(desk or job['actor'] == grant['id'], 'denied')
                if job['status']=='queued':
                    self.finish_waiting(job,'cancelled')
                    self.dispatch()
                    return {}
                require(job['id'] in self.active, 'changed')
                self.active[job['id']].set()
            elif op == 'reject':
                require(desk or job['actor'] == grant['id'] or grant['write'], 'denied')
                require(job['status'] == 'review', 'changed')
                job.update(status='rejected')
                self.journal(job,'review')
            elif op in ('apply', 'undo'):
                require(grant['write'], 'denied')
                self.change(job, p)
            else:
                raise Problem('input')
            return {}


def clean_path(value):
    require(isinstance(value, (str, Path)) and 0 < len(str(value)) <= 380 and '\x00' not in str(value), 'path')
    return str(value).strip().strip('"')
