#!/usr/bin/env python3
"""R364 Stage 0 dynamic checks (no GPU training)."""
import json, os, sys
import torch
import torch.nn as nn
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r364"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config
from approach.pgq_state import validate_quadrature_config
from approach.h6_qmc_joint_decision import (
    _qmc_cycle_loss, backward_with_conflict_projection, temporal_adjusted_cross_entropy)
from types import SimpleNamespace

out={}
cfg=candidate_h6_config("QMC-GC-TCJD")
out["candidate_config"]={k:getattr(cfg,k) for k in (
    "quadrature_state_mode","use_qmc_joint_decision_loss","use_qmc_temporal_adjustment",
    "use_qmc_adapter_cycle","use_qmc_decision_transport_loss","use_continuous_gate","use_drift_refresh")}
out["r363_config_unchanged"]={k:getattr(candidate_h6_config("QMC-GC-JD"),k) for k in (
    "use_qmc_joint_decision_loss","use_qmc_temporal_adjustment","use_qmc_adapter_cycle")}
out["variant_validation"]=validate_quadrature_config(
    "QMC-GC-TCJD","qmc_gaussian_closure",512,8,"full","3","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner_defaults"]={"lambda_bi_2.95":"default=2.95" in runner,
                        "margin_arm_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner,
                        "probes_off":'default="off", choices=["off", "on"]' in runner}
# temporal: Q expansion and absent-old protection covered by unit tests; add fixed-point check
lam=0.995; qmax=lam/(1-lam); n_old=4; n_new=2
appr=SimpleNamespace()
logits=torch.randn(12,n_old+n_new)
targets=torch.arange(n_old+n_new).repeat(2)[:12]
stream=torch.tensor([20,21]*6)
loss,meta=temporal_adjusted_cross_entropy(logits,targets,stream,torch.tensor([20,21]),n_old,appr)
out["temporal_fixed_point"]={"loss_finite":bool(torch.isfinite(loss)),
                             "old_weight":float(meta["temporal_old_weight_mean"]),
                             "new_weight":float(meta["temporal_new_weight_mean"]),
                             "q_len":int(appr._qjd_temporal_Q.numel())}
assert out["temporal_fixed_point"]["q_len"]==n_old+n_new
# cycle: D_g frozen, gradient reaches A_g only
A=nn.Sequential(nn.Linear(8,16),nn.Tanh(),nn.Linear(16,8))
D=nn.Sequential(nn.Linear(8,16),nn.Tanh(),nn.Linear(16,8))
for p in D.parameters(): p.requires_grad_(False)
old_q=torch.randn(6,8); new_q=torch.randn(6,8)
cyc=_qmc_cycle_loss(A,D,old_q,new_q,None)
cyc.backward()
out["cycle_gradient"]={"cycle_finite":bool(torch.isfinite(cyc)),
                       "A_grads_finite":all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in A.parameters()),
                       "A_grad_nonzero":any(p.grad is not None and float(p.grad.abs().sum())>0 for p in A.parameters()),
                       "D_grad_none":all(p.grad is None for p in D.parameters())}
assert all(out["cycle_gradient"][k] for k in ("cycle_finite","A_grads_finite","A_grad_nonzero","D_grad_none"))
# 25% conflict projection
p=nn.Parameter(torch.tensor([0.5,0.5]))
base=(p[0]-1.0).square(); dec=(p[0]+1.0).square()+(p[1]-1.0).square()
g=backward_with_conflict_projection(base,dec,[p])
out["conflict_projection"]={"fraction":float(g["decision_gradient_fraction"]),
                            "projected":bool(g.get("gradient_conflict_projected",False)),
                            "grad_finite":bool(torch.isfinite(p.grad).all())}
assert abs(out["conflict_projection"]["fraction"]-0.25)<1e-6
# static integration check
src=open(os.path.join(REPO,"src/approach/bicyc_lebt.py"),encoding="utf-8").read()
out["integration"]={"use_qmc_adapter_cycle_occurrences":src.count("use_qmc_adapter_cycle"),
                    "cycle_state_occurrences":src.count("_joint_cycle_state"),
                    "joint_loss_occurrences":src.count("qmc_joint_decision_loss")}
assert out["integration"]["use_qmc_adapter_cycle_occurrences"]>=4
assert out["integration"]["cycle_state_occurrences"]>=4
print(json.dumps(out,indent=1,sort_keys=True))
