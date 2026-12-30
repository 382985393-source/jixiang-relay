"""On-demand desktop status snapshots. Never resume, list, send a turn or retain a thread ID."""
import json
import os
import re
import secrets
import subprocess
import threading
import time

import assistants
import groups
from activity import VERSION
from workspace import Problem, clean, require

ALLOWED={'notLoaded','active','idle','systemError'}
MAX_LINE=131072


def label(value):
    text=clean(value,28).strip()
    require(re.fullmatch(r'[\w\u4e00-\u9fff][\w\u4e00-\u9fff .-]*',text),'input')
    return text


def exchange(send,receive,ref):
    def write(message):
        send.write(json.dumps(message,separators=(',',':')).encode()+b'\n')
        send.flush()

    def wait_for(number):
        for _ in range(32):
            raw=receive.readline(MAX_LINE+1)
            require(raw and len(raw)<=MAX_LINE,'snapshot')
            obj=json.loads(raw)
            require(isinstance(obj,dict),'snapshot')
            if 'id' not in obj:
                continue
            require('method' not in obj and obj['id']==number and type(obj['id']) is int
                    and 'error' not in obj and isinstance(obj.get('result'),dict),'snapshot')
            return obj['result']
        raise Problem('snapshot')

    write(dict(method='initialize',id=1,params=dict(clientInfo=dict(
        name='jixiang_relay',title='Jixiang Relay',version=VERSION))))
    wait_for(1)
    write(dict(method='initialized',params={}))
    write(dict(method='thread/read',id=2,params=dict(threadId=ref)))
    thread=wait_for(2).get('thread')
    require(isinstance(thread,dict) and thread.get('id')==ref,'snapshot')
    status=thread.get('status')
    value=status.get('type') if isinstance(status,dict) else None
    require(isinstance(value,str) and value in ALLOWED,'snapshot')
    return value


def read_status(program,folder,ref,timeout=6):
    keys={'SYSTEMROOT','WINDIR','PATHEXT','PATH','TEMP','TMP','LANG','HOME','USERPROFILE',
          'LOCALAPPDATA','APPDATA','HOMEDRIVE','HOMEPATH','PROGRAMDATA','PROGRAMFILES','CODEX_HOME'}
    env={k:v for k,v in os.environ.items() if k.upper() in keys}
    try:
        process=subprocess.Popen([program,'app-server'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,env=env,cwd=folder,shell=False,creationflags=assistants.HIDDEN,
            start_new_session=not assistants.WINDOWS)
    except OSError:
        raise Problem('missing') from None
    result=[]
    def run():
        try:
            with process.stdin,process.stdout:
                result.append(exchange(process.stdin,process.stdout,ref))
        except Exception:
            pass
    worker=threading.Thread(target=run,daemon=True)
    try:
        worker.start()
        worker.join(timeout)
        require(not worker.is_alive(),'timeout')
        require(result,'snapshot')
        return result[0]
    finally:
        try:
            process.wait(timeout=.3)
        except subprocess.TimeoutExpired:
            assistants.stop(process)
        worker.join(1)


class Companion:
    def init_companion(self):
        self.preview_card=None
        self.reading_card=False

    def expire_cards(self):
        if self.preview_card and self.preview_card['until']<=time.time():
            self.preview_card=None
        for node in self.devices.values():
            if node.get('card') and node['card']['until']<=time.time():
                del node['card']
                self.rev=secrets.token_hex(12)

    def preview_thread(self,p,actor):
        with self.lock:
            require(actor=='desk','denied')
            require(p.get('client')==VERSION,'upgrade')
            require(p.get('consent') is True,'denied')
            ref=p.get('reference')
            require(isinstance(ref,str) and re.fullmatch(
                r'(?:[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}|thr_[a-zA-Z0-9_-]{3,80})',ref),'input')
            title=label(p.get('title'))
            program=self.tools.get('codex')
            require(program,'missing')
            require(not self.reading_card,'busy')
            self.reading_card=True
            self.preview_card=None
        try:
            status=read_status(program,self.work,ref)
            require(status in ALLOWED,'snapshot')
            with self.lock:
                self.expire()
                ticket=secrets.token_hex(12)
                card=dict(title=title,status=status,at=int(time.time()))
                self.preview_card=dict(ticket=ticket,until=card['at']+90,card=card)
                return dict(ticket=ticket,card=card)
        finally:
            with self.lock:
                self.reading_card=False

    def card_action(self,p,actor):
        require(actor=='desk','denied')
        node=next((d for d in self.devices.values() if d['id']==p.get('device')),None)
        require(node,'changed')
        if p['op']=='shareCard':
            pending=self.preview_card
            require(p.get('confirm') is True and pending and pending['ticket']==p.get('ticket'),'changed')
            require(p.get('previous','')==node.get('card',{}).get('revision',''),'changed')
            node['card']=dict(pending['card'],until=min(node['until'],int(time.time())+900),
                              revision=secrets.token_hex(12))
            self.preview_card=None
        else:
            require(node.get('card') and node['card']['revision']==p.get('revision'),'changed')
            del node['card']
        self.rev=secrets.token_hex(12)
        return {}

    def card_info(self,grant):
        if grant['id']=='desk':
            return None
        card=grant.get('card')
        if card and card['until']>time.time():
            return {k:card[k] for k in ('title','status','at','until')}
        return None

    def machine(self):
        return self.items.get('machine',{}).get('title','')

    def rename_machine(self,p,actor):
        require(actor=='desk','denied')
        require(p.get('previous')==self.machine(),'changed')
        title='' if p.get('title')=='' else label(p.get('title'))
        item=dict(id='machine',kind='machine',title=title)
        self.save(item)
        self.items['machine']=item
        return {}

    def overview(self,p,actor):
        node=self.devices.get(actor)
        require(node and node.get('direct') and (node['id']==p.get('channel') or
                (p.get('initial') is True and 'channel' not in p)),'denied')
        allowed=[j for j in self.jobs.values() if groups.visible(j,node['files'])]
        rows=self.feed(allowed,node)
        return dict(channel=node['id'],server=VERSION,host=self.session[:6],machine=self.machine(),
                    unread=sum(not x['read'] for x in rows),
                    waiting=sum(j['status']=='review' for j in allowed),
                    repairs=sum(j['status'] in ('partial','unsaved') for j in allowed),
                    running=sum(j['status'] in ('running','queued') for j in allowed))
