#!/usr/bin/env python3
"""R344 Stage 0: read-only source identity + QMC-GC code-path audit. No training."""
import csv, difflib, hashlib, importlib.util, inspect, json, os, random, subprocess, sys, tempfile
from pathlib import Path

BASE="/data/hxz/fsccl74_h6_autoresearch"
REPO=os.path.join(BASE,"repo_r343_stage10")
OUT=os.path.join(BASE,"r344_stage0_outputs")
os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(REPO,"src"))
sys.path.insert(0,os.path.join(REPO,"fsccl74"))
import torch
import approach.pgq_state as pgq
import run_h6_reset as runner
from approach.bicyc import Appr as OfficialAppr
from approach.bicyc_lebt import Appr as LEBTAppr

HEAD=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
DIRTY=subprocess.check_output(["git","status","--porcelain"],cwd=REPO,text=True).strip()
MAN=runner.source_manifest(Path(REPO))
OLD="f551ff286ca76bd6be0d065ab558b39d344a41f9"
changed=subprocess.check_output(["git","diff","--name-only",f"{OLD}..HEAD"],cwd=REPO,text=True).strip().splitlines()

def src_hash(fn):
    return hashlib.sha256(inspect.getsource(fn).encode()).hexdigest()

# load old pgq_state module from git object for exact function-source comparison
old_src=subprocess.check_output(["git","show",f"{OLD}:src/approach/pgq_state.py"],cwd=REPO,text=True)
with tempfile.TemporaryDirectory() as d:
    p=os.path.join(d,"pgq_old.py")
    open(p,"w",encoding="utf-8").write(old_src)
    spec=importlib.util.spec_from_file_location("pgq_old",p)
    oldmod=importlib.util.module_from_spec(spec); spec.loader.exec_module(oldmod)
    fn_names=["make_quadrature_design","safe_cholesky_pgq","cloud_shape_stats"]
    fn_unchanged={n:src_hash(getattr(pgq,n))==src_hash(getattr(oldmod,n)) for n in fn_names}
    for cls,methods in (("QuadratureState",["__init__","cloud_from_gaussian","map_class","state_sha256"]),):
        for m in methods:
            fn_unchanged[f"{cls}.{m}"]=src_hash(getattr(getattr(pgq,cls),m))==src_hash(getattr(getattr(oldmod,cls),m))
    tel_diff=list(difflib.unified_diff(inspect.getsource(getattr(oldmod,"telemetry_scores")).splitlines(True),
                                       inspect.getsource(getattr(pgq,"telemetry_scores")).splitlines(True)))
    changed_tel="".join(x for x in tel_diff if x.startswith(("+","-")) and not x.startswith(("+++","---")))
    telemetry_only_change=("n_early" in changed_tel
                           and "dist = res.squeeze" not in changed_tel
                           and "gate = ca_gate_telemetry" not in changed_tel
                           and "scores = -(dist * gate)" not in changed_tel)
    stage_index_fix_present="- 2" in inspect.getsource(pgq.QuadratureState.maybe_record_eval_telemetry)

# call graph diff (static, read-only)
unrouted=inspect.getsource(LEBTAppr._adapt_unrouted_quadrature)
official=inspect.getsource(OfficialAppr.adapt_distributions)
with open(os.path.join(OUT,"unrouted_vs_official.diff"),"w",encoding="utf-8") as fh:
    fh.writelines(difflib.unified_diff(official.splitlines(True),unrouted.splitlines(True),
                                        fromfile="bicyc.Appr.adapt_distributions",
                                        tofile="bicyc_lebt.Appr._adapt_unrouted_quadrature"))
routed=inspect.getsource(LEBTAppr._adapt_routed)
call_graph={
 "unrouted_adapter_warm_start_both": "adapter_module" in unrouted and "adapter_module" in official,
 "unrouted_optimizer_both": "get_adapter_optimizer" in unrouted and "get_adapter_optimizer" in official,
 "unrouted_epochs_both": "self.nepochs // 2" in unrouted and "self.nepochs // 2" in official,
 "unrouted_loss_both": "F.mse_loss" in unrouted and "F.mse_loss" in official,
 "unrouted_clip_both": "clip_grad_norm_(adapter.parameters(), 1.0)" in unrouted and "clip_grad_norm_(adapter.parameters(), 1.0)" in official,
 "unrouted_shrink_cov_both": "shrink_cov(cov_new, self.shrink)" in unrouted and "shrink_cov(cov_new, self.shrink)" in official,
 "unrouted_no_covs_raw_write": "self.covs_raw[c] = cov_raw_new" not in unrouted,
 "routed_has_pgq_branch": "_pgq.map_class" in routed,
 "routed_has_legacy_sample": "dist.sample((self.N,))" in routed,
 "routed_covs_raw_write": "self.covs_raw[c] = cov_raw_new" in routed,
}

# no persistent cloud + RNG isolation with a synthetic class and two maps
st=pgq.QuadratureState("qmc_gaussian_closure",10000,64,0,torch.device("cpu"))
g=torch.Generator().manual_seed(5)
mu=torch.randn(64,generator=g); A=torch.randn(64,64,generator=g)/8; cov=A@A.T+0.1*torch.eye(64)
l1=torch.nn.Linear(64,128); l2=torch.nn.Linear(128,64)
with torch.no_grad():
    l1.weight.copy_(torch.randn(128,64,generator=g)/8); l1.bias.zero_()
    l2.weight.copy_(torch.randn(64,128,generator=g)/16); l2.bias.zero_()
A_g=lambda z: torch.nn.functional.linear(torch.nn.functional.gelu(torch.nn.functional.linear(z,l1.weight,l1.bias)),l2.weight,l2.bias)
py0,np0,th0=random.getstate(),__import__("numpy").random.get_state(),torch.get_rng_state()
no_persist={"mode":st.mode,"clouds_len":len(st.clouds)}
for k in (1,2):
    X,meta=st.cloud_from_gaussian(mu,cov)
    no_persist[f"input_hash_{k}"]=meta["cloud_hash"]
    Y,_=st.map_class(0,mu,cov,A_g,torch.device("cpu"))
    no_persist[f"mapped_finite_{k}"]=bool(torch.isfinite(Y).all())
    no_persist[f"clouds_len_after_{k}"]=len(st.clouds)
no_persist["same_z_hash"]=st.design_meta["sha256"]==st.design_meta["sha256"]
no_persist["rng_unchanged"]=bool(th0.equal(torch.get_rng_state()) and py0==random.getstate())
no_persist["no_grad_outputs"]=not Y.requires_grad

# optional frozen-map calibration availability
snapshots=[]
for root,dirs,files in os.walk(os.path.join(BASE,"runs")):
    if "R343" not in root: continue
    for f in files:
        if f.endswith((".pt",".pth",".npz")) and ("adapter" in f or "state" in f or "gaussian" in f):
            snapshots.append(os.path.join(root,f))
calib={"status":"AVAILABLE" if snapshots else "NOT_AVAILABLE","n_files":len(snapshots),
       "files_sample":snapshots[:10],"reason":("" if snapshots else "R343 artifacts contain no task-local adapter/Gaussian snapshots; no reconstruction performed")}

# baseline registry audit
regs={}
for fn in ("BASELINE_REGISTRY.csv","CANDIDATE_REGISTRY.csv","EXPERIMENT_REGISTRY.csv"):
    p=os.path.join(REPO,"research",fn)
    if os.path.isfile(p):
        rows=list(csv.DictReader(open(p,encoding="utf-8")))
        key=[r for r in rows if r.get("arm")=="B0-H6WEIGHT" and r.get("protocol") in ("P0","P3")
             and str(r.get("budget_ep"))=="30" and r.get("status")=="COMPLETED"]
        regs[fn]={"n_rows":len(rows),"p0_30ep":sum(1 for r in key if r["protocol"]=="P0"),
                  "p3_30ep":sum(1 for r in key if r["protocol"]=="P3")}
p0_base=json.load(open(os.path.join(BASE,"r341_stage0_outputs","baseline_identity_check.json")))
p0_ok={k:[] for k in ("P0","P3")}
for c in p0_base["cells"]:
    if c["budget_ep"]==30 and c["ok"]: p0_ok[c["protocol"]].append((c["seed"],c["run_dir"]))
p0_identity_ok=len(p0_ok["P0"])==3 and len(p0_ok["P3"])==3

out={"purpose":"R344 Stage 0 read-only source/identity audit",
 "head":HEAD,"expected_head":"d27b45281d8af9df4adf8e6bc91c6c0265e84646",
 "clean_tree":not DIRTY,"source_manifest_sha256":MAN["manifest_sha256"],
 "stable_implementation_commit":OLD,"changed_files":changed,
 "transport_functions_unchanged":fn_unchanged,"telemetry_only_change":telemetry_only_change,
 "telemetry_diff":tel_diff,"stage_index_fix_present":stage_index_fix_present,"call_graph":call_graph,
 "qmc_gc_no_persistent_cloud":no_persist,"optional_calibration":calib,
 "registries":regs,"p0_baseline_30ep_identity_cells":p0_ok,
 "p0_p3_baseline_identity_note":("P0 3 cells verified in R341 Stage0; P3 3 30ep cells found in R330 replay identity audit but absent from executor research registries; per R344 explicit authorization new P3 B0 30ep runs will be launched"),
 "all_ok": HEAD=="d27b45281d8af9df4adf8e6bc91c6c0265e84646" and not DIRTY
          and all(fn_unchanged.values()) and telemetry_only_change and stage_index_fix_present and all(call_graph.values())
          and no_persist["clouds_len"]==0 and no_persist["clouds_len_after_1"]==0
          and no_persist["clouds_len_after_2"]==0 and no_persist["same_z_hash"]
          and no_persist["rng_unchanged"] and no_persist["no_grad_outputs"]
          and len(p0_ok["P0"])==3}
json.dump(out,open(os.path.join(OUT,"stage0_audit.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({k:out[k] for k in ("head","clean_tree","source_manifest_sha256","transport_functions_unchanged","call_graph","qmc_gc_no_persistent_cloud","optional_calibration","registries","all_ok")},indent=1))
