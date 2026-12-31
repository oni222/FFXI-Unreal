"""Audit last saved population snapshots against installed character packages.

Run with the project's Python on the local training server after at least one
login. No live clients or Unreal processes are necessary. The NPC appearance
classification uses a read-only query against the host's local NPC catalog.
"""
from collections import Counter
from pathlib import Path
import json
import sys
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
PACKAGE_TAG=bytes.fromhex('c1832a9e')


def valid_package(model,suffix,kind):
    path=ROOT/'Content/Residents'/model/(model+suffix+'.uasset')
    try:
        data=path.read_bytes()
    except OSError:
        return False
    return (data.startswith(PACKAGE_TAG) and data.endswith(PACKAGE_TAG)
            and kind in data and path.stem.encode() in data)


def main():
    sys.path[:0]=[str(ROOT/'Server'),str(ROOT/'Content/Python')]
    import play
    server=play.server
    catalog=json.loads((server/'rill-residents.json').read_text())
    if not {'npcs','fixed_npcs','outfits'} <= catalog.keys():
        raise RuntimeError('Log in once to refresh the local population catalog.')
    npc_types={int(i):('fixed' if look.startswith('0000') else 'equipped')
               for i,look in (line.split() for line in play.sql('SELECT npcid,HEX(look) FROM npc_list').splitlines())}

    # Run the client's real ID, appearance, and equipped-model collision rules.
    # Replace only UI initialization, unrelated to model resolution.
    with patch.dict(sys.modules,{name:Mock() for name in ('unreal','city_talk','character_menu','wardrobe')}):
        import city_live, npc_preview
        city_live.u.Paths.convert_relative_path_to_full.return_value=str(ROOT)
        path=server/'rill-npcs.tsv'
        with patch.object(city_live,'local_mob_models',return_value=[]):
            base=city_live.City(path)
        city=city_live.City(path)

    models=set(base.models.values())|set(base.fixed.values())
    groups={'existing':models}
    for manifest in sorted((ROOT/'Saved/NPC230').glob('Zone[0-9]*.json')):
        groups[manifest.stem]={'N'+ident for ident in json.loads(manifest.read_text())}
    all_models=set.union(*groups.values())
    bad_mesh=sorted(m for m in all_models if not valid_package(m,'',b'SkeletalMesh'))
    bad_idle=sorted(m for m in all_models if not valid_package(m,'_idl0',b'AnimSequence'))
    ready=all_models.difference(bad_mesh,bad_idle)
    report={
        'scope':'Saved frames, ignoring their age and the camera radius. Matching packages have Unreal headers, trailers, names and class markers. Runtime rendering is not checked.',
        'packages':{group:{'models':len(ids),'valid':len(ids&ready)} for group,ids in groups.items()},
        'distinct_models':len(all_models),'valid_models':len(ready),
        'invalid_mesh':bad_mesh,'invalid_idle':bad_idle,
        'missing_snapshots':[], 'zones':{}
    }

    totals={'npc':Counter(),'mob':Counter()}
    used={'npc':set(),'mob':set()}
    zones=json.loads((ROOT/'Content/Python/zones.json').read_text())
    for zone in sorted(map(int,zones)):
        zone_result={'name':zones[str(zone)]['name']}
        for kind in totals:
            if kind=='mob' and zone==230: continue  # The client uses only NPCs here.
            file=server/('rill-npcs.tsv' if zone==230 else f'rill-{kind}s-{zone}.tsv')
            if not file.is_file():
                report['missing_snapshots'].append(file.name)
                continue
            # Ignore expiry for offline analysis. Keep all in-game feed validation,
            # filtering and deduplication, including status and coordinates.
            with patch.object(npc_preview,'time',Mock(time=lambda:0)):
                rows=(city_live.read if kind=='npc' else city_live.read_mobs)(file,zone)
            counts=Counter(rows=len(rows),matched=0,existing=0,fixed=0,fixed_matched=0,
                           equipped=0,equipped_matched=0)
            for ident,row in rows.items():
                if kind=='npc':
                    model=city.models.get(ident)
                    before=base.models.get(ident)
                    appearance=npc_types.get(ident,'unknown')
                else:
                    model=city.mob_model(ident,row[3])
                    before=base.mob_model(ident,row[3])
                    appearance='equipped' if (ident,row[3]) in city.mob_outfits else 'fixed'
                counts[appearance]+=1
                if before in ready: counts['existing']+=1
                if model in ready:
                    counts['matched']+=1
                    counts[appearance+'_matched']+=1
                    used[kind].add(model)
            totals[kind].update(counts)
            zone_result[kind]=dict(counts)
        report['zones'][zone]=zone_result
    for kind,counts in totals.items():
        counts['zones_with_matches']=sum(row.get(kind,{}).get('matched',0)>0 for row in report['zones'].values())
        counts['distinct_models_used']=len(used[kind])
    report['totals']=totals
    target=ROOT/'Saved/PopulationReport.json'
    target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in report.items() if k!='zones'},indent=2))
    print('Zone 35',report['zones'].get(35))
    print(target)
    if bad_mesh or bad_idle: raise SystemExit(1)


if __name__=='__main__': main()
