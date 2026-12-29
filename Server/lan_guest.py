"""Consume one disposable test seat. No account credentials or shell access."""
import sys,json,ssl,socket,base64
from pathlib import Path
from remote import Stream,paths,write
from test_pair import paired_game

root=Path(__file__).resolve().parents[1]
class Guest(Stream):
    def __init__(self,pipe):
        self.folder=root/'Saved'/'LanTest'/'second'
        self.folder.mkdir(parents=True,exist_ok=True)
        self.lines=[]
        self.sent=0
        self.look=None
        self.pipe=pipe
        self.call('ready')
    def call(self,*args):
        self.pipe.write((json.dumps(args)+'\n').encode())
        self.pipe.flush()
        data=self.pipe.readline(16000000)
        if not data: raise RuntimeError('Host disconnected')
        allowed=paths(self.folder)
        for k,v in json.loads(data).items():
            write(allowed[k],base64.b64decode(v,validate=True))

if __name__=='__main__':
    if not (root/'pair.json').is_file():
        raise SystemExit('This is a standalone archive. Use the fresh guest zip from Test-Multiplayer.ps1 -Mode LAN.')
    if len(sys.argv)!=2 or not Path(sys.argv[1]).is_file():
        raise SystemExit('Set UE59_ROOT to your Unreal Engine 5.9 installation directory.')
    address,pem=json.loads((root/'pair.json').read_text())
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cadata=pem)
    with socket.create_connection((address,49873),timeout=240) as raw, ctx.wrap_socket(raw,server_hostname=address) as s, s.makefile('rwb') as pipe:
        guest=Guest(pipe)
        print('Connected. Starting Unreal on this PC.')
        paired_game(guest,sys.argv[1],root/'Rill.uproject')
        guest.call('done')
        print('Both Unreal clients completed the test and the server verified the purchases.')
