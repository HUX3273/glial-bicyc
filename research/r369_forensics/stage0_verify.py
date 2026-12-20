#!/usr/bin/env python3
"""R369 Stage 0 dynamic/static checks (no GPU)."""
import json, os, sys
from dataclasses import asdict
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r369"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
c003=asdict(candidate_h6_config("C003"))
tri=asdict(candidate_h6_config("QMC-GC-C003-C019"))
out["delta_vs_c003"]=[k for k in c003 if c003[k]!=tri[k]]
out["variant_registered"]="QMC-GC-C003-C019" in candidate_h6_config_ids()
out["variant_validation"]=validate_quadrature_config("QMC-GC-C003-C019","qmc_gaussian_closure",10000,64,"full","2","0")
try:
    validate_quadrature_config("QMC-GC-C003-C019","off",10000,64,"full","2","0")
    out["fail_closed_mode"]=False
except RuntimeError: out["fail_closed_mode"]=True
out["paths"]={"c003_router":tri["spectral_basis_mode"]=="efm_grad" and tri["use_adaptive_rank"] and tri["use_soft_spectral_mask"],
              "qmc_closure":tri["quadrature_state_mode"]=="qmc_gaussian_closure",
              "apg_identity":tri["disable_apg_routing"]}
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner"]={"lambda_bi_2.95":"default=2.95" in runner,
               "variant_occurrences":runner.count("QMC-GC-C003-C019"),
               "seed_injection":'os.environ["GLIA_H6_RUN_SEED"]' in runner,
               "pgq_diag_path":'os.environ["GLIA_PGQ_DIAG_PATH"]' in runner,
               "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
apg=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["runtime"]={"c019_detects_triple":'_variant in ("C019", "QMC-GC-C019", "QMC-GC-C003-C019")' in apg,
                "fail_closed_guard":"disable_apg_routing is inactive" in apg,
                "identity_channel":'fusion_arm = "lebt_apg_identity_plastic_channel"' in apg,
                "lebt_required":"requires the LEBT transport to remain active" in apg}
assert set(out["delta_vs_c003"])=={"quadrature_state_mode","disable_apg_routing"}
assert out["variant_registered"] and out["fail_closed_mode"]
assert all(out["paths"].values()) and all(out["runner"].values()) and all(out["runtime"].values())
print(json.dumps(out,indent=1,sort_keys=True))
