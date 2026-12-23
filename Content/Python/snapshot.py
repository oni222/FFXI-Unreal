import math
from pathlib import Path
import time


def parse(raw):
    lines = raw.decode("ascii").splitlines()
    if len(lines)<2 or not raw.endswith(b"\n"):
        raise ValueError("incomplete snapshot")
    version, zone = lines[0].split("\t")
    if version != "RILL1" or lines[-1] != "END\t"+str(len(lines)-2):
        raise ValueError("invalid snapshot")
    players = {}
    for row in lines[1:-1]:
        key,x,y,z,r,hp,mp,tp,hpp,mpp = row.split("\t")
        key = int(key)
        coords = float(x)*100,float(z)*100,-float(y)*100
        stats = tuple(map(int,(r,hp,mp,tp,hpp,mpp)))
        if (not all(math.isfinite(v) and abs(v)<1e8 for v in coords)
            or key in players or min(stats)<0 or max(stats[-2:])>100 or stats[0]>255):
            raise ValueError("invalid player")
        players[key] = coords + stats
    return int(zone), players


def read(path):
    path = Path(path)
    if time.time()-path.stat().st_mtime > 15:
        return None, {}
    with path.open("rb") as f:
        return parse(f.read(1024*1024))
