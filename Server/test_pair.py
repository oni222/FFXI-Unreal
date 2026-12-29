"""Exercise two simultaneous loopback sessions with disposable accounts."""
import secrets,time,os,subprocess,sys
from concurrent.futures import ThreadPoolExecutor


def paired_game(link,editor,project):
    env=dict(os.environ,RILL_CITY=str(link.folder/"rill-npcs.tsv"))
    args=[editor,project,"/Game/Sandy/SouthernSanDoria","-game","-windowed","-ResX=1280","-ResY=720","-nop4","-stdout",
          "-FullStdOutLogOutput","-RillLocal","-RillPairTest","-RillRouteTest","-unattended","-nosound","-ExecCmds=t.MaxFPS 30"]
    start=time.monotonic()
    completed=False
    with subprocess.Popen(args,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace") as game:
        try:
            for line in game.stdout:
                if "PairTest complete" in line or "LogPython: Error" in line or "RillGear " in line: print(line.strip(),flush=True)
                if "PairTest complete" in line: completed=True
                if time.monotonic()-start>240 or "LogPython: Error" in line: raise RuntimeError("Paired route failed")
                link.update(line)
            assert completed,game.returncode
        except Exception:
            import traceback
            traceback.print_exc()
            raise
        finally:
            if game.poll() is None: game.terminate()

def guest_session(name,pwd,aid,folder):
    from play import roster
    from remote import Stream
    from pathlib import Path
    folder.mkdir(exist_ok=True,parents=True)
    config=os.getenv('RILL_TEST_SSH_CONFIG')
    link=Stream(folder,'qa-seat',None if config else [str(Path(__file__).resolve().parents[1]/'Rill-Seat.cmd')],config=config)
    assert link.call('login',name,pwd)[0]==2
    assert link.call('0')[0]==6
    link.char=max(roster(aid))
    link.x=link.y=link.z=0
    def send(remote=link):
        remote.update(f"LogBlueprintUserMessages: RillPos X={remote.x} Y={remote.y} Z={remote.z}")
        remote.update("LogBlueprintUserMessages: RillRot P=0 Y=0 R=0")
    link.send=send
    return link

def run(remote_game=None):
    from play import Link,auth,character,roster,sql,server
    users=[]
    shell_name='QA'+secrets.token_hex(6)
    shell=int(sql(f"INSERT INTO linkshells(name) VALUES('{shell_name}'); SELECT LAST_INSERT_ID()"))
    links=[]
    def pump(n=6):
        for _ in range(n):
            for link in links: link.send()
            time.sleep(.09)
    def ask(i,op,value):
        link=links[i]
        link.seq+=1
        link.update(f"LogPython: RillTalk {link.seq} 17719296 {op} {value}")
        pump()
        row=(link.folder/'rill.reply').read_text().strip().split(chr(9))
        assert row[:2]==[str(link.seq),'17719296'],row
        return row[2]
    def peer(i):
        return (links[i].folder/'rill-peer.tsv').read_text().split()
    try:
        for i in range(2):
            name="qa"+secrets.token_hex(5)
            pwd=secrets.token_hex(12)
            auth(name,pwd,True)
            aid=auth(name,pwd)
            users.append((name,aid))
            character(aid,"Test"+"".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(9)),craft=True,white_mage=(i==0))
            cid=max(roster(aid))
            sql(f"INSERT INTO char_inventory(charid,location,slot,itemid,quantity,extra) VALUES({cid},0,22,515,1,UNHEX('{shell.to_bytes(4,'little').hex()}' ))")
            if i and '--stream' in sys.argv:
                link=guest_session(name,pwd,aid,server/'qa-stream'/'second')
            else:
                link=Link(aid,max(roster(aid)),bool(i))
            if i: sql(f"UPDATE char_stats SET hp=1 WHERE charid={link.char}")
            links.append(link)
            link.seq=secrets.randbelow(10000000)
        if len([a for a in sys.argv if a!='--stream'])==3:
            with ThreadPoolExecutor(2) as pool:
                if remote_game:
                    guest=pool.submit(remote_game,links[1])
                    paired_game(links[0],*sys.argv[1:3])
                    guest.result()
                else:
                    list(pool.map(lambda link: paired_game(link,*sys.argv[1:3]),links))
            for link,gil in zip(links,[13,7]):
                assert sql(f"SELECT quantity FROM char_inventory WHERE charid={link.char} AND location=0 AND slot=0")==str(gil)
                assert sql(f"SELECT SUM(quantity) FROM char_inventory WHERE charid={link.char} AND itemid=688")=="1"
            assert sql(f"SELECT SUM(quantity) FROM char_inventory WHERE charid={links[1].char} AND itemid=4098")=="2"
            return
        pump(12)
        assert peer(0)[2]!="-" and peer(1)[2]!="-"
        for i in range(2):
            (links[i].folder/"rill-say.txt").write_text("hello"+str(i))
            pump()
            assert bytes.fromhex(peer(1-i)[10].split(":")[1]).decode()=="hello"+str(i)
        print("Two-way Say passed",flush=True)
        assert ask(0,13,409820)=="Offer updated"
        rev=int(peer(0)[1])
        assert ask(1,13,68821)=="Offer updated"
        assert ask(0,14,rev)=="Review the current offers"
        rev=int(peer(0)[1])
        assert ask(0,14,rev)=="Waiting for partner"
        assert ask(1,14,rev)=="Completed"
        for link,item in zip(links,[688,4098]):
            assert sql(f"SELECT SUM(quantity) FROM char_inventory WHERE charid={link.char} AND itemid={item}")=="2"
        def quote():
            lines=(links[1].folder/'rill-market.tsv').read_text().splitlines()
            return int(next(r.split()[2] for r in lines if r.startswith('1 21 ')))*1000+1
        def balances():
            return [int(sql(f'SELECT quantity FROM char_inventory WHERE charid={l.char} AND slot=0 AND location=0')) for l in links]
        before=balances()
        assert ask(0,18,9921)=='Price set'
        old=quote()
        assert ask(1,17,old)=='Not enough gil'
        assert ask(0,18,321)=='Price set'
        assert ask(1,17,old)=='Listing changed'
        buy=quote()
        assert ask(1,17,buy)=='Purchase complete'
        assert balances()==[before[0]+3,before[1]-3]
        assert ask(1,17,buy)=='Listing changed'
        print('Bazaar price changes, affordability, purchase and stale quotes passed')
        links[1].x=2400
        pump()
        assert peer(0)[2]=="-"
        def send_shell(ident):
            (links[1].folder/'rill-say.txt').write_text(f'/l {ident} hello shell')
            pump()
        last=peer(0)[9]
        send_shell(shell+1)
        assert peer(0)[9]==last
        send_shell(shell)
        assert peer(0)[9]!=last and bytes.fromhex(peer(0)[10].split(':')[1])==b'hello shell'
        received=peer(0)[9]
        pump(8)
        assert peer(0)[9]==received,'Linkshell message delivered twice'
        print('Linkshell range, membership and deduplication passed')
        assert "closer" in ask(0,13,68821)
        print("Offer revision, two-party exchange, inventory persistence and range passed")
        for link in links:
            link.x,link.y,link.z=-11046,-5447,208
        for i in range(2):
            assert ask(i,3,100)=='travel'
            links[i].x,links[i].y,links[i].z=-12588,27410,6464
        pump(16)
        assert ask(1,16,1)=='No active invitation'
        assert ask(0,16,0)=='Invitation sent'
        assert ask(1,16,1)=='Party formed'
        pump()
        assert peer(0)[18]!='-' and peer(1)[18]!='-'
        hp=int(peer(0)[19])
        assert ask(0,10,19999)=='Casting started'
        pump(40)
        assert int(peer(0)[19])>hp,peer(0)
        assert ask(1,16,2)=='Party disbanded'
        pump()
        assert peer(0)[18]=='-' and peer(1)[18]=='-'
        print('Party invite, acceptance, ally Cure and disband passed')
    finally:
        for link in links: link.close()
        time.sleep(5)
        for name,aid in users:
            if sql(f"SELECT id FROM accounts WHERE login='{name}'")!=str(aid): continue
            for table in ("spells","look","stats","exp","jobs","points","unlocks","profile","storage","inventory","equip"):
                sql(f"DELETE FROM char_{table} WHERE charid IN (SELECT charid FROM chars WHERE accid={aid})")
            sql(f"DELETE FROM chars WHERE accid={aid};DELETE FROM accounts WHERE id={aid} AND login='{name}'")
        sql(f"DELETE FROM linkshells WHERE linkshellid={shell} AND name='{shell_name}'")
if __name__=="__main__": run()
