#!/usr/bin/env python3
"""R362 Stage 0 dynamic identity/correctness checks (no GPU training)."""
import json, os, sys
import torch
import torch.nn as nn
sys.path.insert(0, os.path.join(os.getcwd(), "src"))
from approach.glia61.config import candidate_h6_config
from approach.h6_qmc_decision_transport import (
    qmc_decision_transport_loss, backward_with_decision_budget, _official_scores)
from approach.pgq_state import QuadratureState

out = {}
cfg = candidate_h6_config("QMC-GC-DS")
out["variant_config"] = {
    "quadrature_state_mode": cfg.quadrature_state_mode,
    "use_qmc_decision_transport_loss": cfg.use_qmc_decision_transport_loss,
    "use_continuous_gate": cfg.use_continuous_gate,
    "use_drift_refresh": cfg.use_drift_refresh,
}
# runner defaults from source
runner = open("fsccl74/run_h6_reset.py", encoding="utf-8").read()
out["runner_defaults"] = {
    "lambda_bi_2.95": 'default=2.95' in runner,
    "margin_arm_off": 'default="off", choices=["off", "M0", "M1", "M2"]' in runner,
    "a_support_probes_off": 'default="off", choices=["off", "on"]' in runner,
}

dim, n_cls = 8, 5
torch.manual_seed(7)
means = torch.randn(n_cls, dim, requires_grad=True)
a = torch.randn(dim, dim) / (dim ** 0.5)
covs = torch.stack([a @ a.t() + 0.5 * torch.eye(dim) for _ in range(n_cls)])
covs = covs.detach().requires_grad_(True)
prec = torch.linalg.inv(covs.detach()).detach().requires_grad_(True)
z_new = torch.randn(16, dim, requires_grad=True)
class Appr:
    covs_inverted = prec
    shrink = 0.0
    adaptation_strategy = "full"
    is_normalization = True
    _qds_step = 0
appr = Appr()
adapter = nn.Sequential(nn.Linear(dim, 16), nn.GELU(), nn.Linear(16, dim))
backbone = nn.Parameter(torch.randn(dim, dim))
pgq = QuadratureState("qmc_gaussian_closure", 512, dim, 3, torch.device("cpu"))
rng_before = torch.get_rng_state().clone()
loss, meta = qmc_decision_transport_loss(appr, adapter, means, covs, z_new, pgq)
rng_after = torch.get_rng_state().clone()
out["loss_meta"] = {k: str(v) if not isinstance(v, (int, float, bool, type(None))) else v
                    for k, v in meta.items()}
out["rng_unchanged"] = bool(torch.equal(rng_before, rng_after))
assert loss is not None
base = sum(p.square().sum() for p in adapter.parameters())
gmeta = backward_with_decision_budget(base, loss, adapter.parameters())
out["gradient_checks"] = {
    "adapter_grads_finite": all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in adapter.parameters()),
    "decision_gradient_fraction": float(gmeta["decision_gradient_fraction"]),
    "backbone_grad_none": backbone.grad is None,
    "old_means_grad_none": means.grad is None,
    "old_covs_grad_none": covs.grad is None,
    "teacher_precision_grad_none": prec.grad is None,
    "current_features_grad_none": z_new.grad is None,
}
assert out["gradient_checks"]["adapter_grads_finite"]
assert abs(out["gradient_checks"]["decision_gradient_fraction"] - 0.25) < 1e-6
assert all([out["gradient_checks"]["backbone_grad_none"], out["gradient_checks"]["old_means_grad_none"],
            out["gradient_checks"]["old_covs_grad_none"], out["gradient_checks"]["teacher_precision_grad_none"],
            out["gradient_checks"]["current_features_grad_none"]])
# official score parity (negative normalized Mahalanobis distance)
zn = torch.nn.functional.normalize(z_new.detach(), p=2, dim=-1)
mn = torch.nn.functional.normalize(means.detach(), p=2, dim=-1)
d = zn[:, None, :] - mn[None, :, :]
res = torch.einsum("csd,qcd->qcs", prec.detach(), d)
dist = (d * res).sum(-1)
ref = -dist
got = _official_scores(z_new.detach(), means.detach(), prec.detach(), True)
out["official_score_parity"] = {
    "max_abs_diff": float((got - ref).abs().max()),
    "shape": list(got.shape),
}
assert out["official_score_parity"]["max_abs_diff"] < 1e-6
print(json.dumps(out, indent=1, sort_keys=True))
