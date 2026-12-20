#!/usr/bin/env python3
"""R362 Stage 1: 10ep seed0 P0/P3 QMC-GC-C003-SBGCP screen."""
import glob, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r372")
OUT=os.path.join(BASE,"r372_runs"); LOG=os.path.join(OUT,"logs")
os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER=os.path.join(REPO,"fsccl74","run_h6_reset.py")
JOBS=[("R372_SBGCP10_P0_s0","P0",0),("R372_SBGCP10_P3_s0","P3",3)]

def run_one(item):
    tag,proto,gpu=item
    run_root=os.path.join(BASE,"runs",tag)
    log=os.path.join(LOG,"run_"+tag+".log")
    cmd=[PY,RUNNER,"--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC-C003-SBGCP",
         "--margin-arm","off","--nepochs","10","--seed","0","--protocol",proto,
         "--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
    env=dict(os.environ); env.update({
        "LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
        "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1"})
    t0=time.time()
    with open(log,"w") as lf:
        p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
        print(f"[r362] START {tag} gpu={gpu} pid={p.pid}",flush=True)
        rc=p.wait()
    dirs=sorted(glob.glob(os.path.join(run_root,"H6-RESET_s0_*")))
    rec={"tag":tag,"protocol":proto,"budget_ep":10,"seed":0,"gpu":gpu,"pid":p.pid,
         "rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,"run_dir":dirs[0] if dirs else None,"log":log}
    json.dump(rec,open(os.path.join(OUT,"manifest_stage1_"+tag+".json"),"w"),indent=1,sort_keys=True)
    print(f"[r362] END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
    return rec

def main():
    with ThreadPoolExecutor(max_workers=2) as ex:
        res=list(ex.map(run_one,JOBS))
    json.dump(res,open(os.path.join(OUT,"manifest_stage1.json"),"w"),indent=1,sort_keys=True)
    print(json.dumps({"n_ok":sum(r["rc"]==0 for r in res),"n_failed":sum(r["rc"]!=0 for r in res)},indent=1),flush=True)

if __name__=="__main__": main()
