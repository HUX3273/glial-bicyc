#!/usr/bin/env python3
"""R371 authorized 200ep x seeds 0/1/2, P0/P3, exact candidate HEAD 91e770d4."""
import glob, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r371")
OUT=os.path.join(BASE,"r371_runs"); LOG=os.path.join(OUT,"logs")
os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER=os.path.join(REPO,"fsccl74","run_h6_reset.py")
JOBS=[(f"R371_SGCP200_{p}_s{s}",p,s,1 if p=="P0" else 2)
      for s in (0,1,2) for p in ("P0","P3")]

def run_one(item):
    tag,proto,seed,gpu=item
    run_root=os.path.join(BASE,"runs",tag)
    log=os.path.join(LOG,"run_"+tag+".log")
    cmd=[PY,RUNNER,"--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC-C003-SGCP",
         "--margin-arm","off","--nepochs","200","--seed",str(seed),"--protocol",proto,
         "--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
    env=dict(os.environ); env.update({
        "LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
        "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1"})
    t0=time.time()
    with open(log,"w") as lf:
        p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
        print(f"[R371-200] START {tag} gpu={gpu} seed={seed} pid={p.pid}",flush=True)
        rc=p.wait()
    dirs=sorted(glob.glob(os.path.join(run_root,f"H6-RESET_s{seed}_*")))
    rec={"tag":tag,"protocol":proto,"budget_ep":200,"seed":seed,"gpu":gpu,"pid":p.pid,
         "rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,
         "run_dir":dirs[0] if dirs else None,"log":log,
         "candidate_head":"91e770d405b23bce40eca71f30a82d5a5b7e99e3"}
    json.dump(rec,open(os.path.join(OUT,"manifest_200ep_"+tag+".json"),"w"),indent=1,sort_keys=True)
    print(f"[R371-200] END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
    return rec

def main():
    with ThreadPoolExecutor(max_workers=2) as ex:
        res=list(ex.map(run_one,JOBS))
    json.dump(res,open(os.path.join(OUT,"manifest_200ep.json"),"w"),indent=1,sort_keys=True)
    print(json.dumps({"n_ok":sum(r["rc"]==0 for r in res),"n_failed":sum(r["rc"]!=0 for r in res)},indent=1),flush=True)

if __name__=="__main__": main()
