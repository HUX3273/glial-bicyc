#!/usr/bin/env python3
"""R370 Stage 0 dynamic/static checks (no GPU)."""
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
out["paths"]={"c003_router":cur["spectral_basis_mode"]=="efm_grad" and cur["use_adaptive_rank"] and cur["use_soft_spectral_mask"],
              "qmc_closure":cur["quadrature_state_mode"]=="qmc_gaussian_closure",
              "normal_apg_split":not cur["disable_apg_routing"]}
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner"]={"lambda_bi_2.95":"default=2.95" in runner,
               "variant_occurrences":runner.count("QMC-GC-C003-ODGP"),
               "seed_injection":'os.environ["GLIA_H6_RUN_SEED"]' in runner,
               "pgq_diag_path":'os.environ["GLIA_PGQ_DIAG_PATH"]' in runner,
               "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
apg=open(os.path.join(REPO,"src/approach/bicyc_apg.py"),encoding="utf-8").read()
lebt=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["runtime"]={"odgp_variant_detected":'_variant == "QMC-GC-C003-ODGP"' in lebt,
                "requires_plastic_split":"APG plastic/KD-split mode" in lebt,
                "requires_c003_basis":"requires the live C003 old discriminative basis" in apg,
                "kd_hook_identity":"_odgp_kd_hook" in apg,
                "gate_telemetry":"odgp_grad_norm_before" in apg}
assert out["variant_registered"] and all(out["paths"].values())
assert all(out["runner"].values()) and all(out["runtime"].values())
print(json.dumps(out,indent=1,sort_keys=True))
