#!/usr/bin/env python3
"""R374 Stage 0 identity and three-arm isolation checks."""
import json, os, sys
from dataclasses import asdict
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r374"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
ids=candidate_h6_config_ids()
out["arms_registered"]={v:v in ids for v in ("QMC-GC-C003-APG","QMC-GC-C003-C019","QMC-GC-C003-SGCP")}
A=asdict(candidate_h6_config("QMC-GC-C003-APG"))
B=asdict(candidate_h6_config("QMC-GC-C003-C019"))
C=asdict(candidate_h6_config("QMC-GC-C003-SGCP"))
out["configs"]={"A":{k:A[k] for k in ("quadrature_state_mode","spectral_basis_mode","use_adaptive_rank","use_soft_spectral_mask","disable_apg_routing","use_sgcp")},
                "B":{k:B[k] for k in ("quadrature_state_mode","spectral_basis_mode","use_adaptive_rank","use_soft_spectral_mask","disable_apg_routing","use_sgcp")},
                "C":{k:C[k] for k in ("quadrature_state_mode","spectral_basis_mode","use_adaptive_rank","use_soft_spectral_mask","disable_apg_routing","use_sgcp")}}
out["arm_differences"]={
 "A_vs_B":[k for k in A if A[k]!=B[k]],
 "A_vs_C":[k for k in A if A[k]!=C[k]],
 "B_vs_C":[k for k in B if B[k]!=C[k]]}
out["validation"]={v:validate_quadrature_config(v,"qmc_gaussian_closure",10000,64,"full","2","0") for v in out["arms_registered"]}
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
lines=runner.splitlines()
seed_idx=next(i for i,l in enumerate(lines) if "GLIA_H6_RUN_SEED" in l)
seed_line=next(l for l in lines[:seed_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
diag_idx=next(i for i,l in enumerate(lines) if "GLIA_PGQ_DIAG_PATH" in l and "os.environ" in l)
diag_line=next(l for l in lines[:diag_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
out["runner_allowlists"]={"seed_line":seed_line.strip(),"diag_line":diag_line.strip(),
                          "A_in_seed":"QMC-GC-C003-APG" in seed_line,
                          "A_in_diag":"QMC-GC-C003-APG" in diag_line,
                          "lambda_bi_2.95":"default=2.95" in runner}
apg=open(os.path.join(REPO,"src/approach/bicyc_apg.py"),encoding="utf-8").read()
lebt=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["native_apg_path"]={"current_operator_not_hijacked":'== "QMC-GC-C003-APG"' not in apg[:apg.index("def _route_features")],
                        "route_features_generic":"if t == 0 or not features.requires_grad" in apg,
                        "no_apg_override_in_lebt":'== "QMC-GC-C003-APG"' not in lebt}
assert all(out["arms_registered"].values())
assert out["runner_allowlists"]["A_in_seed"] and out["runner_allowlists"]["A_in_diag"]
assert all(out["native_apg_path"].values())
if len(sys.argv)>3:
    env=json.load(open(sys.argv[1],encoding="utf-8"))
    out["env_json"]={"GLIA_H6_RUN_SEED":env.get("GLIA_H6_RUN_SEED"),"GLIA_H6_VARIANT":env.get("GLIA_H6_VARIANT")}
    out["diag_files_exist"]={os.path.basename(sys.argv[2]):os.path.exists(sys.argv[2]),
                             os.path.basename(sys.argv[3]):os.path.exists(sys.argv[3])}
    assert str(out["env_json"]["GLIA_H6_RUN_SEED"])=="0"
    assert out["env_json"]["GLIA_H6_VARIANT"]=="QMC-GC-C003-APG"
    assert all(out["diag_files_exist"].values())
print(json.dumps(out,indent=1,sort_keys=True))
