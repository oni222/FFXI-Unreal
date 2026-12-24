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
    auth(name,password,True)
    try:
        account=auth(name,password)
        print("TLS sign-in passed",flush=True)
        try: auth(name,secrets.token_hex(12))
        except ValueError: pass
        else: raise RuntimeError("Invalid password accepted")
        for initial in ("A","B"):
            character(account,initial+"test"+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(6)),initial=="A")
        choices=roster(account)
        assert len(choices)==2
        char=max(choices)
        print("Selected second Hume",flush=True)
        assert char not in roster(account+1)
        if '--talk' in sys.argv: interactions(account,char)
        elif len(sys.argv)>2:
            states=play(sys.argv[1],sys.argv[2],account,char,True)
            import os
            if '--travel' in sys.argv:
                assert sql(f"SELECT quantity FROM char_inventory WHERE charid={char} AND itemid=65535")=='200'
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
        # Remove only rows created for this randomly named test account.
        aid=sql(f"SELECT id FROM accounts WHERE login='{name}'")
        if aid.isdigit():
            commands=["START TRANSACTION"]
            for table in ("look","stats","exp","jobs","points","unlocks","profile","storage","inventory"):
                commands.append(f"DELETE FROM char_{table} WHERE charid IN (SELECT charid FROM chars WHERE accid={aid})")
            commands.extend([f"DELETE FROM chars WHERE accid={aid}",f"DELETE FROM accounts WHERE id={aid} AND login='{name}'","COMMIT"])
            sql(";".join(commands))
    print("Local test passed")

if __name__=="__main__": check()
