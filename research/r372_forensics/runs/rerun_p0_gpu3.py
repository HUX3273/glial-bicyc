#!/usr/bin/env python3
"""R372 P0 rerun on GPU3 after GPU0 CUDA illegal instruction fault."""
import glob, json, os, subprocess, time
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r372")
OUT=os.path.join(BASE,"r372_runs"); LOG=os.path.join(OUT,"logs")
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
tag="R372_SBGCP10_P0_s0"; proto="P0"; gpu=3; seed=0
run_root=os.path.join(BASE,"runs",tag); log=os.path.join(LOG,"run_"+tag+".log")
cmd=[PY,os.path.join(REPO,"fsccl74","run_h6_reset.py"),"--arm","H6-RESET","--lossnorm","off",
     "--h6-variant","QMC-GC-C003-SBGCP","--margin-arm","off","--nepochs","10","--seed",str(seed),
     "--protocol",proto,"--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
env=dict(os.environ); env.update({"LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
 "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1"})
t0=time.time()
with open(log,"w") as lf:
    p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
    print(f"START {tag} gpu={gpu} pid={p.pid}",flush=True)
    rc=p.wait()
dirs=sorted(glob.glob(os.path.join(run_root,f"H6-RESET_s{seed}_*")))
rec={"tag":tag,"protocol":proto,"budget_ep":10,"seed":seed,"gpu":gpu,"pid":p.pid,"rc":rc,
     "elapsed_sec":round(time.time()-t0,1),"cmd":cmd,"run_dir":dirs[0] if dirs else None,"log":log,
     "note":"rerun after GPU0 CUDA illegal instruction fault"}
json.dump(rec,open(os.path.join(OUT,"manifest_stage1_"+tag+".json"),"w"),indent=1,sort_keys=True)
print(f"END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
