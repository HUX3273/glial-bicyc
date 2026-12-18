#!/usr/bin/env python3
"""R346 Stage 0B verification: capsule completeness, paired coverage, parity, invariance."""
import glob, hashlib, json, os, sys
from pathlib import Path

import numpy as np
import torch

BASE="/data/hxz/fsccl74_h6_autoresearch"; OUT=os.path.join(BASE,"r346_stage0b_attempt2")
ANA=os.path.join(OUT,"analysis"); os.makedirs(ANA,exist_ok=True)
sys.path.insert(0, os.path.join(BASE,"repo_r343_stage10","src"))
sys.path.insert(0, os.path.join(BASE,"repo_r343_stage10","research","r346_capsules","scripts"))
sys.path.insert(0, os.path.join(BASE,"repo_r343_stage10","research","r345_stage0","scripts"))
import capsule as caplib
from score_helper import official_scores, lebt_scores

def J(p): return json.load(open(p,encoding="utf-8"))
def sha(p): return hashlib.sha256(open(p,"rb").read()).hexdigest()
def acc_path(root):
    hs=glob.glob(os.path.join(root,"**","acc_tag-*.txt"),recursive=True); hs.sort(key=os.path.getmtime); return hs[-1]
def metrics(root):
    a=acc_path(root); mat=np.loadtxt(a)*100
    return {"acc_tag":a,"acc_tag_sha256":sha(a),"A_last":float(mat[:,-1].mean()),
            "A_inc":float(np.mean(np.diag(mat))),"F_last":float(np.mean(np.max(mat,0)-mat[:,-1]))}

result={"purpose":"R346 Stage 0B capsule smoke verification","protocols":{}}
for proto, root in (("P0",os.path.join(BASE,"runs","QMC-GC_STAGE10_CAPSULE_R346_V2")),
                    ("P3",os.path.join(BASE,"runs","QMC-GC_STAGE10_CAPSULE_R346_V2"))):
    cdir=os.path.join(OUT,"capsules",proto)
    tasks=sorted(glob.glob(os.path.join(cdir,"task*")))
    rows=[]; cover=[]; recon=[]; scores=[]
    for d in tasks:
        meta,tensors,complete=caplib.load_capsule(d)
        if meta is None: continue
        off=int(tensors["task_offset"][-1].item()) if "task_offset" in tensors else 0
        nc=10 if proto=="P0" else 5
        expected=set(range(max(0,off-nc),off))
        labels=set(int(x) for x in tensors.get("pair_labels",torch.tensor([])).tolist())
        cover.append({"task":int(meta["meta"]["task"]),"n_pairs":int(len(labels)) if labels else 0,
                      "expected_classes":sorted(expected),"covered_classes":sorted(labels & expected),
                      "missing_classes":sorted(expected-labels),"full_coverage":bool(expected<=labels)})
        # wrapped-A fingerprint from adapter state + P_A
        h=None
        if "adapter_state" in " ".join(meta["files"].keys()) and "P_A" in meta["files"]:
            hh=hashlib.sha256()
            for k in sorted(k for k in meta["files"] if k.startswith("adapter_state.")):
                hh.update(k.encode()); hh.update(tensors[k].numpy().tobytes())
            hh.update(tensors["P_A"].numpy().tobytes()); h=hh.hexdigest()
        recon.append({"task":int(meta["meta"]["task"]),"wrapped_fingerprint_match":bool(h==meta["meta"].get("wrapped_A_fingerprint")),
                      "Z_sha256":meta["meta"].get("quadrature",{}).get("Z_sha256"),
                      "persistent_cloud_count":meta["meta"].get("quadrature",{}).get("persistent_cloud_count"),
                      "variant":meta["meta"].get("variant")})
        # readout score reconstruction from capsule state + paired z_new
        if "z_new_pairs" in tensors and "covs_inverted" in tensors:
            X=tensors["z_new_pairs"][:8]
            means=tensors["old_means"]; invs=tensors["covs_inverted"]; ca=tensors["class_ca_states"]
            active=bool(meta["meta"].get("lebt_active")); scope=str(meta["meta"].get("lebt_scope"))
            if (not active) or scope=="train":
                s=official_scores(X,means,invs,normalize=bool(meta["meta"].get("is_normalization")))
                kind="official"
            else:
                s=lebt_scores(X,means,invs,ca,float(meta["meta"].get("beta_asg_prot",0.08)),
                              int(meta["meta"].get("hybrid_tasks",0)),
                              float(meta["meta"].get("hybrid_weight",1.0)),
                              tensors["task_offset"].tolist())
                kind="lebt_raw_ca"
            scores.append({"task":int(meta["meta"]["task"]),"readout_kind":kind,
                           "finite":bool(torch.isfinite(s).all()),"argmax":s.argmax(1).tolist()})
        rows.append({"task":int(meta["meta"]["task"]),"complete":bool(complete),
                     "n_tensors":len(meta["files"]),"paired":int(meta["meta"].get("paired_feature_count",0)),
                     "bytes":sum(os.path.getsize(os.path.join(d,f"{k}.pt")) for k in meta["files"])})
    # canonical invariance vs R343 10ep capture-off QMC-GC s0
    cand_run=sorted(glob.glob(os.path.join(root,f"H6-RESET_s0_*_R346S10QMC_GC_CAPSULE_{proto}_V2")))[-1]
    ref_root=os.path.join(BASE,"runs","QMC-GC_STAGE10_R343")
    ref_run=sorted(glob.glob(os.path.join(ref_root,f"H6-RESET_s0_*_R343S10QMC-GC{proto}")))[-1]
    inv={"capture_run":cand_run,"reference_run":ref_run,
         "capture_metrics":metrics(cand_run),"reference_metrics":metrics(ref_run)}
    inv["canonical_identical"]=all(abs(inv["capture_metrics"][k]-inv["reference_metrics"][k])<1e-9
                                   for k in ("A_last","A_inc","F_last"))
    inv["raw_acc_tag_hash_identical"]=inv["capture_metrics"]["acc_tag_sha256"]==inv["reference_metrics"]["acc_tag_sha256"]
    result["protocols"][proto]={"n_capsules":len(tasks),"capsules":rows,
        "all_complete":all(r["complete"] for r in rows),
        "paired_full_coverage":all(c["full_coverage"] for c in cover),
        "coverage":cover,"reconstruction":recon,"score_reconstruction":scores,
        "invariance":inv,"total_capsule_bytes":sum(r["bytes"] for r in rows)}

result["stop_code"]=("PASS_CAPSULE_PIPELINE" if all(v["all_complete"] and v["paired_full_coverage"]
    and all(x["wrapped_fingerprint_match"] for x in v["reconstruction"])
    and all(x["finite"] for x in v["score_reconstruction"])
    and v["invariance"]["canonical_identical"] and v["invariance"]["raw_acc_tag_hash_identical"]
    for v in result["protocols"].values()) else "INCONCLUSIVE")
with open(os.path.join(OUT,"stage0b_verification.json"),"w",encoding="utf-8") as fh:
    json.dump(result,fh,indent=1,sort_keys=True)
print(json.dumps({"stop_code":result["stop_code"],"protocols":{p:{
    "n":v["n_capsules"],"complete":v["all_complete"],"coverage":v["paired_full_coverage"],
    "recon":all(x["wrapped_fingerprint_match"] for x in v["reconstruction"]),
    "score_finite":all(x["finite"] for x in v["score_reconstruction"]),
    "canonical_identical":v["invariance"]["canonical_identical"],
    "hash_identical":v["invariance"]["raw_acc_tag_hash_identical"],
    "bytes":v["total_capsule_bytes"]} for p,v in result["protocols"].items()}},indent=1))
