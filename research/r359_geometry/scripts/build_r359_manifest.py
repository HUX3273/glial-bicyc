#!/usr/bin/env python3
"""R359: build identity manifest, backbone hash table, and readout-branch table."""
import csv, json, os
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT=os.path.join(ROOT,"research","r359_geometry","outputs")
rows=list(csv.DictReader(open(os.path.join(OUT,"new_old_competition.csv"),encoding="utf-8")))
# backbone hashes
bb=[]
for proto in ("P0","P3"):
    on={int(r["task_1based"]):r["backbone_sha256"] for r in rows if r["protocol"]==proto and r["arm"]=="ON"}
    off={int(r["task_1based"]):r["backbone_sha256"] for r in rows if r["protocol"]==proto and r["arm"]=="OFF"}
    for t in sorted(on):
        bb.append({"protocol":proto,"task_1based":t,"ON_sha256":on[t],"OFF_sha256":off.get(t),
                   "same_coordinate_system":on[t]==off.get(t)})
with open(os.path.join(OUT,"boundary_backbone_hashes.csv"),"w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(bb[0].keys())); w.writeheader(); w.writerows(bb)
# readout branch table (hybrid off in this config: all old classes raw-gated)
prepost=[]
for r in rows:
    hyb = str(r.get("hybrid_enabled")).lower()=="true"
    prepost.append({
        "protocol":r["protocol"],"arm":r["arm"],"task_1based":r["task_1based"],
        "hybrid_enabled":hyb,
        "pre_hybrid_group_exists":hyb,
        "n_early_hybrid_classes":int(r.get("n_early") or 0),
        "raw_gated_old_classes":int(r["old_n"]),
        "raw_gated_new_classes":int(r["new_n"]),
        "delta_raw_pp":r["delta_raw_pp"],"delta_final_pp":r["delta_final_pp"],
        "old_pred_rate":r["old_pred_rate"],
        "note":"hybrid disabled; all old classes use raw-feature Ca-gated Mahalanobis (Ca states all zero => gate=1)" if not hyb else "hybrid active"
    })
with open(os.path.join(OUT,"pre_post_lebt_competition.csv"),"w",encoding="utf-8",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(prepost[0].keys())); w.writeheader(); w.writerows(prepost)
# identity manifest
man=json.load(open(os.path.join(OUT,"manifest_all.json")))
identity={
 "base_algorithm_commit":"8cdc0575",
 "r358_telemetry_overlay":"6efdc24e",
 "r359_state_overlay":"aab771990e33b533eb83f0d698c45cb97be027ca",
 "r359_overlay_fixes":["b34c7a8 initial state capture","a19bb9f post-state at eval","bd38831 avoid RNG-consuming val_loader iteration","aab7719 fused eval hook for LEBT boundaries"],
 "source_worktree":"/data/hxz/fsccl74_h6_autoresearch/repo_r359",
 "state_root":"/data/hxz/fsccl74_h6_autoresearch/r359_runs",
 "runs":[],
 "aborted_attempts":[
   {"attempt":1,"reason":"covs_inverted None at create_distributions hook","preserved":"R359_*_ABORTED_covs_inv, state_attempt1, run_*_attempt1.log"},
   {"attempt":2,"reason":"val_loader iteration consumed torch RNG -> identity mismatch","preserved":"R359_*_ABORTED_rng_state_capture, state_attempt2, run_*_attempt2.log"},
   {"attempt":3,"reason":"post_state missing for LEBT boundaries (fused eval override)","preserved":"R359_*_ABORTED_missing_post, state_attempt3, run_*_attempt3.log"},
 ],
 "ecaf_r_audit":"No ECAF-R run or reusable per-boundary old/new competition metric found in research/ or server runs; R331A exact reprobe uses different metrics (gradient/overlap/chi) and is not equivalent.",
 "reference_identity":{
   "D-P0-ON":"dfb9ba86fb43","D-P0-OFF":"f608ddd9a15a","D-P3-ON":"5768ca389a60","D-P3-OFF":"3baf28d989dc"},
}
canon={r["tag"]:r for r in csv.DictReader(open(os.path.join(OUT,"canonical_metrics.csv")))}
for m in man:
    identity["runs"].append({
      "tag":m["tag"],"protocol":m["protocol"],"arm":m["rapg"],"gpu":m["gpu"],"rc":m["rc"],
      "elapsed_sec":m["elapsed_sec"],"run_dir":m["run_dir"],"state_dir":m["state_dir"],
      "commit":"aab771990e33",
      "acc_tag":canon.get(m["tag"],{}).get("acc_tag"),
      "A_last":canon.get(m["tag"],{}).get("A_last"),"A_inc":canon.get(m["tag"],{}).get("A_inc"),"F_last":canon.get(m["tag"],{}).get("F_last"),
    })
json.dump(identity,open(os.path.join(OUT,"identity_manifest.json"),"w"),indent=1,sort_keys=True)
print("identity runs",len(identity["runs"]),"backbone rows",len(bb),"branch rows",len(prepost))
