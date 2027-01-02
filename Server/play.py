"""Local-only UE launcher for the isolated city."""
import os, getpass, re, socket, ssl, subprocess, sys, time, secrets

from local import server, query

def auth(name,password,create=False):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,15}",name) or not re.fullmatch(r"[!-~]{8,31}", password):
        raise ValueError("Use 3-15 letters, digits or underscores and an 8-31 character ASCII password without spaces.")
    packet=bytearray(102)
    packet[0]=255
    packet[9:9+len(name)]=name.encode()
    packet[25:25+len(password)]=password.encode()
    packet[57]=32 if create else 16
    packet[97:]=b"1.0.0"
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=str(server/"login.cert"))
    with socket.create_connection(("127.0.0.1",54231),timeout=6) as raw:
        with ctx.wrap_socket(raw,server_hostname="127.0.0.1") as conn:
            conn.sendall(packet)
            with conn.makefile("rb") as f:
                status=f.read(1)
                if create and status==b"\x03": return
                if status!=b"\x01": raise ValueError("AirSkyBoat rejected the request (status "+status.hex()+")")
                body=f.read(20)
                if len(body)!=20: raise IOError("Incomplete login reply")
                return int.from_bytes(body[:4],"little")

def sql(cmd):
    return query(cmd,"xidb","rill")

def roster(account):
    rows=sql(f"SELECT c.charid,c.charname FROM chars c JOIN char_look l USING(charid) WHERE c.accid={account} AND l.race=1 ORDER BY c.charid")
    return {int(k):n for k,n in (line.split("\t") for line in rows.splitlines())}

def character(account,name,materials=False,white_mage=False,craft=False):
    if not re.fullmatch("[A-Z][a-z]{2,13}",name): raise ValueError("Use a capital letter then 2-13 lowercase letters")
    if sql(f"SELECT charid FROM chars WHERE charname='{name}'"): raise ValueError("Name taken")
    cmd=f"""START TRANSACTION;
    SET @id=(SELECT COALESCE(MAX(charid),0)+1 FROM chars);
    INSERT INTO chars(charid,accid,charname,pos_zone,nation) VALUES(@id,{account},'{name}',230,0);
    INSERT INTO char_look(charid,race) VALUES(@id,1);
    INSERT INTO char_stats(charid,mjob) VALUES(@id,{3 if white_mage else 1});
    """
    if white_mage:
        cmd+="INSERT INTO char_spells(charid,spellid) VALUES(@id,1);"
    if craft:
        cmd+="INSERT INTO char_inventory(charid,location,slot,itemid,quantity) VALUES(@id,0,20,4098,1),(@id,0,21,688,1);"
    if materials:
        cmd+="""INSERT INTO char_inventory (charid,location,slot,itemid,quantity)
                VALUES (@id,0,1,768,4),(@id,0,2,505,1),(@id,0,3,505,1),(@id,0,4,505,1);"""
    sql(cmd+"COMMIT;")

def gear_catalog(folder=server):
    """Expose public item definitions once per launch, without character data."""
    import json
    stats={1:"DEF",2:"HP",5:"MP",8:"STR",9:"DEX",10:"VIT",11:"AGI",12:"INT",
           13:"MND",14:"CHR",23:"Attack",24:"Ranged attack",25:"Accuracy",26:"Ranged accuracy",68:"Evasion"}
    gear={}
    for line in sql("SELECT itemId,dmg,delay FROM item_weapon WHERE dmg>0").splitlines():
        ident,damage,delay=line.split("\t")
        gear[ident]=[f"Damage {damage}    Delay {delay}"]
    for line in sql("SELECT itemId,modId,value FROM item_mods WHERE modId IN ("+
                    ",".join(map(str,stats))+") ORDER BY itemId,modId").splitlines():
        ident,mod,value=line.split("\t")
        gear.setdefault(ident,[]).append(f"{stats[int(mod)]} {int(value):+d}")
    temp=folder/"rill-gear.tmp"
    temp.write_text(json.dumps(gear),encoding="ascii")
    temp.replace(folder/"rill-gear.json")


def status_catalog(char,folder=server):
    """Read-only login snapshot for the selected local character."""
    import json
    cid=int(char)
    def rows(table,cols):
        return [list(map(int,s.split())) for s in sql(f"SELECT {cols} FROM {table} WHERE charid={cid}").splitlines() if s.strip()]
    jobs='war mnk whm blm rdm thf pld drk bst brd rng sam nin drg smn blu cor pup dnc sch geo run'.split()
    levels=rows('char_jobs',','.join(jobs))
    points=rows('char_points','sandoria_cp,bastok_cp,windurst_cp,beastman_seal,kindred_seal,kindred_crest,high_kindred_crest,sacred_kindred_crest')
    data={'id':cid,'jobs':levels[0] if levels else [],'skills':dict(rows('char_skills','skillid,value')),
          'points':points[0] if points else [],'storage':rows('char_inventory','location,itemid,quantity'),
          'time':rows('chars','playtime')[0][0]}
    from journal import journal
    logs=sql(f"SELECT CONCAT('0',IFNULL(HEX(quests),'')),CONCAT('0',IFNULL(HEX(missions),'')),CONCAT('0',IFNULL(HEX(keyitems),'')) FROM chars WHERE charid={cid}")
    data.update(journal(server/'scripts',*(bytes.fromhex(s[1:]) for s in logs.strip().split())))
    extra=rows('char_points','guild_fishing,guild_woodworking,guild_smithing,guild_goldsmithing,guild_weaving,guild_leathercraft,guild_bonecraft,guild_alchemy,guild_cooking,allied_notes,bayld')
    data['extra']=extra[0] if extra else []
    data['jobpoints']=rows('char_job_points','jobid,capacity_points,job_points,job_points_spent')
    data['unity']=rows('char_points','unity_accolades')
    # AirSkyBoat stores the linkshell ID in the first four bytes of item extras.
    data['shells']=[line.split(chr(9)) for line in sql(f"SELECT DISTINCT l.name,l.broken,l.linkshellid FROM char_inventory i JOIN linkshells l ON l.linkshellid=CONV(HEX(REVERSE(LEFT(i.extra,4))),16,10) WHERE i.charid={cid} AND i.itemid IN (513,514,515) ORDER BY l.name").splitlines() if line.strip()]
    data['abilities']=[line.split('\t') for line in sql("SELECT job,level,name,recastTime,abilityId,validTarget FROM abilities WHERE job BETWEEN 1 AND 22 AND addType=0 ORDER BY level,abilityId").splitlines()]
    data['recipes']=[r.split('\t') for r in sql("SELECT r.ID,b.name,r.Crystal,r.Ingredient1,r.Ingredient2,r.Ingredient3,r.Ingredient4,r.Ingredient5,r.Ingredient6,r.Ingredient7,r.Ingredient8 FROM synth_recipes r JOIN item_basic b ON b.itemid=r.Result ORDER BY b.name,r.ID").splitlines()]
    data['spells']=[line.split('\t') for line in sql(f"SELECT s.`group`,s.name,s.mpCost,s.spellid,s.validTargets FROM char_spells c JOIN spell_list s USING(spellid) WHERE c.charid={cid} ORDER BY s.spellid").splitlines()]
    data['traits']=[line.split('\t') for line in sql("SELECT DISTINCT job,level,name FROM traits WHERE meritid=0 AND job BETWEEN 1 AND 22 ORDER BY level").splitlines()]
    data['weapons']=[line.split('\t') for line in sql("SELECT type,skilllevel,name,HEX(jobs),main_only,weaponskillid FROM weapon_skills WHERE unlock_id=0 AND skilllevel>0 ORDER BY type,skilllevel").splitlines()]
    data['merit']=rows('char_exp','merits,limits')
    temp=folder/'rill-status.tmp'
    temp.write_text(json.dumps(data),encoding='ascii')
    temp.replace(folder/'rill-status.json')


def population_catalog(root):
    """Match imported appearances. Visibility comes from the live map feed."""
    import json
    known=set()
    fixed={}
    for name in ('NPC230','TravelNPCs','Population'):
        for row in json.loads((root/'Tools'/(name+'.json')).read_text()).values():
            look=row['look']
            known.add(look)
            if 'fixed' in row['files']:
                fixed[look[:8]]=look
    matches={}
    fixed_npcs={}
    # A fixed look_t stores just the type and model. Some NPCs have a
    # packet name in its unused tail. Equipment looks require all 20 bytes.
    for line in sql("""SELECT npcid,HEX(look),
        IF(namevis=0 AND COALESCE(TRIM(polutils_name),'')<>'',1,0) FROM npc_list""").splitlines():
        ident,look,named=line.split()
        match=fixed.get(look[:8],look)
        if match in known:
            matches[ident]=match
        elif named=='1' and len(look)==40 and look.startswith('0000') and look[4:8]!='0000':
            # Guests can import different DAT models locally. Group the
            # remaining fixed IDs once by model instead of repeating a look
            # string for each spawn. Skip hidden names and script placeholders
            # (some contain binary identifiers) and never infer equipment.
            model=int.from_bytes(bytes.fromhex(look[4:8]),'little')
            fixed_npcs.setdefault(str(model),[]).append(int(ident))

    # getModelId() returns a union. For equipped mobs the same two bytes
    # encode face and race, and can collide with an imported monster ID.
    # Keep all non-fixed appearances. A guest can have locally imported
    # models that the server does not know about.
    outfits={}
    for line in sql("""SELECT s.mobid,HEX(p.modelid) FROM mob_spawn_points s
        STRAIGHT_JOIN mob_groups g ON g.zoneid=(s.mobid >> 12)-4096 AND g.groupid=s.groupid
        STRAIGHT_JOIN mob_pools p ON p.poolid=g.poolid
        WHERE LEFT(HEX(p.modelid),4)!='0000'""").splitlines():
        ident,look=line.split()
        outfits[ident]=look
    return {'npcs':matches,'fixed_npcs':fixed_npcs,'outfits':outfits}


def write_routes(folder):
    import json
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    catalog=json.loads((root/'Content/Python/zones.json').read_text())
    kinds=dict(line.split() for line in sql("SELECT zoneid,zonetype FROM zone_settings WHERE zoneport>0").splitlines())
    destinations=[]
    available=set()
    for key,row in catalog.items():
        work=root/'Saved/ZoneCache'/key
        if key not in kinds: continue
        if key not in ('230','231','100') and not ((work/'City.obj').is_file() and (work/'ready.json').is_file()): continue
        available.add(key)
        destinations.append('\t'.join(map(str,[key,*row.get('entry',[0,0,0]),0])))
    # Only reciprocal zonelines supply an approach point. Keep both directions
    # deterministic when a pair has several entrances in the source tables.
    edges={}
    for line in sql("SELECT fromzone,tozone,tox,toy,toz,rotation FROM zonelines ORDER BY fromzone,tozone,zoneline").splitlines():
        a,b,*_=line.split()
        if a!=b and a in available and b in available: edges.setdefault((a,b),line)
    routes=[line for (a,b),line in edges.items() if (b,a) in edges]
    if not all((a,b) in edges for a,b in [('230','100'),('100','230'),('230','231'),('231','230')]):
        raise RuntimeError("Missing AirSkyBoat zone links")
    for directory in {server,folder}:
        for name,rows in [('rill-zones',routes),('rill-destinations',destinations)]:
            target=directory/(name+'.tsv')
            content='\n'.join(rows)+'\n'
            if not target.exists() or target.read_text()!=content:
                tmp=target.with_suffix('.'+secrets.token_hex(5)+'.tmp')
                tmp.write_text(content,encoding='ascii')
                tmp.replace(target)
    residents=folder/'rill-residents.json'
    tmp=residents.with_suffix('.'+secrets.token_hex(5)+'.tmp')
    tmp.write_text(json.dumps(population_catalog(root),separators=(',',':')),encoding='ascii')
    tmp.replace(residents)
    return len(routes),len(destinations)

def admit(account,char,folder=server):
    if char not in roster(account): raise ValueError("Choose a Hume from this account")
    folder.mkdir(exist_ok=True)
    gear_catalog(folder)
    status_catalog(char,folder)
    if folder!=server:
        import shutil
        # NPC and mob positions are live shared files, never seat snapshots.
        dialog=server/'rill-dialog.json'
        if dialog.exists(): shutil.copyfile(dialog,folder/dialog.name)
    write_routes(folder)
    token=secrets.token_hex(16)
    sql(f"""CREATE TABLE IF NOT EXISTS rill_training(ticket CHAR(32) PRIMARY KEY, accid INT UNSIGNED, charid INT UNSIGNED, expires DATETIME);
    DELETE FROM rill_training WHERE expires<NOW();
    INSERT INTO rill_training VALUES('{token}',{account},{char},DATE_ADD(NOW(),INTERVAL 2 HOUR));""")
    return token

motions=("","Idle","Walk","Run","Jump")
def seat_folder(index):
    return server if not index else server/('second' if index==1 else f'seat{index+1}')

class Link:
    def __init__(self,account,char,second=False):
        self.folder=seat_folder(int(second))
        self.say=0
        self.chat_payload=''
        self.chat_until=0
        self.char=char
        self.token=admit(account,char,self.folder)
        (self.folder/"rill-say.txt").unlink(missing_ok=True)
        self.frame=secrets.randbelow(100000000)+1
        self.acked=self.frame
        self.last=time.monotonic()
        self.actions=[]
        self.x=self.y=self.z=self.yaw=0.
        self.motion=1
        self.sent=0.
        self.request=""
        self.deadline=0.

    def update(self,line):
        if "RillTalk " in line:
            match=re.search(r"LogPython: RillTalk ([0-9]{1,9} (?:(?:177[0-9]{5}|17187490) [0123] [0-9]{1,3}|1[67][0-9]{6} [45] 0|17719296 (?:[6789]|10|12|20) [0-9]{5,9}|17719296 (?:11|1[3456789]) [0-9]{1,9}))$",line.strip())
            if match:
                self.request=match[1]
                self.deadline=time.monotonic()+2
        if "LogBlueprintUserMessages:" not in line: return
        if "Hume: " in line:
            self.motion=motions.index(line.split("Hume: ")[-1].strip())
        elif "RillPos " in line:
            self.x,self.y,self.z=[float(i[2:]) for i in line.split("RillPos ")[-1].split()]
        elif "RillRot " in line:
            self.yaw=float(line.split("RillRot ")[-1].split()[1][2:])
            if time.monotonic()-self.sent>=.05: self.send()

    def send(self):
        if not self.sent: self.last=time.monotonic()
        self.sent=time.monotonic()
        self.frame+=1
        tmp=self.folder/"rill.tmp"
        if self.sent>self.deadline: self.request=""
        if self.request:
            try:
                reply=(self.folder/"rill.reply").read_text().strip().split("\t")
                if reply[:2]==self.request.split()[:2] and reply[-1]=='END':
                    self.request=""
            except OSError: pass
        payload=self.request
        if not payload:
            path=self.folder/'rill-say.txt'
            try:
                msg=path.read_text(encoding='utf8')[:120].strip()
                path.unlink()
                if msg and msg.isprintable():
                    self.say+=1
                    # The map samples a latest-frame file. Repeat using the same
                    # sequence so a position frame cannot erase a chat message.
                    self.chat_payload=f"0 0 0 0 {self.say} {msg.encode().hex()}"
                    self.chat_until=self.sent+.6
            except (OSError,UnicodeError): pass
            if self.sent<self.chat_until: payload=self.chat_payload
        tmp.write_text(f"{self.token} {self.char} {self.frame} {self.x} {self.y} {self.z} {self.yaw} {self.motion} {payload}\n")
        try: tmp.replace(self.folder/"rill.in")
        except PermissionError: return
        try:
            cid,frame,x,y,z,yaw,state=(self.folder/"rill.out").read_text().split()
            if int(cid)==self.char and self.acked<int(frame)<=self.frame:
                self.acked=int(frame)
                self.last=self.sent
                action=motions[int(state)]
                if not self.actions or self.actions[-1]!=action:
                    print(f"Map confirmed {action} at {x}, {y}, {z}",flush=True)
                    self.actions.append(action)
        except (OSError,ValueError): pass
        if self.sent-self.last>90: raise TimeoutError("No response from xi_map. Check the server log.")

    def close(self):
        sql(f"DELETE FROM rill_training WHERE ticket='{self.token}'")
        for name in ("rill.in","rill.tmp"):
            for retry in range(20):
                try:
                    (self.folder/name).unlink(missing_ok=True)
                    break
                except PermissionError:
                    time.sleep(.05)

def play(editor,project,account,char,test=False):
    if not (server/"rill-dialog.json").exists():
        import runpy
        runpy.run_path(os.path.join(os.path.dirname(__file__),"dialog.py"))
    link=Link(account,char)
    args=[editor,project,"/Game/Sandy/SouthernSanDoria","-game","-windowed","-ResX=1280","-ResY=720","-nop4","-stdout","-FullStdOutLogOutput","-RillLocal"]
    if test: args+=["-HumeTest","-unattended","-nosound","-benchmark","-fps=30","-benchmarkseconds=6"]
    dialogue_test=test and os.getenv('RILL_TALK_TEST')=='1'
    if dialogue_test: args.remove('-HumeTest')
    route_test=test and '--travel' in sys.argv
    if route_test: args=args[:args.index('-RillLocal')+1]+['-RillRouteTest','-unattended','-nosound','-ExecCmds=t.MaxFPS 30']
    if route_test and "--world" in sys.argv:
        args.extend(["-RillWorldTest","-ForceRes"])
    if route_test and "--reference" in sys.argv:
        args=[a for a in args if not a.startswith(('-ResX=','-ResY='))]
        args.extend(['-ResX=2560','-ResY=1440','-ForceRes','-RillReferenceTest'])
    if route_test and "--home" in sys.argv: args.append("-RillHomeTest")
    if route_test and "--field" in sys.argv: args.append("-RillFieldTest")
    if route_test and "--kit" in sys.argv: args.append("-RillKitTest")
    if route_test and "--armed" in sys.argv: args.append("-RillArmedTest")
    if route_test and "--fight" in sys.argv: args.append("-RillFightTest")
    if route_test and "--burst" in sys.argv: args.append("-RillBurstTest")
    if route_test and "--gear" in sys.argv: args.append("-RillGearTest")
    if route_test and "--bags" in sys.argv: args.append("-RillBagTest")
    field_clips=[]
    travelled=False
    start=time.monotonic()
    displayed=False
    try:
        with subprocess.Popen(args,env=dict(os.environ,RILL_CITY=str(server/"rill-npcs.tsv")),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace") as game:
            try:
                for line in game.stdout:
                    if route_test:
                        if 'LogPython: Error' in line:
                            lines=[line.strip()]
                            # The first line of a UE Python exception is often
                            # only "Traceback". Preserve the offending frame.
                            if 'Traceback' in line:
                                for detail in game.stdout:
                                    if 'LogPython: Error' not in detail: break
                                    lines.append(detail.strip())
                                    if len(lines)>=24: break
                            raise RuntimeError('\n'.join(lines))
                        if 'LogPython: RillField ' in line: field_clips.append(line.split()[-1])
                        if 'RouteTest complete' in line: travelled=True
                        if 'World entry' in line or 'Tracing Screenshot' in line or 'No floor at entry' in line or 'Rill Ultra' in line or 'RillField ' in line or 'RillPanel ' in line or 'RillGear ' in line or 'RillBattle ' in line or 'LogPython: RouteTest ' in line or 'RillArrival ' in line: print(line.strip(),flush=True)
                        if time.monotonic()-start>(7200 if "--world" in sys.argv else 270 if "--burst" in sys.argv else 180): raise TimeoutError("Route test timed out")
                    if dialogue_test and "LogPython: RillDisplayed 17719298 582" in line: displayed=True
                    if test and ("LogPython: Error" in line or "RillTalk " in line): print(line.strip())
                    link.update(line)
                    if test and not route_test and "RillRot " in line: time.sleep(.032)
            except BaseException:
                game.terminate()
                raise
        if '--field' in sys.argv:
            assert len(field_clips)==6 and [v[-1] for v in field_clips]==list('012012'),field_clips
        if game.returncode or not link.actions: raise RuntimeError(f"Unreal exited with {game.returncode} after {len(link.actions)} movement states")
        if dialogue_test and not displayed: raise RuntimeError("Missing guard dialogue")
        if route_test and not travelled: raise RuntimeError("Route not completed")
        return link.actions
    finally: link.close()

def main():
    print("AirSkyBoat | Southern San d'Oria (local)")
    print("Use 3-15 letters, digits or underscores for accounts. Use 8-31 printable ASCII characters without spaces for passwords.")
    name=input("Local account name: ").strip()
    create=input("Create new account? [y/N] ").lower()=="y"
    password=getpass.getpass("Local test password (never reuse a real password): ")
    if create: auth(name,password,True)
    account=auth(name,password)
    del password
    choices=roster(account)
    if not choices or input("Add another Hume? [y/N] ").lower()=="y":
        new_name=input("New male Hume name (e.g. Rowan): ").strip()
        materials=input("Start this new test Hume with 4 flint stones and 3 sheepskins? [y/N] ").strip().lower()=="y"
        character(account,new_name,materials)
        choices=roster(account)
    for k,n in choices.items(): print(f"  {k}   {n}")
    char=int(input("Character number: "))
    if char not in choices: raise ValueError("Unknown character")
    print("Launching",choices[char])
    play(sys.argv[1],sys.argv[2],account,char)

if __name__=="__main__":
    import msvcrt
    with (server/"rill.lock").open("a+b") as lock:
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: sys.exit("A local session is already active.")
        try: main()
        except (ValueError,RuntimeError,OSError) as err: sys.exit(str(err))
