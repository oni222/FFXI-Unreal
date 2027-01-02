"""Exercise the loopback server with a disposable account and the Hume input test."""
import secrets, sys, time
from play import auth,character,roster,sql,play,Link

def interactions(account,char):
    from play import server
    sql(f"UPDATE char_inventory SET quantity=10000 WHERE charid={char} AND location=0 AND slot=0 AND itemid=65535")
    coords={int(f[0]):list(map(float,f[1:4])) for row in (server/'rill-npcs.tsv').read_text().splitlines()[1:-1] if (f:=row.split('\t'))}
    seq=secrets.randbelow(1000000)+1
    def ask(n,op=0,index=0,far=False):
        nonlocal seq
        seq+=1
        x,y,z=coords[n]
        link.x,link.y,link.z=x*100+(1200 if far else 0),z*100,-y*100
        link.update(f"LogPython: RillTalk {seq} {n} {op} {index}")
        for _ in range(24):
            link.send()
            time.sleep(.09)
            try: row=(server/'rill.reply').read_text().strip().split('\t')
            except OSError: continue
            if row[:2]==[str(seq),str(n)] and row[-1]=='END':
                print(n,op,row[2:7],flush=True)
                return row[2:-1]
        raise TimeoutError("Interaction")
    if '--cure' in sys.argv:
        sql(f"UPDATE char_stats SET hp=1 WHERE charid={char}")
    link=Link(account,char)
    for area in (231,100):
        for row in (server/f'rill-npcs-{area}.tsv').read_text(errors='replace').splitlines()[1:-1]:
            fields=row.split('\t')
            coords[int(fields[0])]=list(map(float,fields[1:4]))
    gates={(int(a),int(b)):list(map(float,(x,y,z))) for a,b,x,y,z,r in
           (line.split() for line in (server/'rill-zones.tsv').read_text().splitlines())}
    def travel(start,end):
        coords[17719296]=gates[end,start]
        assert ask(17719296,3,end,True)[0]=='Move closer to the gate'
        response=ask(17719296,3,end)
        assert response[:2]==['travel',str(end)]
        assert list(map(float,response[2:5]))==gates[start,end]
    try:
        if '--recycle' in sys.argv:
            coords[17719296]=[0,0,0]
            def stack():
                return tuple(map(int,sql(f"SELECT location,slot,quantity FROM char_inventory WHERE charid={char} AND itemid=4098").split()))
            assert stack()==(0,20,1)
            assert ask(17719296,7,40981720)==['This container is not available here']
            assert ask(17719296,20,40980220)==['Stack changed']
            assert stack()==(0,20,1)
            assert ask(17719296,20,40980120)==['Stored']
            loc,slot,count=stack()
            assert loc==17 and count==1
            assert ask(17719296,8,40981700+slot)==['Retrieved']
            assert stack()[::2]==(0,1)
            print('Recycle Bin alternate path and stale quantity rejected, crystal recovered')
            return
        if '--destinations' in sys.argv:
            coords[17719296]=[0,0,0]
            assert ask(17719296,3,586)[0]=='Destination unavailable'
            results={}
            for line in (server/'rill-destinations.tsv').read_text().splitlines():
                zone=int(line.split()[0])
                reply=ask(17719296,3,300+zone)
                if reply[:2]!=['travel',str(zone)]: results[zone]=reply
            print('Failed destinations',results,flush=True)
            assert not results
            assert ask(17719296,3,530)[:2]==['travel','230']
            return
        if '--actions' in sys.argv or '--cure' in sys.argv:
            travel(230,100)
            coords[17719296]=gates[230,100]
            def wait():
                for _ in range(46):
                    link.send()
                    time.sleep(.1)
            wait()
            if '--cure' in sys.argv:
                def vitals():
                    return list(map(int,(server/'rill-player.tsv').read_text().splitlines()[0].split('\t')[10:14]))
                before=vitals()
                assert ask(17719296,10,10000)[0]=='Casting started'
                wait()
                after=vitals()
                print(before,after)
                assert before[0]<after[0] and before[2]>after[2]
            else:
                assert ask(17719296,11,2)[0].startswith('Synthesis resolved')
                assert ask(17719296,11,2)[0]=='Missing ingredients'
                assert ask(17719296,9,160000)[0]=='Ability started'
                wait()
            return
        if '--aggro' in sys.argv:
            import math
            travel(230,100)
            for _ in range(240):
                rows=(server/'rill-mobs-100.tsv').read_text().splitlines()
                orc=next((r.split() for r in rows if 'Orcish_Fodder' in r),None)
                if orc:
                    x,y,z,rotation=map(float,orc[1:5])
                    angle=-rotation*math.pi/128
                    link.x,link.y,link.z=(x+math.cos(angle))*100,(z+math.sin(angle))*100,-y*100
                link.send()
                time.sleep(.1)
                try: state=(server/'rill-battle.tsv').read_text().split()
                except OSError: continue
                if len(state)>9 and int(state[8])>0:
                    print("Incoming attack without engaging",state[:9])
                    assert int(state[5])==0 and int(state[6])==0
                    travel(100,230)
                    return
            raise AssertionError("No aggression")
        if '--combat' in sys.argv:
            travel(230,100)
            def rabbit():
                return next(r.split() for r in (server/'rill-mobs-100.tsv').read_text().splitlines() if 'Wild_Rabbit' in r)
            for _ in range(100): link.send(); time.sleep(.1)
            mob=rabbit()
            n=int(mob[0])
            coords[n]=list(map(float,mob[1:4]))
            coords[n][0]-=1
            link.x,link.y,link.z=coords[n][0]*100,coords[n][2]*100,-coords[n][1]*100
            for _ in range(4): link.send(); time.sleep(.1)
            assert ask(n,4)==['Engaged']
            if '--combo' in sys.argv:
                used=set()
                for _ in range(1600):
                    link.send()
                    time.sleep(.1)
                    try:
                        head=(server/'rill-player.tsv').read_text().splitlines()[0].split()
                        battle=(server/'rill-battle.tsv').read_text().split()
                        tp,tid=int(head[14]),int(battle[5])
                    except (OSError,ValueError,IndexError): continue
                    assert int(head[10])>0,'KO'
                    if tid and tp>=1000:
                        coords[17719296]=coords[n]
                        answer=ask(17719296,12,10000+tid)
                        if answer==['Weapon skill started']:
                            for _ in range(32):
                                time.sleep(.1)
                                link.send()
                            after=int((server/'rill-player.tsv').read_text().splitlines()[0].split()[14])
                            print('Combo TP',tp,after,flush=True)
                            assert after<tp
                            return
                    if not tid and int(battle[4])>0:
                        used.add(n)
                        mobs=[r.split() for r in (server/'rill-mobs-100.tsv').read_text().splitlines() if 'Wild_Rabbit' in r and int(r.split()[0]) not in used]
                        if not mobs: continue
                        mob=mobs[0]
                        n=int(mob[0])
                        coords[n]=list(map(float,mob[1:4]))
                        coords[n][0]-=1
                        link.x,link.y,link.z=coords[n][0]*100,coords[n][2]*100,-coords[n][1]*100
                        for _ in range(12): link.send(); time.sleep(.1)
                        print('Next target at TP',tp,flush=True)
                        ask(n,4)
                        for _ in range(8): link.send(); time.sleep(.1)
                raise TimeoutError('Combo did not execute')
            if '--ws' in sys.argv:
                coords[17719296]=coords[n]
                assert ask(17719296,12,10000+(n&4095))==['Not enough TP']
            last=None
            for _ in range(900):
                link.send()
                time.sleep(.1)
                state=(server/'rill-battle.tsv').read_text().split()
                if state and state!=last:
                    print(state,flush=True)
                    last=state
                    if int(state[4])>0:
                        time.sleep(3)
                        print((server/'rill-battle.tsv').read_text())
                        travel(100,230)
                        return
                    if int(state[1])<=0: break
            raise AssertionError("No XP")
        assert ask(17719298,far=True)==['Move closer']
        assert ask(17719298)==['event','582']
        assert ask(17719299)==['event','581']
        for merchant in (17719303,17719304,17719305,17719306,17719317,17719318,
                         17719321,17719337,17719350,17719351,17719352,17719354,
                         17719355,17719387,17719388,17719488,17719493):
            assert ask(merchant)[0] in ('shop','text','event')
        assert ask(17719389)[3]=='12432:1450'
        assert ask(17719389,1,1)==['Bought','12432','8550']
        assert ask(17719389,1,1)[0].startswith('Offer expired')
        quests=(17719496,17719385,17719328,17719386)
        for n in quests:
            assert ask(n)[0]=='quest'
            assert ask(n,2)[0].startswith('Quest accepted')
        link.close()
        link=Link(account,char)
        for n in quests:
            assert ask(n)[0].startswith(('Active quest','Take the ointment','Bring the receipt'))
        assert ask(17719389)[1]=='8550'
        assert sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND itemid=12432")=='1'
        assert sql(f"SELECT LENGTH(keyitems)>0 FROM chars WHERE charid={char}")=='1'
        link.close()
        sql(f"UPDATE char_inventory SET quantity=0 WHERE charid={char} AND location=0 AND slot=0 AND itemid=65535")
        link=Link(account,char)
        assert ask(17719389)[1]=='0'
        assert ask(17719389,1,1)==['Insufficient gil']
        link.close()
        sql(f"""INSERT INTO char_inventory (charid,location,slot,itemid,quantity) VALUES
            ({char},0,10,768,2),({char},0,11,768,2),({char},0,12,505,1),
            ({char},0,13,505,1),({char},0,14,505,1)""")
        link=Link(account,char)
        wrong='--wrong-prince' in sys.argv
        for n in quests:
            area,recipient={quests[2]:(100,17187490),quests[3]:(231,17723397)}.get(n,(230,n))
            if area!=230:
                assert ask(recipient)[0]=='Wrong zone'
                travel(230,area)
                assert ask(n)[0]=='Wrong zone'
            offer=ask(recipient)
            assert offer[0]=='turn'
            pick=2 if 'Prince Trion' in offer[2] else 1
            if wrong and n==quests[3]: pick=3-pick
            assert ask(recipient,2,pick)[0]=='reward'
            assert ask(recipient,2,pick)[0].startswith('Offer expired')
            if n in quests[2:]:
                travel(area,230)
                link.close()
                link=Link(account,char)
                assert ask(n)[0]=='turn'
                assert ask(n,2,1)[0]=='reward'
        link.close()
        link=Link(account,char)
        for n in quests:
            assert ask(n)[0].startswith(('Completed','Repeat'))
        print(sql(f"SELECT itemid,quantity FROM char_inventory WHERE charid={char}"))
        def fame():
            return int(sql(f"SELECT fame_sandoria FROM char_profile WHERE charid={char}"))
        def gil():
            return int(sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND itemid=65535"))
        assert fame()==90
        assert gil()==(200 if wrong else 300)
        assert sql(f"SELECT count(*) FROM char_inventory WHERE charid={char} AND itemid IN (768,505,600,601)")=='0'
        assert sql(f"SELECT count(*) FROM char_inventory WHERE charid={char} AND itemid IN (12696,12832)")=='2'
        link.close()
        sql(f"""INSERT INTO char_inventory (charid,location,slot,itemid,quantity) VALUES
            ({char},0,15,768,4),({char},0,16,505,1),({char},0,17,505,1),({char},0,18,505,1)""")
        link=Link(account,char)
        for n in quests[:2]:
            assert ask(n)[0]=='turn'
            assert '5 fame' in ask(n,2,1)
        assert fame()==100 and gil()==(300 if wrong else 400)
    finally: link.close()

def check():
    name="qa"+secrets.token_hex(5)
    password=secrets.token_hex(12)
    if '--menu' in sys.argv:
        from desktop import Session
        menu=Session()
        assert menu.request('signup')[0]==1
        assert menu.request('register',name,password)==[2,"",[]]
        assert menu.request('back')[0]==0
    else:
        auth(name,password,True)
    try:
        account=auth(name,password)
        print("TLS sign-in passed",flush=True)
        try: auth(name,secrets.token_hex(12))
        except ValueError: pass
        else: raise RuntimeError("Invalid password accepted")
        if '--menu' in sys.argv:
            assert menu.request('login',name,password)==[2,"",[]]
            for initial in ("A","B"):
                assert menu.request('new')[0]==3
                result=menu.request('create',initial+"test"+secrets.token_hex(6).translate(str.maketrans("0123456789","abcdefghij"))[:6],"0")
                assert result[0]==2
            assert len(result[2])==2
            assert menu.request('1')[0]==6
            try:
                assert menu.link.char==max(roster(account))
                for _ in range(10):
                    menu.link.send()
                    time.sleep(.1)
                assert menu.link.actions
                print("Menu registration, login, roster and selected Hume map session passed")
            finally:
                assert menu.request('logout')[0]==2
                assert menu.link is None
            return
        for initial in ("A","B"):
            character(account,initial+"test"+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(6)),initial=="A", "--cure" in sys.argv or "--field" in sys.argv, any(a in sys.argv for a in ('--actions','--kit','--recycle')))
        choices=roster(account)
        assert len(choices)==2
        char=max(choices)
        print("Selected second Hume",flush=True)
        assert char not in roster(account+1)
        if '--combat' in sys.argv:
            sql(f"UPDATE char_jobs SET war=5 WHERE charid={char}")
            if '--ws' in sys.argv or '--combo' in sys.argv:
                sql(f"REPLACE INTO char_skills(charid,skillid,value) VALUES({char},1,60)")
            interactions(account,char)
        elif any(arg in sys.argv for arg in ('--aggro','--actions','--cure')): interactions(account,char)
        elif '--talk' in sys.argv or '--recycle' in sys.argv: interactions(account,char)
        elif len(sys.argv)>2:
            if "--burst" in sys.argv:
                # Grant the same starter skill as --combo. Earn TP in combat.
                sql(f"UPDATE char_jobs SET war=5 WHERE charid={char}")
                sql(f"REPLACE INTO char_skills(charid,skillid,value) VALUES({char},1,60)")
            if "--fight" in sys.argv: sql(f"UPDATE char_jobs SET war=5 WHERE charid={char}")
            if "--home" in sys.argv:
                sql(f"UPDATE char_stats SET hp=1 WHERE charid={char}")
            if "--world" in sys.argv:
                # The disposable surveyor walks within aggro range for enemy captures.
                # Start at the training level cap with full HP, retaining normal damage.
                sql(f"UPDATE char_jobs SET war=75 WHERE charid={char}")
                sql(f"UPDATE char_stats SET hp=9999 WHERE charid={char}")
            # AirSkyBoat raises an empty first-login wallet to START_GIL.
            # Seed only the quest test above that floor to check the exact reward.
            if '--bags' in sys.argv:
                # Match the visible stacks and container sizes in the 1440p references.
                # Only the new, disposable test character receives these items.
                items=[(4098,6),(4099,9),(4155,11),(4164,11),(4165,11),(4172,1),
                       (4357,2),(4373,3),(5148,5),(5166,10)]+[(688,1)]*25
                gear=[17858,18746,18254,15602,14821,13952,14303,13361,15266,13054]+list(range(12432,12465))
                values=[f'({char},0,{i},{item},{count})' for i,(item,count) in enumerate(items,1)]
                values.extend(f'({char},11,{i},{item},1)' for i,item in enumerate(gear,1))
                sql(f"UPDATE chars SET playtime=1 WHERE charid={char}; "
                    f"INSERT INTO char_storage(charid,inventory,wardrobe3) VALUES({char},60,43) "
                    "ON DUPLICATE KEY UPDATE inventory=60,wardrobe3=43; "
                    "INSERT INTO char_inventory(charid,location,slot,itemid,quantity) VALUES "+','.join(values))
            quest_route='--travel' in sys.argv and not any(arg in sys.argv for arg in ('--fight','--gear','--world','--field','--home','--bags','--burst'))
            if quest_route:
                sql(f"UPDATE char_inventory SET quantity=1000 WHERE charid={char} AND location=0 AND slot=0 AND itemid=65535")
            states=play(sys.argv[1],sys.argv[2],account,char,True)
            import os
            if "--fight" in sys.argv:
                assert int(sql(f"SELECT war FROM char_exp WHERE charid={char}"))>0
            elif "--home" in sys.argv:
                assert int(sql(f"SELECT hp FROM char_stats WHERE charid={char}"))>1
                print("Returned from KO with HP restored")
            elif "--field" in sys.argv:
                assert not sql(f"SELECT itemid FROM char_inventory WHERE charid={char} AND itemid=4098")
            elif "--bags" in sys.argv:
                assert sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND location=0 AND itemid=4098")=='6'
                assert sql(f"SELECT COUNT(*) FROM char_inventory WHERE charid={char} AND location=11")=='43'
                assert not sql(f"SELECT itemid FROM char_inventory WHERE charid={char} AND location=17")
                print('Inventory, Recycle Bin and Wardrobe 3 verified')
            elif "--gear" in sys.argv:
                assert sql(f"SELECT COUNT(*) FROM char_inventory WHERE charid={char} AND itemid=16534 AND location=0 AND quantity=1")=='1'
                assert sql(f"SELECT COUNT(*) FROM char_inventory WHERE charid={char} AND itemid=16534")=='1'
                assert sql(f"SELECT COUNT(*) FROM char_equip WHERE charid={char} AND equipslotid=5")=='1'
            elif "--world" in sys.argv:
                assert 'Idle' in states
            elif quest_route:
                balance=sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND location=0 AND slot=0 AND itemid=65535")
                assert balance=='1200',balance
                print("Rosel quest reward persisted (+200 gil)")
                assert sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND itemid=12832")=='1'
                assert sql(f"SELECT COUNT(*) FROM char_inventory WHERE charid={char} AND itemid IN (600,601)")=='0'
            if os.getenv('RILL_TALK_TEST')!='1' and '--travel' not in sys.argv:
                assert states==["Idle","Walk","Run","Jump","Run","Walk","Idle"],states
        else:
            link=Link(account,char)
            try:
                for motion in (1,2,3,4):
                    link.motion=motion
                    for i in range(6):
                        link.x+=1
                        link.send()
                        time.sleep(.09)
                assert len(link.actions)==4
            finally: link.close()
    finally:
        if any(arg in sys.argv for arg in ("--destinations","--world","--home","--actions","--cure","--combat","--aggro","--fight","--gear","--bags","--recycle","--burst")): time.sleep(5)
        # Remove only rows created for this randomly named test account.
        aid=sql(f"SELECT id FROM accounts WHERE login='{name}'")
        if aid.isdigit():
            commands=["START TRANSACTION"]
            for table in ("skills","spells","look","stats","exp","jobs","points","unlocks","profile","storage","inventory","equip"):
                commands.append(f"DELETE FROM char_{table} WHERE charid IN (SELECT charid FROM chars WHERE accid={aid})")
            commands.extend([f"DELETE FROM chars WHERE accid={aid}",f"DELETE FROM accounts WHERE id={aid} AND login='{name}'","COMMIT"])
            sql(";".join(commands))
    print("Local test passed")

if __name__=="__main__": check()
