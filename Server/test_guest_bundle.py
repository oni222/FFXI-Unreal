"""Check that the test guest can start without files from the host checkout."""
from pathlib import Path
from zipfile import ZipFile
import json,sys

def verify(path):
    with ZipFile(path) as bundle:
        names=set(bundle.namelist())
        expected={'Rill.uproject','Test-Guest.sh','Test-Guest.cmd','Content/Python/init_unreal.py',
                  'Content/Sandy/SouthernSanDoria.umap','Plugins/RillLogin/Binaries/Win64/UnrealEditor-RillLogin.dll',
                  'Plugins/RillLogin/Source/RillLogin/ClientWidgets.inl','Plugins/RillLogin/Source/RillLogin/RillLogin.Build.cs',
                  'Plugins/RillLogin/Source/RillLogin/RillLandscapeMesh.h',
                  'Server/lan_guest.py','Server/remote.py','Server/test_pair.py',
                  'Prepare-World.ps1','Tools/zones.py','Tools/map_pages.py','Tools/ability_help.py','Tools/ability_icons.py',
                  'Tools/export_item_help.py','Tools/export_icons.py','Content/Python/item_help.py',
                  'Content/Python/terrain.py','Content/Python/map_origins.json','Content/Python/menu_input.py'}
        expected.update('Tools/'+n+'.json' for n in ['NPC230','HumeFrames','TravelNPCs','HumeWardrobe','Population'])
        assert not expected-names,sorted(expected-names)
        assert len(names)==len(bundle.namelist())
        script=bundle.read('Test-Guest.sh')
        assert script.startswith(b'#!/usr/bin/env bash\n') and b'\r' not in script
        assert not any(n.startswith(('Saved/','../','/')) or '..' in Path(n).parts or
                       n.lower().endswith(('.key','.pem','.pfx','.env','.sql')) for n in names)
        assert b'securitytoken' not in bundle.read('Config/DefaultEngine.ini').lower()
        if 'pair.json' in names:
            host,cert=json.loads(bundle.read('pair.json'))
            assert cert.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE KEY' not in cert
        for n in names:
            if n.endswith('.py'): compile(bundle.read(n),n,'exec')
        assert bundle.testzip() is None
        print(f'Guest archive passed ({len(names)} files).')

if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'Saved/RillGuest.zip')
