"""Read local English action descriptions from the supplied client records."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

root=Path(__file__).resolve().parents[1]
rotations=[bytes(((v>>n)|(v<<(8-n)))&255 for v in range(256)) for n in range(8)]

def descriptions(data,name_start,help_start):
    if len(data)%1024:
        raise ValueError('Incomplete action table')
    for offset in range(1024,len(data),1024):
        record=data[offset:offset+1024]
        ident=(offset//1024).to_bytes(2,'little')
        for table in rotations:
            if record[:2].translate(table)!=ident: continue
            row=record.translate(table)
            name=row[name_start:help_start].partition(b'\0')[0]
            body=row[help_start:].partition(b'\0')[0]
            if not name.isascii() or not body.isascii(): continue
            name=name.decode().strip()
            body=' '.join(body.decode().split())
            if not name.isprintable() or not body.isprintable() or len(name)<2 or len(body)<3: continue
            if not any(ch.isalpha() for ch in name): continue
            yield name,body
            break

def build(archive):
    result={}
    with ZipFile(archive) as data:
        for number,start,help_start in ((55,10,42),(56,61,209)):
            for label,text in descriptions(data.read(f'ROM/119/{number}.DAT'),start,help_start):
                result.setdefault(label,text)
    if not {'Provoke','Mighty Strikes','Cure'}<=result.keys():
        raise ValueError('Missing English action data')
    destination=root/'Saved/AbilityHelp.json'
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(result,indent=2,sort_keys=True),encoding='utf8')
    print(len(result),'action descriptions saved to',destination)

if __name__=='__main__': build(sys.argv[1])
