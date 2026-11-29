#!/usr/bin/env python
"""R1-S3 unit tests for LEBT x APG functional-channel fusion.

The tests deliberately operate on a 16-D toy feature space so they can run on
CPU and do not need CIFAR.  They test the two things that are easy to get
silently wrong in this integration:

  * Test 3: APG routing of the CE/anti-collapse path must NOT touch the
    LEBT transport (distillation) feature gradient in ``transport_aware``.
  * Test 4: one full update cycle is repeatable after restoring model,
    optimizer, APG K/P and LEBT P_A/P_D state.

The run-level APG-off / LEBT-off equivalence tests are separate (they need the
real BiCyC loop and data loader); see ``UNIT_TEST_REPORT.md``.
"""
import argparse
import copy
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from approach.apg_geometry import (  # noqa: E402
    APG,
    make_isotropic_operator,
    route_gradient,
)
from approach.lebt_controller import LEBTSpectralTransport  # noqa: E402


def _psd(dim, seed, floor=0.2):
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(dim, dim, generator=g, dtype=torch.float64)
    m = a @ a.t() / float(dim) + float(floor) * torch.eye(dim, dtype=torch.float64)
    return 0.5 * (m + m.t())


def _apg_operator(dim, beta, seed=7):
    apg = APG(dim, rho=0.9, alpha=0.1, beta=beta, refresh=1, top_k=max(1, dim // 2))
    apg.K = _psd(dim, seed).numpy()
    apg.refresh_operator()
    return apg, torch.as_tensor(apg.operator(), dtype=torch.float32)


def test_transport_gradient_conservation():
    torch.manual_seed(3)
    dim, batch = 16, 8
    _, P = _apg_operator(dim, beta=2.0)
    x = torch.randn(batch, dim, dtype=torch.float32)
    w_cls = torch.randn(batch, dim, dtype=torch.float32)
    w_kd = torch.randn(batch, dim, dtype=torch.float32)

    def grads_for(mode):
        feats = x.clone().requires_grad_(True)
        if mode == "c3":
            cls = (route_gradient(feats, P) * w_cls).sum()
            kd = (feats.view_as(feats) * w_kd).sum()
        elif mode == "c5":
            cls = (route_gradient(feats, P) * w_cls).sum()
            kd = (route_gradient(feats, P) * w_kd).sum()
        elif mode == "plain":
            cls = (feats * w_cls).sum()
            kd = (feats * w_kd).sum()
        else:
            raise ValueError(mode)
        cls.backward(retain_graph=True)
        g_cls = feats.grad.detach().clone()
        feats.grad.zero_()
        kd.backward()
        g_kd = feats.grad.detach().clone()
        return g_cls, g_kd, cls.detach(), kd.detach()

    g_cls_plain, g_kd_plain, _, _ = grads_for("plain")
    g_cls_c3, g_kd_c3, _, _ = grads_for("c3")
    g_cls_c5, g_kd_c5, _, _ = grads_for("c5")

    # The forward values of the routed/identity views are exactly the input.
    feats = x.clone().requires_grad_(True)
    assert torch.equal(route_gradient(feats, P), feats)
    assert torch.equal(feats.view_as(feats), feats)

    # C3: plastic gradient is P^T g_cls, transport gradient is untouched.
    exp_c3 = g_cls_plain @ P.t()
    err_c3_cls = float((g_cls_c3 - exp_c3).abs().max())
    err_c3_kd = float((g_kd_c3 - g_kd_plain).abs().max())
    r_t_c3 = float((g_kd_c3 - g_kd_plain).norm() / (g_kd_plain.norm() + 1e-12))

    # C5: both channels are routed.
    exp_c5 = (g_cls_plain + g_kd_plain) @ P.t()
    err_c5 = float((g_cls_c5 + g_kd_c5 - exp_c5).abs().max())
    r_t_c5 = float((g_kd_c5 - g_kd_plain).norm() / (g_kd_plain.norm() + 1e-12))

    assert err_c3_cls < 1e-6, err_c3_cls
    assert err_c3_kd < 1e-7, err_c3_kd
    assert r_t_c3 < 1e-7, r_t_c3
    assert r_t_c5 > 1e-4, r_t_c5
    assert err_c5 < 1e-5, err_c5

    return {
        "P_fro": float(P.norm()),
        "c3_cls_err": err_c3_cls,
        "c3_transport_err": err_c3_kd,
        "c3_r_T": r_t_c3,
        "c5_r_T": r_t_c5,
        "c5_combined_err": err_c5,
    }


class _ToyModel(nn.Module):
    def __init__(self, dim=16):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(dim, 24), nn.ReLU(), nn.Linear(24, dim))

    def forward(self, x):
        return self.net(x)


def _max_diff(a, b):
    if isinstance(a, torch.Tensor):
        return float((a - b).abs().max())
    if isinstance(a, dict):
        return max((_max_diff(a[k], b[k]) for k in a), default=0.0)
    if isinstance(a, (list, tuple)):
        return max((_max_diff(x, y) for x, y in zip(a, b)), default=0.0)
    return 0.0


def test_update_order_checkpoint():
    torch.manual_seed(11)
    dim = 16
    apg, P = _apg_operator(dim, beta=1.5, seed=5)
    torch.manual_seed(12)
    model = _ToyModel(dim)
    dist_net = nn.Sequential(nn.Linear(dim, 24), nn.ReLU(), nn.Linear(24, dim))
    P_A = _psd(dim, 21)
    P_D = _psd(dim, 22)
    transport = LEBTSpectralTransport(dist_net, P_D)

    params = list(model.parameters()) + list(dist_net.parameters())
    opt = torch.optim.SGD(params, lr=0.05, momentum=0.9, weight_decay=5e-4)
    x = torch.randn(12, dim)
    target = torch.randn(12, dim)

    def one_step():
        opt.zero_grad()
        z = model(x)
        z_cls = route_gradient(z, P)
        z_kd = z.view_as(z)
        z_hat = transport(z_kd)
        loss = F.mse_loss(z_hat, target) + 0.1 * (z_cls * z).sum()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        # APG observes after the step, exactly like the training loop.
        h = z.detach().numpy()
        q = np.abs(h).mean(0)
        apg.form(h, q)
        apg.refresh_operator()
        return float(loss.detach())

    loss1 = one_step()

    def snapshot():
        return {
            "model": copy.deepcopy(model.state_dict()),
            "dist": copy.deepcopy(dist_net.state_dict()),
            "opt": copy.deepcopy(opt.state_dict()),
            "K": apg.K.copy(),
            "P": apg.operator().copy(),
            "P_A": P_A.clone(),
            "P_D": P_D.clone(),
            "rng": torch.get_rng_state().clone(),
        }

    def restore(s):
        model.load_state_dict(s["model"])
        dist_net.load_state_dict(s["dist"])
        opt.load_state_dict(s["opt"])
        apg.K = s["K"].copy()
        apg._P = s["P"].copy()
        P_A.copy_(s["P_A"])
        P_D.copy_(s["P_D"])
        torch.set_rng_state(s["rng"])

    ckpt = snapshot()
    loss2 = one_step()
    state_after = snapshot()

    restore(ckpt)
    loss3 = one_step()
    state_replay = snapshot()

    checks = {
        "loss_step2": loss2,
        "loss_replay": loss3,
        "loss_diff": abs(loss2 - loss3),
        "model_diff": _max_diff(state_after["model"], state_replay["model"]),
        "opt_diff": _max_diff(state_after["opt"], state_replay["opt"]),
        "K_diff": float(np.max(np.abs(state_after["K"] - state_replay["K"]))),
        "P_diff": float(np.max(np.abs(state_after["P"] - state_replay["P"]))),
        "P_A_diff": float((state_after["P_A"] - state_replay["P_A"]).abs().max()),
        "P_D_diff": float((state_after["P_D"] - state_replay["P_D"]).abs().max()),
    }
    assert checks["loss_diff"] < 1e-7, checks
    for key in ("model_diff", "opt_diff", "K_diff", "P_diff", "P_A_diff", "P_D_diff"):
        assert checks[key] < 1e-7, checks
    checks["loss_step1"] = loss1
    return checks


def test_isotropic_dose_matching():
    dim = 16
    _, P = _apg_operator(dim, beta=3.0, seed=9)
    Pn = P.numpy()
    iso = make_isotropic_operator(Pn)
    fro_p = float(np.linalg.norm(Pn, "fro"))
    fro_i = float(np.linalg.norm(iso, "fro"))
    assert abs(fro_p - fro_i) < 1e-6 * max(1.0, fro_p)
    # higher beta must not increase the trace of the P operator at fixed K
    _, P1 = _apg_operator(dim, beta=1.0, seed=9)
    _, P10 = _apg_operator(dim, beta=10.0, seed=9)
    assert float(P10.trace()) <= float(P1.trace()) + 1e-6
    return {"P_fro": fro_p, "iso_fro": fro_i, "trace_beta1": float(P1.trace()),
            "trace_beta10": float(P10.trace())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    out = {
        "transport_gradient_conservation": test_transport_gradient_conservation(),
        "update_order_checkpoint": test_update_order_checkpoint(),
        "isotropic_dose_matching": test_isotropic_dose_matching(),
    }
    text = json.dumps(out, indent=2, sort_keys=True)
    print(text)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")


if __name__ == "__main__":
    main()
