#!/usr/bin/env python3
"""R372 Stage 0 identity checks."""
import json, os, sys
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r372"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import validate_quadrature_config
out={}
cfg=candidate_h6_config("QMC-GC-C003-SBGCP")
out["config"]={k:getattr(cfg,k) for k in ("use_sbgcp","use_sgcp","disable_apg_routing","spectral_basis_mode","use_adaptive_rank","min_rank","max_rank","use_soft_spectral_mask","quadrature_state_mode")}
out["variant_registered"]="QMC-GC-C003-SBGCP" in candidate_h6_config_ids()
out["variant_validation"]=validate_quadrature_config("QMC-GC-C003-SBGCP","qmc_gaussian_closure",10000,64,"full","2","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
lines=runner.splitlines()
seed_idx=next(i for i,l in enumerate(lines) if "GLIA_H6_RUN_SEED" in l)
seed_line=next(l for l in lines[:seed_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
diag_idx=next(i for i,l in enumerate(lines) if "GLIA_PGQ_DIAG_PATH" in l and "os.environ" in l)
diag_line=next(l for l in lines[:diag_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
out["runner_allowlists"]={"seed_line":seed_line.strip(),"diag_line":diag_line.strip(),
                          "candidate_in_seed":"QMC-GC-C003-SBGCP" in seed_line,
                          "candidate_in_diag":"QMC-GC-C003-SBGCP" in diag_line,
                          "lambda_bi_2.95":"default=2.95" in runner,
                          "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner}
geom=open(os.path.join(REPO,"src/approach/apg_geometry.py"),encoding="utf-8").read()
apg=open(os.path.join(REPO,"src/approach/bicyc_apg.py"),encoding="utf-8").read()
lebt=open(os.path.join(REPO,"src/approach/bicyc_lebt_apg.py"),encoding="utf-8").read()
out["paths"]={"sbgcp_function":"class SplitGradientBlockConflictProtection" in geom,
              "sbgcp_route":'"QMC-GC-C003-SBGCP"' in apg,
              "sbgcp_guard":'_variant == "QMC-GC-C003-SBGCP"' in lebt,
              "c003_guard":"requires its registered C003 routing and plastic channel" in lebt,
              "mode_telemetry":"sbgcp_mode_conflict_fraction" in geom,
              "block_telemetry":"sbgcp_block_count" in geom}
assert out["variant_registered"] and all(out["runner_allowlists"][k] for k in ("candidate_in_seed","candidate_in_diag","lambda_bi_2.95","margin_off"))
assert all(out["paths"].values())
if len(sys.argv)>3:
    env=json.load(open(sys.argv[1],encoding="utf-8"))
    out["env_json"]={"GLIA_H6_RUN_SEED":env.get("GLIA_H6_RUN_SEED"),"GLIA_H6_VARIANT":env.get("GLIA_H6_VARIANT")}
    out["diag_files_exist"]={os.path.basename(sys.argv[2]):os.path.exists(sys.argv[2]),
                             os.path.basename(sys.argv[3]):os.path.exists(sys.argv[3])}
    assert str(out["env_json"]["GLIA_H6_RUN_SEED"])=="0"
    assert out["env_json"]["GLIA_H6_VARIANT"]=="QMC-GC-C003-SBGCP"
    assert all(out["diag_files_exist"].values())
print(json.dumps(out,indent=1,sort_keys=True))
