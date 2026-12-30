"""Per-pairing result cursors, review receipts and reusable file selections."""
import json
import re
import secrets
import time

import groups
from workspace import clean, digest, require

VERSION = '0.9.0'


def event(job, channel):
    return digest(f"{channel}/{job['id']}/{job.get('finished')}/{job['status']}/{job.get('updated',0)}", False)[:24]


def approval(job, picks, grant):
    # A stale preview, a different device or a different selection cannot authorize a save.
    values = [job['id'], grant['id'], picks, job.get('proposal', ''), job['base']]
    return digest(json.dumps(values, sort_keys=True), False)


class Activity:
    def feed(self, allowed, grant):
        records = sorted((j for j in allowed if j.get('finished') or j['status'] in ('interrupted','unsaved','partial','review')),
                         key=lambda j:(j.get('updated', j.get('finished', 0)*1000000), j['order'], j['id']),
                         reverse=True)
        seen = self.seen.get(grant['id'], {})
        channel = self.session if grant['id']=='desk' else grant['id']
        return [dict(id=j['id'], file=j['file'], count=len(groups.members(j)), status=j['status'],
                     mobile=j['mobile'], mode=j['mode'], revised=bool(j.get('source')),
                     rank=len(records)-position, at=j.get('updated', j.get('finished', 0)*1000000)//1000000000 or j['at'],
                     token=token, read=seen.get(j['id'])==token) for position,j in enumerate(records) for token in (event(j, channel),)]

    def acknowledge(self, p, actor):
        grant = self.devices.get(actor) if actor!='desk' else {'id':'desk','files':self.files}
        require(grant and p.get('channel')==(self.session if actor=='desk' else grant['id']), 'denied')
        rows = self.feed([j for j in self.jobs.values() if groups.visible(j, grant['files'])], grant)
        if p.get('all') is True:
            require(p.get('stamp')==self.feed_stamp(rows), 'changed')
        else:
            rows = [r for r in rows if r['id']==p.get('task') and r['token']==p.get('token')]
            require(rows, 'changed')
        if any(not r['read'] for r in rows):
            self.seen.setdefault(grant['id'], {}).update((r['id'],r['token']) for r in rows)
            self.rev = secrets.token_hex(12)
        return {}

    @staticmethod
    def feed_stamp(rows):
        return digest(''.join(row['token'] for row in rows), False)

    def collections_for(self, scope, allowed):
        result = []
        for p in self.items.values():
            if p['kind']!='collection' or not set(p['files']).issubset(scope):
                continue
            recent = max((j for j in allowed if set(groups.members(j)).issubset(p['files'])),
                         key=lambda j:j['order'], default={})
            result.append(dict(id=p['id'], name=p['name'], files=p['files'], pin=p['pin'],
                               last=recent.get('id',''), file=recent.get('file',p['files'][0])))
        return sorted(result,key=lambda x:(not x['pin'],x['name'].casefold()))

    def collection(self, p):
        require(p.get('selectionStamp')==self.selection_stamp(),'changed')
        key = p.get('project')
        if p['op']=='saveProject':
            keys = groups.choices(p.get('files'),p.get('file'),self.files)
            require(all(groups.version(self.files[k]) for k in keys),'changed')
            name = clean(p.get('name'), 30).strip()
            require(re.fullmatch(r'[\w\u4e00-\u9fff][\w\u4e00-\u9fff .-]*',name),'input')
            items = [v for v in self.items.values() if v['kind']=='collection']
            require(len(items)<24,'limit')
            require(not any(x['name'].casefold()==name.casefold() for x in items),'exists')
            key = secrets.token_hex(12)
            record = dict(kind='collection',id=key,files=keys,name=name,pin=False)
        else:
            item = self.items.get(key)
            require(item and item['kind']=='collection', 'changed')
            if p['op']=='forgetProject':
                with self.db:
                    self.db.execute('DELETE FROM objects WHERE id=?',(key,))
                self.items.pop(key)
                self.rev = secrets.token_hex(12)
                return {}
            require(type(p.get('pin')) is bool)
            record = dict(item,pin=p['pin'])
        self.save(record)
        self.items[key]=record
        return dict(project=key)

    def result_card(self, job):
        history = job.get('outcome', {})
        return dict(checks=history.get('checks',{}), saved=history.get('saved',0),
                    restored=history.get('restored',0), source=job.get('source',''),
                    feedback=job.get('feedback',''), defaults=job.get('defaults',{}),
                    replacedBy=job.get('replacedBy',''), proposal=job.get('proposal', job['id']))

    def remember_checks(self, job, targets):
        job['outcome'] = dict(checks={x['key']:x['check'] for x in targets})

    def apply_once(self, p, job, grant):
        require(grant['write'],'denied')
        proof = p.get('approval')
        if p.get('client') or proof is not None:
            require(proof==approval(job,p.get('picks'),grant),'changed')
            if job['status']=='applied' and job.get('approved')==proof:
                return True
            require(job['status']=='review','handled')
            job['approved']=proof
        return False

    def update_time(self, item):
        if item['kind']=='job' and item['status'] not in ('writing','undoing'):
            item['updated']=time.time_ns()
            if item['status'] in ('applied','undone'):
                key='saved' if item['status']=='applied' else 'restored'
                item.setdefault('outcome',{}).setdefault(key,item['updated']//1000000000)

