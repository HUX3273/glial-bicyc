#!/usr/bin/env python3
"""Retry the 3 R344 P3 B0 30ep baseline cells after CUDA-OOM failures, one GPU each."""
import json, os, subprocess, time
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r343_stage10")
OUT=os.path.join(BASE,"r344_stage2_outputs"); LOG=os.path.join(OUT,"logs")
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER=os.path.join(REPO,"fsccl74","run_b0_official.py")
env=dict(os.environ)
env["LD_LIBRARY_PATH"]="/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH","")
env["OMP_NUM_THREADS"]="4"; env["MKL_NUM_THREADS"]="4"; env["PYTHONDONTWRITEBYTECODE"]="1"; env["PYTHONUNBUFFERED"]="1"
jobs=[(s,g) for s,g in zip((0,1,2),(1,2,3))]
procs=[]
for s,g in jobs:
    log=os.path.join(LOG,f"run_B0_P3_s{s}_RETRY1.log")
    cmd=[PY,RUNNER,"--arm","B0-H6WEIGHT","--nepochs","30","--seed",str(s),
         "--protocol","P3","--tag","B0H6W30P3R344","--gpu",str(g),
         "--run-root",os.path.join(BASE,"runs","B0_P3_STAGE30_R344_RETRY1")]
    lf=open(log,"w"); p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
    procs.append({"seed":s,"gpu":g,"pid":p.pid,"proc":p,"log":log,"cmd":cmd,"start":time.time()})
    print(f"[retry] START B0_P3_s{s} gpu={g} pid={p.pid}",flush=True)
done=[]
while any(x["proc"].poll() is None for x in procs):
    time.sleep(20)
for x in procs:
    rc=x["proc"].poll()
    d={"seed":x["seed"],"gpu":x["gpu"],"pid":x["pid"],"rc":rc,"elapsed_sec":time.time()-x["start"],
       "log":x["log"],"cmd":x["cmd"],"run_root":os.path.join(BASE,"runs","B0_P3_STAGE30_R344_RETRY1")}
    done.append(d)
    print(f"[retry] END B0_P3_s{d['seed']} rc={rc} {d['elapsed_sec']:.1f}s",flush=True)
json.dump({"n":len(done),"done":done},open(os.path.join(OUT,"baseline_retry_manifest.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"n_ok":sum(1 for d in done if d["rc"]==0),"n_failed":sum(1 for d in done if d["rc"]!=0)},indent=1),flush=True)
