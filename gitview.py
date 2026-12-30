"""Explicit desktop-only snapshot. No status traversal, external diff, filters or network."""
import os
import re
import shutil
import subprocess
import time
from workspace import read, clean, Problem


def inspect_files(files):
    program=shutil.which('git')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',
               GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT='0')
    until=time.monotonic()+6
    rows=[]
    for key,path in files.items():
        row=dict(file=key,status='unknown',branch='')
        rows.append(row)
        if not program:
            row['status']='missing'
            continue
        try:
            text,bom=read(path)
            root=next((d for d in path.parents if (d/'.git').is_dir() and (d/'.git').resolve()==d/'.git'),None)
            if root is None:
                row['status']='outside'
                continue
            name=path.relative_to(root).as_posix()

            def git(*args,body=b''):
                left=until-time.monotonic()
                if left<=0:
                    raise TimeoutError
                return subprocess.run([program,'--no-pager','--literal-pathspecs','-c','core.fsmonitor=false',
                    '-c','core.hooksPath='+os.devnull,'-c','core.untrackedCache=false',*args],
                    cwd=root,input=body,env=env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    check=True,timeout=min(2,left),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).stdout
            raw=git('rev-parse','--abbrev-ref','HEAD').decode().strip()
            if re.fullmatch(r'[\w./-]{1,64}',raw):
                row['branch']=clean(raw,64)
            index=git('ls-files','--stage','-z','--',name).split(b'\0')
            tree=git('ls-tree','-z','HEAD','--',name)
            if len(index)>2 or (index[0] and not index[0].split(b'\t')[0].endswith(b' 0')):
                row['status']='conflict'
            elif not index[0]:
                row['status']='staged' if tree else 'untracked'
            else:
                current=git('hash-object','--no-filters','--stdin',body=text.encode('utf-8-sig' if bom else 'utf8')).strip()
                entry=index[0].split(b'\t')[0].split()
                head=tree.split(b'\t')[0].split()
                saved=not head or entry[:2]!=[head[0],head[2]]
                changed=entry[1]!=current
                row['status']=('both' if changed else 'staged') if saved else ('changed' if changed else 'clean')
        except (Problem,OSError,ValueError,IndexError,subprocess.SubprocessError):
            pass
    return rows
