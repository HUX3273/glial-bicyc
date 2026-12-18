#!/usr/bin/env python3
"""R346 Stage 0B: two 10ep diagnostic capsule-capture smokes (P0/P3, QMC-GC, s0)."""
import json, os, subprocess, time
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r343_stage10")
OUT=os.path.join(BASE,"r346_stage0b"); LOG=os.path.join(OUT,"logs"); os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"; RUNNER=os.path.join(REPO,"fsccl74","run_h6_reset.py")
jobs=[("P0",1),("P3",2)]
procs=[]
for proto,gpu in jobs:
    env=dict(os.environ)
    env["LD_LIBRARY_PATH"]="/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH","")
    env["OMP_NUM_THREADS"]="4"; env["MKL_NUM_THREADS"]="4"; env["PYTHONUNBUFFERED"]="1"; env["PYTHONDONTWRITEBYTECODE"]="1"
    env["GLIA_H6_CAPSULE_DIR"]=os.path.join(OUT,"capsules",proto)
    log=os.path.join(LOG,f"run_{proto}.log")
    cmd=[PY,RUNNER,"--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC",
         "--nepochs","10","--seed","0","--protocol",proto,
         "--tag","R346S10QMC_GC_CAPSULE","--gpu",str(gpu),
         "--run-root",os.path.join(BASE,"runs","QMC-GC_STAGE10_CAPSULE_R346")]
    lf=open(log,"w"); p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
    procs.append({"protocol":proto,"gpu":gpu,"pid":p.pid,"proc":p,"log":log,"cmd":cmd,"start":time.time()})
    print(f"[0b] START {proto} gpu={gpu} pid={p.pid}",flush=True)
done=[]
while any(x["proc"].poll() is None for x in procs): time.sleep(20)
for x in procs:
    rc=x["proc"].poll()
    d={"protocol":x["protocol"],"gpu":x["gpu"],"pid":x["pid"],"rc":rc,
       "elapsed_sec":time.time()-x["start"],"log":x["log"],"cmd":x["cmd"]}
    done.append(d); print(f"[0b] END {x['protocol']} rc={rc} {d['elapsed_sec']:.1f}s",flush=True)
json.dump({"n_jobs":2,"done":done},open(os.path.join(OUT,"stage0b_run_manifest.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"n_ok":sum(1 for d in done if d["rc"]==0),"n_failed":sum(1 for d in done if d["rc"]!=0)},indent=1),flush=True)
