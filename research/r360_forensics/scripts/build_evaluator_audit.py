#!/usr/bin/env python3
"""R360 Stage A: evaluator path audit across source identities."""
import csv, json, os
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT=os.path.join(ROOT,"research","r360_forensics","outputs")
families=[
 {"family":"R344","commit":"56bab2f78020","patch_line":427,"main_line":429,"config":"c161a2f7f5f7","budget":30},
 {"family":"R351","commit":"5b8a1513211a","patch_line":433,"main_line":435,"config":"c161a2f7f5f7","budget":10},
 {"family":"R354","commit":"8cdc05758d63","patch_line":448,"main_line":450,"config":"f4846639c9f1","budget":30},
 {"family":"R359","commit":"aab771990e33","patch_line":456,"main_line":458,"config":"f4846639c9f1/c161a2f7f5f7","budget":30},
]
hashes={
 "56bab2f78020":("a92a017ecd698049","55d7744ecf47b6f9","a300324dc0e2d6e0"),
 "5b8a1513211a":("dc1f2740dcbd1912","55d7744ecf47b6f9","b499520b1ecac045"),
 "8cdc05758d63":("66abe018ef13f5ed","55d7744ecf47b6f9","0900b1a086a59f26"),
 "aab771990e33":("67c1b8e44fb72409","55d7744ecf47b6f9","158fa9a571e713ea"),
}
rows=[]
for f in families:
  for proto,K in (("P0",10),("P3",20)):
    for t in range(K):
      lebt=t>=5
      rows.append({
        "family":f["family"],"protocol":proto,"source_commit":f["commit"],
        "runner_sha16":hashes[f["commit"]][0],"bicyc_sha16":hashes[f["commit"]][1],
        "lebt_sha16":hashes[f["commit"]][2],
        "config_hash":f["config"],"task_0based":t,"task_1based":t+1,
        "lebt_active":lebt,
        "patch_eval_official_invoked":True,
        "patch_call_line":f["patch_line"],"main_call_line":f["main_line"],
        "evaluator_reached":("super(lebt_mod.Appr,self).eval -> approach.bicyc.Appr.eval" if lebt else "lebt_mod.Appr.eval (original)"),
        "class_eval_raw_gate_path":False if lebt else True,
        "query_and_mean_L2_normalized":True if lebt else False,
        "precision_tensor":"self.covs_inverted (shrink->corr-normalize->invert)",
        "ca_gate_participates":False if lebt else True,
        "hybrid_participates":False,
        "canonical_matrix_source":"src/official_metrics.py on acc_tag",
        "note":"patch installed before main_incremental.main; docstring 'PRIMARY raw readout' does not imply runtime call" if lebt else "pre-LEBT tasks use class-level raw-gate eval",
      })
with open(os.path.join(OUT,"evaluator_path_audit.csv"),"w",encoding="utf-8",newline="") as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
manifest={
 "taskbook_commit":"292ceea4ad3422bf05d34b323e4bb4c20eda63d0",
 "base_branch_at_taskbook":"ff8367cdfd46fff59caf7d5e8b7be11aec46f4d9",
 "families":families,
 "source_hashes":{c:{"run_h6_reset.py":h[0],"bicyc.py":h[1],"bicyc_lebt.py":h[2]} for c,h in hashes.items()},
 "r359_reference_hashes":{"D-P0-ON":"dfb9ba86fb43","D-P0-OFF":"f608ddd9a15a","D-P3-ON":"5768ca389a60","D-P3-OFF":"3baf28d989dc"},
 "r359_state_root":"/data/hxz/fsccl74_h6_autoresearch/r359_runs",
 "r344_canonical":"research/r344_stage2/outputs/analysis/canonical_cells_full.json",
 "r330_canonical":"research/r344_stage2/outputs/analysis/canonical_cells_full.json (B0 rows) / research/r330_evidence",
 "original_r359_outputs_immutable":True,
 "erratum_policy":"append-only; new versioned outputs in research/r360_forensics/outputs",
}
json.dump(manifest,open(os.path.join(OUT,"source_identity_manifest.json"),"w"),indent=1,sort_keys=True)
print("audit rows",len(rows))
