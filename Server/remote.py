"""Guest JSON stream over an existing trusted OpenSSH connection."""
import base64, contextlib, json, os, re, subprocess, sys, threading, time
from pathlib import Path
from functools import lru_cache

FILES = ('rill-residents.json rill-dialog.json rill-gear.json rill-status.json rill-zones.tsv '
         'rill-npcs.tsv rill-npcs-100.tsv rill-npcs-231.tsv rill-player.tsv '
         'rill-peer.tsv rill-group.tsv rill-market.tsv rill-storage.tsv rill-battle.tsv rill.reply').split()
WORLD = ['rill-mobs-100.tsv','rill-mobs-231.tsv','rill-look.json']

@lru_cache(maxsize=16)
def paths(folder,hosting=False):
    looks={f'look{i}.json':folder/f'look{i}.json' for i in range(6)}
    if hosting:
        from play import seat_folder
        looks={f'look{i}.json':seat_folder(i)/'rill-look.json' for i in range(6)}
    if not hosting:
        for i in range(1,300):
            looks[f'rill-npcs-{i}.tsv']=folder/f'rill-npcs-{i}.tsv'
            looks[f'rill-mobs-{i}.tsv']=folder.parent/f'rill-mobs-{i}.tsv'
    return looks | {name:(folder.parent if name in WORLD or (hosting and name.startswith('rill-npcs')) else folder)/name for name in FILES+WORLD}

def changes(folder,seen):
    result={}
    files=paths(folder,True).copy()
    try:
        reply=(folder/'rill.reply').read_text().split('\t')
        if len(reply)>=8 and reply[2]=='travel' and 1<=int(reply[3])<=299:
            seen['area']=int(reply[3])
    except (OSError,ValueError): pass
    area=seen.get('area',230)
    if area!=230:
        for prefix in ('npcs','mobs'):
            filename=f'rill-{prefix}-{area}.tsv'
            files[filename]=folder.parent/filename
    for name,path in files.items():
        try:
            stamp=path.stat().st_mtime_ns
            if seen.get(name)==stamp: continue
            result[name]=base64.b64encode(path.read_bytes()).decode('ascii')
            seen[name]=stamp
        except OSError: pass
    return result

def write(path,data):
    tmp=path.with_suffix('.remote-tmp')
    tmp.write_bytes(data)
    for attempt in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt==9: raise
            time.sleep(.005)

def host():
    import msvcrt
    from desktop import Session,server
    from play import seat_folder
    seen={}
    with contextlib.ExitStack() as locks:
        for index in range(1,6):
            folder=seat_folder(index)
            folder.mkdir(exist_ok=True)
            lock=locks.enter_context((folder/'rill.lock').open('a+b'))
            try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            except OSError: continue
            session=Session(index)
            break
        else: raise RuntimeError('No guest seats available')
        try:
            while True:
                line=sys.stdin.buffer.readline(16384)
                if not line or not line.endswith(b'\n'): break
                kind,*args=json.loads(line)
                try:
                    if kind=='frame' and session.link:
                        lines,say,look=args
                        if say: write(folder/'rill-say.txt',say[:120].encode())
                        if look:
                            name,gear=json.loads(look)
                            if isinstance(name,str) and isinstance(gear,dict):
                                write(folder/'rill-look.json',json.dumps([name,gear]).encode())
                        for msg in lines: session.link.update(msg)
                        value=None
                    else:
                        value=session.request(kind,*args)
                        seen.clear()
                    result=[True,value,changes(folder,seen) if session.link else {}]
                except ValueError as exc:
                    result=[False,str(exc),{}]
                print(json.dumps(result),file=sys.__stdout__,flush=True)
        finally:
            if session.link: session.link.close()

class Stream:
    def __init__(self,folder,alias,command=None,config=None):
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9._-]*',alias): raise ValueError('Use an SSH config host alias.')
        self.folder=folder
        self.lock=threading.RLock()
        self.lines=[]
        self.sent=0
        self.look=None
        ssh=['ssh']+(['-F',str(config)] if config else [])
        self.proc=subprocess.Popen(command or ssh+['-T','-oBatchMode=yes','-oStrictHostKeyChecking=yes',
            '-oConnectTimeout=10','-oServerAliveInterval=10','-oServerAliveCountMax=2',alias,'Rill-Seat.cmd'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    def call(self,*args):
        with self.lock:
            self.proc.stdin.write((json.dumps(args)+'\n').encode())
            self.proc.stdin.flush()
            line=self.proc.stdout.readline(16000000)
            if not line: raise RuntimeError('Remote seat disconnected.')
            ok,value,files=json.loads(line)
            if not ok: raise ValueError(value)
            allowed=paths(self.folder)
            for key,data in files.items(): write(allowed[key],base64.b64decode(data,validate=True))
            return value
    def update(self,line):
        if not any(k in line for k in ('LogPython: RillTalk ','Hume: ','RillPos ','RillRot ')): return
        if len(line)>512: return
        if 'RillTalk ' in line: self.lines.append(line)
        elif 'LogBlueprintUserMessages:' in line:
            key=next(k for k in ('Hume: ','RillPos ','RillRot ') if k in line)
            self.lines=[s for s in self.lines if key not in s]+[line]
        if 'RillRot ' not in line or time.monotonic()-self.sent<.05: return
        say=look=''
        path=self.folder/'rill-say.txt'
        if path.exists():
            say=path.read_text(encoding='utf8')[:120]
            path.unlink()
        path=self.folder/'rill-look.json'
        if path.exists():
            data=path.read_text()
            if data!=self.look: look=self.look=data
        self.call('frame',self.lines[-12:],say,look)
        self.lines=[]
        self.sent=time.monotonic()
    def close(self):
        self.proc.stdin.close()
        try: self.proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()

if __name__=='__main__':
    with contextlib.redirect_stdout(sys.stderr): host()
