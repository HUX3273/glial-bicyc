#!/usr/bin/env python3
"""R359: four authorized 30ep seed0 runs with boundary state capture."""
import glob, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r359")
OUT=os.path.join(BASE,"r359_runs"); LOG=os.path.join(OUT,"logs")
os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER=os.path.join(REPO,"fsccl74","run_h6_reset.py")
JOBS=[("D-P0-ON","P0",True,1),("D-P0-OFF","P0",False,2),
      ("D-P3-ON","P3",True,3),("D-P3-OFF","P3",False,4)]

def run_one(item):
    tag,proto,on,gpu=item
    state=os.path.join(OUT,tag,"state"); os.makedirs(state,exist_ok=True)
    run_root=os.path.join(BASE,"runs","R359_"+tag)
    log=os.path.join(LOG,"run_"+tag+".log")
    cmd=[PY,RUNNER,"--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC",
         "--margin-arm","off","--nepochs","30","--seed","0","--protocol",proto,
         "--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
    cmd += (["--a-support-probes","on","--asp-geometry","mahalanobis"] if on else ["--a-support-probes","off"])
    env=dict(os.environ); env.update({
        "LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
        "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1",
        "GLIA_R359_STATE_DIR":state})
    t0=time.time()
    with open(log,"w") as lf:
        p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
        print(f"[r359] START {tag} gpu={gpu} pid={p.pid}",flush=True)
        rc=p.wait()
    dirs=sorted(glob.glob(os.path.join(run_root,"H6-RESET_s0_*")))
    rec={"tag":tag,"protocol":proto,"rapg":"ON" if on else "OFF","budget_ep":30,"seed":0,
         "gpu":gpu,"pid":p.pid,"rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,
         "run_dir":dirs[0] if dirs else None,"state_dir":state,"log":log}
    json.dump(rec,open(os.path.join(OUT,"manifest_"+tag+".json"),"w"),indent=1,sort_keys=True)
    print(f"[r359] END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
    return rec

def main():
    with ThreadPoolExecutor(max_workers=4) as ex:
        results=list(ex.map(run_one,JOBS))
    json.dump(results,open(os.path.join(OUT,"manifest_all.json"),"w"),indent=1,sort_keys=True)
    print(json.dumps({"n_ok":sum(r["rc"]==0 for r in results),"n_failed":sum(r["rc"]!=0 for r in results)},indent=1),flush=True)

if __name__=="__main__": main()
