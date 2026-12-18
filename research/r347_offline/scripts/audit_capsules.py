#!/usr/bin/env python3
"""R347 Stage 0A: capsule hash/semantic forensic audit (read-only)."""
import glob, hashlib, json, os, subprocess, sys
from pathlib import Path
import torch

BASE="/data/hxz/fsccl74_h6_autoresearch"; OUT=os.path.join(BASE,"r347_offline")
REPO=os.path.join(BASE,"repo_r343_stage10"); os.makedirs(OUT,exist_ok=True)
sys.path.insert(0, os.path.join(REPO,"research","r346_capsules","scripts"))
import capsule as caplib

def sha(p): return hashlib.sha256(open(p,"rb").read()).hexdigest()
def J(p): return json.load(open(p,encoding="utf-8"))

rows=[]; hashes=[]; unavailable=[]
for proto in ("P0","P3"):
    root=os.path.join(BASE,"r346_stage0b_attempt2","capsules",proto)
    for d in sorted(glob.glob(os.path.join(root,"task*"))):
        meta,t,ok=caplib.load_capsule(d)
        if meta is None: continue
        mf=meta["meta"]; files=meta["files"]
        # raw hash verification
        hv={}
        for k,rec in files.items():
            p=os.path.join(d,f"{k}.pt")
            hv[k]=os.path.isfile(p) and sha(p)==rec["sha256"]
        task=int(mf["task"])
        off=t["task_offset"].tolist()
        nc=10 if proto=="P0" else 5
        pre_expected=off[task] if task < len(off) else None
        post_expected=off[task+1] if task+1 < len(off) else None
        actual_old=int(t["old_means"].shape[0])
        rows.append({"protocol":proto,"task":task,"n_seen":int(mf["n_seen_classes"]),
                     "pre_expected_classes":pre_expected,"post_expected_classes":post_expected,
                     "old_means_actual_classes":actual_old,
                     "semantics":("POST_TASK_OVERWRITE" if post_expected is not None and actual_old==post_expected else "UNKNOWN"),
                     "hashes_all_ok":all(hv.values()),"n_files":len(files),
                     "paired":int(mf.get("paired_feature_count",0)),
                     "lebt_active":bool(mf.get("lebt_active")),"scope":mf.get("lebt_scope"),
                     "seed":mf.get("seed"),"python_hash_seed":mf.get("seed"),
                     "source_commit":mf.get("source_manifest_sha256","")[:12],
                     "Z_sha256":mf.get("quadrature",{}).get("Z_sha256")})
        hashes.append({"protocol":proto,"task":task,"n_files":len(hv),"all_match":all(hv.values()),
                       "manifest_sha256":sha(os.path.join(d,"manifest.json"))})
    # task00 search
    hits=[]
    for pat in ("**/*task00*","**/*state*","**/*checkpoint*","**/means*","**/covs*"):
        hits += glob.glob(os.path.join(BASE,"runs","QMC-GC_STAGE10_CAPSULE_R346_V2",pat),recursive=True)
    hits=[h for h in hits if h.endswith((".pt",".pth",".npz"))]
    unavailable.append({"protocol":proto,"boundary":1,"status":"PRESTATE_UNAVAILABLE" if not hits else "REVIEW",
                        "exact_task00_candidates":hits[:20]})

# source audit: writes to means/covs between boundary calls
src=open(os.path.join(REPO,"src","approach","bicyc.py"),encoding="utf-8").read()
lebt=open(os.path.join(REPO,"src","approach","bicyc_lebt.py"),encoding="utf-8").read()
writes=[]
for name,text in (("bicyc.py",src),("bicyc_lebt.py",lebt)):
    for i,line in enumerate(text.splitlines(),1):
        if ("self.means" in line or "self.covs" in line) and "=" in line and "==" not in line:
            writes.append({"file":name,"line":i,"code":line.strip()})
out={"purpose":"R347 Stage 0A forensic capsule audit","n_capsules":len(rows),
     "all_hashes_ok":all(h["all_match"] for h in hashes),
     "semantic_counts":{k:sum(1 for r in rows if r["semantics"]==k) for k in sorted(set(r["semantics"] for r in rows))},
     "capsules":rows,"hashes":hashes,"unavailable_boundaries":unavailable,
     "source_writes_to_means_covs":writes,
     "note":"POST_TASK_OVERWRITE means old_means/old_covs actually contain post-task all-seen state; pre-state chain must use previous capsule."}
json.dump(out,open(os.path.join(OUT,"stage0a_capsule_audit.json"),"w"),indent=1,sort_keys=True)
import pandas as pd
pd.DataFrame(rows).to_csv(os.path.join(OUT,"stage0a_capsule_audit.csv"),index=False)
print(json.dumps({"n":len(rows),"all_hashes_ok":out["all_hashes_ok"],"semantics":out["semantic_counts"],
                  "unavailable":unavailable},indent=1)[:2000])
