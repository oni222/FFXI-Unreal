"""Exercise the loopback server with a disposable account and the Hume input test."""
import secrets, sys, time
from play import auth,character,roster,sql,play,Link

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
            character(account,initial+"test"+''.join(secrets.choice('abcdefghijklmnopqrstuvwxyz') for _ in range(6)))
        choices=roster(account)
        assert len(choices)==2
        char=max(choices)
        print("Selected second Hume",flush=True)
        assert char not in roster(account+1)
        if len(sys.argv)>2:
            states=play(sys.argv[1],sys.argv[2],account,char,True)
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
