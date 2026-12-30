"""One replacement block becomes a new proposal. Never patch disk here."""
import json
import sqlite3
import time

import assistants
import groups
from workspace import Problem, chunks, clean, linesep, require, selected, verify_format


def prepare(app, job, request, grant):
    require(isinstance(request,dict) and grant['write'], 'denied')
    old=app.jobs.get(request.get('task'))
    require(old and old['file']==job['file'] and groups.members(old)==groups.members(job),'denied')
    require(old['status']=='review' and old['id']==request.get('proposal'),'changed')
    parts=old.get('parts',{old['file']:old})
    target=request.get('part')
    index=request.get('index')
    require(target in parts and type(index) is int,'selection')
    require(not any(j.get('source')==old['id'] and j['status'] in ('running','queued','unsaved')
                    for j in app.jobs.values()),'busy')
    keep=request.get('keep')
    require(isinstance(keep,dict) and set(keep).issubset(parts),'selection')
    for key,part in parts.items():
        require(groups.version(app.files[key])==part['base'],'changed')
        diff=chunks(part['before'],part.get('after',part['before']))
        if key==target:
            require(0<=index<len(diff),'selection')
        picks=keep.setdefault(key,[])
        require(isinstance(picks,list) and all(type(n) is int and 0<=n<len(diff) for n in picks)
                and len(set(picks))==len(picks),'selection')
    require(request.get('confirm') is True and job['prompt'].strip(),'input')
    if job['tool']=='local':
        require(job['mode']=='replace','input')
    else:
        require(job['mode']=='edit' and not job['other'],'input')
    job.update(source=old['id'],feedback=job['prompt'],defaults=keep,part=target,index=index,
               formatOnly=old['mode']=='format' or old.get('formatOnly',False))


def propose(app, job, cancel):
    old=app.jobs[job['source']]
    require(old['status']=='review','changed')
    parts=old.get('parts',{old['file']:old})
    target=job['part']
    part=parts[target]
    before=part['before']
    diff=chunks(before,part['after'])
    i=job['index']
    block=diff[i]
    initial=''.join(block['new'])
    if job['tool']=='local':
        replacement=job['other']
    else:
        prompt=json.dumps(dict(instruction=job['feedback'],original=''.join(block['old']),
                         scope='Return only the revised block as content, without surrounding lines.'),ensure_ascii=False)
        _,replacement=assistants.run(job['tool'],app.tools[job['tool']],'edit',app.files[target].name,
                                     initial,prompt,[],app.work,cancel)
    replacement=clean(replacement).replace('\r\n','\n').replace('\n',linesep(before))
    if replacement and not replacement.endswith('\n') and (initial.endswith('\n') or
            block['n']-1+len(block['old'])<len(before.splitlines(True))):
        replacement+=linesep(before)
    require(replacement!=initial,'conflict')
    diff[i]=dict(block,new=replacement.splitlines(True))
    after=clean(selected(before,diff,list(range(len(diff)))))
    require(len(after.splitlines())<=1600 and len(after.encode())+3*part['bom']<=32768,'size')
    # Refuse ambiguous re-alignment. All other addresses and selections remain identical.
    require(chunks(before,after)==diff,'conflict')
    if job['formatOnly']:
        verify_format(before,after,app.files[target].suffix.lower())
    result=dict(status='review', answer='已更新一处提案，原件未写入。',
                answer_en='One block revised. Originals unchanged.')
    if 'parts' in job:
        revised={key:rec.copy() for key,rec in job['parts'].items()}
        for key,previous in parts.items():
            if 'after' in previous:
                revised[key]['after']=previous['after']
        revised[target]['after']=after
        result['parts']=revised
    else:
        result['after']=after
    return result


def finish(app, job):
    old=app.jobs[job['source']]
    parts=old.get('parts',{old['file']:old})
    if old['status']!='review' or any(groups.version(app.files[k])!=v['base'] for k,v in parts.items()):
        job.update(status='interrupted', error='changed',answer='',answer_en='')
        return app.checkpoint(job)
    previous=dict(old,status='superseded',replacedBy=job['id'],updated=time.time_ns())
    job['updated']=time.time_ns()
    try:
        with app.db:
            app.db.executemany('UPDATE objects SET body=? WHERE id=?',
                               [(json.dumps(t,ensure_ascii=False),t['id']) for t in (previous,job)])
    except (sqlite3.Error,OSError):
        job.update(status='interrupted',error='storage',answer='',answer_en='')
        return app.checkpoint(job)
    old.update(previous)
    app.rev=str(time.time_ns())
    return True
