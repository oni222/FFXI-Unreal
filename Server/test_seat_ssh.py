"""Exercise the Windows OpenSSH client against a one-command loopback fixture."""
import asyncio, os, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Saved/seat-test-deps'))
import asyncssh

async def serve(stream):
    if stream.command!='Rill-Seat.cmd':
        stream.exit(1)
        return
    proc=await asyncio.create_subprocess_exec(str(root/'Rill-Seat.cmd'),
        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,limit=16000000)
    try:
        async for line in stream.stdin:
            proc.stdin.write(line)
            await proc.stdin.drain()
            reply=await proc.stdout.readline()
            if not reply: break
            stream.stdout.write(reply)
            await stream.stdout.drain()
    finally:
        proc.stdin.close()
        stream.exit(await proc.wait())

async def main():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        import subprocess
        account=subprocess.check_output(['whoami'],text=True).strip()
        subprocess.run(['icacls',str(path),'/inheritance:r','/grant:r',account+':(OI)(CI)F'],check=True,stdout=subprocess.DEVNULL)
        server_key=asyncssh.generate_private_key('ssh-ed25519')
        user_key=asyncssh.generate_private_key('ssh-ed25519')
        user_key.write_private_key(path/'identity')
        subprocess.run(['icacls',str(path/'identity'),'/inheritance:r','/grant:r',account+':F'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(['icacls',str(path/'identity'),'/remove:g','*S-1-3-4'],check=True,stdout=subprocess.DEVNULL)
        user_key.write_public_key(path/'authorized')
        async with asyncssh.listen('127.0.0.1',0,server_host_keys=[server_key],
                authorized_client_keys=str(path/'authorized'),process_factory=serve,encoding=None) as listener:
            port=listener.get_port()
            (path/'known').write_bytes(f'[127.0.0.1]:{port} '.encode()+server_key.export_public_key())
            config=path/'config'
            config.write_text(f'Host qa-seat\n HostName 127.0.0.1\n Port {port}\n User qa\n'
                f' IdentitiesOnly yes\n IdentityFile "{path.as_posix()}/identity"\n UserKnownHostsFile "{path.as_posix()}/known"\n')
            proc=await asyncio.create_subprocess_exec(sys.executable,'-u',str(root/('Server/test_group.py' if '--group' in sys.argv else 'Server/test_pair.py')),
                *sys.argv[1:],'--stream',env=dict(os.environ,RILL_TEST_SSH_CONFIG=str(config)))
            return await proc.wait()
if __name__=='__main__':
    sys.exit(asyncio.run(main()))
