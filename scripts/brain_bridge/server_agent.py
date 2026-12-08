#!/usr/bin/env python3
"""Offline Linux executor with supervised jobs and durable exit status (Python 3.6+)."""
import argparse, base64, datetime, hashlib, json, os, pathlib, signal, subprocess, tarfile, time, uuid

ENV_KEYS={"CUDA_VISIBLE_DEVICES","PYTHONPATH","PYTHONUNBUFFERED","OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","LD_LIBRARY_PATH","CIFAR100_ROOT","GPU_IDS","JITTOR_HOME","TORCH_HOME","HF_HOME","TRANSFORMERS_CACHE"}
ROOTS=("runners/","scripts/","tests/")
def fail(s): raise SystemExit(json.dumps({"ok":False,"error":s}))
def now(): return datetime.datetime.utcnow().replace(microsecond=0).isoformat()+"Z"
def alive(pid):
    if not isinstance(pid,int) or pid<=1: return False
    try: os.kill(pid,0); return True
    except ProcessLookupError: return False
    except PermissionError: return True
def job_active(meta):
    # A lost supervisor does not prove its child stopped; fail closed if either PID lives.
    return meta.get("status") in ("starting","running","supervisor_lost") and (
        alive(meta.get("supervisor_pid")) or alive(meta.get("pid"))
    )
def safe(root,rel):
    if not isinstance(rel,str) or not rel or rel.startswith(("/","\\")) or "\\" in rel: fail("invalid relative path")
    p=(root/rel).resolve()
    try: p.relative_to(root.resolve())
    except ValueError: fail("path escapes root")
    return p
def jd_for(state,jid):
    if not isinstance(jid,str) or len(jid)!=32 or any(c not in "0123456789abcdef" for c in jid): fail("invalid job id")
    return state/".brain_bridge"/"jobs"/jid
def emit(x): print(json.dumps(x,ensure_ascii=False))
def atomic_json(path,obj):
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(json.dumps(obj,indent=2,sort_keys=True),encoding="utf-8")
    os.replace(str(tmp),str(path))
def read_json(path):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except Exception: fail("invalid or unreadable job metadata")
def decode_payload(raw):
    try:
        obj=json.loads(raw)
        if isinstance(obj,dict): return obj
    except Exception: pass
    try:
        obj=json.loads(base64.b64decode(raw,validate=True).decode("utf-8"))
        if isinstance(obj,dict): return obj
    except Exception: pass
    fail("invalid JSON/base64 payload")

def supervise(repo,state,jid):
    jd=jd_for(state,jid); mf=jd/"job.json"; meta=read_json(mf)
    stop=[False]
    def on_term(signum,frame): stop[0]=True
    signal.signal(signal.SIGTERM,on_term); signal.signal(signal.SIGINT,on_term)
    payload=read_json(jd/"launch.json")
    meta.update({"supervisor_pid":os.getpid(),"status":"starting"})
    atomic_json(mf,meta)
    try:
        with open(jd/"combined.log","ab",buffering=0) as log:
            child=subprocess.Popen(payload["cmd"],cwd=str(repo),env=payload["env"],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
            meta=read_json(mf); meta.update({"pid":child.pid,"status":"running","child_started_at":now()}); atomic_json(mf,meta)
            deadline=time.time()+payload["timeout_seconds"]; reason=None
            while child.poll() is None:
                if stop[0]: reason="stopped"; break
                if time.time()>=deadline: reason="timeout"; break
                time.sleep(0.25)
            if reason:
                try: os.killpg(child.pid,signal.SIGTERM)
                except ProcessLookupError: pass
                grace=time.time()+10.0
                while child.poll() is None and time.time()<grace: time.sleep(0.2)
                if child.poll() is None:
                    try: os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                rc=child.wait()
            else: rc=child.wait()
        meta=read_json(mf)
        meta.update({"exit_code":int(rc),"finished_at":now(),"termination_reason":reason})
        meta["status"]="timeout" if reason=="timeout" else ("stopped" if reason=="stopped" else ("completed" if rc==0 else "failed"))
        atomic_json(mf,meta)
    except Exception as exc:
        meta=read_json(mf); meta.update({"status":"failed","exit_code":127,"finished_at":now(),"termination_reason":"supervisor_exception: "+str(exc)[:500]})
        atomic_json(mf,meta)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--repo",required=True); ap.add_argument("--state",required=True)
    ap.add_argument("op",choices=["health","submit","status","logs","stop","collect","sync_code","supervise"]); ap.add_argument("--payload",default="{}")
    a=ap.parse_args(); repo=pathlib.Path(a.repo).resolve(); state=pathlib.Path(a.state).resolve(); state.mkdir(parents=True,exist_ok=True); d=decode_payload(a.payload)
    if a.op=="supervise":
        jid=d.get("job_id")
        if not jid: fail("job_id required")
        supervise(repo,state,jid); return
    if a.op=="health":
        import platform,shutil
        git=subprocess.run(["git","-C",str(repo),"rev-parse","HEAD"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True).stdout.strip() if repo.is_dir() else None
        emit({"ok":True,"host":platform.node(),"platform":platform.platform(),"python":os.sys.executable,"repo":str(repo),"repo_exists":repo.is_dir(),"git":git,"nvidia_smi":shutil.which("nvidia-smi"),"disk_free_bytes":shutil.disk_usage(str(repo if repo.exists() else state)).free}); return
    if a.op=="sync_code":
        if set(d)!={"bundle_path","branch","commit"}: fail("sync_code schema mismatch")
        bundle=pathlib.Path(d["bundle_path"]).resolve(); branch=d["branch"]; commit=d["commit"]
        if bundle.parent!=state.parent.resolve() or not bundle.is_file(): fail("bundle must be in the bridge incoming directory")
        if not isinstance(branch,str) or not branch.startswith("refs/heads/") or any(x in branch for x in ("..","\\"," ")): fail("invalid branch ref")
        if not isinstance(commit,str) or len(commit)!=40 or any(c not in "0123456789abcdef" for c in commit): fail("invalid commit SHA")
        jobs=state/".brain_bridge"/"jobs"
        if jobs.exists():
            for mf in jobs.glob("*/job.json"):
                m=read_json(mf)
                if job_active(m): fail("refusing sync while a GPU job is active or has an unverified live child")
        dirty=subprocess.run(["git","-C",str(repo),"status","--porcelain"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True)
        if dirty.returncode or dirty.stdout.strip(): fail("canonical checkout is not clean; refusing reset")
        fetched=subprocess.run(["git","-C",str(repo),"fetch",str(bundle),branch],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True)
        if fetched.returncode: fail("bundle fetch failed: "+fetched.stderr[-1000:])
        got=subprocess.run(["git","-C",str(repo),"rev-parse","FETCH_HEAD"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True)
        if got.returncode or got.stdout.strip()!=commit: fail("bundle commit SHA mismatch")
        reset=subprocess.run(["git","-C",str(repo),"reset","--hard",commit],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True)
        if reset.returncode: fail("git reset failed: "+reset.stderr[-1000:])
        actual=subprocess.run(["git","-C",str(repo),"rev-parse","HEAD"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,universal_newlines=True).stdout.strip()
        if actual!=commit: fail("post-reset HEAD mismatch")
        emit({"ok":True,"synced":True,"head":actual,"branch":branch}); return
    if a.op=="submit":
        if set(d)!={"script","args","python","env","timeout_seconds"}: fail("submit schema mismatch")
        script=d["script"]
        if not isinstance(script,str) or not script.startswith(ROOTS) or not script.endswith((".py",".sh")): fail("script path rejected")
        path=safe(repo,script); allowed=False
        for root in ROOTS:
            try: path.relative_to((repo/root).resolve()); allowed=True; break
            except ValueError: pass
        if not allowed or not path.is_file(): fail("script not found or outside allowed script roots")
        args=d["args"]; env_add=d["env"]; py=d["python"]; timeout=d["timeout_seconds"]
        if not isinstance(args,list) or len(args)>100 or any(not isinstance(x,str) or chr(0) in x for x in args): fail("invalid argv")
        if not isinstance(env_add,dict) or set(env_add)-ENV_KEYS or any(not isinstance(v,str) or chr(0) in v for v in env_add.values()): fail("environment rejected")
        if not isinstance(py,str) or not py or chr(0) in py: fail("python executable rejected")
        if not isinstance(timeout,int) or isinstance(timeout,bool) or not 1<=timeout<=432000: fail("timeout rejected")
        jobs=state/".brain_bridge"/"jobs"; jobs.mkdir(parents=True,exist_ok=True)
        for old in jobs.iterdir():
            mf=old/"job.json"
            if not old.is_dir() or not mf.is_file(): continue
            m=read_json(mf)
            if job_active(m): fail("another GPU job is active or has an unverified live child: "+str(m.get("job_id")))
        jid=uuid.uuid4().hex; jd=jd_for(state,jid); jd.mkdir(parents=True)
        cmd=(["bash",str(path)] if path.suffix==".sh" else [py,"-u",str(path)])+args
        env={k:v for k,v in os.environ.items() if not any(x in k.upper() for x in ("TOKEN","SECRET","PASSWORD","CREDENTIAL","API_KEY","PRIVATE_KEY"))}
        inherited=env.get("LD_LIBRARY_PATH",""); env.update(env_add)
        if "LD_LIBRARY_PATH" in env_add:
            prefix=env_add["LD_LIBRARY_PATH"]; env["LD_LIBRARY_PATH"]=prefix+(os.pathsep+inherited if inherited else "")
        env.setdefault("PYTHONUNBUFFERED","1")
        atomic_json(jd/"launch.json",{"cmd":cmd,"env":env,"timeout_seconds":timeout})
        meta={"job_id":jid,"pid":None,"supervisor_pid":None,"script":script,"args":args,"started_at":now(),"timeout_seconds":timeout,"status":"starting","command_sha256":hashlib.sha256(json.dumps(cmd,separators=(",",":")).encode()).hexdigest()}
        atomic_json(jd/"job.json",meta)
        sup_log=open(jd/"supervisor.log","ab",buffering=0)
        scmd=[os.sys.executable,str(pathlib.Path(__file__).resolve()),"--repo",str(repo),"--state",str(state),"supervise","--payload",base64.b64encode(json.dumps({"job_id":jid}).encode()).decode()]
        sup=subprocess.Popen(scmd,cwd=str(repo),stdin=subprocess.DEVNULL,stdout=sup_log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
        sup_log.close()
        deadline=time.time()+5
        while time.time()<deadline:
            m=read_json(jd/"job.json")
            if m.get("supervisor_pid")==sup.pid: break
            if not alive(sup.pid): fail("supervisor failed to initialize; inspect supervisor.log")
            time.sleep(0.05)
        else: fail("supervisor initialization timed out")
        emit({"ok":True,"job_id":jid,"supervisor_pid":sup.pid,"status":m.get("status")}); return
    jid=d.get("job_id"); jd=jd_for(state,jid); mf=jd/"job.json"
    if not mf.is_file(): fail("job not found")
    meta=read_json(mf)
    if a.op=="status":
        if meta.get("status") in ("starting","running") and not alive(meta.get("supervisor_pid")):
            meta.update({"status":"supervisor_lost","finished_at":now(),"termination_reason":"supervisor process disappeared; exit code unavailable"}); atomic_json(mf,meta)
        emit({"ok":True,**meta})
    elif a.op=="logs":
        n=d.get("lines",200)
        if not isinstance(n,int) or isinstance(n,bool) or not 1<=n<=2000: fail("lines must be 1..2000")
        with open(jd/"combined.log","r",encoding="utf-8",errors="replace") as f: lines=f.read().splitlines()
        emit({"ok":True,"job_id":jid,"lines":lines[-n:]})
    elif a.op=="stop":
        if meta.get("status") not in ("starting","running"): emit({"ok":True,"job_id":jid,"status":meta.get("status"),"already_terminal":True}); return
        spid=meta.get("supervisor_pid")
        if not alive(spid): fail("supervisor is not alive; refusing to signal an unverified process")
        os.kill(spid,signal.SIGTERM); emit({"ok":True,"job_id":jid,"status":"stop_requested"})
    elif a.op=="collect":
        files=d.get("files",[])
        if not isinstance(files,list) or not 1<=len(files)<=50: fail("files must contain 1..50 paths")
        out=jd/"collected.tar.gz"
        with tarfile.open(str(out),"w:gz") as tar:
            for rel in files:
                p=safe(repo,rel)
                if not p.is_file(): fail("file not found: "+rel)
                tar.add(str(p),arcname=rel,recursive=False)
        emit({"ok":True,"job_id":jid,"archive":str(out)})
if __name__=="__main__": main()
