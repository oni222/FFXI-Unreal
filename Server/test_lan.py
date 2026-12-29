"""Two-device disposable test. Only a fixed guest scenario is exposed on the LAN."""
from http.server import BaseHTTPRequestHandler,HTTPServer
from ipaddress import ip_address
import time,secrets,sys,json,msvcrt,contextlib
from play import Link,sql,roster,character,auth,seat_folder

page=b"""<!doctype html><meta charset=utf-8><title>Rill LAN test</title>
<style>body{background:#10152a;color:#e2ecff;font:20px system-ui;margin:10%}h1{font-size:32px}pre{line-height:2;color:#8ce5c3}</style>
<h1>Rill / two-player connection check</h1><pre id="log">Joining Southern San d'Oria...</pre>
<script>
const log=document.querySelector('#log');
async function step(op) {
 const r=await fetch('/'+op,{method:'POST',headers:{'X-Rill':'check'}});
 if(!r.ok)throw Error('Test failed at '+op);
 const msg=await r.text();log.textContent+='\\n'+msg;return msg
}
(async()=>{
 await step('join');
 await step('move');
 await step('say');
 await step('receive');
 await step('buy');
 await step('done');
})().catch(e=>log.textContent+='\\n'+e);
</script>"""

def run(local,peer,port):
    if not all(ip_address(x).is_private for x in (local,peer)): raise ValueError('Private addresses required')
    users=[];links=[];steps=['join','move','say','receive','buy','done']
    def pump(n=6):
        for _ in range(n):
            for l in links: l.send()
            time.sleep(.095)
    def ask(i,op,value):
        l=links[i]
        l.seq+=1
        l.update(f'LogPython: RillTalk {l.seq} 17719296 {op} {value}')
        pump()
        row=(l.folder/'rill.reply').read_text().split('\t')
        assert row[0]==str(l.seq),row
        return row[2]
    def state(i):return (links[i].folder/'rill-peer.tsv').read_text().split()
    def action(op):
        if op=='join':
            for i in range(2):
                name='qa'+secrets.token_hex(5)
                pwd=secrets.token_hex(12)
                auth(name,pwd,True)
                aid=auth(name,pwd)
                users.append((name,aid))
                character(aid,'Test'+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(9)),craft=True)
                l=Link(aid,max(roster(aid)),i)
                l.seq=secrets.randbelow(10000000)
                links.append(l)
            pump(15)
            for i in range(2): assert ask(i,19,1-i)=='Player selected'
            assert state(0)[2]!='-' and state(1)[2]!='-'
            return 'Two characters joined the map.'
        if op=='move':
            links[1].x=150
            pump(12)
            assert abs(float(state(0)[11])-1.5)<.1,state(0)
            return 'Host observed guest movement at 1.5 m.'
        if op in ('say','receive'):
            i=int(op=='say')
            msg='Guest ready' if i else 'Host ready'
            (links[i].folder/'rill-say.txt').write_text(msg)
            pump()
            assert bytes.fromhex(state(1-i)[10].split(':')[1]).decode()==msg
            return msg+' / Say delivered.'
        if op=='buy':
            assert ask(0,18,321)=='Price set'
            rows=(links[1].folder/'rill-market.tsv').read_text().splitlines()
            quote=int(next(r.split()[2] for r in rows if r.startswith('1 21 ')))
            assert ask(1,17,quote*1000+1)=='Purchase complete'
            assert [sql(f'SELECT quantity FROM char_inventory WHERE charid={l.char} AND location=0 AND slot=0') for l in links]==['13','7']
            return 'Bazaar purchase verified. Seller 13 gil / buyer 7 gil.'
        return 'Passed. Test session closing.'
    class Handler(BaseHTTPRequestHandler):
        def response(self,status,data,mime='text/plain'):
            self.send_response(status)
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Type',mime)
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            self.response(200,page,'text/html') if self.path=='/' else self.send_error(404)
        def do_POST(self):
            if not steps or self.path!='/'+steps[0] or self.headers.get('X-Rill')!='check' or self.headers.get('Origin')!=f'http://{local}:{port}':
                self.send_error(403);return
            try:
                message=action(steps.pop(0))
                print(message,flush=True)
                self.response(200,message.encode())
            except Exception:
                steps.clear()
                raise
    class Limited(HTTPServer):
        def verify_request(self,sock,address):
            sock.settimeout(8)
            return address[0]==peer
    with contextlib.ExitStack() as stack:
        for i in range(2):
            lock=stack.enter_context((seat_folder(i)/'rill.lock').open('a+b'))
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        web=stack.enter_context(Limited((local,port),Handler))
        web.timeout=.12
        until=time.monotonic()+300
        print('Ready',flush=True)
        try:
            while steps and time.monotonic()<until:
                web.handle_request()
                for l in links:l.send()
        finally:
            for l in links:l.close()
            if links:time.sleep(5)
            for name,aid in users:
                if sql(f"SELECT id FROM accounts WHERE login='{name}'")!=str(aid): continue
                for table in ('spells','look','stats','exp','jobs','points','unlocks','profile','storage','inventory','equip'):
                    sql(f'DELETE FROM char_{table} WHERE charid IN (SELECT charid FROM chars WHERE accid={aid})')
                sql(f"DELETE FROM chars WHERE accid={aid};DELETE FROM accounts WHERE id={aid} AND login='{name}'")
if __name__=='__main__':run(sys.argv[1],sys.argv[2],int(sys.argv[3]))
