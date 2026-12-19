#!/usr/bin/env python3
"""R348 Stage 0A/0B: corrected DSP offline audit.

Read-only over immutable R346 capsules. No training, no optimizer.step, no
parameter fitting, no B0/10ep/30ep/200ep, no DSP loss in src/.

Every evaluation of J_U(theta) recomputes student moments/precision from F_fit
under the current theta. Gradients are kept per-parameter with exact shapes.
True generating-class top-1 carries source class labels.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r348_repair")
REPO = os.path.join(BASE, "repo_r343_stage10")
for p in (os.path.join(REPO, "src"),
          os.path.join(REPO, "research", "r346_capsules", "scripts"),
          os.path.join(REPO, "research", "r345_stage0", "scripts")):
    sys.path.insert(0, p)

import capsule as caplib  # noqa: E402
from dsp_math import (  # noqa: E402
    WrappedA, adapter_param_tensors, set_adapter_params, student_state,
    dsp_objective, scores_for, profile_metrics, class_bootstrap_delta,
    directional_summary, flatten_grads, per_param_step,
)
from score_helper import centered_profile, covs_to_inverted  # noqa: E402
from approach.bicyc import loss_ac  # noqa: E402
from approach.pgq_state import derive_quadrature_seed, QuadratureState, safe_cholesky_pgq  # noqa: E402

RUN_SEED = 0
S = 64
SEED_BASE = derive_quadrature_seed(RUN_SEED, S)
FLOOR = 1e-3
DEGENERATE = 1e-4
ALPHA = 1.0  # resolved runner: --alpha 1.0 ; no ECAF keys in effective config
BETA = 1.0   # resolved runner: --beta 1.0
EPS_SWEEP = (1e-4, 1e-3, 1e-2, 3e-2)


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def J(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def load(d):
    return caplib.load_capsule(d)


# deterministic node sets derived from RUN_SEED + S only (never protocol/task index)
_QFIT = QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED, torch.device("cpu"))
_QCALT = {
    "U_train": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 101, torch.device("cpu")),
    "U_hold0": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 211, torch.device("cpu")),
    "U_hold1": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 307, torch.device("cpu")),
    "U_hold2": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 419, torch.device("cpu")),
    "U_hold3": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 523, torch.device("cpu")),
}
_HOLD_KEYS = [k for k in _QCALT if k.startswith("U_hold")]


def gen_nodes(qstate, means, covs, K, offset=0):
    """QMC support nodes; returns (C, K, S) and generating-class labels (C*K,)."""
    Z = qstate.Z[offset:offset + K]
    xs = []
    for mu, cov in zip(means, covs):
        L, _, _ = safe_cholesky_pgq(cov.float())
        xs.append(mu.float().unsqueeze(0) + Z @ L.t())
    X = torch.stack(xs, 0)
    labels = torch.arange(X.shape[0]).unsqueeze(1).expand(X.shape[0], K).reshape(-1)
    return X, labels


def a0_gradient(A, z_old, z_new):
    """Exact active A0 objective: MSE + alpha*loss_ac, per source+resolved config."""
    yhat = A(z_old)
    base = torch.nn.functional.mse_loss(yhat, z_new)
    if ALPHA > 0:
        ac, _ = loss_ac(yhat, BETA)
        base = base + ALPHA * ac
    A.zero_grad(set_to_none=True)
    base.backward()
    g = [p.grad.detach().clone() for p in A.parameters() if p.grad is not None]
    return base.detach(), g


def eval_boundary(proto, t, cur_dir, prev_dir):
    cur_meta, cur_t, cur_ok = load(cur_dir)
    prev_meta, prev_t, prev_ok = load(prev_dir)
    if not (cur_ok and prev_ok):
        return None, {"status": "CAPSULE_INCOMPLETE"}
    off = cur_t["task_offset"].tolist()
    o_t = off[t]
    nc = 10 if proto == "P0" else 5
    # state chain checks
    if prev_t["old_means"].shape[0] != o_t:
        return None, {"status": "STATE_CHAIN_MISMATCH"}
    # A fingerprint
    if "P_A" in cur_t:
        fp = hashlib.sha256()
        for k in sorted(k for k in cur_meta["files"] if k.startswith("adapter_state.")):
            fp.update(k.encode()); fp.update(cur_t[k].numpy().tobytes())
        fp.update(cur_t["P_A"].numpy().tobytes())
        if fp.hexdigest() != cur_meta["meta"].get("wrapped_A_fingerprint"):
            return None, {"status": "A_FINGERPRINT_MISMATCH"}
    Zc = cur_meta["meta"].get("quadrature", {}).get("Z_sha256")
    Zp = prev_meta["meta"].get("quadrature", {}).get("Z_sha256")
    if Zc != Zp:
        return None, {"status": "Z_MISMATCH"}

    A = WrappedA(cur_t, S=S, trainable=True, width=32)
    meta = cur_meta["meta"]
    ca = cur_t["class_ca_states"].float()

    # teacher: old classes from prev post-task Gaussian (== this task pre-adaptation);
    # current classes from paired z_old under the frozen old model.
    pre_m = prev_t["old_means"].float()
    pre_c = prev_t["old_covs"].float()
    zold = cur_t["z_old_pairs"].float()
    labs = cur_t["pair_labels"].long()
    cm, cc = [], []
    for j in range(o_t, o_t + nc):
        z = zold[labs == j]
        cm.append(z.mean(0) if z.shape[0] >= 2 else torch.zeros(S))
        cc.append(torch.cov(z.t()) if z.shape[0] >= 2 else torch.eye(S))
    means_T = torch.cat([pre_m[:o_t], torch.stack(cm)], 0)
    covs_T = torch.cat([pre_c[:o_t], torch.stack(cc)], 0)
    invs_T = torch.cat([
        prev_t["covs_inverted"].float()[:o_t],
        covs_to_inverted(torch.stack(cc), normalize=bool(meta.get("is_normalization"))),
    ], 0)
    new_means = cur_t["old_means"].float()[o_t:]
    new_invs = cur_t["covs_inverted"].float()[o_t:]

    # disjoint node sets
    F_fit, _ = gen_nodes(_QFIT, pre_m[:o_t], pre_c[:o_t], K=10000, offset=0)
    U_train, y_train = gen_nodes(_QCALT["U_train"], pre_m[:o_t], pre_c[:o_t], K=256, offset=0)
    U_hold = {}
    y_hold = {}
    for k in _HOLD_KEYS:
        U_hold[k], y_hold[k] = gen_nodes(_QCALT[k], pre_m[:o_t], pre_c[:o_t], K=128, offset=0)

    # teacher profiles frozen (computed once, no grad)
    with torch.no_grad():
        sT_tr = scores_for(meta, U_train.reshape(-1, S), means_T, invs_T, ca).reshape(o_t, 256, -1)
        qT_tr = centered_profile(sT_tr).detach()
        qT_hold = {}
        sT_hold = {}
        for k in _HOLD_KEYS:
            s = scores_for(meta, U_hold[k].reshape(-1, S), means_T, invs_T, ca).reshape(o_t, 128, -1)
            qT_hold[k] = centered_profile(s).detach()
            sT_hold[k] = s.detach()

    def objective_for(Uset, qT, recompute=True):
        mS, iS, mu, iv = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
        return dsp_objective(A, Uset, qT, mS, iS, ca, meta)

    # post-moment parity (sanity: reconstructed old means match saved post state)
    with torch.no_grad():
        mS0, iS0, mu0, iv0 = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
    m_err = float((mu0 - cur_t["old_means"].float()[:o_t]).abs().max())
    if m_err > 1e-2:
        return None, {"status": "POST_MOMENT_PARITY_FAIL", "max_mean_err": m_err}

    # ---- full A-only DSP gradient (query + statistics paths) ----
    A.zero_grad(set_to_none=True)
    J_train = objective_for(U_train, qT_tr)
    params = [p for p in A.parameters() if p.requires_grad]
    g_full = list(torch.autograd.grad(J_train, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)
    # query-only path: detach student moments/precision
    mS_d, iS_d, _, _ = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
    with torch.no_grad():
        mS_d = mS_d.detach(); iS_d = iS_d.detach()
    J_q = dsp_objective(A, U_train, qT_tr, mS_d, iS_d, ca, meta)
    g_q = list(torch.autograd.grad(J_q, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)
    g_stats = [gf - gq for gf, gq in zip(g_full, g_q)]

    # ---- exact active A0 gradient ----
    a0_loss, g_a0 = a0_gradient(A, zold, cur_t["z_new_pairs"].float())
    A.zero_grad(set_to_none=True)

    gf_flat = flatten_grads(g_full)
    gq_flat = flatten_grads(g_q)
    gs_flat = flatten_grads(g_stats)
    ga_flat = flatten_grads(g_a0)
    ratio = float(gf_flat.norm() / max(ga_flat.norm(), 1e-12))
    cos = float(torch.nn.functional.cosine_similarity(gf_flat.unsqueeze(0), ga_flat.unsqueeze(0)).item())
    grad_ok = bool(torch.isfinite(gf_flat).all() and gf_flat.norm() > 0)

    # ---- train-objective derivative consistency (moments recomputed each step) ----
    orig_params = adapter_param_tensors(A)
    train_delta = {}
    for eps in EPS_SWEEP:
        step = per_param_step(params, g_full, eps, unit_norm=True)
        set_adapter_params(A, step)
        J_new = objective_for(U_train, qT_tr)
        train_delta[eps] = float(J_new.detach() - J_train.detach())
        set_adapter_params(A, orig_params)
    # analytic directional derivative along -g/||g|| == -||g||
    analytic = -float(gf_flat.norm())
    fd_slope = train_delta[EPS_SWEEP[0]] / EPS_SWEEP[0]
    deriv_consistent = bool(abs(fd_slope - analytic) <= 0.15 * abs(analytic) + 1e-8)

    # ---- held-out directional generalization (multi-design, class bootstrap) ----
    hold_rows = []
    # baseline student state at theta (once); shared across all hold designs
    mS_b, iS_b, _, _ = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
    base_hold = {k: float(dsp_objective(A, U_hold[k], qT_hold[k], mS_b, iS_b, ca, meta))
                 for k in _HOLD_KEYS}
    for eps in EPS_SWEEP:
        step = per_param_step(params, g_full, eps, unit_norm=True)
        set_adapter_params(A, step)
        mS_e, iS_e, _, _ = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
        for k in _HOLD_KEYS:
            J_new = dsp_objective(A, U_hold[k], qT_hold[k], mS_e, iS_e, ca, meta)
            hold_rows.append({"protocol": proto, "task": t, "design": k, "eps": eps,
                              "j_before": base_hold[k], "j_after": float(J_new.detach()),
                              "delta": float(J_new.detach() - base_hold[k])})
        set_adapter_params(A, orig_params)
    # class-bootstrap of the per-class profile-error delta on each hold design (eps=1e-2)
    boot = {}
    eps_boot = 1e-2
    # baseline student profile at theta (BEFORE the DSP step) -- NOT teacher-vs-teacher
    qp_before = {}
    s0_before = {}
    for k in _HOLD_KEYS:
        Y0 = A(U_hold[k].reshape(-1, S)).reshape(o_t, 128, S)
        s0 = scores_for(meta, Y0.reshape(-1, S), mS_b, iS_b, ca).reshape(o_t, 128, -1)
        qp_before[k] = centered_profile(s0)
        s0_before[k] = s0
    # DSP step, recompute student state from F_fit under perturbed theta
    step = per_param_step(params, g_full, eps_boot, unit_norm=True)
    set_adapter_params(A, step)
    mSb, iSb, _, _ = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
    for k in _HOLD_KEYS:
        Yb = A(U_hold[k].reshape(-1, S)).reshape(o_t, 128, S)
        s_plus_b = scores_for(meta, Yb.reshape(-1, S), mSb, iSb, ca).reshape(o_t, 128, -1)
        qp_b = centered_profile(s_plus_b)
        per_before = ((qp_before[k] - qT_hold[k]) ** 2).sum(-1).mean(-1)  # (o_t,)
        per_after = ((qp_b - qT_hold[k]) ** 2).sum(-1).mean(-1)  # (o_t,)
        class_delta = per_after - per_before  # (o_t,) per-class error CHANGE
        boot[k] = class_bootstrap_delta(class_delta.tolist(), [0.0] * o_t,
                                        n_boot=400, seed=SEED_BASE + t)
    # harm checks: generating-class top1 and A0 objective after the DSP step
    harm_gc_after = float((s_plus_b.argmax(-1).reshape(-1) == y_hold[k].reshape(-1)).float().mean())
    a0_after, _ = a0_gradient(A, zold, cur_t["z_new_pairs"].float())
    harm_a0_after = float(a0_after)
    set_adapter_params(A, orig_params)
    with torch.no_grad():
        gc_before = float((s0_before[k].argmax(-1).reshape(-1) == y_hold[k].reshape(-1)).float().mean())

    # ---- decision-quality in q-units on held out support (teacher vs student at theta) ----
    with torch.no_grad():
        mS_f, iS_f, _, _ = student_state(A, F_fit, new_means, new_invs, bool(meta.get("is_normalization")))
        k = _HOLD_KEYS[0]
        Yb = A(U_hold[k].reshape(-1, S)).reshape(o_t, 128, S)
        s_plus_final = scores_for(meta, Yb.reshape(-1, S), mS_f, iS_f, ca).reshape(o_t, 128, -1)
        s_plus_2d = s_plus_final.reshape(-1, s_plus_final.shape[-1])
        t_scores_2d = sT_hold[k].reshape(-1, sT_hold[k].shape[-1])
        pm = profile_metrics(s_plus_2d, t_scores_2d, y_hold[k], old_n=o_t)
        # per-class teacher/student gc accuracy for bootstrap
        t_pred = sT_hold[k].argmax(-1).reshape(o_t, 128)
        s_pred = s_plus_final.argmax(-1).reshape(o_t, 128)
        yl = y_hold[k].reshape(o_t, 128)
        t_pc = (t_pred == yl).float().mean(-1).tolist()
        s_pc = (s_pred == yl).float().mean(-1).tolist()
    teacher_boot = class_bootstrap_delta(t_pc, s_pc, n_boot=400, seed=SEED_BASE + t + 7)

    row = {
        "protocol": proto, "task": t, "n_old": o_t,
        "Z_sha256": Zc, "A_fingerprint_match": True, "post_moment_max_err": m_err,
        # corrected decision metrics
        "teacher_gc_top1": pm["teacher_gc_top1"],
        "student_gc_top1": pm["student_gc_top1"],
        "teacher_minus_student_gc_boot": teacher_boot["mean"],
        "gc_boot_lo": teacher_boot["lo"], "gc_boot_hi": teacher_boot["hi"],
        "old_block_win_teacher": pm["old_block_win_teacher"],
        "old_block_win_student": pm["old_block_win_student"],
        "old_to_new_takeover": pm["old_to_new_takeover"],
        "top1_agreement": pm["top1_agreement"],
        "profile_mse": pm["profile_mse"], "profile_above_floor": bool(pm["profile_mse"] > FLOOR),
        "gamma_q_half_frac": pm["gamma_q_half_frac"],
        "gamma_raw_half_diag_frac": pm["gamma_raw_half_diag_frac"],
        "raw_centered_score_rms": pm["raw_centered_score_rms"],
        "normalized_profile_rms": pm["normalized_profile_rms"],
        "norm_rms_dev": pm["norm_rms_dev"],
        "degenerate_frac": float(sum(1 for k in _HOLD_KEYS if pm["raw_centered_score_rms"] < DEGENERATE) / len(_HOLD_KEYS)),
        "sign_agreement": pm["sign_agreement"],
        # DSP-step harm checks (eps_boot=1e-2)
        "gc_top1_before_step": gc_before, "gc_top1_after_step": harm_gc_after,
        "gc_top1_step_delta": harm_gc_after - gc_before,
        "a0_loss_before_step": float(a0_loss), "a0_loss_after_step": harm_a0_after,
        "a0_loss_step_delta": harm_a0_after - float(a0_loss),
        # gradients
        "dsp_loss": float(J_train.detach()), "grad_norm": float(gf_flat.norm()),
        "grad_query_norm": float(gq_flat.norm()), "grad_stats_norm": float(gs_flat.norm()),
        "a0_loss": float(a0_loss), "a0_grad_norm": float(ga_flat.norm()),
        "grad_ratio": ratio, "grad_cosine": cos, "gradient_finite_nonzero": grad_ok,
        # derivative consistency
        "analytic_dir_deriv": analytic, "train_fd_slope": fd_slope,
        "deriv_consistent": deriv_consistent,
        "train_delta_1e4": train_delta[1e-4], "train_delta_1e3": train_delta[1e-3],
        "train_delta_1e2": train_delta[1e-2], "train_delta_3e2": train_delta[3e-2],
    }
    return (row, hold_rows, boot), {"status": "OK"}


def main():
    # ---- Stage 0A: preserve R347 outputs immutably; hash all inputs ----
    r347 = os.path.join(BASE, "r347_offline")
    preserved = {}
    for fn in ("stage0a_capsule_audit.csv", "stage0b_boundary_metrics.csv",
               "stage0c_gradient_metrics.csv", "dsp_offline_result.json"):
        p = os.path.join(r347, fn)
        if os.path.isfile(p):
            preserved[fn] = sha(p)
    input_hashes = {}
    for p in (os.path.join(REPO, "src", "approach", "pgq_state.py"),
              os.path.join(REPO, "research", "r345_stage0", "scripts", "score_helper.py"),
              os.path.join(REPO, "research", "r346_capsules", "scripts", "capsule.py")):
        if os.path.isfile(p):
            input_hashes[os.path.basename(p)] = sha(p)
    src_head = subprocess_check(["git", "rev-parse", "HEAD"], cwd=REPO)
    src_dirty = subprocess_check(["git", "status", "--porcelain"], cwd=REPO)

    rows, hold_rows, boot_rows, block_rows = [], [], [], []
    for proto in ("P0", "P3"):
        root = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto)
        dirs = sorted(glob.glob(os.path.join(root, "task*")))
        by_task = {int(Path(d).name.replace("task", "")): d for d in dirs}
        for t in sorted(by_task):
            if t < 2 or (t - 1) not in by_task:
                block_rows.append({"protocol": proto, "task": t, "status": "PRESTATE_UNAVAILABLE"})
                continue
            res, status = eval_boundary(proto, t, by_task[t], by_task[t - 1])
            if res is None:
                block_rows.append({"protocol": proto, "task": t, **status})
                continue
            row, hrows, boots = res
            rows.append(row)
            hold_rows.extend(hrows)
            for k, b in boots.items():
                boot_rows.append({"protocol": proto, "task": t, "design": k,
                                  "eps": 1e-2, **b})

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "stage0b_boundary_metrics_v2.csv"), index=False)
    pd.DataFrame(hold_rows).to_csv(os.path.join(OUT, "stage0c_directional.csv"), index=False)
    pd.DataFrame(boot_rows).to_csv(os.path.join(OUT, "stage0c_class_bootstrap.csv"), index=False)
    pd.DataFrame(block_rows).to_csv(os.path.join(OUT, "blocked_boundaries_v2.csv"), index=False)

    # ---- Stop code from pre-registered criteria, summaries generated from rows ----
    dsum = directional_summary(hold_rows, col="delta")
    n_valid = len(rows)
    # teacher unreliable: gc boot hi < 0 on majority of valid boundaries
    n_teacher_worse = sum(1 for r in rows if r["gc_boot_hi"] < 0)
    frac_teacher_worse = n_teacher_worse / n_valid if n_valid else 0.0
    # score closed: no boundary above floor
    n_above = sum(1 for r in rows if r["profile_above_floor"])
    # gradient failures
    grad_fail = sum(1 for r in rows if not r["gradient_finite_nonzero"])
    deriv_fail = sum(1 for r in rows if not r["deriv_consistent"])
    # held-out: fraction of designs/eps with negative delta (from rows)
    frac_neg = dsum["n_negative"] / dsum["n"] if dsum["n"] else 0.0
    # class bootstrap: fraction of designs with hi<0 (stable improvement) or lo>0 (harm)
    boot_stable_improve = sum(1 for b in boot_rows if b["hi"] < 0)
    boot_stable_harm = sum(1 for b in boot_rows if b["lo"] > 0)

    harm_gc = int((df["gc_top1_step_delta"] < -0.01).sum()) if len(df) else 0
    harm_a0 = int((df["a0_loss_step_delta"] > 0.05 * df["a0_loss_before_step"].abs().clip(lower=1e-8)).sum()) if len(df) else 0
    if src_dirty.strip() or grad_fail or deriv_fail:
        verdict = "BLOCKED_IMPLEMENTATION"
    elif frac_teacher_worse > 0.5:
        verdict = "FAIL_TEACHER_UNRELIABLE"
    elif n_above == 0:
        verdict = "FAIL_SCORE_ALREADY_CLOSED"
    elif frac_neg > 0.75 and boot_stable_improve > 0 and boot_stable_harm == 0 and harm_gc == 0 and harm_a0 == 0:
        verdict = "PASS_DSP_OFFLINE_FEASIBILITY"
    elif frac_neg < 0.25 and boot_stable_harm > boot_stable_improve:
        verdict = "FAIL_GRADIENT_PATH"
    else:
        verdict = "INCONCLUSIVE"

    result = {
        "verdict": verdict,
        "parent_head": "eb6121440a3981e0c8feb4a32df69cd000cf6cf1",
        "source_head": src_head, "source_dirty": bool(src_dirty.strip()),
        "n_valid_boundaries": n_valid, "n_blocked": len(block_rows),
        "preserved_r347_sha256": preserved, "input_sha256": input_hashes,
        "constants": {"RUN_SEED": RUN_SEED, "S": S, "FLOOR": FLOOR, "ALPHA": ALPHA,
                      "BETA": BETA, "EPS_SWEEP": list(EPS_SWEEP),
                      "node_sets": ["F_fit", "U_train"] + _HOLD_KEYS,
                      "node_set_derivation": "run_seed+S offsets only; never protocol/task"},
        "teacher_worse_boundaries": n_teacher_worse, "teacher_worse_fraction": frac_teacher_worse,
        "profile_above_floor_boundaries": n_above,
        "gradient_failures": grad_fail, "derivative_failures": deriv_fail,
        "directional_summary": dsum, "directional_frac_negative": frac_neg,
        "boot_stable_improve": boot_stable_improve, "boot_stable_harm": boot_stable_harm,
        "harm_gc_boundaries": harm_gc, "harm_a0_boundaries": harm_a0,
        "per_protocol": {},
    }
    for proto in ("P0", "P3"):
        sub = df[df.protocol == proto]
        hsub = [r for r in hold_rows if r["protocol"] == proto]
        result["per_protocol"][proto] = {
            "n_boundaries": int(len(sub)),
            "teacher_gc_top1_mean": float(sub["teacher_gc_top1"].mean()) if len(sub) else None,
            "student_gc_top1_mean": float(sub["student_gc_top1"].mean()) if len(sub) else None,
            "profile_mse_mean": float(sub["profile_mse"].mean()) if len(sub) else None,
            "grad_ratio_median": float(sub["grad_ratio"].median()) if len(sub) else None,
            "grad_cosine_median": float(sub["grad_cosine"].median()) if len(sub) else None,
            "directional": directional_summary(hsub, col="delta"),
        }
    with open(os.path.join(OUT, "dsp_offline_result_v2.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
    print(json.dumps({
        "verdict": verdict, "n_valid": n_valid, "n_blocked": len(block_rows),
        "teacher_worse_frac": round(frac_teacher_worse, 3),
        "profile_above_floor": n_above, "grad_fail": grad_fail, "deriv_fail": deriv_fail,
        "directional": dsum, "boot_improve": boot_stable_improve, "boot_harm": boot_stable_harm,
    }, indent=1))


def subprocess_check(cmd, cwd):
    import subprocess
    return subprocess.check_output(cmd, cwd=cwd, text=True).strip()


if __name__ == "__main__":
    main()
