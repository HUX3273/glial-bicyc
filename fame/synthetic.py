# -*- coding: utf-8 -*-
"""Synthetic continual-learning streams and offline audit harness for FAMe."""
from __future__ import annotations

import copy
import json
import math
import os
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .baselines import AFCS, DiagonalEWC, OGD, PlainSGD, QGPMReference, SketchOGD
from .learner import FAMeConfig, FAMeLearner, _theta_vec
from .margin import margin_and_grad, smooth_margin


class LinearClassifier(nn.Module):
    def __init__(self, d: int, c: int, seed: int = 0, dtype=torch.float32,
                 init_scale: float = 0.1):
        super().__init__()
        self.fc = nn.Linear(d, c, dtype=dtype)
        g = torch.Generator().manual_seed(int(seed))
        with torch.no_grad():
            self.fc.weight.copy_(init_scale * torch.randn(c, d, generator=g, dtype=dtype))
            self.fc.bias.zero_()

    def forward(self, x):
        return self.fc(x)


class TwoLayerTanhMLP(nn.Module):
    def __init__(self, d: int, h: int, c: int, seed: int = 0,
                 dtype=torch.float32, init_scale: float = 0.35):
        super().__init__()
        self.d, self.h, self.c = d, h, c
        self.fc1 = nn.Linear(d, h, dtype=dtype)
        self.fc2 = nn.Linear(h, c, dtype=dtype)
        g = torch.Generator().manual_seed(int(seed))
        with torch.no_grad():
            self.fc1.weight.copy_(init_scale * torch.randn(h, d, generator=g, dtype=dtype))
            self.fc1.bias.copy_(0.1 * torch.randn(h, generator=g, dtype=dtype))
            self.fc2.weight.copy_(init_scale * torch.randn(c, h, generator=g, dtype=dtype))
            self.fc2.bias.zero_()

    def forward(self, x):
        return self.fc2(torch.tanh(self.fc1(x)))


@dataclass
class TaskData:
    train: List[Tuple[torch.Tensor, int]]
    test: List[Tuple[torch.Tensor, int]]
    classes: List[int]


@dataclass
class Scenario:
    name: str
    kind: str
    model_kind: str
    d: int
    c: int
    h: int
    tasks: List[TaskData]
    tau: float = 1.0
    eta: float = 0.1
    K: int = 16
    k: int = 8
    ewc_lambda: float = 10.0
    kappa_mode: str = "linear_analytic"
    kappa_R: float = 2.0
    notes: str = ""


def _orthonormal_teacher(rng: np.random.RandomState, c: int, d: int,
                         scale: float = 2.0) -> np.ndarray:
    # correlated class prototypes (normalized rows); jointly separable when
    # scale is large relative to noise, with stronger cross-task interference
    # than an orthonormal simplex.
    w = rng.randn(c, d)
    w = w / np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-12) * scale
    return w.astype(np.float64)


def _sample_class_vectors(w: np.ndarray, classes: List[int], n: int,
                          noise: float, rng: np.random.RandomState,
                          alpha: float = 1.0, beta: float = 0.0,
                          proto_override: Optional[Dict[int, int]] = None,
                          proto_override_map: Optional[Dict[int, int]] = None):
    d = w.shape[1]
    xs, ys = [], []
    for i in range(n):
        y = int(classes[i % len(classes)])
        proto = proto_override_map.get(y, y) if proto_override_map else y
        if proto_override and y in proto_override:
            proto = proto_override[y]
        x = alpha * w[proto]
        if beta > 0.0:
            other = classes[(classes.index(y) + 1) % len(classes)]
            other_proto = proto_override_map.get(other, other) if proto_override_map else other
            if proto_override and other in proto_override:
                other_proto = proto_override[other]
            x = x + beta * w[other_proto]
        x = x + noise * rng.randn(d)
        xs.append(x.astype(np.float32))
        ys.append(y)
    return [(torch.tensor(x), int(y)) for x, y in zip(xs, ys)]


def make_linear_scenario(kind: str, seed: int = 0, tau: float = 1.0,
                         eta: float = 0.1) -> Scenario:
    rng = np.random.RandomState(1000 + seed)
    if kind == "joint":
        c, d = 6, 8
        w = _orthonormal_teacher(rng, c, d, scale=3.0)
        classes_tasks = [[0, 1], [2, 3], [4, 5]]
        tasks = []
        for ti, cls in enumerate(classes_tasks):
            tr = _sample_class_vectors(w, cls, 24, 0.30, np.random.RandomState(2000 + seed * 10 + ti))
            te = _sample_class_vectors(w, cls, 16, 0.30, np.random.RandomState(3000 + seed * 10 + ti))
            tasks.append(TaskData(tr, te, cls))
        return Scenario("linear_joint", "joint", "linear", d, c, 0, tasks, tau=tau,
                        eta=eta, K=16, k=8, kappa_mode="linear_analytic")
    if kind == "conflict":
        c, d = 4, 8
        w = _orthonormal_teacher(rng, c, d, scale=3.0)
        # Task 0: classes 0,1 on prototypes 0,1. Task 1: classes 2,3 on same prototypes.
        tr0 = _sample_class_vectors(w, [0, 1], 24, 0.30, np.random.RandomState(2100 + seed))
        te0 = _sample_class_vectors(w, [0, 1], 16, 0.30, np.random.RandomState(3100 + seed))
        tr1 = _sample_class_vectors(w, [2, 3], 24, 0.30, np.random.RandomState(2200 + seed),
                                    proto_override_map={2: 0, 3: 1})
        te1 = _sample_class_vectors(w, [2, 3], 16, 0.30, np.random.RandomState(3200 + seed),
                                    proto_override_map={2: 0, 3: 1})
        tasks = [TaskData(tr0, te0, [0, 1]), TaskData(tr1, te1, [2, 3])]
        return Scenario("linear_conflict", "conflict", "linear", d, c, 0, tasks, tau=tau,
                        eta=eta, K=16, k=8, kappa_mode="linear_analytic")
    if kind == "imbalanced":
        c, d = 6, 8
        w = _orthonormal_teacher(rng, c, d, scale=3.0)
        tasks = []
        specs = [([0, 1], 12, 0.8, 0.2, 0.18),
                 ([2, 3], 40, 1.0, 0.0, 0.22),
                 ([4, 5], 40, 1.0, 0.0, 0.22)]
        for ti, (cls, n_tr, alpha, beta, noise) in enumerate(specs):
            tr = _sample_class_vectors(w, cls, n_tr, noise,
                                       np.random.RandomState(2300 + seed * 10 + ti),
                                       alpha=alpha, beta=beta)
            te = _sample_class_vectors(w, cls, 16, noise,
                                       np.random.RandomState(3300 + seed * 10 + ti),
                                       alpha=alpha, beta=beta)
            tasks.append(TaskData(tr, te, cls))
        return Scenario("linear_imbalanced", "imbalanced", "linear", d, c, 0, tasks,
                        tau=tau, eta=eta, K=16, k=8, kappa_mode="linear_analytic")
    raise ValueError(kind)


def make_mlp_scenario(kind: str = "joint", seed: int = 0, tau: float = 1.0,
                      eta: float = 0.05) -> Scenario:
    rng = np.random.RandomState(4000 + seed)
    c, d, h = 4, 4, 8
    w = _orthonormal_teacher(rng, c, d, scale=2.4)
    if kind == "joint":
        classes_tasks = [[0, 1], [2, 3]]
        tasks = []
        for ti, cls in enumerate(classes_tasks):
            tr = _sample_class_vectors(w, cls, 28, 0.35, np.random.RandomState(4100 + seed * 10 + ti))
            te = _sample_class_vectors(w, cls, 16, 0.35, np.random.RandomState(5100 + seed * 10 + ti))
            tasks.append(TaskData(tr, te, cls))
        return Scenario("mlp_joint", "joint", "mlp", d, c, h, tasks, tau=tau, eta=eta,
                        K=16, k=8, kappa_mode="mlp_certified", kappa_R=2.0)
    if kind == "conflict":
        tr0 = _sample_class_vectors(w, [0, 1], 28, 0.35, np.random.RandomState(4200 + seed))
        te0 = _sample_class_vectors(w, [0, 1], 16, 0.35, np.random.RandomState(5200 + seed))
        tr1 = _sample_class_vectors(w, [2, 3], 28, 0.35, np.random.RandomState(4300 + seed),
                                    proto_override_map={2: 0, 3: 1})
        te1 = _sample_class_vectors(w, [2, 3], 16, 0.35, np.random.RandomState(5300 + seed),
                                    proto_override_map={2: 0, 3: 1})
        tasks = [TaskData(tr0, te0, [0, 1]), TaskData(tr1, te1, [2, 3])]
        return Scenario("mlp_conflict", "conflict", "mlp", d, c, h, tasks, tau=tau, eta=eta,
                        K=16, k=8, kappa_mode="mlp_certified", kappa_R=2.0)
    raise ValueError(kind)


def build_model(sc: Scenario, seed: int):
    if sc.model_kind == "linear":
        return LinearClassifier(sc.d, sc.c, seed=seed, dtype=torch.float32)
    return TwoLayerTanhMLP(sc.d, sc.h, sc.c, seed=seed, dtype=torch.float32)


def _linear_kappa_factory(tau: float):
    def kappa_fn(x, y, model, theta, margin):
        xn2 = float(torch.sum(x.detach() * x.detach()).cpu().item())
        return (xn2 + 1.0) / (4.0 * float(tau))
    return kappa_fn


def _mlp_kappa_factory(tau: float, R: float):
    def kappa_fn(x, y, model, theta, margin):
        h = int(model.fc2.in_features)
        c = int(model.fc2.out_features)
        w2n = float(model.fc2.weight.detach().norm().item())
        b2 = w2n + float(R)
        u2 = float(torch.sum(x.detach() * x.detach()).cpu().item()) + 1.0
        return ((b2 * b2) * u2 + c * (h + 1)) / (4.0 * float(tau)) \
            + 2.0 * (b2 * u2 + math.sqrt(2.0 * h) * math.sqrt(u2))
    return kappa_fn


def make_method(sc: Scenario, method: str, seed: int = 0):
    model = build_model(sc, seed)
    loss_fn = lambda logits, y: F.cross_entropy(logits, y)
    p = int(sum(q.numel() for q in model.parameters()))
    fame_bytes = 24 + int(sc.K) * (6 * int(sc.k) + 16)
    if method == "sgd":
        return PlainSGD(model, eta=sc.eta, loss_fn=loss_fn)
    if method == "ewc":
        return DiagonalEWC(model, eta=sc.eta, lam=sc.ewc_lambda, loss_fn=loss_fn)
    if method == "ogd":
        return OGD(model, eta=sc.eta, loss_fn=loss_fn)
    if method == "sketchogd":
        m = max(1, (fame_bytes - 16) // max(1, 4 * p))
        return SketchOGD(model, eta=sc.eta, capacity=m, tau=sc.tau, loss_fn=loss_fn)
    if method == "qgpm":
        m = max(1, (fame_bytes - 16) // max(1, p + 4))
        return QGPMReference(model, eta=sc.eta, capacity=m, tau=sc.tau, loss_fn=loss_fn)
    if method == "afcs":
        rank = max(1, (fame_bytes - 16) // max(1, 4 * (p + 1)))
        s_dim = min(sc.c, max(1, rank))
        return AFCS(model, eta=sc.eta, tau=sc.tau, rank=rank, sketch_dim=s_dim,
                    seed=seed, loss_fn=loss_fn)
    if method in ("fame_dense", "fame_dense_k0"):
        cfg = FAMeConfig(tau=sc.tau, K=sc.K, k=p, eta=sc.eta, dense=True, eps0=1e-8)
        kf = None
        if method == "fame_dense" and sc.kappa_mode == "linear_analytic":
            kf = _linear_kappa_factory(sc.tau)
        elif method == "fame_dense" and sc.kappa_mode == "mlp_certified":
            kf = _mlp_kappa_factory(sc.tau, sc.kappa_R)
        return FAMeLearner(model, cfg, loss_fn=loss_fn, kappa_fn=kf)
    if method in ("fame_sparse", "fame_sparse_k0") or method.startswith("fame_sparse_k0_sel_"):
        selector = "dual"
        if method.startswith("fame_sparse_k0_sel_"):
            selector = method[len("fame_sparse_k0_sel_"):]
        cfg = FAMeConfig(tau=sc.tau, K=sc.K, k=sc.k, eta=sc.eta, dense=False,
                         eps0=1e-8, kappa=0.0, selector=selector, selector_seed=seed)
        kf = None
        if method == "fame_sparse" and sc.kappa_mode == "linear_analytic":
            kf = _linear_kappa_factory(sc.tau)
        elif method == "fame_sparse" and sc.kappa_mode == "mlp_certified":
            kf = _mlp_kappa_factory(sc.tau, sc.kappa_R)
        return FAMeLearner(model, cfg, loss_fn=loss_fn, kappa_fn=kf)
    raise ValueError(method)


def evaluate_model(model, seen_train, seen_test_by_task, tau: float,
                   seen_classes: List[int], seen_task_ids=None) -> Dict:
    model.eval()
    with torch.no_grad():
        xs = torch.stack([x for x, _ in seen_train])
        ys = torch.tensor([y for _, y in seen_train], dtype=torch.long)
        logits = model(xs)
        m = smooth_margin(logits, ys, float(tau)).cpu().numpy()
        order = np.sort(m)
        k10 = max(1, int(math.ceil(0.10 * len(order))))
        per_task_acc = {}
        for ti, test in enumerate(seen_test_by_task):
            if not test:
                continue
            xt = torch.stack([x for x, _ in test])
            yt = torch.tensor([y for _, y in test], dtype=torch.long)
            pred = model(xt).argmax(dim=1)
            per_task_acc[str(ti)] = float((pred == yt).float().mean().item())
        accs = list(per_task_acc.values())
        per_task_margins = {}
        if seen_task_ids is not None:
            tids = np.asarray(seen_task_ids)
            for ti in sorted(set(int(x) for x in tids.tolist())):
                idx = (tids == ti)
                if idx.any():
                    per_task_margins[str(ti)] = {
                        "mean": float(m[idx].mean()), "worst": float(m[idx].min()),
                        "p10": float(np.percentile(m[idx], 10)), "n": int(idx.sum())}
        # per-class (seen label universe) margins/accuracy for diagnostic
        per_class = {}
        for cls in sorted(set(int(y) for y in ys.tolist())):
            idx = (ys.numpy() == cls)
            if idx.any():
                per_class[str(cls)] = {"margin_mean": float(m[idx].mean()),
                                       "margin_min": float(m[idx].min())}
        return {
            "worst_margin": float(m.min()),
            "p10_margin": float(np.percentile(m, 10)),
            "lower_decile_mean_margin": float(order[:k10].mean()),
            "mean_margin": float(m.mean()),
            "n_seen_train": int(len(m)),
            "old_task_acc": per_task_acc,
            "avg_old_acc": float(np.mean(accs)) if accs else None,
            "worst_task_acc": float(np.min(accs)) if accs else None,
            "per_task_margins": per_task_margins,
            "per_class": per_class,
        }


def run_stream(sc: Scenario, method: str, seed: int = 0, verbose: bool = False) -> Dict:
    learner = make_method(sc, method, seed=seed)
    model = learner.model
    p = int(sum(q.numel() for q in model.parameters()))
    tau = float(sc.tau)
    seen_train: List[Tuple[torch.Tensor, int]] = []
    seen_task_ids: List[int] = []
    seen_test_by_task: List[List[Tuple[torch.Tensor, int]]] = []
    task_metrics = []
    step_diags = []
    # offline harness-side audit structures (never part of learner state)
    facet_sources: Dict[int, Dict] = {}
    facet_status: Dict[int, Dict] = {}
    evicted_records = []
    max_w2_norm = float(model.fc2.weight.detach().norm().item()) if hasattr(model, "fc2") else None
    t0 = time.perf_counter()
    step = 0
    for ti, task in enumerate(sc.tasks):
        order = np.random.RandomState(7000 + seed * 100 + ti).permutation(len(task.train))
        for j in order:
            x, y = task.train[int(j)]
            out = learner.step(x, y)
            step += 1
            if hasattr(model, "fc2"):
                max_w2_norm = max(max_w2_norm, float(model.fc2.weight.detach().norm().item()))
            if method.startswith("fame"):
                theta_now = _theta_vec(model)
                # register new facets with source sample (harness side only)
                for f in out.get("new_facets", []):
                    fid = id(f)
                    m_acq, a_acq, _ = margin_and_grad(model, x.unsqueeze(0), int(y), tau)
                    b2 = None
                    if sc.kappa_mode == "mlp_certified":
                        b2 = float(model.fc2.weight.detach().norm().item()) + float(sc.kappa_R)
                    facet_sources[fid] = {
                        "x": x.detach().cpu().clone(), "y": int(y), "task": ti,
                        "step": step, "margin_acq": float(m_acq),
                        "theta_acq": out["theta"].copy(),
                        "dense_grad": a_acq.tolist(), "b2": b2,
                    }
                    facet_status[fid] = {"retained": True, "evicted_step": None,
                                         "margin_at_eviction": None}
                cur_ids = set(id(f) for f in learner.facets)
                for fid, st in facet_status.items():
                    if st["retained"] and fid not in cur_ids:
                        st["retained"] = False
                        st["evicted_step"] = step
                        src = facet_sources[fid]
                        mm, _, _ = margin_and_grad(model, src["x"].unsqueeze(0), src["y"], tau)
                        st["margin_at_eviction"] = float(mm)
                        evicted_records.append({"fid": fid, "step": step,
                                                "margin_at_eviction": float(mm)})
            diag = {k: v for k, v in out.items()
                    if k not in ("theta", "new_facets", "new_margins")}
            diag["step"] = step
            diag["task"] = ti
            step_diags.append(diag)
        if hasattr(learner, "end_task"):
            learner.end_task(task.train)
        seen_train.extend(task.train)
        seen_task_ids.extend([ti] * len(task.train))
        seen_test_by_task.append(task.test)
        ev = evaluate_model(model, seen_train, seen_test_by_task, tau,
                            task.classes, seen_task_ids)
        # current task test accuracy
        cur_acc = ev["old_task_acc"].get(str(ti))
        task_metrics.append({"task": ti, "after_step": step, **ev,
                             "current_task_acc": cur_acc,
                             "n_facets": len(getattr(learner, "facets", []))})
    wall = time.perf_counter() - t0
    final_eval = evaluate_model(model, seen_train, seen_test_by_task, tau,
                                sc.tasks[-1].classes, seen_task_ids)
    final_theta = _theta_vec(model)
    result = {
        "scenario": sc.name, "kind": sc.kind, "method": method, "seed": seed,
        "tau": tau, "eta": sc.eta, "p": p, "n_steps": step,
        "K": sc.K, "k": sc.k, "d": sc.d, "c": sc.c, "h": sc.h,
        "wall_sec": float(wall),
        "memory": learner.memory_report() if hasattr(learner, "memory_report") else {},
        "final_eval": final_eval,
        "task_metrics": task_metrics,
        "step_diag_summary": _summarize_steps(step_diags),
    }
    if method.startswith("fame"):
        audit = _audit_fame(learner, model, facet_sources, facet_status,
                            evicted_records, final_theta, tau, sc, max_w2_norm)
        result["fame_audit"] = audit
        result["memory"]["harness_audit_bytes"] = int(
            sum(len(s["dense_grad"]) * 8 for s in facet_sources.values()))
    else:
        result["memory"]["harness_audit_bytes"] = 0
    if verbose:
        print(json.dumps({k: result[k] for k in ("scenario", "method", "seed", "wall_sec")},
                         ensure_ascii=False), flush=True)
    return result


def _summarize_steps(step_diags: List[Dict]) -> Dict:
    def arr(key, default=0.0):
        vals = []
        for d in step_diags:
            v = d.get(key)
            if isinstance(v, (int, float)) and np.isfinite(float(v)):
                vals.append(float(v))
        return np.asarray(vals, dtype=np.float64) if vals else np.asarray([default])

    out = {}
    for key in ("u_norm", "u0_norm", "plasticity_ratio", "loss_before", "loss_after",
                "solver_time"):
        a = arr(key)
        out[key] = {"mean": float(a.mean()), "min": float(a.min()),
                    "max": float(a.max()), "p10": float(np.percentile(a, 10))}
    ratios = arr("plasticity_ratio")
    out["plasticity_ratio"]["fraction_below_0.5"] = float(np.mean(ratios < 0.5))
    out["n_steps"] = len(step_diags)
    out["solver_fallbacks"] = int(sum(bool(d.get("solver_fallback")) for d in step_diags))
    out["status_counts"] = {}
    for d in step_diags:
        st = str(d.get("status"))
        out["status_counts"][st] = out["status_counts"].get(st, 0) + 1
    if step_diags and "n_evicted" in step_diags[0]:
        out["n_evicted_total"] = int(sum(int(d.get("n_evicted", 0)) for d in step_diags))
        out["n_new_total"] = int(sum(int(d.get("n_new_facets", 0)) for d in step_diags))
        out["n_ineligible_total"] = int(sum(int(d.get("n_ineligible", 0)) for d in step_diags))
        mu = [float(d.get("probe", {}).get("max_mu", 0.0)) for d in step_diags]
        out["probe_max_mu"] = {"mean": float(np.mean(mu)), "max": float(np.max(mu))}
        act = [int(d.get("probe", {}).get("n_active_dual", 0)) for d in step_diags]
        out["probe_active_dual"] = {"mean": float(np.mean(act)), "max": int(np.max(act))}
    if step_diags and "ewc_penalty" in step_diags[0]:
        ep = arr("ewc_penalty")
        out["ewc_penalty"] = {"mean": float(ep.mean()), "max": float(ep.max())}
    if step_diags and "lam" in step_diags[0]:
        lam = arr("lam")
        out["afcs_lambda"] = {"mean": float(lam.mean()), "max": float(lam.max())}
    return out


def _audit_fame(learner: FAMeLearner, model, facet_sources, facet_status,
                evicted_records, final_theta, tau, sc: Scenario,
                max_w2_norm) -> Dict:
    retained_ids = set(id(f) for f in learner.facets)
    retained = []
    discarded = []
    for fid, src in facet_sources.items():
        f = None
        # locate facet object among retained or evicted side records
        for cand in learner.facets:
            if id(cand) == fid:
                f = cand
                break
        m_final, _, _ = margin_and_grad(model, src["x"].unsqueeze(0), src["y"], tau)
        rec = {
            "step": src["step"], "task": src["task"], "margin_acq": src["margin_acq"],
            "margin_final": float(m_final),
            "evicted_step": facet_status[fid]["evicted_step"],
            "margin_at_eviction": facet_status[fid]["margin_at_eviction"],
        }
        if f is not None:
            lb = float(f.lower_bound(final_theta))
            dg = np.asarray(src["dense_grad"], dtype=np.float64)
            delta = final_theta - src["theta_acq"]
            affine_exact = float(src["margin_acq"]) + float(np.dot(dg, delta))
            rec.update({"retained": True, "lower_bound_final": lb,
                        "true_minus_lower": float(m_final) - lb,
                        "affine_exact_final": affine_exact,
                        "affine_minus_lower": affine_exact - lb,
                        "lower_bound_valid": bool(lb <= float(m_final) + 1e-4),
                        "affine_bound_valid": bool(lb <= affine_exact + 1e-4),
                        "true_margin_violated": bool(float(m_final) < 0.0),
                        "d": float(f.d), "eps": float(f.eps), "kappa": float(f.kappa),
                        "net_displacement": float(np.linalg.norm(delta))})
            if src.get("b2") is not None and max_w2_norm is not None:
                rec["kappa_weight_bound_valid"] = bool(max_w2_norm <= src["b2"] + 1e-6)
            retained.append(rec)
        else:
            rec.update({"retained": False,
                        "true_margin_violated": bool(float(m_final) < 0.0),
                        "violated_after_eviction": bool(
                            float(m_final) < 0.0 and (
                                facet_status[fid]["margin_at_eviction"] is None or
                                facet_status[fid]["margin_at_eviction"] >= 0.0))})
            discarded.append(rec)
    gaps = [r["true_minus_lower"] for r in retained]
    return {
        "n_acquired_total": len(facet_sources),
        "n_retained_final": len(retained),
        "n_discarded_final": len(discarded),
        "retained_all_lower_bounds_valid": bool(
            all(r["lower_bound_valid"] for r in retained)) if retained else True,
        "retained_all_affine_bounds_valid": bool(
            all(r["affine_bound_valid"] for r in retained)) if retained else True,
        "retained_lower_bound_violations": int(sum(
            not r["lower_bound_valid"] for r in retained)),
        "retained_affine_bound_violations": int(sum(
            not r["affine_bound_valid"] for r in retained)),
        "retained_affine_minus_lower_mean": float(np.mean(
            [r["affine_minus_lower"] for r in retained])) if retained else None,
        "retained_d_ge_net_displacement": bool(
            all(r["d"] + 1e-4 >= r["net_displacement"] for r in retained)) if retained else True,
        "retained_true_margin_violations": int(sum(
            r["true_margin_violated"] for r in retained)),
        "discarded_true_margin_violations_final": int(sum(
            r["true_margin_violated"] for r in discarded)),
        "discarded_violated_after_eviction": int(sum(
            r["violated_after_eviction"] for r in discarded)),
        "retained_gap_mean": float(np.mean(gaps)) if gaps else None,
        "retained_gap_min": float(np.min(gaps)) if gaps else None,
        "retained_gap_max": float(np.max(gaps)) if gaps else None,
        "retained_d_mean": float(np.mean([r["d"] for r in retained])) if retained else None,
        "retained_kappa_mean": float(np.mean([r["kappa"] for r in retained])) if retained else None,
        "retained_kappa_weight_bound_violations": int(sum(
            r.get("kappa_weight_bound_valid") is False for r in retained)),
        "evicted_records": evicted_records,
        "retained_examples": retained[:20],
    }


__all__ = [
    "LinearClassifier", "TwoLayerTanhMLP", "TaskData", "Scenario",
    "make_linear_scenario", "make_mlp_scenario", "build_model", "make_method",
    "evaluate_model", "run_stream",
]
