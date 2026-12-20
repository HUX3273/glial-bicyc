#!/usr/bin/env python3
"""R365 Stage 0 dynamic checks (no GPU training)."""
import json, os, sys
from types import SimpleNamespace
import torch
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r365"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config
from approach.pgq_state import validate_quadrature_config
from approach.h6_qmc_joint_decision import temporal_adjusted_cross_entropy, backward_with_conflict_projection
out={}
cfg=candidate_h6_config("QMC-GC-JDTAL")
out["candidate_config"]={k:getattr(cfg,k) for k in (
    "quadrature_state_mode","use_qmc_joint_decision_loss","use_qmc_temporal_adjustment",
    "use_qmc_decision_transport_loss","use_continuous_gate","use_drift_refresh")}
out["cycle_field_absent"]=not hasattr(cfg,"use_qmc_adapter_cycle")
out["r363_config"]={k:getattr(candidate_h6_config("QMC-GC-JD"),k) for k in (
    "use_qmc_joint_decision_loss","use_qmc_temporal_adjustment")}
out["variant_validation"]=validate_quadrature_config("QMC-GC-JDTAL","qmc_gaussian_closure",512,8,"full","3","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner_defaults"]={"lambda_bi_2.95":"default=2.95" in runner,
                        "margin_arm_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner,
                        "probes_off":'default="off", choices=["off", "on"]' in runner,
                        "variant_registered":runner.count("QMC-GC-JDTAL")>=4}
# temporal dynamic check: fixed point finite, Q expands, old weight decays
lam=0.995; qmax=lam/(1-lam); n_old=4; n_new=2
appr=SimpleNamespace()
logits=torch.randn(12,n_old+n_new)
targets=torch.arange(n_old+n_new).repeat(2)[:12]
stream=torch.tensor([20,21]*6)
loss,meta=temporal_adjusted_cross_entropy(logits,targets,stream,torch.tensor([20,21]),n_old,appr)
out["temporal"]={"loss_finite":bool(torch.isfinite(loss)),"q_len":int(appr._qjd_temporal_Q.numel()),
                 "old_weight":float(meta["temporal_old_weight_mean"]),"new_weight":float(meta["temporal_new_weight_mean"])}
# conflict projection
p=nn.Parameter(torch.tensor([0.5,0.5])) if False else None
import torch.nn as nn
p=nn.Parameter(torch.tensor([0.5,0.5]))
g=backward_with_conflict_projection((p[0]-1.0).square(),(p[0]+1.0).square()+(p[1]-1.0).square(),[p])
out["conflict_projection"]={"fraction":float(g["decision_gradient_fraction"]),"finite":bool(torch.isfinite(p.grad).all())}
# static: no cycle code, stream labels wired in both paths
joint_src=open(os.path.join(REPO,"src/approach/h6_qmc_joint_decision.py"),encoding="utf-8").read()
lebt_src=open(os.path.join(REPO,"src/approach/bicyc_lebt.py"),encoding="utf-8").read()
out["cycle_absent"]={"no_cycle_loss_fn":"_qmc_cycle_loss" not in joint_src,
                     "no_cycle_flag":"use_qmc_adapter_cycle" not in joint_src and "use_qmc_adapter_cycle" not in lebt_src,
                     "no_D_g_param":"D_g=None" not in joint_src}
out["label_wiring"]={"stream_targets_call_count":lebt_src.count("stream_targets=targets")}
assert out["cycle_field_absent"] and all(out["cycle_absent"].values())
assert out["label_wiring"]["stream_targets_call_count"]==2
assert abs(out["conflict_projection"]["fraction"]-0.25)<1e-6
print(json.dumps(out,indent=1,sort_keys=True))
