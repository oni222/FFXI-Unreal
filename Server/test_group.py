"""Exercise six simultaneous loopback sessions with disposable accounts."""
import os,secrets,time,sys
from test_pair import guest_session
from play import Link,auth,character,roster,sql,server

def run():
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
        # A previous seat may have left a reply. Wait for this request's full frame.
        pump()
        until=time.monotonic()+3
        while True:
            try: row=(link.folder/'rill.reply').read_text().strip().split(chr(9))
            except OSError: row=[]
            if row[:2]==[str(link.seq),'17719296'] and row[-1]=='END': return row[2]
            if time.monotonic()>until:
                raise TimeoutError(f'Seat {i} did not acknowledge {op} sequence {link.seq}, last reply {row[:3]}')
            pump(1)
    def peer(i):
        return (links[i].folder/'rill-peer.tsv').read_text().split()
    try:
        for i in range(6):
            if links: pump(1)
            name="qa"+secrets.token_hex(5)
            pwd=secrets.token_hex(12)
            auth(name,pwd,True)
            aid=auth(name,pwd)
            users.append((name,aid))
            character(aid,"Test"+"".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(9)),craft=True,white_mage=(i==0))
            cid=max(roster(aid))
            if i==1:
                # Paladin with Cover, which can only target a party member.
                sql(f"UPDATE char_jobs SET pld=35 WHERE charid={cid};UPDATE char_stats SET mjob=7 WHERE charid={cid}")
            # First-login starter gil depends on the job level. Use known
            # balances and a sale large enough to exercise whole-percent tax.
            sql(f"UPDATE char_inventory SET quantity=1000 WHERE charid={cid} AND location=0 AND slot=0 AND itemid=65535")
            sql(f"INSERT INTO char_inventory(charid,location,slot,itemid,quantity,extra) VALUES({cid},0,22,515,1,UNHEX('{shell.to_bytes(4,'little').hex()}' ))")
            sql(f"UPDATE char_inventory SET quantity=4 WHERE charid={cid} AND slot=20 AND location=0")
            if i and '--stream' in sys.argv:
                link=guest_session(name,pwd,aid,server/f'qa-group-{i}'/'second')
            else:
                link=Link(aid,cid,i)
            links.append(link)
            link.seq=secrets.randbelow(10000000)
        pump(18)
        def members(i):
            rows=(links[i].folder/'rill-group.tsv').read_text().splitlines()
            assert rows[-1]=='END'
            return sum(int(r.split()[2]) for r in rows[1:-1])
        def count(i,item):
            condition=f"itemid={item}" if item else "slot=0"
            return int(sql(f"SELECT SUM(quantity) FROM char_inventory WHERE charid={links[i].char} AND {condition} AND location=0"))
        for i in range(6):
            assert ask(i,19,0 if i else 1)=='Player selected'
        (links[0].folder/'rill-say.txt').write_text('hello')
        pump()
        assert all(bytes.fromhex(peer(i)[10].split(':')[1])==b'hello' for i in range(1,6))
        # Exercise a remote sender and all other recipients. A made-up
        # shell ID must leave the last delivered message unchanged.
        before=[peer(i)[9] for i in range(5)]
        (links[5].folder/'rill-say.txt').write_text(f'/l {shell+1} blocked')
        pump()
        assert before==[peer(i)[9] for i in range(5)]
        (links[5].folder/'rill-say.txt').write_text(f'/l {shell} six seats')
        pump()
        assert all(bytes.fromhex(peer(i)[10].split(':')[1])==b'six seats' for i in range(5))
        print('Six-seat Say and Linkshell delivery passed',flush=True)
        assert [count(i,0) for i in range(2)]==[1000,1000]
        result=ask(0,18,5020)
        assert result=='Price set',result
        lines=(links[1].folder/'rill-market.tsv').read_text().splitlines()
        quote=int(next(r.split()[2] for r in lines if r.startswith('1 20 ')))*1000
        assert ask(1,17,quote+5)=='Invalid quantity'
        result=ask(1,17,quote+2)
        assert result=='Purchase complete',result
        assert ask(1,17,quote+1)!='Purchase complete'
        assert [count(i,4098) for i in range(2)]==[2,6]
        rate=int((links[1].folder/'rill-group.tsv').read_text().splitlines()[0].split()[3])
        assert rate==int(os.getenv('RILL_EXPECT_TAX','0')),rate
        balances=[count(i,0) for i in range(2)]
        assert balances==[1100,900-100*rate//10000],balances
        print(f'Zone tax {rate/100:g}% on 100 gil, seller and buyer balances {balances}',flush=True)
        print('Partial sale and chat passed',flush=True)
        for link in links: link.x,link.y,link.z=-11046,-5447,208
        for i in range(6):
            assert ask(i,3,100)=='travel'
            links[i].x,links[i].y,links[i].z=-12588,27410,6464
        pump(16)
        assert ask(1,9,799999)=='Select a party member first.'
        for j in range(1,6):
            assert ask(0,19,j)=='Player selected'
            result=ask(0,16,0)
            assert result=='Invitation sent',result
            result=ask(j,16,1)
            assert result=='Party formed',result
        assert all(members(i)==5 for i in range(6))
        result=ask(1,9,799999)
        assert result=='Ability started',result
        print('Cover started on selected party member',flush=True)
        ask(0,19,1)
        for j in range(5,0,-1):
            print(ask(j,16,2),flush=True)
            assert members(0)==j-1
        print('Six-seat party passed')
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
