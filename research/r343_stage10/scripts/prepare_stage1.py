#!/usr/bin/env python3
"""R343 Stage 1 preflight: identity, configs, Z hashes, B0 baselines, GPU status."""
import json, os, subprocess, sys
from pathlib import Path
ROOT="/data/hxz/fsccl74_h6_autoresearch"
REPO=os.path.join(ROOT,"repo_r343_stage10")
OUT=os.path.join(ROOT,"r343_stage10_outputs")
os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(REPO,"src"))
sys.path.insert(0,os.path.join(REPO,"fsccl74"))
from approach.glia61.config import FROZEN_H6_EFF, config_hash
from approach.pgq_state import derive_quadrature_seed, make_quadrature_design, tensor_sha256
import run_h6_reset as runner

EXPECTED_HEAD="ce6c8add39a05ad3e219e110a5ff2b5a34830edd"
head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
dirty=subprocess.check_output(["git","status","--porcelain"],cwd=REPO,text=True).strip()
man=runner.source_manifest(Path(REPO))
base=dict(FROZEN_H6_EFF); base["GLIA_FSCCL61_PURE_BASE"]="1"
configs=[]
for v in ("PGQ","QMC-GC"):
    cfg=dict(base); cfg["GLIA_H6_VARIANT"]=v
    configs.append({"variant":v,"run_config_hash":config_hash(cfg),
                    "diff_vs_base":["GLIA_H6_VARIANT"]})
zrows=[]
for seed in (0,1,2):
    sd=derive_quadrature_seed(seed,64)
    Z,_=make_quadrature_design(10000,64,sd)
    zrows.append({"seed":seed,"quadrature_seed":sd,"Z_sha256":tensor_sha256(Z)})
base_ok=json.load(open(os.path.join(ROOT,"r341_stage0_outputs","baseline_identity_check.json")))
gpu=subprocess.check_output(["nvidia-smi","--query-gpu=index,memory.used,utilization.gpu","--format=csv,noheader"],text=True).strip().splitlines()
out={"purpose":"R343 Stage 1 preflight (no training)","expected_head":EXPECTED_HEAD,
     "head":head,"clean_tree":not dirty,"source_manifest_sha256":man["manifest_sha256"],
     "source_manifest_files":man["n_files"],"configs":configs,"base_run_hash":config_hash(base),
     "Z_by_seed":zrows,"baseline_10ep_all_ok":base_ok["all_ok"],
     "baseline_10ep_cells":sum(1 for c in base_ok["cells"] if c["budget_ep"]==10),
     "gpu":gpu,
     "all_ok": head==EXPECTED_HEAD and not dirty and base_ok["all_ok"]
              and all(c["diff_vs_base"]==["GLIA_H6_VARIANT"] for c in configs)
              and base_ok["n_cells"]==12}
json.dump(out,open(os.path.join(OUT,"stage1_preflight.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({k:out[k] for k in ("head","clean_tree","source_manifest_sha256","configs","Z_by_seed","baseline_10ep_all_ok","baseline_10ep_cells","all_ok")},indent=1))
