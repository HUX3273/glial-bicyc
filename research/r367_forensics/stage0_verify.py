#!/usr/bin/env python3
"""R367 Stage 0 dynamic/static checks (no GPU training)."""
import json, os, sys
from dataclasses import asdict
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r367"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
qmc=asdict(candidate_h6_config("QMC-GC"))
fused=asdict(candidate_h6_config("QMC-GC-C019"))
out["config_delta"]=[k for k in qmc if qmc[k]!=fused[k]]
out["variant_registered"]="QMC-GC-C019" in candidate_h6_config_ids()
out["variant_validation"]=validate_quadrature_config("QMC-GC-C019","qmc_gaussian_closure",10000,64,"full","2","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner"]={"lambda_bi_2.95":"default=2.95" in runner,
               "variant_occurrences":runner.count("QMC-GC-C019"),
               "seed_injection":'os.environ["GLIA_H6_RUN_SEED"]' in runner,
               "pgq_diag_path":'os.environ["GLIA_PGQ_DIAG_PATH"]' in runner,
               "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
apg=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["runtime_wiring"]={"c019_variant_detects_fusion":'_variant in ("C019", "QMC-GC-C019")' in apg,
                       "fail_closed_guard":"disable_apg_routing is inactive" in apg,
                       "identity_channel":'fusion_arm = "lebt_apg_identity_plastic_channel"' in apg,
                       "lebt_required":"requires the LEBT transport to remain active" in apg}
assert out["config_delta"]==["disable_apg_routing"]
assert out["variant_registered"]
assert out["runner"]["seed_injection"] and out["runner"]["pgq_diag_path"]
assert all(out["runtime_wiring"].values())
print(json.dumps(out,indent=1,sort_keys=True))
