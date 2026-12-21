#!/usr/bin/env python3
"""R374 Stage2 rerun B_P0_s0 after GPU0 CUDA illegal instruction."""
import glob,json,os,subprocess,time
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r374")
OUT=os.path.join(BASE,"r374_runs"); LOG=os.path.join(OUT,"logs")
tag="R374_30ep_C_P0_s0"; proto="P0"; seed=0; gpu=7
run_root=os.path.join(BASE,"runs",tag); log=os.path.join(LOG,"run_"+tag+".log")
cmd=["/home/hxz/miniconda3/envs/jittor_env/bin/python",os.path.join(REPO,"fsccl74","run_h6_reset.py"),
 "--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC-C003-SGCP","--margin-arm","off",
 "--nepochs","30","--seed",str(seed),"--protocol",proto,"--tag",tag,"--gpu",str(gpu),"--run-root",run_root]
env=dict(os.environ); env.update({"LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
 "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1"})
t0=time.time()
with open(log,"w") as lf:
    p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
    print(f"START {tag} gpu={gpu} pid={p.pid}",flush=True); rc=p.wait()
dirs=sorted(glob.glob(os.path.join(run_root,f"H6-RESET_s{seed}_*")))
rec={"tag":tag,"arm":"C","variant":"QMC-GC-C003-SGCP","protocol":proto,"seed":seed,"budget_ep":30,
     "gpu":gpu,"pid":p.pid,"rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,
     "run_dir":dirs[0] if dirs else None,"log":log,"note":"rerun after GPU0 CUDA illegal instruction"}
json.dump(rec,open(os.path.join(OUT,"manifest_stage2_"+tag+".json"),"w"),indent=1,sort_keys=True)
print(f"END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
