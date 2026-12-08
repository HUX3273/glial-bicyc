#!/usr/bin/env python3
"""Offline Linux executor for the Windows LAN bridge; compatible with Python 3.6+."""
import argparse, base64, datetime, json, os, pathlib, signal, subprocess, tarfile, uuid, time
ENV_KEYS={"CUDA_VISIBLE_DEVICES","PYTHONPATH","PYTHONUNBUFFERED","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","LD_LIBRARY_PATH","CIFAR100_ROOT","GPU_IDS","JITTOR_HOME","TORCH_HOME","HF_HOME","TRANSFORMERS_CACHE"}
ROOTS=("runners/","scripts/","tests/")
def fail(s): raise SystemExit(json.dumps({"ok":False,"error":s}))
def safe(root,rel):
    if not isinstance(rel,str) or not rel or rel.startswith(("/","\\")) or "\\" in rel: fail("invalid relative path")
    p=(root/rel).resolve()
    try:p.relative_to(root.resolve())
    except ValueError:fail("path escapes root")
    return p
def jd_for(state,jid):
    if not isinstance(jid,str) or len(jid)!=32 or any(c not in "0123456789abcdef" for c in jid):fail("invalid job id")
    return state/".brain_bridge"/"jobs"/jid
def emit(x):print(json.dumps(x,ensure_ascii=False))
def decode_payload(raw):
    try:
        obj=json.loads(raw)
        if isinstance(obj,dict):return obj
    except Exception:pass
    try:
        obj=json.loads(base64.b64decode(raw,validate=True).decode("utf-8"))
        if isinstance(obj,dict):return obj
    except Exception:pass
    fail("invalid JSON/base64 payload")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--repo",required=True);ap.add_argument("--state",required=True)
    ap.add_argument("op",choices=["health","submit","status","logs","stop","collect"]);ap.add_argument("--payload",default="{}");a=ap.parse_args()
    repo=pathlib.Path(a.repo).resolve();state=pathlib.Path(a.state).resolve();state.mkdir(parents=True,exist_ok=True)
    d=decode_payload(a.payload)
    if a.op=="health":
        import platform,shutil
        git=subprocess.run(["git","-C",str(repo),"rev-parse","HEAD"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True).stdout.strip() if repo.is_dir() else None
        emit({"ok":True,"host":platform.node(),"platform":platform.platform(),"python":os.sys.executable,"repo":str(repo),"repo_exists":repo.is_dir(),"git":git,"nvidia_smi":shutil.which("nvidia-smi"),"disk_free_bytes":shutil.disk_usage(str(repo if repo.exists() else state)).free});return
    if a.op=="submit":
        if set(d)!={"script","args","python","env","timeout_seconds"}:fail("submit schema mismatch")
        script=d["script"]
        if not isinstance(script,str) or not script.startswith(ROOTS) or not script.endswith((".py",".sh")):fail("script path rejected")
        path=safe(repo,script)
        allowed=False
        for root in ROOTS:
            try:path.relative_to((repo/root).resolve());allowed=True;break
            except ValueError:pass
        if not allowed:fail("script resolves outside allowed script roots")
        if not path.is_file():fail("script not found")
        args=d["args"];env_add=d["env"];py=d["python"];timeout=d["timeout_seconds"]
        if not isinstance(args,list) or len(args)>100 or any(not isinstance(x,str) or chr(0) in x for x in args):fail("invalid argv")
        if not isinstance(env_add,dict) or set(env_add)-ENV_KEYS or any(not isinstance(v,str) for v in env_add.values()):fail("environment rejected")
        if not isinstance(py,str) or not py or chr(0) in py:fail("python executable rejected")
        if not isinstance(timeout,int) or isinstance(timeout,bool) or not 1<=timeout<=432000:fail("timeout rejected")
        jid=uuid.uuid4().hex;jd=jd_for(state,jid);jd.mkdir(parents=True)
        log=open(jd/"combined.log","ab",buffering=0)
        cmd=(["bash",str(path)] if path.suffix==".sh" else [py,"-u",str(path)])+args
        env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ("TOKEN","SECRET","PASSWORD","CREDENTIAL","API_KEY","PRIVATE_KEY"))}
        inherited_ld = env.get("LD_LIBRARY_PATH", "")
        env.update(env_add)
        if "LD_LIBRARY_PATH" in env_add:
            prefix = env_add["LD_LIBRARY_PATH"]
            env["LD_LIBRARY_PATH"] = prefix + (os.pathsep + inherited_ld if inherited_ld else "")
        env.setdefault("PYTHONUNBUFFERED","1")
        p=subprocess.Popen(cmd,cwd=str(repo),env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        meta={"job_id":jid,"pid":p.pid,"script":script,"args":args,"started_at":datetime.datetime.utcnow().isoformat()+"Z","timeout_seconds":timeout,"deadline_epoch":time.time()+timeout,"status":"running"}
        (jd/"job.json").write_text(json.dumps(meta,indent=2),encoding="utf-8");emit({"ok":True,"job_id":jid,"pid":p.pid,"status":"running"});return
    jid=d.get("job_id");jd=jd_for(state,jid);mf=jd/"job.json"
    if not mf.is_file():fail("job not found")
    meta=json.loads(mf.read_text(encoding="utf-8"))
    if a.op=="status":
        try:os.kill(meta["pid"],0);alive=True
        except ProcessLookupError:alive=False
        except PermissionError:alive=True
        if alive and time.time()>meta["deadline_epoch"]:
            try:os.killpg(meta["pid"],signal.SIGTERM)
            except ProcessLookupError:pass
            meta["status"]="timeout"
        elif not alive and meta["status"]=="running":meta["status"]="finished_unknown_exit"
        meta["checked_at"]=datetime.datetime.utcnow().isoformat()+"Z";mf.write_text(json.dumps(meta,indent=2),encoding="utf-8");emit({"ok":True,**meta})
    elif a.op=="logs":
        n=int(d.get("lines",200))
        if not 1<=n<=2000:fail("lines must be 1..2000")
        with open(jd/"combined.log","r",encoding="utf-8",errors="replace") as f:lines=f.read().splitlines()
        emit({"ok":True,"job_id":jid,"lines":lines[-n:]})
    elif a.op=="stop":
        try:os.killpg(meta["pid"],signal.SIGTERM);meta["status"]="stopping"
        except ProcessLookupError:meta["status"]="not_running"
        mf.write_text(json.dumps(meta,indent=2),encoding="utf-8");emit({"ok":True,"job_id":jid,"status":meta["status"]})
    elif a.op=="collect":
        files=d.get("files",[])
        if not isinstance(files,list) or not 1<=len(files)<=50:fail("files must contain 1..50 paths")
        out=jd/"collected.tar.gz"
        with tarfile.open(str(out),"w:gz") as tar:
            for rel in files:
                p=safe(repo,rel)
                if not p.is_file():fail("file not found: "+rel)
                tar.add(str(p),arcname=rel,recursive=False)
        emit({"ok":True,"job_id":jid,"archive":str(out)})
if __name__=="__main__":main()
