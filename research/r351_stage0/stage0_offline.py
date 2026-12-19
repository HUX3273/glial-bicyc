#!/usr/bin/env python3
"""R351 Stage 0C: offline boundary analysis using R346/R348 capsules.

No training. Uses the 26 valid boundaries. Verifies readout parity, closed-loop
gradient, finite differences, QMC approximation, reference validity, M0/M1/M2
activity and runtime. All perturbation from frozen theta0 (R350 helper).
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r351_stage0")
for p in (os.path.join(REPO, "src"),
          os.path.join(REPO, "research", "r346_capsules", "scripts"),
          os.path.join(REPO, "research", "r345_stage0", "scripts"),
          os.path.join(REPO, "research", "r350_central_diff_repair", "scripts")):
    sys.path.insert(0, p)

import capsule as caplib  # noqa: E402
from approach import h6_margin as M  # noqa: E402
from approach.pgq_state import QuadratureState, safe_cholesky_pgq, derive_quadrature_seed  # noqa: E402
from perturb import make_perturbed_params, assert_perturbation  # noqa: E402
from approach.pgq_state import telemetry_scores  # noqa: E402
from score_helper import covs_to_inverted  # noqa: E402

RUN_SEED = 0
S = 64
SEED_BASE = derive_quadrature_seed(RUN_SEED, S)
EPS = (1e-4, 1e-2)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


class MockAppr:
    def __init__(self, tensors, meta, wrapped_A):
        self.device = torch.device("cpu")
        self.S = int(meta.get("n_seen_classes", 0)) and S
        self.means = tensors["old_means"].float()
        self.covs = tensors["old_covs"].float()
        self.covs_inverted = tensors["covs_inverted"].float()
        self.class_ca_states = tensors["class_ca_states"].float()
        self.task_offset = tensors["task_offset"].tolist()
        self.classes_in_tasks = tensors["classes_in_tasks"].tolist()
        self.is_normalization = bool(meta.get("is_normalization", True))
        self.lebt_active = bool(meta.get("lebt_active", False))
        self.lebt_scope = str(meta.get("lebt_scope", "full"))
        self.shrink = 0.0
        self.adaptation_strategy = "full"
        self.alpha = 1.0
        self.beta = 1.0
        self._A = wrapped_A


def load_A(tensors):
    net = torch.nn.Sequential(torch.nn.Linear(S, 32 * S), torch.nn.GELU(), torch.nn.Linear(32 * S, S))
    with torch.no_grad():
        for k, v in tensors.items():
            if k.startswith("adapter_state."):
                parts = k.split(".")[1:]
                mod = net[int(parts[0])]
                getattr(mod, parts[1]).copy_(v.float().reshape_as(getattr(mod, parts[1])))
    P = tensors.get("P_A", torch.eye(S)).float()
    class W(torch.nn.Module):
        def __init__(self, net, P):
            super().__init__(); self.net = net; self.register_buffer("P", P)
        def forward(self, x):
            return x + (self.net(x) - x) @ self.P
    return W(net, P)


def current_prototypes_from_capsule(tensors, nc, o_t):
    z_old = tensors["z_old_pairs"].float()
    z_new = tensors["z_new_pairs"].float()
    labels = tensors["pair_labels"].long()
    ref_mu, ref_cov, stu_mu, stu_cov = [], [], [], []
    for j in range(o_t, o_t + nc):
        fo = z_old[labels == j]; fn = z_new[labels == j]
        if fo.shape[0] < 2:
            ref_mu.append(torch.zeros(S)); ref_cov.append(torch.eye(S))
            stu_mu.append(torch.zeros(S)); stu_cov.append(torch.eye(S))
            continue
        ref_mu.append(fo.mean(0)); stu_mu.append(fn.mean(0))
        ref_cov.append(torch.cov(fo.T)); stu_cov.append(torch.cov(fn.T))
    return ((torch.stack(ref_mu), torch.stack(ref_cov)),
            (torch.stack(stu_mu), torch.stack(stu_cov)))


def evaluate_boundary(proto, t, cur_dir, prev_dir, arm):
    os.environ[M.ENV_ARM] = arm
    cm, ct, cok = caplib.load_capsule(cur_dir)
    pm, pt, pok = caplib.load_capsule(prev_dir)
    if not (cok and pok):
        return None, {"status": "CAPSULE_INCOMPLETE"}
    o_t = int(ct["task_offset"][t])
    nc = int(ct["classes_in_tasks"][t])
    A = load_A(ct)
    appr = MockAppr(ct, cm["meta"], A)
    appr.means = pt["old_means"].float()  # pre-adaptation old Gaussians
    appr.covs = pt["old_covs"].float()
    injected = current_prototypes_from_capsule(ct, nc, o_t)
    t0 = time.time()
    helper = M.MarginHelper(appr, t, None, A, RUN_SEED,
                            injected_prototypes=injected)
    build_sec = time.time() - t0

    # readout parity: helper's deployed_scores vs R345 telemetry_scores on query nodes
    with torch.no_grad():
        qh = M.deployed_scores(helper.query_nodes.reshape(-1, S), helper.ref_mu,
                               helper.ref_prec, helper.ca, helper.normalize,
                               helper.beta, helper.lebt_active, helper.lebt_scope,
                               helper.hybrid_tasks, helper.hybrid_weight, helper.off)
        qt, _qmeta = telemetry_scores(appr, helper.query_nodes.reshape(-1, S),
                                      helper.ref_mu, helper.ref_prec, int(helper.C))
    par = float((qh - qt).abs().max()) if qt.shape == qh.shape else float("nan")

    # gradient check: full vs query-only vs stats-only
    params = [p for p in A.parameters() if p.requires_grad]
    A.zero_grad(set_to_none=True)
    loss, tel = helper.margin_loss(A)
    loss.backward()
    g_full = [p.grad.detach().clone() for p in params]
    A.zero_grad(set_to_none=True)
    # query-only: detach transported student moments/precision (diagnostic only)
    lq, _ = helper.margin_loss(A, detach_stats=True)
    lq.backward()
    g_q = [p.grad.detach().clone() for p in params]
    A.zero_grad(set_to_none=True)
    gf = float(torch.cat([g.reshape(-1) for g in g_full]).norm())
    gq = float(torch.cat([g.reshape(-1) for g in g_q]).norm())
    gstats = float(torch.cat([(a - b).reshape(-1) for a, b in zip(g_full, g_q)]).norm())

    # finite difference on one eps (full closed-loop, from frozen theta0)
    theta0 = [p.detach().clone() for p in params]
    dvec = [g / max(gf, 1e-12) for g in g_full]
    eps = 1e-3
    tp = make_perturbed_params(theta0, dvec, +eps)
    tm = make_perturbed_params(theta0, dvec, -eps)
    diag = assert_perturbation(theta0, tp, tm, eps)
    vals = {}
    for tag, cand in (("plus", tp), ("minus", tm)):
        for p, tv in zip(params, cand):
            p.data.copy_(tv)
        lv, _ = helper.margin_loss(A)
        vals[tag] = float(lv.detach())
    for p, tv in zip(params, theta0):
        p.data.copy_(tv)
    central = (vals["plus"] - vals["minus"]) / (2 * eps)
    analytic = gf  # d = +g/||g||, directional derivative of L is +||g||

    # QMC approximation: 1024 fit vs exact 10000 transport on held-out query
    with torch.no_grad():
        held = helper.holdout_nodes.reshape(-1, S)
        # student state from 1024 fit
        Yfit = A(helper.fit_nodes.reshape(-1, S)).reshape(o_t, M.K_FIT, S)
        mu1024 = Yfit.mean(1)
        cov1024 = (Yfit - mu1024.unsqueeze(1)).transpose(1, 2) @ (Yfit - mu1024.unsqueeze(1)) / (M.K_FIT - 1)
        prec1024, _ = M.diff_precision(cov1024, helper.shrink, helper.normalize, helper.diag_only)
        # exact 10000 transport from same old Gaussian using run Z
        q = QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED, torch.device("cpu"))
        Z = q.Z[:10000]
        xs = []
        for c in range(o_t):
            L, _, _ = safe_cholesky_pgq(helper.old_covs[c].cpu())
            xs.append(helper.old_means[c].cpu().unsqueeze(0) + Z @ L.t())
        X10 = torch.stack(xs, 0).reshape(-1, S).to(appr.device)
        Y10 = A(X10).reshape(o_t, 10000, S)
        mu10 = Y10.mean(1)
        c10 = (Y10 - mu10.unsqueeze(1)).transpose(1, 2) @ (Y10 - mu10.unsqueeze(1)) / 9999
        prec10, _ = M.diff_precision(c10, helper.shrink, helper.normalize, helper.diag_only)
        mu_err = float((mu1024 - mu10).abs().max())
        prec_err = float((prec1024 - prec10).abs().max())
        # score argmax agreement on heldout
        mu_s = torch.cat([mu10, helper.stu_cur_mu], 0)
        prec_s = torch.cat([prec10, helper.stu_cur_prec], 0)
        s10 = M.deployed_scores(held, mu_s, prec_s, helper.ca, helper.normalize,
                                helper.beta, helper.lebt_active, helper.lebt_scope,
                                helper.hybrid_tasks, helper.hybrid_weight, helper.off)
        # 1024 state scores on same heldout query
        mu_s1 = torch.cat([mu1024, helper.stu_cur_mu], 0)
        prec_s1 = torch.cat([prec1024, helper.stu_cur_prec], 0)
        s1 = M.deployed_scores(held, mu_s1, prec_s1, helper.ca, helper.normalize,
                               helper.beta, helper.lebt_active, helper.lebt_scope,
                               helper.hybrid_tasks, helper.hybrid_weight, helper.off)
        agree = float((s10.argmax(-1) == s1.argmax(-1)).float().mean())

    return {
        "protocol": proto, "task": t, "arm": arm, "o_t": o_t, "nc": nc,
        "reference_correct_frac": helper.telemetry["reference_correct_frac"],
        "gate_frac": helper.telemetry["gate_frac"],
        "margin_loss": float(loss.detach()),
        "grad_norm": gf, "grad_query_norm": gq, "grad_stats_norm": gstats,
        "readout_parity_maxdiff": par,
        "fd_central": central, "fd_analytic": analytic, "fd_gap": abs(central - analytic),
        "symmetry_ok": diag["ok"],
        "qmc_mu_err": mu_err, "qmc_prec_err": prec_err, "qmc_argmax_agree": agree,
        "build_sec": build_sec, "total_sec": time.time() - t0,
    }, {"status": "OK"}


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for arm in ("M0", "M1", "M2"):
        for proto in ("P0", "P3"):
            root = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto)
            by = {int(Path(d).name.replace("task", "")): d
                  for d in sorted(glob.glob(os.path.join(root, "task*")))}
            for t in sorted(by):
                if t < 2 or (t - 1) not in by:
                    continue
                res, st = evaluate_boundary(proto, t, by[t], by[t - 1], arm)
                if res:
                    rows.append(res)
                else:
                    print(f"skip {proto} t{t} {arm}: {st}")
                pd.DataFrame(rows).to_csv(os.path.join(OUT, "stage0_boundary.csv"), index=False)
    print(json.dumps({"n": len(rows), "arms": sorted(set(r["arm"] for r in rows))}, indent=1))


if __name__ == "__main__":
    main()
