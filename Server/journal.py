"""Decode the local AirSkyBoat char logs using the layouts in src/common/mmo.h."""
import re

def entries(source):
    for name,value in re.findall(r'^\s*([A-Z][A-Z0-9_]*)\s*=\s*(\d+)\s*[,}]',source,re.M):
        yield int(value),name.replace('_',' ').title()

def sections(root,kind):
    text=(root/'globals'/(kind+'s.lua')).read_text(encoding='utf8')
    ids={name:int(value) for name,value in re.findall(r'([A-Z_]+)\s*=\s*(\d+)',text.split(kind+'.area =')[0])}
    for region,body in re.findall(r'log_id\.([A-Z_]+)\]\]\s*=\s*\{([^}]+)\}',text):
        if region in ids: yield ids[region],dict(entries(body))

def journal(root,quests,missions,keys):
    def flag(data,offset,bit):
        index=offset+bit//8
        return index<len(data) and data[index]&(1<<(bit%8))
    result={'quests':{},'missions':{},'keys':[]}
    for area,labels in sections(root,'quest'):
        active=[]
        done=[]
        for i,name in labels.items():
            if i>=256: continue
            if flag(quests,64*area,i): active.append(name)
            elif flag(quests,64*area+32,i): done.append(name)
        result['quests'][area]=active+['Done   '+label for label in done]
    for area,labels in sections(root,'mission'):
        record=missions[area*70:area*70+70]
        if len(record)!=70: continue
        current=int.from_bytes(record[:2],'little')
        lines=[labels[current]] if current in labels and current!=65535 else []
        lines.extend('Done   '+name for i,name in labels.items() if i<64 and record[6+i] and i!=current)
        result['missions'][area]=lines
    for i,name in entries((root/'enum/key_item.lua').read_text(encoding='utf8')):
        if flag(keys,128*(i//512),i%512): result['keys'].append(name)
    return result
