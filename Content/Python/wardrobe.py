import json
from pathlib import Path
import unreal as u

class Wardrobe:
    def __init__(self):
        root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
        self.data=json.loads((root/'Tools/HumeWardrobe.json').read_text())
        self.keys=self.pawn=None
        self.group=21
        self.skill=0
        self.cache={}

    def look(self,equipment):
        keys=[self.data['base'].get(str(i)) for i in range(9)]
        keys[3]='Face'
        skill=0
        for slot,item in equipment.items():
            if slot not in (0,1,2,4,5,6,7,8): continue
            pair=self.data['items'].get(str(item),{}).get(str(slot))
            if pair:
                keys[slot]=pair[0]
                if slot==0: skill=pair[1]
        return keys,skill

    def dress(self,driver,keys):
        for key in filter(None,keys):
            if key not in self.cache:
                self.cache[key]=u.load_asset(f'/Game/Wardrobe/{key}/{key}')
            if not self.cache[key]: return
        u.RillLogin.outfit(driver,[self.cache.get(key) for key in keys])
        return True

    def update(self,world,player,folder):
        if not world or not player: return
        pawn=u.GameplayStatics.get_player_pawn(world,0)
        if not pawn: return
        u.RillLogin.player_view(pawn,player.name)
        equipment={slot:item for slot,(_,_,item) in player.equipment.items()}
        keys,skill=self.look(equipment)
        if pawn==self.pawn and self.keys==keys: return
        if not self.dress(pawn.mesh,keys): return
        temp=folder/'rill-look.tmp'
        try:
            temp.write_text(json.dumps([player.name,equipment]))
            temp.replace(folder/'rill-look.json')
        except OSError: pass
        self.pawn,self.keys=pawn,keys
        self.skill=skill
        self.group={1:15,2:14,3:13,4:17,5:13,6:18,7:20,8:20,9:16,10:19,11:13,12:18}.get(skill,21)
        u.log(f'RillOutfit {keys} Battle{self.group}')
