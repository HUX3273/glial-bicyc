#!/usr/bin/env python3
"""R363 Stage 0 dynamic checks (no GPU training)."""
import json, os, sys
from types import SimpleNamespace
import numpy as np
import torch
import torch.nn as nn
BASE="/data/hxz/fsccl74_h6_autoresearch"; REPO=os.path.join(BASE,"repo_r363")
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.glia61.config import candidate_h6_config
from approach.h6_qmc_joint_decision import (
    CurrentTaskSupport, qmc_joint_decision_loss, backward_with_conflict_projection)
from approach.h6_qmc_decision_transport import _classifier_precision
from approach.pgq_state import QuadratureState, validate_quadrature_config
from approach.bicyc import Appr as OfficialAppr

out={}
cfg=candidate_h6_config("QMC-GC-JD")
out["variant_validation"]=validate_quadrature_config(
    "QMC-GC-JD", "qmc_gaussian_closure", 512, 8, "full", "3", "0")
out["variant_config"]={
 "quadrature_state_mode":cfg.quadrature_state_mode,
 "use_qmc_joint_decision_loss":cfg.use_qmc_joint_decision_loss,
 "use_qmc_decision_transport_loss":cfg.use_qmc_decision_transport_loss,
 "use_continuous_gate":cfg.use_continuous_gate,
 "use_drift_refresh":cfg.use_drift_refresh}
runner=open(os.path.join(REPO,"fsccl74","run_h6_reset.py"),encoding="utf-8").read()
out["runner_defaults"]={
 "lambda_bi_2.95":"default=2.95" in runner,
 "margin_arm_off":'default="off", choices=["off", "M0", "M1", "M2"]' in runner,
 "a_support_probes_off":'default="off", choices=["off", "on"]' in runner,
 "a_rmar_off":'default="off", choices=["off", "on"]' in runner}

# build_current_task_support parity with official create_distributions
class Images:
    def __init__(self):
        g=np.random.RandomState(5)
        self.images=(g.rand(8,4,4,3)*255).astype(np.uint8)
        self.labels=np.asarray([0]*4+[1]*4,dtype=np.int64)
class Flatten(nn.Module):
    def forward(self,x): return x.flatten(1)
transform=lambda im: torch.from_numpy(np.asarray(im).copy()).permute(2,0,1).float()/255.0
dataset=Images()
trn=SimpleNamespace(dataset=dataset,num_workers=0)
val=SimpleNamespace(dataset=SimpleNamespace(transform=transform))
model=Flatten()
class DummyOfficial:
    model=model; device=torch.device("cpu"); S=48; shrink=0.05
    adaptation_strategy="full"; task_offset=[0]
    means=torch.empty(0,48); covs=torch.empty(0,48,48); covs_raw=torch.empty(0,48,48)
    def shrink_cov(self,cov,alpha1=1.0,alpha2=0.0):
        diag_mean=torch.diagonal(cov).mean()
        eye=torch.eye(cov.shape[0]); mask=eye==0
        off=torch.mean(cov[mask]) if mask.any() else torch.tensor(0.0)
        return cov+(alpha1*diag_mean*eye)+(alpha2*off*(1-eye))+1e-8*eye
d=DummyOfficial()
OfficialAppr.create_distributions(d,0,trn,val,2)
sys.path.insert(0,"/tmp")  # not used
from approach.h6_qmc_joint_decision import build_current_task_support
appr0=SimpleNamespace(model=model,device=torch.device("cpu"),adaptation_strategy="full",shrink=0.05)
sup=build_current_task_support(appr0,trn,val)
out["current_support_parity"]={
 "mean_max_abs":float((sup.means-d.means).abs().max()),
 "cov_raw_max_abs":float((sup.covs_raw-d.covs_raw).abs().max()),
 "class_ids":sup.class_ids.tolist(),
 "shape":list(sup.means.shape),
}
assert out["current_support_parity"]["mean_max_abs"]<1e-5
assert out["current_support_parity"]["cov_raw_max_abs"]<1e-5

# joint loss gradient locality and conflict projection
torch.manual_seed(13)
dim,n_old,n_new=8,4,2
om=torch.randn(n_old,dim,requires_grad=True)
a=torch.randn(dim,dim)/np.sqrt(dim)
oc=torch.stack([a@a.t()+0.5*torch.eye(dim) for _ in range(n_old)]).detach().requires_grad_(True)
prec=torch.linalg.inv(oc.detach()).detach().requires_grad_(True)
class Appr:
    covs_inverted=prec; shrink=0.05; adaptation_strategy="full"; is_normalization=True
    device=torch.device("cpu"); _qjd_step=0
appr=Appr()
nm=torch.randn(n_new,dim,requires_grad=True)
nc=torch.stack([a@a.t()+0.5*torch.eye(dim) for _ in range(n_new)]).detach().requires_grad_(True)
nq=torch.randn(n_new,8,dim,requires_grad=True)
current=CurrentTaskSupport(means=nm,covs_raw=nc,precision=_classifier_precision(appr,nc),queries=nq,class_ids=torch.tensor([10,11]))
pgq=QuadratureState("qmc_gaussian_closure",512,dim,3,torch.device("cpu"))
adapter=nn.Sequential(nn.Linear(dim,16),nn.Tanh(),nn.Linear(16,dim))
backbone=nn.Parameter(torch.randn(dim,dim))
rng=torch.get_rng_state().clone()
loss,meta=qmc_joint_decision_loss(appr,adapter,om,oc,current,pgq)
out["rng_unchanged"]=bool(torch.equal(rng,torch.get_rng_state()))
base=sum(p.square().sum() for p in adapter.parameters())
gmeta=backward_with_conflict_projection(base,loss,adapter.parameters())
out["gradient_checks"]={
 "adapter_grads_finite":all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in adapter.parameters()),
 "decision_gradient_fraction":float(gmeta["decision_gradient_fraction"]),
 "conflict_projected":bool(gmeta.get("gradient_conflict_projected",False)),
 "backbone_grad_none":backbone.grad is None,
 "old_means_grad_none":om.grad is None,
 "old_covs_grad_none":oc.grad is None,
 "teacher_precision_grad_none":prec.grad is None,
 "new_stats_grad_none":all(t.grad is None for t in (nm,nc,nq)),
}
assert out["gradient_checks"]["adapter_grads_finite"]
assert abs(out["gradient_checks"]["decision_gradient_fraction"]-0.25)<1e-5
assert all([out["gradient_checks"]["backbone_grad_none"],out["gradient_checks"]["old_means_grad_none"],
            out["gradient_checks"]["old_covs_grad_none"],out["gradient_checks"]["teacher_precision_grad_none"],
            out["gradient_checks"]["new_stats_grad_none"]])
print(json.dumps(out,indent=1,sort_keys=True))
