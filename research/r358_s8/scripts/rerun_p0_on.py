#!/usr/bin/env python3
"""R358-S8: rerun only D-P0-ON on GPU1 (reference GPU) for identity parity."""
import subprocess
import glob, json, os, time
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r358_s8")
OUT=os.path.join(BASE,"r358_s8_runs"); LOG=os.path.join(OUT,"logs")
tag="D-P0-ON"; proto="P0"; gpu=1
diag=os.path.join(OUT,tag,"r358_diag"); os.makedirs(diag,exist_ok=True)
run_root=os.path.join(BASE,"runs","R358S8_"+tag)
log=os.path.join(LOG,"run_"+tag+".log")
cmd=["/home/hxz/miniconda3/envs/jittor_env/bin/python",os.path.join(REPO,"fsccl74","run_h6_reset.py"),
     "--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC","--margin-arm","off",
     "--a-support-probes","on","--asp-geometry","mahalanobis",
     "--nepochs","30","--seed","0","--protocol",proto,"--tag",tag,
     "--gpu",str(gpu),"--run-root",run_root]
env=dict(os.environ); env.update({
 "LD_LIBRARY_PATH":"/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH",""),
 "OMP_NUM_THREADS":"4","MKL_NUM_THREADS":"4","PYTHONDONTWRITEBYTECODE":"1","PYTHONUNBUFFERED":"1",
 "GLIA_R358_DIAG_PATH":diag,"GLIA_R358_PROTOCOL":proto})
t0=time.time()
with open(log,"w") as lf:
    p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
    print(f"[rerun] START {tag} gpu={gpu} pid={p.pid}",flush=True)
    rc=p.wait()
dirs=sorted(glob.glob(os.path.join(run_root,"H6-RESET_s0_*")))
rec={"tag":tag,"protocol":proto,"rapg":"ON","budget_ep":30,"seed":0,"gpu":gpu,"pid":p.pid,
     "rc":rc,"elapsed_sec":round(time.time()-t0,1),"cmd":cmd,"run_dir":dirs[0] if dirs else None,
     "diag_dir":diag,"log":log}
json.dump(rec,open(os.path.join(OUT,"manifest_"+tag+".json"),"w"),indent=1,sort_keys=True)
print(f"[rerun] END {tag} rc={rc} {rec['elapsed_sec']}s",flush=True)
