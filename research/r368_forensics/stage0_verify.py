#!/usr/bin/env python3
"""R368 Stage 0 dynamic/static checks (no GPU)."""
import json, os, sys
from dataclasses import asdict
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r368"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
c003=asdict(candidate_h6_config("C003"))
fused=asdict(candidate_h6_config("QMC-GC-C003"))
out["config_delta"]=[k for k in c003 if c003[k]!=fused[k]]
out["variant_registered"]="QMC-GC-C003" in candidate_h6_config_ids()
out["variant_validation"]=validate_quadrature_config("QMC-GC-C003","qmc_gaussian_closure",10000,64,"full","2","0")
try:
    validate_quadrature_config("QMC-GC-C003","off",10000,64,"full","2","0")
    out["fail_closed_mode"]=False
except RuntimeError: out["fail_closed_mode"]=True
try:
    validate_quadrature_config("QMC-GC-C003","qmc_gaussian_closure",10000,64,"full","","0")
    out["fail_closed_seed"]=False
except RuntimeError: out["fail_closed_seed"]=True
cfg=fused
out["router_and_transport"]={"spectral_basis_mode":cfg["spectral_basis_mode"],
                             "use_adaptive_rank":cfg["use_adaptive_rank"],
                             "use_soft_spectral_mask":cfg["use_soft_spectral_mask"],
                             "quadrature_state_mode":cfg["quadrature_state_mode"],
                             "normal_apg_path":not cfg["disable_apg_routing"]}
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner"]={"lambda_bi_2.95":"default=2.95" in runner,
               "variant_occurrences":runner.count("QMC-GC-C003"),
               "seed_injection":'os.environ["GLIA_H6_RUN_SEED"]' in runner,
               "pgq_diag_path":'os.environ["GLIA_PGQ_DIAG_PATH"]' in runner,
               "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
assert out["config_delta"]==["quadrature_state_mode"]
assert out["variant_registered"] and out["fail_closed_mode"] and out["fail_closed_seed"]
assert out["router_and_transport"]["normal_apg_path"]
assert all(out["runner"].values())
print(json.dumps(out,indent=1,sort_keys=True))
