#!/usr/bin/env python3
"""R370 Stage 0 candidate-specific identity verification at fixed HEAD 412debe."""
import json, os, sys
from dataclasses import asdict
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r370"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
prev=asdict(candidate_h6_config("QMC-GC-C003-C019"))
cur=asdict(candidate_h6_config("QMC-GC-C003-ODGP"))
out["delta_vs_r369"]=[k for k in prev if prev[k]!=cur[k]]
out["variant_registered"]="QMC-GC-C003-ODGP" in candidate_h6_config_ids()
out["variant_validation"]=validate_quadrature_config("QMC-GC-C003-ODGP","qmc_gaussian_closure",10000,64,"full","2","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
lines=runner.splitlines()
seed_idx=next(i for i,l in enumerate(lines) if "GLIA_H6_RUN_SEED" in l)
seed_line=next(l for l in lines[:seed_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
diag_idx=next(i for i,l in enumerate(lines) if "GLIA_PGQ_DIAG_PATH" in l and "os.environ" in l)
diag_line=next(l for l in lines[:diag_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
out["runner_allowlists"]={"seed_line":seed_line.strip(),"diag_line":diag_line.strip(),
                          "candidate_in_seed":"QMC-GC-C003-ODGP" in seed_line,
                          "candidate_in_diag":"QMC-GC-C003-ODGP" in diag_line,
                          "lambda_bi_2.95":"default=2.95" in runner,
                          "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
out["paths"]={"c003_router":cur["spectral_basis_mode"]=="efm_grad" and cur["use_adaptive_rank"] and cur["use_soft_spectral_mask"],
              "qmc_closure":cur["quadrature_state_mode"]=="qmc_gaussian_closure",
              "normal_apg_split":not cur["disable_apg_routing"]}
apg=open(os.path.join(REPO,"src/approach/bicyc_apg.py"),encoding="utf-8").read()
lebt=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["runtime"]={"odgp_variant_detected":'_variant == "QMC-GC-C003-ODGP"' in lebt,
                "requires_plastic_split":"APG plastic/KD-split mode" in lebt,
                "requires_c003_basis":"requires the live C003 old discriminative basis" in apg,
                "kd_hook_identity":"_odgp_kd_hook" in apg,
                "gate_telemetry":"odgp_grad_norm_before" in apg}
if len(sys.argv)>1:
    env=json.load(open(sys.argv[1],encoding="utf-8"))
    out["env_json"]={"GLIA_H6_RUN_SEED":env.get("GLIA_H6_RUN_SEED"),
                     "GLIA_H6_VARIANT":env.get("GLIA_H6_VARIANT")}
    if len(sys.argv)>3:
        out["diag_files_exist"]={os.path.basename(sys.argv[2]):os.path.exists(sys.argv[2]),
                                 os.path.basename(sys.argv[3]):os.path.exists(sys.argv[3])}
assert out["variant_registered"] and all(out["paths"].values()) and all(out["runtime"].values())
assert out["runner_allowlists"]["candidate_in_seed"] and out["runner_allowlists"]["candidate_in_diag"]
if len(sys.argv)>1:
    assert str(out["env_json"]["GLIA_H6_RUN_SEED"])=="0"
    assert out["env_json"]["GLIA_H6_VARIANT"]=="QMC-GC-C003-ODGP"
    if len(sys.argv)>3:
        assert all(out["diag_files_exist"].values())
print(json.dumps(out,indent=1,sort_keys=True))
