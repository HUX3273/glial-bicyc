#!/usr/bin/env python3
"""R374 Stage 2: 3 arms x P0/P3 x seeds 0/1/2, 30ep. 6 GPUs, no baseline rerun."""
import glob, json, os, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r374")
OUT=os.path.join(BASE,"r374_runs"); LOG=os.path.join(OUT,"logs"); os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER=os.path.join(REPO,"fsccl74","run_h6_reset.py")
VARIANTS={"A":"QMC-GC-C003-APG","B":"QMC-GC-C003-C019","C":"QMC-GC-C003-SGCP"}
JOBS=[]
for i,(arm,proto,seed) in enumerate([(a,p,s) for a in "ABC" for p in ("P0","P3") for s in (0,1,2)]):
    JOBS.append((f"R374_30ep_{arm}_{proto}_s{seed}",arm,proto,seed,i%6))
def run_one(item):
    tag,arm,proto,seed,gpu=item
    run_root=os.path.join(BASE,"runs",tag); log=os.path.join(LOG,"run_"+tag+".log")
    cmd=[PY,RUNNER,"--arm","H6-RESET","--lossnorm","off","--h6-variant",VARIANTS[arm],
         "--margin-arm","off","--nepochs","30","--seed",str(seed),"--protocol",proto,
         "--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
    env=dict(os.environ); env.update({"LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
        "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1"})
    t0=time.time()
    with open(log,"w") as lf:
        p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
        print(f"[R374-30] START {tag} arm={arm} gpu={gpu} pid={p.pid}",flush=True)
        rc=p.wait()
    dirs=sorted(glob.glob(os.path.join(run_root,f"H6-RESET_s{seed}_*")))
    rec={"tag":tag,"arm":arm,"variant":VARIANTS[arm],"protocol":proto,"seed":seed,"budget_ep":30,
         "gpu":gpu,"pid":p.pid,"rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,
         "run_dir":dirs[0] if dirs else None,"log":log,"candidate_head":"2c410eb635d33a9708a9880be073d938a214f66c"}
    json.dump(rec,open(os.path.join(OUT,"manifest_stage2_"+tag+".json"),"w"),indent=1,sort_keys=True)
    print(f"[R374-30] END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
    return rec
def main():
    with ThreadPoolExecutor(max_workers=6) as ex:
        res=list(ex.map(run_one,JOBS))
    json.dump(res,open(os.path.join(OUT,"manifest_stage2.json"),"w"),indent=1,sort_keys=True)
    print(json.dumps({"n_ok":sum(r["rc"]==0 for r in res),"n_failed":sum(r["rc"]!=0 for r in res)},indent=1),flush=True)
if __name__=="__main__": main()
