"""Check the client projection of all arrival gates in AirSkyBoat's SQL export.

Runs offline using the committed DAT origins and optionally the installed page
index. Pixel bounds do not establish that a location matches a drawn landmark.
"""
import argparse
from collections import Counter
import os
from pathlib import Path
import sys
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]


def gates(path):
    prefix='INSERT INTO `zonelines` VALUES ('
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.startswith(prefix): continue
        _,source,zone,x,altitude,y,_=line[len(prefix):].removesuffix(');').split(',')
        # Server Y runs downward. The game projects Unreal centimetres.
        yield int(source),int(zone),float(x)*100,float(y)*100,-float(altitude)*100


def main():
    default=Path(os.environ['LOCALAPPDATA'])/'RillASB/server/sql/zonelines.sql' if 'LOCALAPPDATA' in os.environ else None
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sql',type=Path,nargs='?',default=default,help='Path to zonelines.sql')
    args=parser.parse_args()
    if not args.sql or not args.sql.is_file(): parser.error('Supply the path to the server zonelines.sql file.')
    sys.path.insert(0,str(ROOT/'Content/Python'))
    with patch.dict(sys.modules,{'unreal':Mock()}):
        import client_navigation as nav
    result=Counter()
    for source,zone,x,y,z in gates(args.sql):
        if zone not in nav.names:
            result['uncatalogued']+=1
            continue
        layout=nav.LAYOUT.get(zone,())
        floor=nav.map_floor(zone,x,y,z)
        if floor>=len(layout) or layout[floor] not in nav.ORIGINS:
            result['unpositioned']+=1
            continue
        px,py=nav.project(zone,x,y,z)
        if nav.on_chart(zone,y,px,py):
            result['inside']+=1
            continue
        # The north approach from Ru'Aun lies beyond the Shimmering Circle.
        kind='unmapped approach' if (source,zone)==(130,251) and y>=20000 else 'unexpected'
        result[kind]+=1
        print(f'{source} -> {zone} page {layout[floor]} ({px:.1f}, {py:.1f}) {kind}')
    print(f"{result['inside']} inside map bounds, {result['unmapped approach']} known off-chart, "
          f"{result['unexpected']} unexpected, {result['unpositioned']} without positioned pages, "
          f"{result['uncatalogued']} outside the zone catalog")
    return int(bool(result['unexpected']) or not result['inside'])


if __name__=='__main__': raise SystemExit(main())
