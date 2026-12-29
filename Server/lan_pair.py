"""One disposable pair test. Defaults to a second extracted Unreal client on loopback."""
import contextlib, datetime, ipaddress, json, msvcrt, socket, ssl, subprocess, sys, tempfile, zipfile
from pathlib import Path
import remote, test_pair
from play import seat_folder

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Saved/seat-test-deps'))
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

def prepare(address):
    key=ec.generate_private_key(ec.SECP256R1())
    name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'Rill pair test')])
    now=datetime.datetime.now(datetime.timezone.utc)
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
          .not_valid_after(now+datetime.timedelta(hours=2))
          .add_extension(x509.SubjectAlternativeName([x509.IPAddress(address)]),False)
          .sign(key,hashes.SHA256()))
    pem=cert.public_bytes(serialization.Encoding.PEM)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'session.pem'
        path.write_bytes(pem+key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        ctx.load_cert_chain(path)
    (root/'Saved/pair.json').write_text(json.dumps([str(address),pem.decode()]))
    subprocess.run([sys.executable,root/'Tools/guest_bundle.py','--pair'],check=True)
    return ctx

def run():
    address,peer=map(ipaddress.IPv4Address,sys.argv[3:] or ['127.0.0.1']*2)
    if not all(a.is_private and not a.is_unspecified and not a.is_multicast for a in (address,peer)):
        raise ValueError('Private addresses only')
    del sys.argv[3:]
    ctx=prepare(address)
    with contextlib.ExitStack() as stack:
        for i in (0,1):
            folder=seat_folder(i)
            folder.mkdir(exist_ok=True)
            lock=stack.enter_context((folder/'rill.lock').open('a+b'))
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        sock=stack.enter_context(socket.socket())
        sock.bind((str(address),49873))
        sock.listen(1)
        sock.settimeout(900)
        guest=None
        if address.is_loopback:
            target=root/'Saved/GuestCheck'
            with zipfile.ZipFile(root/'Saved/RillGuest.zip') as bundle:
                bundle.extractall(target)
            guest=subprocess.Popen([sys.executable,'-u','Server/lan_guest.py',sys.argv[1]],cwd=target)
            sock.settimeout(30)
        print('Awaiting guest',flush=True)
        raw,source=sock.accept()
        stack.enter_context(raw)
        if source[0]!=str(peer): raise PermissionError('Unexpected guest address')
        raw.settimeout(240)
        s=stack.enter_context(ctx.wrap_socket(raw,server_side=True))
        pipe=stack.enter_context(s.makefile('rwb'))
        def reply(data):
            pipe.write((json.dumps(data)+'\n').encode())
            pipe.flush()
        def bridge(link):
            seen={}
            while True:
                line=pipe.readline(16384)
                if not line: raise EOFError('Guest disconnected')
                kind,*args=json.loads(line)
                if kind=='done': return
                if kind=='frame':
                    lines,say,look=args
                    if say: remote.write(link.folder/'rill-say.txt',say[:120].encode())
                    if look:
                        name,gear=json.loads(look)
                        if isinstance(name,str) and isinstance(gear,dict):
                            remote.write(link.folder/'rill-look.json',json.dumps([name,gear]).encode())
                    for msg in lines: link.update(msg)
                elif kind!='ready': raise ValueError('Unsupported request')
                reply(remote.changes(link.folder,seen))
        test_pair.run(bridge)
        reply({})
        if guest and guest.wait(timeout=15): raise RuntimeError('Guest failed')
        print('Verified both clients, inventory and gil.')
if __name__=='__main__': run()
