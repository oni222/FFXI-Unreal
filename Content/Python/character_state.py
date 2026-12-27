"""Read a complete character snapshot. Only the local adapter knows the file format."""
from dataclasses import dataclass
from pathlib import Path
import time
import json

JOBS = "None WAR MNK WHM BLM RDM THF PLD DRK BST BRD RNG SAM NIN DRG SMN BLU COR PUP DNC SCH GEO RUN".split()
SLOTS = ("Main", "Sub", "Ranged", "Ammo", "Head", "Body", "Hands", "Legs", "Feet",
         "Neck", "Waist", "Left ear", "Right ear", "Left ring", "Right ring", "Back")
ATTRIBUTES = ("STR", "DEX", "VIT", "AGI", "INT", "MND", "CHR", "Attack", "Defense", "Accuracy", "Evasion")


@dataclass(frozen=True)
class Item:
    slot: int
    id: int
    count: int
    stack: int
    mask: int
    level: int
    jobs: int

    def destinations(self):
        return [i for i in range(16) if self.mask & (1 << i)]


@dataclass
class Player:
    id: int
    name: str
    job: int
    level: int
    sub: int
    sublevel: int
    vitals: list
    attributes: list
    capacity: int
    gil: int
    inventory: dict
    equipment: dict
    weapon_skills: set | None = None

    @property
    def title(self):
        sub = f" / {JOBS[self.sub]} {self.sublevel}" if self.sub else ""
        return f"{self.name}     {JOBS[self.job]} {self.level}{sub}"

    def worn(self, item):
        return next((s for s,e in self.equipment.items() if e==(0,item.slot,item.id)),None)


def parse(text):
    rows=text.splitlines()
    if len(rows)<2: raise ValueError("Missing snapshot")
    h=rows[0].split('\t')
    if len(h)!=27 or h[0]!='RILL1' or rows[-1]!='END\t'+h[1]:
        raise ValueError("Incomplete snapshot")
    job,level,sub,sublevel,xp,next_xp,hp,max_hp,mp,max_mp,tp=map(int,h[4:15])
    if not (0<job<len(JOBS) and 0<=sub<len(JOBS)): raise ValueError("Unknown job")
    p=Player(int(h[2]),h[3],job,level,sub,sublevel,[hp,max_hp,mp,max_mp,tp,3000,xp,next_xp],
             list(map(int,h[15:26])),int(h[26]),0,{}, {})
    for line in rows[1:-1]:
        tag,*parts=line.split('\t')
        if tag=='I' and len(parts)==7:
            it=Item(*map(int,parts))
            if not it.slot and it.id==65535: p.gil=it.count
            elif 1<=it.slot<=p.capacity and it.slot not in p.inventory: p.inventory[it.slot]=it
            else: raise ValueError("Invalid inventory slot")
        elif tag=='WS':
            p.weapon_skills=set(map(int,parts))
        elif tag=='E' and len(parts)==4:
            dest,bag,index,ident=map(int,parts)
            if dest not in range(16) or dest in p.equipment: raise ValueError("Invalid gear")
            p.equipment[dest]=(bag,index,ident)
        else: raise ValueError("Invalid row")
    for dest,(bag,index,ident) in p.equipment.items():
        if bag==0:
            item=p.inventory.get(index)
            if item is None or item.id!=ident or dest not in item.destinations():
                raise ValueError("Equipment and inventory disagree")
    return p


class LocalPlayer:
    def __init__(self,folder):
        self.path=Path(folder)/'rill-player.tsv'
        self.started=time.time()
        try: self.gear=json.loads((Path(folder)/"rill-gear.json").read_text(encoding="ascii"))
        except (OSError,ValueError): self.gear={}

    def properties(self,ident):
        values=self.gear.get(str(ident),[])
        return ["    ".join(values)] if values else []

    def read(self):
        modified=self.path.stat().st_mtime
        if modified<self.started-1 or time.time()-modified>3: raise OSError("Stale data")
        return parse(self.path.read_text(encoding="utf8"))

    @staticmethod
    def command(seq,dest,source,ident):
        if not (0<=dest<16 and 0<=source<=80 and 0<ident<=65535): raise ValueError("Invalid equipment request")
        return f"RillTalk {seq} 17719296 6 {ident*10000+dest*100+source}"
