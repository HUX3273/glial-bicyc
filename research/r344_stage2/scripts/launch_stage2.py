#!/usr/bin/env python3
"""R344 Stage 2: 9 x 30ep jobs (QMC-GC P0/P3 seeds 0/1/2 + new P3 B0 baseline)."""
import json, os, subprocess, time
BASE="/data/hxz/fsccl74_h6_autoresearch"
REPO=os.path.join(BASE,"repo_r343_stage10")
OUT=os.path.join(BASE,"r344_stage2_outputs")
LOG=os.path.join(OUT,"logs")
os.makedirs(LOG,exist_ok=True)
PY="/home/hxz/miniconda3/envs/jittor_env/bin/python"
QMC=os.path.join(REPO,"fsccl74","run_h6_reset.py")
B0=os.path.join(REPO,"fsccl74","run_b0_official.py")
GPUS=[1,2,3,4,5,6,7]
jobs=[]
for proto in ("P0","P3"):
    for seed in (0,1,2):
        jobs.append({"role":"candidate","variant":"QMC-GC","protocol":proto,"seed":seed,
                     "label":f"QMC_GC_{proto}_s{seed}"})
for seed in (0,1,2):
    jobs.append({"role":"baseline","variant":"B0-H6WEIGHT","protocol":"P3","seed":seed,
                 "label":f"B0_P3_s{seed}"})
env=dict(os.environ)
env["LD_LIBRARY_PATH"]="/home/hxz/miniconda3/envs/jittor_env/lib:"+env.get("LD_LIBRARY_PATH","")
env["OMP_NUM_THREADS"]="4"; env["MKL_NUM_THREADS"]="4"; env["PYTHONUNBUFFERED"]="1"; env["PYTHONDONTWRITEBYTECODE"]="1"
pending=list(jobs); running=[]; done=[]; t0=time.time()

def status():
    d={"elapsed_sec":time.time()-t0,"n_done":len(done),"n_pending":len(pending),
       "running":[{"label":x["label"],"pid":x["pid"],"gpu":x["gpu"]} for x in running],"done":done}
    with open(os.path.join(OUT,"stage2_run_status.json.tmp"),"w") as fh: json.dump(d,fh,indent=1,sort_keys=True)
    os.replace(os.path.join(OUT,"stage2_run_status.json.tmp"),os.path.join(OUT,"stage2_run_status.json"))

while pending or running:
    while pending and len(running)<len(GPUS):
        j=pending.pop(0); gpu=GPUS[len(running)%len(GPUS)]
        log=os.path.join(LOG,f"run_{j['label']}.log")
        if j["role"]=="candidate":
            cmd=[PY,QMC,"--arm","H6-RESET","--lossnorm","off","--h6-variant","QMC-GC",
                 "--nepochs","30","--seed",str(j["seed"]),"--protocol",j["protocol"],
                 "--tag",f"R344S30QMC_GC{j['protocol']}","--gpu",str(gpu),
                 "--run-root",os.path.join(BASE,"runs","QMC-GC_STAGE30_R344")]
        else:
            cmd=[PY,B0,"--arm","B0-H6WEIGHT","--nepochs","30","--seed",str(j["seed"]),
                 "--protocol","P3","--tag","B0H6W30P3R344","--gpu",str(gpu),
                 "--run-root",os.path.join(BASE,"runs","B0_P3_STAGE30_R344")]
        lf=open(log,"w"); p=subprocess.Popen(cmd,stdout=lf,stderr=subprocess.STDOUT,env=env,cwd=REPO)
        r=dict(j); r.update({"proc":p,"pid":p.pid,"gpu":gpu,"log":log,"cmd":cmd,"start":time.time()})
        running.append(r); print(f"[driver] START {j['label']} gpu={gpu} pid={p.pid}",flush=True)
    still=[]
    for r in running:
        rc=r["proc"].poll()
        if rc is None: still.append(r); continue
        rec={k:r[k] for k in ("label","role","variant","protocol","seed","gpu","log","cmd","pid")}
        rec.update({"rc":rc,"elapsed_sec":time.time()-r["start"]})
        done.append(rec); print(f"[driver] END {r['label']} rc={rc} {rec['elapsed_sec']:.1f}s",flush=True)
    running=still; status()
    if pending or running: time.sleep(20)
status()
json.dump({"n_jobs":len(jobs),"done":done,"elapsed_sec":time.time()-t0},
          open(os.path.join(OUT,"stage2_run_manifest.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"n_jobs":len(jobs),"n_ok":sum(1 for d in done if d["rc"]==0),
                  "n_failed":sum(1 for d in done if d["rc"]!=0),
                  "elapsed_sec":time.time()-t0},indent=1),flush=True)
