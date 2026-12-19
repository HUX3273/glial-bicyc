#!/usr/bin/env python3
"""Recompute R348 verdict/JSON from saved CSVs (no re-audit)."""
import json, os, subprocess
import pandas as pd

OUT="/data/hxz/fsccl74_h6_autoresearch/r348_repair"
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r343_stage10"
EPS=(1e-4,1e-3,1e-2,3e-2)
b=pd.read_csv(os.path.join(OUT,"stage0b_boundary_metrics_v2.csv"))
d=pd.read_csv(os.path.join(OUT,"stage0c_directional.csv"))
boot=pd.read_csv(os.path.join(OUT,"stage0c_class_bootstrap.csv"))
blk=pd.read_csv(os.path.join(OUT,"blocked_boundaries_v2.csv"))

n_valid=len(b)
frac_teacher_worse=float((b["gc_boot_hi"]<0).sum())/n_valid if n_valid else 0.0
n_above=int(b["profile_above_floor"].sum())
grad_fail=int((~b["gradient_finite_nonzero"]).sum())
deriv_fail=int((~b["deriv_consistent"]).sum())
n_neg=int((d["delta"]<0).sum()); n_pos=int((d["delta"]>0).sum()); n_zero=int((d["delta"]==0).sum())
frac_neg=n_neg/len(d) if len(d) else 0.0
boot_improve=int((boot["hi"]<0).sum()); boot_harm=int((boot["lo"]>0).sum())
harm_gc=int((b["gc_top1_step_delta"]<-0.01).sum())
harm_a0=int((b["a0_loss_step_delta"]>0.05*b["a0_loss_before_step"].abs().clip(lower=1e-8)).sum())
src_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
src_dirty=subprocess.check_output(["git","status","--porcelain"],cwd=REPO,text=True).strip()

if src_dirty or grad_fail or deriv_fail: verdict="BLOCKED_IMPLEMENTATION"
elif frac_teacher_worse>0.5: verdict="FAIL_TEACHER_UNRELIABLE"
elif n_above==0: verdict="FAIL_SCORE_ALREADY_CLOSED"
elif frac_neg>0.75 and boot_improve>0 and boot_harm==0 and harm_gc==0 and harm_a0==0:
    verdict="PASS_DSP_OFFLINE_FEASIBILITY"
elif frac_neg<0.25 and boot_harm>boot_improve: verdict="FAIL_GRADIENT_PATH"
else: verdict="INCONCLUSIVE"

dsum={"n":len(d),"n_negative":n_neg,"n_positive":n_pos,"n_zero":n_zero,
      "mean":float(d["delta"].mean()),"median":float(d["delta"].median())}
perproto={}
for proto in ("P0","P3"):
    s=b[b.protocol==proto]; sd=d[d.protocol==proto]
    perproto[proto]={"n_boundaries":int(len(s)),
        "teacher_gc_top1_mean":float(s["teacher_gc_top1"].mean()),
        "student_gc_top1_mean":float(s["student_gc_top1"].mean()),
        "profile_mse_mean":float(s["profile_mse"].mean()),
        "grad_ratio_median":float(s["grad_ratio"].median()),
        "grad_cosine_median":float(s["grad_cosine"].median()),
        "directional":{"n":len(sd),"n_negative":int((sd["delta"]<0).sum()),
                       "n_positive":int((sd["delta"]>0).sum())}}

# read preservation hashes from the (partial) v2 json if present else from R347 dir
import hashlib
def sha(p): return hashlib.sha256(open(p,"rb").read()).hexdigest()
r347="/data/hxz/fsccl74_h6_autoresearch/r347_offline"
preserved={fn:sha(os.path.join(r347,fn)) for fn in ("stage0a_capsule_audit.csv","stage0b_boundary_metrics.csv","stage0c_gradient_metrics.csv","dsp_offline_result.json") if os.path.isfile(os.path.join(r347,fn))}
inp={}
for p in (os.path.join(REPO,"src","approach","pgq_state.py"),
          os.path.join(REPO,"research","r345_stage0","scripts","score_helper.py"),
          os.path.join(REPO,"research","r346_capsules","scripts","capsule.py")):
    if os.path.isfile(p): inp[os.path.basename(p)]=sha(p)

result={"verdict":verdict,"parent_head":"eb6121440a3981e0c8feb4a32df69cd000cf6cf1",
        "source_head":src_head,"source_dirty":bool(src_dirty),
        "n_valid_boundaries":n_valid,"n_blocked":len(blk),
        "preserved_r347_sha256":preserved,"input_sha256":inp,
        "constants":{"RUN_SEED":0,"S":64,"FLOOR":1e-3,"ALPHA":1.0,"BETA":1.0,
                     "EPS_SWEEP":list(EPS),"node_sets":["F_fit","U_train","U_hold0","U_hold1","U_hold2","U_hold3"],
                     "node_set_derivation":"run_seed+S offsets only; never protocol/task"},
        "teacher_worse_boundaries":int((b["gc_boot_hi"]<0).sum()),"teacher_worse_fraction":frac_teacher_worse,
        "profile_above_floor_boundaries":n_above,
        "gradient_failures":grad_fail,"derivative_failures":deriv_fail,
        "directional_summary":dsum,"directional_frac_negative":frac_neg,
        "boot_stable_improve":boot_improve,"boot_stable_harm":boot_harm,
        "harm_gc_boundaries":harm_gc,"harm_a0_boundaries":harm_a0,
        "per_protocol":perproto}
json.dump(result,open(os.path.join(OUT,"dsp_offline_result_v2.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"verdict":verdict,"n_valid":n_valid,"teacher_worse_frac":round(frac_teacher_worse,3),
    "profile_above":n_above,"grad_fail":grad_fail,"deriv_fail":deriv_fail,
    "directional":dsum,"boot_improve":boot_improve,"boot_harm":boot_harm,
    "harm_gc":harm_gc,"harm_a0":harm_a0},indent=1))
