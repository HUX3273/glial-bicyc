#!/usr/bin/env python3
"""R366 Stage 0 dynamic checks (no GPU training)."""
import json, os, sys
from types import SimpleNamespace
import numpy as np
import torch
import torch.nn as nn
REPO="/data/hxz/fsccl74_h6_autoresearch/repo_r366"
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config
from approach.pgq_state import validate_quadrature_config, QuadratureState
from approach.h6_qmc_joint_decision import (
    CurrentTaskSupport, qmc_joint_decision_loss, backward_with_conflict_projection)
from approach.h6_qmc_decision_transport import _classifier_precision
out={}
cfg=candidate_h6_config("QMC-GC-GBJD")
out["candidate_config"]={k:getattr(cfg,k,"absent") for k in (
    "quadrature_state_mode","use_qmc_joint_decision_loss","use_qmc_joint_decision_group_balance",
    "use_qmc_decision_transport_loss","use_qmc_temporal_adjustment",
    "use_qmc_adapter_cycle","use_continuous_gate","use_drift_refresh")}
out["candidate_config"]["tal_absent"]=not hasattr(cfg,"use_qmc_temporal_adjustment")
out["candidate_config"]["cycle_absent"]=not hasattr(cfg,"use_qmc_adapter_cycle")
jd=candidate_h6_config("QMC-GC-JD")
out["historical_jd_config"]={k:getattr(jd,k) for k in (
    "use_qmc_joint_decision_loss","use_qmc_joint_decision_group_balance")}
out["variant_validation"]=validate_quadrature_config("QMC-GC-GBJD","qmc_gaussian_closure",512,8,"full","3","0")
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner"]={"lambda_bi_2.95":"default=2.95" in runner,
               "margin_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner,
               "probes_off":'default="off", choices=["off", "on"]' in runner,
               "variant_occurrences":runner.count("QMC-GC-GBJD")}
# loss formula and RNG
torch.manual_seed(17)
dim,n_old,n_new=8,5,2
om=torch.randn(n_old,dim)
a=torch.randn(dim,dim)/np.sqrt(dim)
oc=torch.stack([a@a.t()+0.5*torch.eye(dim) for _ in range(n_old)])
class Appr:
    covs_inverted=torch.stack([torch.linalg.inv(c) for c in oc])
    shrink=0.05; adaptation_strategy="full"; is_normalization=True
    device=torch.device("cpu"); _qjd_step=0
appr=Appr()
nm=torch.randn(n_new,dim)+0.4
nc=torch.stack([a@a.t()+0.5*torch.eye(dim) for _ in range(n_new)])
nq=torch.randn(n_new,8,dim)+nm.unsqueeze(1)
current=CurrentTaskSupport(means=nm,covs_raw=nc,precision=_classifier_precision(appr,nc),
                           queries=nq,class_ids=torch.tensor([20,21]))
pgq=QuadratureState("qmc_gaussian_closure",512,dim,3,torch.device("cpu"))
adapter=nn.Sequential(nn.Linear(dim,24),nn.Tanh(),nn.Linear(24,dim))
rng=torch.get_rng_state().clone()
loss,meta=qmc_joint_decision_loss(appr,adapter,om,oc,current,pgq,group_balance=True)
out["loss_formula"]={"group_balance":bool(meta["group_balance"]),
                     "loss":float(loss.detach()),
                     "old":float(meta["old_group_loss"]),"new":float(meta["new_group_loss"]),
                     "abs_diff_vs_half_sum":abs(float(loss.detach())-0.5*(float(meta["old_group_loss"])+float(meta["new_group_loss"]))),
                     "rng_unchanged":bool(torch.equal(rng,torch.get_rng_state()))}
assert out["loss_formula"]["abs_diff_vs_half_sum"]<1e-6
# gradient locality + conflict projection
base=sum(p.square().sum() for p in adapter.parameters())
g=backward_with_conflict_projection(base,loss,adapter.parameters())
out["gradient"]={"adapter_finite":all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in adapter.parameters()),
                 "fraction":float(g["decision_gradient_fraction"])}
assert abs(out["gradient"]["fraction"]-0.25)<1e-6
# static path wiring
lebt=open(os.path.join(REPO,"src/approach/bicyc_lebt.py"),encoding="utf-8").read()
out["path_wiring"]={"group_balance_flag_count":lebt.count("use_qmc_joint_decision_group_balance"),
                    "group_balance_call_count":lebt.count("group_balance=bool(")}
assert out["path_wiring"]["group_balance_call_count"]==2
print(json.dumps(out,indent=1,sort_keys=True))
