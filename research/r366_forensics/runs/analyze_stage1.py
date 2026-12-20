#!/usr/bin/env python3
"""R362 Stage 1 canonical gate computation (10ep seed0)."""
import csv, glob, json, os, sys
import numpy as np
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r366")
RUNS=os.path.join(BASE,"r366_runs"); OUT=os.path.join(RUNS,"outputs")
os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(REPO,"src"))
from official_metrics import compute_official_metrics

man=json.load(open(os.path.join(RUNS,"manifest_stage1.json")))
b0_cells=json.load(open(os.path.join(REPO,"research","r354_rapg","outputs","canonical_cells_full.json")))
b0={c["protocol"]:c for c in b0_cells if "matrix" in c and c.get("role")=="B0" and c.get("flag")=="b0"}

def metrics(mat,nc):
    K=mat.shape[0]; n=[nc]*K
    m=compute_official_metrics(mat,n)
    return {"A_last":m["A_last"],"A_inc":m["A_inc"],"F_last":m["F_last"],"P_w":m.get("P_w")}

results=[]; rows=[]
for rec in man:
    proto=rec["protocol"]; tag=rec["tag"]
    accs=glob.glob(os.path.join(rec["run_dir"],"**","acc_tag-*.txt"),recursive=True)
    accs.sort(key=os.path.getmtime)
    mat=np.loadtxt(accs[-1])*100.0
    K=10 if proto=="P0" else 20
    nc=10 if proto=="P0" else 5
    cm=metrics(mat,nc)
    bm=np.array(b0[proto]["matrix"],dtype=float)
    bb=metrics(bm,nc)
    d=mat-bm
    per=[{"task_1based":i+1,"candidate":float(mat[-1,i]),"B0":float(bm[-1,i]),"delta":float(d[-1,i])} for i in range(K)]
    pos=sum(x["delta"]>0 for x in per)
    gate={"A_last":cm["A_last"]>bb["A_last"],
          "A_inc":cm["A_inc"]>bb["A_inc"],
          "F_last":cm["F_last"]<bb["F_last"],
          "coverage":pos>=7 if proto=="P0" else pos>=14}
    results.append({"tag":tag,"protocol":proto,"rc":rec["rc"],"run_dir":rec["run_dir"],
                    "acc_tag_path":accs[-1],"candidate_metrics":cm,"B0_metrics":bb,
                    "positive_tasks":pos,"required_tasks":7 if proto=="P0" else 14,
                    "gates":gate,"all_gates_pass":all(gate.values()),"per_task":per})
    for x in per:
        rows.append({"tag":tag,"protocol":proto,"task_1based":x["task_1based"],
                     "candidate":x["candidate"],"B0":x["B0"],"delta":x["delta"]})
    print(proto,json.dumps(cm), "B0",json.dumps(bb),"pos",pos,"/",K,"gates",gate,flush=True)
json.dump(results,open(os.path.join(OUT,"stage1_results.json"),"w"),indent=1,sort_keys=True)
with open(os.path.join(OUT,"stage1_terminal_deltas.csv"),"w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
