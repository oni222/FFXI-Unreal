import zipfile,struct,json,re
from pathlib import Path
from local import query,server
events={}
z=zipfile.ZipFile(r'C:\HorizonXI\Game\SquareEnix\FINAL FANTASY XI\all files.zip')
d=z.read('ROM/25/39.DAT')[4:].translate(bytes(i^128 for i in range(256)))
def ints(data,n,i=0,fmt='I'): return struct.unpack_from('<'+str(n)+fmt,data,i)
msgs=[d[o:d.index(b'\0',o)] for o in ints(d,ints(d,1)[0]//4)]
ev=z.read('ROM/21/39.DAT')
n=ints(ev,1)[0]
i=4+4*n
models=json.load(open(Path(__file__).resolve().parents[1]/'Tools/NPC230.json'))
for size in ints(ev,n,4):
    a=ev[i:i+size]
    i+=size
    actor,k=ints(a,2)
    offsets=ints(a,k,8,'H')
    ids=ints(a,k,8+2*k,'H')
    count=ints(a,1,8+4*k)[0]
    refs=ints(a,count,12+4*k)
    code=a[16+4*k+4*count:]
    if str(actor) not in models: continue
    for j,event in enumerate(ids):
        b=code[offsets[j]:offsets[j+1] if j+1<k else None]
        # Only linear speech up to the first dialogue choice. Never execute event bytecode.
        lines=[]
        for m in re.finditer(rb'(\x1d|\x2b....|\x24)(.)([\x80-\x8f])',b,re.S):
            idx=(m[3][0]-128)*256+m[2][0]
            if idx>=len(refs) or not 6500<=refs[idx]<len(msgs): continue
            if m[1]==b'\x24': break
            if refs[idx] not in lines: lines.append(refs[idx])
        if lines: events[f'{actor}:{event}']=lines[:12]

def clean(b):
    b=b.replace(b'\x01\x05\x03\x82\x81\x80\x80',b'four').replace(b'\x01\x09)\x82\x81\x80\x80\x82\x80\x80\x80',b'flint stones')
    b=b.replace(b'\x01\x05%\x82\x80\x80\x80',b'sheepskins')

    while b'\x01' in b:
        i=b.index(b'\x01')
        b=b[:i]+b'...'+b[i+2+int.from_bytes(b[i+1:i+2],'little'):]
    b=re.sub(rb'\x7f.|\x1e.|\x0c.',''.encode(),b)
    return ' '.join(re.sub(rb'[^\x20-\x7e]',b' ',b.replace(b'\x08',b'adventurer')).decode().split())

items=dict(row.split('\t',1) for row in query('SELECT itemid,name FROM item_basic','xidb','rill').splitlines())
data=dict(events=events,text={i:clean(m) for i,m in enumerate(msgs) if i>=6500},items=items)
data['direct']={}
source=(server/'scripts/zones/Southern_San_dOria/IDs.lua').read_text(encoding='utf8')
for num,hint in re.findall(r'= *(\d+), *-- *([^\n]+)',source):
    hits=[i for i,t in data['text'].items() if abs(i-int(num))<32 and t==hint.strip()]
    if len(hits)==1: data['direct'][num]=hits[0]
(server/'rill-dialog.json').write_text(json.dumps(data),encoding='ascii')
