#!/usr/bin/env python3
"""R341 Stage 0 resolved-config identity check (no training)."""
import json, os, sys
ROOT="/data/hxz/fsccl74_h6_autoresearch"
sys.path.insert(0, os.path.join(ROOT,"repo_r341_stage0","src"))
from approach.glia61.config import FROZEN_H6_EFF, config_hash, candidate_h6_config
from approach.bicyc import Appr as OfficialAppr
OUT=os.path.join(ROOT,"r341_stage0_outputs")
base=dict(FROZEN_H6_EFF); base["GLIA_FSCCL61_PURE_BASE"]="1"
rows=[]
for v in ("legacy","PGQ","QMC-GC"):
    cfg=dict(base)
    if v!="legacy": cfg["GLIA_H6_VARIANT"]=v
    h=config_hash(cfg)
    diff_keys=sorted(set(cfg)^set(base) | {k for k in cfg if k in base and cfg[k]!=base[k]})
    rows.append({"variant":v,"run_config_hash":h,"diff_vs_h6_base":diff_keys,
                 "n_keys":len(cfg)})
ns,_=OfficialAppr.extra_parser([])
args_defaults={"N":int(ns.N),"S":int(ns.S),"adaptation_strategy":str(ns.adaptation_strategy),
               "classifier":str(ns.classifier),"normalize":bool(ns.normalize),
               "shrink":float(ns.shrink),"lambda_bi":getattr(ns,"lambda_bi",None)}
runner=open(os.path.join(ROOT,"repo_r341_stage0","fsccl74","run_h6_reset.py"),encoding="utf-8").read()
static={
 "runner_has_no_N_override": '"--N"' not in runner,
 "runner_passes_S_64": '"--S", "64"' in runner,
 "runner_passes_bayes": '"--classifier", "bayes"' in runner,
 "runner_passes_normalize": '"--normalize"' in runner,
 "runner_passes_lambda_bi": '"--lambda-bi", str(args.lambda_bi)' in runner,
 "runner_sets_run_seed_env": 'GLIA_H6_RUN_SEED' in runner,
 "runner_sets_pgq_diag_paths": 'GLIA_PGQ_DIAG_PATH' in runner and 'GLIA_PGQ_EVAL_DIAG_PATH' in runner,
}
pgq=candidate_h6_config("PGQ"); qmc=candidate_h6_config("QMC-GC")
switches={k:getattr(pgq,k) for k in ("quadrature_state_mode","use_continuous_gate","use_drift_refresh",
 "use_cov_shrinkage","use_angular_scc","use_bayes_temp_calib","use_entropy_fusion",
 "use_posterior_transport","use_angular_transport_target","disable_apg_routing","use_readout_metric_transport")}
out={"purpose":"R341 Stage 0 resolved config identity (no training)",
     "base_frozen_hash":config_hash(FROZEN_H6_EFF),
     "base_run_hash_legacy":rows[0]["run_config_hash"],
     "variants":rows,"appr_defaults":args_defaults,"runner_static_checks":static,
     "pgq_switches":switches,"qmc_mode":qmc.quadrature_state_mode,
     "all_ok": all(r["diff_vs_h6_base"]==["GLIA_H6_VARIANT"] for r in rows[1:])
              and all(static.values()) and args_defaults["N"]==10000
              and args_defaults["S"]==64 and args_defaults["adaptation_strategy"]=="full"
              and args_defaults["classifier"]=="bayes" and static["runner_passes_normalize"]
              and switches["quadrature_state_mode"]=="persistent"
              and qmc.quadrature_state_mode=="qmc_gaussian_closure"}
with open(os.path.join(OUT,"config_check.json"),"w",encoding="utf-8") as fh: json.dump(out,fh,indent=1,sort_keys=True)
print(json.dumps({"all_ok":out["all_ok"],"hashes":[r["run_config_hash"] for r in rows],"defaults":args_defaults},indent=1))
