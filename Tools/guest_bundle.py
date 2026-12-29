"""Create a client-only zip from tracked game files, excluding machine configuration."""
from pathlib import Path
import subprocess, zipfile

root=Path(__file__).resolve().parents[1]
target=root/'Saved/RillGuest.zip'
files=subprocess.check_output(['git','ls-files','-z','Content','Plugins/RillLogin','Config','Rill.uproject','Engine.ps1','Play-Remote.ps1','Server/desktop.py','Server/play.py','Server/local.py','Server/remote.py'],cwd=root)
with zipfile.ZipFile(target,'w',allowZip64=True) as bundle:
    for name in files.decode().split('\0'):
        if not name: continue
        src=root/name
        if name=='Config/DefaultEngine.ini':
            bundle.writestr(name,'\n'.join(line for line in src.read_text(encoding='utf-8-sig').splitlines()
                if not line.strip().lower().startswith('securitytoken'))+'\n')
        elif src.suffix.lower() in {'.uasset','.umap','.ubulk','.uexp','.py','.json','.uproject','.ps1','.uplugin','.modules','.uclasses','.dll','.png','.ini'}:
            bundle.write(src,name)
print(target,target.stat().st_size)
