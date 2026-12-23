import argparse, json, os, re, subprocess, sys, time
from pathlib import Path
from prepare import ROOT, files, prepare_jobs

def signature(src):
    return [(p.relative_to(src).as_posix(),p.stat().st_size,p.stat().st_mtime_ns) for p in files(src)]

def process(sources,work,editor):
    jobs=[]
    queued=set()
    failed=False
    for src in sources:
        try:
            before=signature(src)
            batch=list(prepare_jobs(src))
            if before!=signature(src): raise ValueError("Input changed, retry after copying finishes")
            for job in batch:
                if job["key"] in queued: continue
                report=work/(job["key"]+".json")
                dest=ROOT/"Content"/job["dest"][6:]
                if dest.exists() and any(dest.rglob("*.uasset")):
                    if report.exists():
                        result=json.loads(report.read_text())
                        if not result["issues"] and result.get("assets") and all((ROOT/"Content"/(r["asset"].split(".")[0][6:]+".uasset")).exists() for r in result["assets"]):
                            print("Already imported:",job["dest"])
                            continue
                    raise ValueError("Destination already has partial or unverified assets. Inspect before retrying: "+str(dest))
                if report.exists(): report.unlink()
                print("Prepared",src.name,job.get("source",job["textures"]),flush=True)
                queued.add(job["key"])
                jobs.append(job)
        except Exception as e:
            failed=True
            print("ERROR",src.name,e,flush=True)
    if jobs:
        (work/"jobs.json").write_text(json.dumps(jobs))
        log=work/"Unreal.log"
        print("Running Unreal. Log:",log,flush=True)
        with log.open("wb") as f:
            result=subprocess.run([editor,str(ROOT/"Rill.uproject"),"-run=pythonscript","-script="+str(ROOT/"Tools/Import/ingest.py"),"-unattended","-nullrhi","-nosound","-nop4","-stdout","-FullStdOutLogOutput"],env=dict(os.environ,RILL_IMPORT_WORK=str(work)),stdout=f,stderr=subprocess.STDOUT)
        if result.returncode:
            print("Unreal returned",result.returncode,"Inspect",log)
            failed=True
        for job in jobs:
            report=work/(job["key"]+".json")
            issues=json.loads(report.read_text())["issues"] if report.exists() else ["No Unreal report"]
            if issues: failed=True
            print("REVIEW" if issues else "IMPORTED",job["dest"],*issues,sep="\n  ",flush=True)
    return failed

def main():
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument("editor")
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--input",type=Path,default=ROOT/"Exports")
    args=parser.parse_args()
    work=ROOT/"Saved/ImportReports"
    work.mkdir(parents=True,exist_ok=True)
    lock=(work/"lock").open("a+b")
    try:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:
        print("An importer is already running or the import lock is unavailable.")
        return 1
    print("Watching" if args.watch else "Reading",args.input,flush=True)
    previous={}
    skipped=0
    while True:
        try:
            folders=[p for p in args.input.iterdir() if p.is_dir() and not p.name.startswith(".")]
            # Avoid recursively polling installed game data and user settings.
            if (args.input/"ROM").is_dir() and (args.input/"SYS").is_dir():
                ignored=[p for p in folders if re.fullmatch(r"ROM\d*|sound\d*|mov|SYS|TEMP|Tools(?:EU|US)?|USER",p.name,re.I)]
                folders=[p for p in folders if p not in ignored]
                if len(ignored)!=skipped:
                    print(f"Skipping {len(ignored)} game folders. Raw DAT files cannot be imported. Add a separate folder containing one FBX, GLB or OBJ with its textures.",flush=True)
                skipped=len(ignored)
            current={p:signature(p) for p in folders}
            changed=[p for p in folders if current[p] and previous.get(p)!=current[p]]
            if args.watch and changed:
                time.sleep(5)
                changed=[p for p in changed if current[p]==signature(p)]
            if changed:
                failed=process(changed,work,args.editor)
                for p in changed: previous[p]=current[p]
            else:
                failed=False
            if not args.watch:
                if not changed: print("No export folders. Place one model per subfolder under Exports.")
                return int(failed)
            previous={k:v for k,v in previous.items() if k in current}
        except OSError as e:
            if not args.watch: raise
            print(e)
        time.sleep(3)

if __name__=="__main__":
    try: sys.exit(main())
    except KeyboardInterrupt: pass
