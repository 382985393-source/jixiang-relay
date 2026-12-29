"""Scoped task dependencies, durability barriers and queue admission. Caller holds Relay.lock."""
import sqlite3
import threading
import time

import groups
from workspace import Problem, require, replace


def branch(jobs, last, limit=12):
    """An old root alone cannot disambiguate siblings. Never guess its children."""
    trail = []
    seen = set()
    while last and last['id'] not in seen and len(trail) < limit:
        seen.add(last['id'])
        trail.append(last)
        parent = jobs.get(last.get('parent'))
        if (not parent or 'parts' in last or 'parts' in parent or
                last['file'] != parent['file'] or last['root'] != parent['root']):
            break
        last = parent
    return trail[::-1]


def context(jobs, job):
    return [dict(user=t['prompt'][:600], answer=t['answer'][:1200])
            for t in branch(jobs, jobs.get(job.get('parent')))
            if t.get('answer') and t['tool'] != 'local'][-4:]


class Scheduling:
    def filename(self, key):
        name = self.files[key].name
        alias = self.items.get(key, {}).get('alias', '')
        conflict = sum(p.name.casefold() == name.casefold() for p in self.files.values()) > 1
        suffix = ' · '+key[:8] if conflict or alias else ''
        return (alias+' · ' if alias else '')+name+suffix

    def record_pairing(self, result):
        if self.pairing:
            self.tickets[self.pairing['ticket']] = result
            if len(self.tickets) > 48:
                del self.tickets[next(iter(self.tickets))]
        self.pairing = None

    def waiting(self):
        return sorted((t for t in self.jobs.values() if t['status']=='queued'), key=lambda j:j['order'])

    def blocked_files(self):
        return {k for t in self.jobs.values() if t['status'] in ('partial','unsaved')
                for k in groups.members(t)}

    def checkpoint(self, job):
        """If the final commit fails, retain the exact result. A retry never invokes the model."""
        try:
            self.save(job)
        except (sqlite3.Error, OSError):
            self.unstored[job['id']] = job.copy()
            effect = job['status'] if job['status'] in ('applied','undone','partial') else ''
            job.update(status='unsaved', effect=effect,
                       error={'applied':'stored_apply','undone':'stored_undo','partial':'stored_partial'}.get(effect,'storage'))
            self.rev = str(time.time_ns())
            return False
        return True

    def journal(self, job, previous):
        try:
            self.save(job)
        except (sqlite3.Error, OSError):
            job['status'] = previous
            raise Problem('storage') from None

    def retry_save(self, job):
        cached = self.unstored.get(job['id'])
        require(cached and job['status']=='unsaved', 'changed')
        try:
            self.save(cached)
        except (sqlite3.Error, OSError):
            raise Problem('storage') from None
        job.clear()
        job.update(self.unstored.pop(cached['id']))
        self.dispatch()

    def finish_waiting(self, t, status, error=''):
        t.update(status=status, error=error, finished=time.time_ns()//1000000)
        self.checkpoint(t)

    def dispatch(self):
        reserved = {k for key in self.active for k in groups.members(self.jobs[key])}
        for job in self.waiting():
            if len(self.active) >= 4:
                break
            keys = set(groups.members(job))
            if keys.intersection(reserved):
                reserved.update(keys)
                continue
            if job['actor'] != 'desk':
                dev = next((d for d in self.devices.values() if d['id']==job['actor']), None)
                if (not dev or dev['until'] <= time.time() or not keys.issubset(dev['files']) or
                        (job['tool']!='local' and not dev['ai'])):
                    self.finish_waiting(job, 'cancelled')
                    continue
            parent = self.jobs.get(job.get('parent'))
            if keys.intersection(self.blocked_files()) or (parent and parent['status'] in
                    ('failed','cancelled','interrupted','unsaved')):
                self.finish_waiting(job, 'interrupted', 'check_first')
                continue
            parts = job['parts'] if 'parts' in job else {job['file']:job}
            if any(groups.version(self.files[k]) != v['base'] for k,v in parts.items()):
                # An overlapping change requires explicit review and a new submission.
                self.finish_waiting(job, 'interrupted', 'changed')
                continue
            job['status'] = 'running'
            if not self.checkpoint(job):
                self.unstored[job['id']].update(status='interrupted',error='check_first')
                continue
            self.launch(job)
            reserved.update(keys)

    def launch(self, job):
        ev = self.active[job['id']] = threading.Event()
        try:
            threading.Thread(target=self.work_one, args=(job, ev, context(self.jobs, job)), daemon=True).start()
        except RuntimeError:
            self.active.pop(job['id'], None)
            self.finish_waiting(job, 'interrupted', 'check_first')

    def recovery(self, job, p):
        require(job['status']=='partial' and 'parts' in job, 'changed')
        if p['op']=='restorePart':
            k = p.get('part')
            part = job['parts'].get(k)
            require(part and part.get('picks') and part.get('written'), 'selection')
            require(groups.version(self.files[k]) == part['written'], 'changed')
            # The existing partial journal remains recoverable even across a crash here.
            replace(self.files[k], part['written'], part['before'], part['bom'])
            self.rev = str(time.time_ns())
        elif p['op']=='original':
            k = p.get('part')
            part = job['parts'].get(k)
            require(part and part.get('picks'), 'selection')
            return dict(content=part['before'], bom=part['bom'])
        else:
            report = {k:groups.version(self.files[k]) for k in job['parts']}
            require(report == p.get('versions') and p.get('confirm') is True, 'changed')
            job['status'] = 'resolved'
            self.journal(job, 'partial')
        return {}

    def controls(self, job, grant, desk):
        mine = desk or job['actor']==grant['id']
        return dict(canCancel=mine and job['status'] in ('queued','running'),
                    canReject=(mine or grant['write']) and job['status']=='review',
                    canRepair=desk and job['status'] in ('partial','unsaved'))

