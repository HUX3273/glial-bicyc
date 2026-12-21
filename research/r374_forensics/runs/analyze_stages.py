#!/usr/bin/env python3
"""R374 Stage2/3 canonical three-arm contrasts. Usage: analyze_stages.py 30|200"""
import glob, json, os, sys, csv
import numpy as np
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r374")
RUNS=os.path.join(BASE,"r374_runs"); OUT=os.path.join(RUNS,"outputs"); os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(REPO,"src"))
from official_metrics import compute_official_metrics
stage=sys.argv[1]
assert stage in ("30","200")
ARMS={"A":"QMC-GC-C003-APG","B":"QMC-GC-C003-C019","C":"QMC-GC-C003-SGCP"}
B0_ROOT={"P0":os.path.join(BASE,"runs","B0H6W_200ep_20261213"),
         "P3":os.path.join(BASE,"runs","ALIGNED200_P3_20261214")}
def metrics(mat,nc):
    m=compute_official_metrics(mat,[nc]*mat.shape[0])
    return {k:float(m[k]) for k in ("A_last","A_inc","F_last")}
def mat_from(rd):
    fs=glob.glob(os.path.join(rd,"**","acc_tag-*.txt"),recursive=True); fs.sort(key=os.path.getmtime)
    return np.loadtxt(fs[-1])*100.0, fs[-1]
def b0_mat(proto,seed):
    if stage=="30":
        cells=json.load(open(os.path.join(REPO,"research","r354_rapg","outputs","canonical_cells_full_30ep.json")))
        c=next(x for x in cells if x.get("role")=="B0" and x.get("protocol")==proto and int(x.get("seed"))==seed)
        return np.array(c["matrix"],dtype=float)
    fs=glob.glob(os.path.join(B0_ROOT[proto],f"B0-H6WEIGHT-{proto}_s{seed}_*","**","acc_tag-*.txt"),recursive=True)
    assert len(fs)==1,(proto,seed,fs); return np.loadtxt(fs[0])*100.0
records=[]
for arm in ARMS:
    for proto in ("P0","P3"):
        nc=10 if proto=="P0" else 5; K=10 if proto=="P0" else 20
        for seed in (0,1,2):
            if stage=="30": tag=f"R374_30ep_{arm}_{proto}_s{seed}"
            else:
                tag=f"R374_200ep_{arm}_{proto}_s{seed}"
                if arm=="C": tag=f"R371_SGCP200_{proto}_s{seed}"
            mf=os.path.join(RUNS,f"manifest_stage{'2' if stage=='30' else '3'}_{tag}.json")
            if not os.path.exists(mf):
                mf=os.path.join(RUNS,f"manifest_200ep_{tag}.json") if arm=="C" else mf
            man=json.load(open(mf)); cm,cp=mat_from(man["run_dir"])
            bm=b0_mat(proto,seed); cmt=metrics(cm,nc); bmt=metrics(bm,nc)
            d=cm-bm
            pos=int(sum(d[-1]>0))
            records.append({"stage":stage,"arm":arm,"protocol":proto,"seed":seed,"tag":tag,
                "matrix_path":cp,"candidate_metrics":cmt,"B0_metrics":bmt,
                "delta":{k:cmt[k]-bmt[k] for k in cmt},"positive_tasks":pos,
                "matrix":cm.tolist(),"B0_matrix":bm.tolist(),
                "diagonal":float(np.mean(np.diag(cm))),"B0_diagonal":float(np.mean(np.diag(bm))),
                "peak":float(np.max(cm,axis=0).mean()),"B0_peak":float(np.max(bm,axis=0).mean())})
summary={}
for proto in ("P0","P3"):
    summary[proto]={}
    for k in ("A_last","A_inc","F_last","diagonal","peak"):
        vals={}
        for a in ARMS:
            if k in ("diagonal","peak"):
                vals[a]=[r[k]-r["B0_"+k] for r in records if r["protocol"]==proto and r["arm"]==a]
            else:
                vals[a]=[r["delta"][k] for r in records if r["protocol"]==proto and r["arm"]==a]
        summary[proto][k]={a:{"mean":round(float(np.mean(v)),4),"std":round(float(np.std(v,ddof=1)),4)} for a,v in vals.items()}
        summary[proto][k]["tau_APG"]=round(summary[proto][k]["A"]["mean"]-summary[proto][k]["B"]["mean"],4)
        summary[proto][k]["tau_SGCP"]=round(summary[proto][k]["C"]["mean"]-summary[proto][k]["B"]["mean"],4)
        summary[proto][k]["tau_replace"]=round(summary[proto][k]["A"]["mean"]-summary[proto][k]["C"]["mean"],4)
    summary[proto]["coverage"]={a:[r["positive_tasks"] for r in records if r["protocol"]==proto and r["arm"]==a] for a in ARMS}
json.dump(records,open(os.path.join(OUT,f"stage{stage}_records.json"),"w"),indent=1,sort_keys=True)
json.dump(summary,open(os.path.join(OUT,f"stage{stage}_summary.json"),"w"),indent=1,sort_keys=True)
print(json.dumps(summary,indent=1,sort_keys=True))
