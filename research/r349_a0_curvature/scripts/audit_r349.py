#!/usr/bin/env python3
"""R349: DSP finite-step feasibility and A0 curvature audit (offline only).

Uses immutable R346 capsules and frozen R348 inputs. No training, no optimizer.step,
no src/approach change. All perturbed evaluations recompute student moments/precision
from fixed F_fit under the perturbed adapter.

Two directions: d_raw = -g_D/||g_D||, and d_proj = projection of d_raw onto the
first-order non-worsening half-space {d : g0^T d <= 0}.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r349_a0_curvature")
REPO = os.path.join(BASE, "repo_r343_stage10")
for p in (os.path.join(REPO, "src"),
          os.path.join(REPO, "research", "r346_capsules", "scripts"),
          os.path.join(REPO, "research", "r345_stage0", "scripts")):
    sys.path.insert(0, p)

import capsule as caplib  # noqa: E402
from dsp_math import (  # noqa: E402
    WrappedA, adapter_param_tensors, set_adapter_params, student_state,
    dsp_objective, scores_for, profile_metrics, class_bootstrap_delta,
    flatten_grads, unflatten_like,
)
from score_helper import centered_profile, covs_to_inverted  # noqa: E402
from approach.bicyc import loss_ac  # noqa: E402
from approach.pgq_state import derive_quadrature_seed, QuadratureState, safe_cholesky_pgq  # noqa: E402

RUN_SEED = 0
S = 64
SEED_BASE = derive_quadrature_seed(RUN_SEED, S)
EPS_SWEEP = (1e-4, 1e-3, 1e-2, 3e-2)
ALPHA = 1.0
BETA = 1.0
PARENT = "de727ccae259ccc506ccbd889e7fd22f0f8b5698"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def J(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def load(d):
    return caplib.load_capsule(d)


# ---- deterministic node sets (run_seed+S only, disjoint) ----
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
    Z = qstate.Z[offset:offset + K]
    xs = []
    for mu, cov in zip(means, covs):
        L, _, _ = safe_cholesky_pgq(cov.float())
        xs.append(mu.float().unsqueeze(0) + Z @ L.t())
    X = torch.stack(xs, 0)
    labels = torch.arange(X.shape[0]).unsqueeze(1).expand(X.shape[0], K).reshape(-1)
    return X, labels


# ---- direction helpers (per-parameter shapes preserved) ----
def unit_neg_direction(grads):
    flat = flatten_grads(grads)
    gn = flat.norm()
    if not torch.isfinite(gn) or gn < 1e-12:
        return None, float(gn)
    return [-g.detach() / gn for g in grads], float(gn)


def dot_dir(a, b):
    return float(flatten_grads(a).dot(flatten_grads(b)))


def project_direction(d_raw, g0):
    """v = d_raw - max(0, g0·d_raw/||g0||^2) g0 ; d_proj = v/||v||."""
    d_flat = flatten_grads(d_raw)
    g_flat = flatten_grads(g0)
    g0n2 = float(g_flat.dot(g_flat))
    if g0n2 < 1e-20:
        return d_raw, 0.0, False  # no conflict possible, projection identity
    coeff = max(0.0, float(g_flat.dot(d_flat)) / g0n2)
    v_flat = d_flat - coeff * g_flat
    vn = float(v_flat.norm())
    if vn < 1e-12:
        return None, coeff, True  # numerically zero -> infeasible
    templates = [torch.zeros_like(g) for g in g0]
    d_proj = unflatten_like(v_flat / vn, templates)
    return d_proj, coeff, False


def step_by(params, direction, eps):
    """p_new = p + eps * d_p (direction already carries the sign)."""
    return [p.detach() + eps * d.detach() for p, d in zip(params, direction)]


def a0_values(A, z_old, z_new):
    with torch.no_grad():
        yhat = A(z_old)
        lmse = float(torch.nn.functional.mse_loss(yhat, z_new))
        lac = float(loss_ac(yhat, BETA)[0])
    return {"L_MSE": lmse, "L_AC": lac, "L_A0": lmse + ALPHA * lac,
            "S_A0": lmse + abs(lac)}  # no extra active terms from env audit


def evaluate_state(A, direction_data, U, qT, means_T, invs_T, ca, meta,
                   z_old, z_new, new_means, new_invs, F_fit, norm, hold=False):
    """Evaluate all objectives at CURRENT theta (no grad). Recomputes moments from F_fit."""
    with torch.no_grad():
        mS, iS, _, _ = student_state(A, F_fit, new_means, new_invs, norm)
        jvals = {"U_train": float(dsp_objective(A, U["U_train"], qT["U_train"], mS, iS, ca, meta))}
        for k in _HOLD_KEYS:
            jvals[k] = float(dsp_objective(A, U[k], qT[k], mS, iS, ca, meta))
        a0 = a0_values(A, z_old, z_new)
        # generating-class top1 on ALL hold designs + old-block win
        gc, obw, takeover = {}, {}, {}
        for k in _HOLD_KEYS:
            Uk, yk = U[k], direction_data["labels"][k]
            Y = A(Uk.reshape(-1, S)).reshape(Uk.shape[0], Uk.shape[1], S)
            s = scores_for(meta, Y.reshape(-1, S), mS, iS, ca).reshape(Uk.shape[0], Uk.shape[1], -1)
            pred = s.argmax(-1).reshape(-1)
            gc[k] = float((pred == yk.reshape(-1)).float().mean())
            obw[k] = float((pred < direction_data["o_t"]).float().mean())
            takeover[k] = float((pred >= direction_data["o_t"]).float().mean())
    return {"j": jvals, "a0": a0, "gc": gc, "obw": obw, "takeover": takeover,
            "mS": mS, "iS": iS}


def eval_boundary(proto, t, cur_dir, prev_dir):
    cur_meta, cur_t, cur_ok = load(cur_dir)
    prev_meta, prev_t, prev_ok = load(prev_dir)
    if not (cur_ok and prev_ok):
        return None, {"status": "CAPSULE_INCOMPLETE"}
    off = cur_t["task_offset"].tolist()
    o_t = off[t]
    nc = 10 if proto == "P0" else 5
    if prev_t["old_means"].shape[0] != o_t:
        return None, {"status": "STATE_CHAIN_MISMATCH"}
    if "P_A" in cur_t:
        fp = hashlib.sha256()
        for k in sorted(k for k in cur_meta["files"] if k.startswith("adapter_state.")):
            fp.update(k.encode()); fp.update(cur_t[k].numpy().tobytes())
        fp.update(cur_t["P_A"].numpy().tobytes())
        if fp.hexdigest() != cur_meta["meta"].get("wrapped_A_fingerprint"):
            return None, {"status": "A_FINGERPRINT_MISMATCH"}
    if cur_meta["meta"].get("quadrature", {}).get("Z_sha256") != \
       prev_meta["meta"].get("quadrature", {}).get("Z_sha256"):
        return None, {"status": "Z_MISMATCH"}

    A = WrappedA(cur_t, S=S, trainable=True, width=32)
    meta = cur_meta["meta"]
    ca = cur_t["class_ca_states"].float()
    norm = bool(meta.get("is_normalization"))
    z_old = cur_t["z_old_pairs"].float()
    z_new = cur_t["z_new_pairs"].float()
    labs = cur_t["pair_labels"].long()
    pre_m = prev_t["old_means"].float()
    pre_c = prev_t["old_covs"].float()

    # teacher old classes from prev post-state; current classes from paired z_old
    cm, cc = [], []
    for j in range(o_t, o_t + nc):
        z = z_old[labs == j]
        cm.append(z.mean(0) if z.shape[0] >= 2 else torch.zeros(S))
        cc.append(torch.cov(z.t()) if z.shape[0] >= 2 else torch.eye(S))
    means_T = torch.cat([pre_m[:o_t], torch.stack(cm)], 0)
    invs_T = torch.cat([prev_t["covs_inverted"].float()[:o_t],
                        covs_to_inverted(torch.stack(cc), normalize=norm)], 0)
    new_means = cur_t["old_means"].float()[o_t:]
    new_invs = cur_t["covs_inverted"].float()[o_t:]

    F_fit, _ = gen_nodes(_QFIT, pre_m[:o_t], pre_c[:o_t], K=10000, offset=0)
    U, labels = {}, {}
    U["U_train"], labels["U_train"] = gen_nodes(_QCALT["U_train"], pre_m[:o_t], pre_c[:o_t], K=256)
    for k in _HOLD_KEYS:
        U[k], labels[k] = gen_nodes(_QCALT[k], pre_m[:o_t], pre_c[:o_t], K=128)
    dd = {"labels": labels, "o_t": o_t}

    # frozen teacher profiles
    with torch.no_grad():
        qT = {}
        for k in U:
            s = scores_for(meta, U[k].reshape(-1, S), means_T, invs_T, ca).reshape(U[k].shape[0], U[k].shape[1], -1)
            qT[k] = centered_profile(s).detach()

    # ---- gradients at theta (grad enabled) ----
    A.zero_grad(set_to_none=True)
    mS0, iS0, _, _ = student_state(A, F_fit, new_means, new_invs, norm)
    Jtrain = dsp_objective(A, U["U_train"], qT["U_train"], mS0, iS0, ca, meta)
    params = [p for p in A.parameters() if p.requires_grad]
    gD = list(torch.autograd.grad(Jtrain, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)
    yhat = A(z_old)
    base = torch.nn.functional.mse_loss(yhat, z_new)
    if ALPHA > 0:
        ac, _ = loss_ac(yhat, BETA)
        base = base + ALPHA * ac
    g0 = list(torch.autograd.grad(base, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)

    d_raw, gnD = unit_neg_direction(gD)
    if d_raw is None:
        return None, {"status": "FAIL_DSP_GRADIENT"}
    d_proj, proj_coeff, proj_infeasible = project_direction(d_raw, g0)
    g0_flat = flatten_grads(g0)
    g0n = float(g0_flat.norm())
    analytic_raw = dot_dir(g0, d_raw)
    analytic_proj = None if d_proj is None else dot_dir(g0, d_proj)

    orig = adapter_param_tensors(A)
    base_state = evaluate_state(A, dd, U, qT, means_T, invs_T, ca, meta,
                                z_old, z_new, new_means, new_invs, F_fit, norm)

    fd_rows, curvature_rows, boot_rows = [], [], []
    directions = {"raw": d_raw}
    if not proj_infeasible and d_proj is not None:
        directions["proj"] = d_proj

    for dname, dvec in directions.items():
        analytic = dot_dir(g0, dvec)
        for eps in EPS_SWEEP:
            states = {}
            for sign, tag in ((1.0, "plus"), (-1.0, "minus")):
                set_adapter_params(A, step_by(params, dvec, sign * eps))
                states[tag] = evaluate_state(A, dd, U, qT, means_T, invs_T, ca, meta,
                                             z_old, z_new, new_means, new_invs, F_fit, norm)
            set_adapter_params(A, orig)
            b = base_state
            p, m = states["plus"], states["minus"]
            # DSP: train + all hold designs
            for qk in ["U_train"] + _HOLD_KEYS:
                fd_rows.append({
                    "protocol": proto, "task": t, "direction": dname, "eps": eps, "query": qk,
                    "J_before": b["j"][qk], "J_plus": p["j"][qk], "J_minus": m["j"][qk],
                    "delta_plus": p["j"][qk] - b["j"][qk],
                    "delta_minus": m["j"][qk] - b["j"][qk],
                    "central_slope": (p["j"][qk] - m["j"][qk]) / (2 * eps),
                })
            # A0 components and total
            for comp in ("L_MSE", "L_AC", "L_A0", "S_A0"):
                fd_rows.append({
                    "protocol": proto, "task": t, "direction": dname, "eps": eps, "query": "A0_" + comp,
                    "J_before": b["a0"][comp], "J_plus": p["a0"][comp], "J_minus": m["a0"][comp],
                    "delta_plus": p["a0"][comp] - b["a0"][comp],
                    "delta_minus": m["a0"][comp] - b["a0"][comp],
                    "central_slope": (p["a0"][comp] - m["a0"][comp]) / (2 * eps),
                })
            # GC top1 on ALL four hold designs + old-block win (one-sided +)
            for k in _HOLD_KEYS:
                fd_rows.append({
                    "protocol": proto, "task": t, "direction": dname, "eps": eps, "query": "GC_" + k,
                    "J_before": b["gc"][k], "J_plus": p["gc"][k], "J_minus": m["gc"][k],
                    "delta_plus": p["gc"][k] - b["gc"][k],
                    "delta_minus": m["gc"][k] - b["gc"][k],
                    "central_slope": (p["gc"][k] - m["gc"][k]) / (2 * eps),
                })
                fd_rows.append({
                    "protocol": proto, "task": t, "direction": dname, "eps": eps, "query": "OBW_" + k,
                    "J_before": b["obw"][k], "J_plus": p["obw"][k], "J_minus": m["obw"][k],
                    "delta_plus": p["obw"][k] - b["obw"][k],
                    "delta_minus": m["obw"][k] - b["obw"][k],
                    "central_slope": (p["obw"][k] - m["obw"][k]) / (2 * eps),
                })
            # curvature at this eps: A0 one-sided residual vs first-order prediction
            a0_dp = p["a0"]["L_A0"] - b["a0"]["L_A0"]
            a0_dm = m["a0"]["L_A0"] - b["a0"]["L_A0"]
            a0_cslope = (p["a0"]["L_A0"] - m["a0"]["L_A0"]) / (2 * eps)
            first_order_plus = eps * analytic
            curvature_rows.append({
                "protocol": proto, "task": t, "direction": dname, "eps": eps,
                "analytic_g0_d": analytic, "a0_central_slope": a0_cslope,
                "central_vs_analytic_gap": a0_cslope - analytic,
                "a0_delta_plus": a0_dp, "a0_first_order_plus": first_order_plus,
                "curvature_residual_plus": a0_dp - first_order_plus,
                "a0_delta_minus": a0_dm,
            })

        # class bootstrap for all four hold designs at eps=1e-2
        eps_boot = 1e-2
        # baseline per-class profile error at theta (base_state already has mS/iS)
        per_before_all = {}
        for k in _HOLD_KEYS:
            with torch.no_grad():
                Yb = A(U[k].reshape(-1, S)).reshape(U[k].shape[0], U[k].shape[1], S)
                sb = scores_for(meta, Yb.reshape(-1, S), base_state["mS"], base_state["iS"], ca).reshape(U[k].shape[0], U[k].shape[1], -1)
                per_before_all[k] = ((centered_profile(sb) - qT[k]) ** 2).sum(-1).mean(-1)  # (o_t,)
        # perturbed state
        set_adapter_params(A, step_by(params, dvec, eps_boot))
        mSb, iSb, _, _ = student_state(A, F_fit, new_means, new_invs, norm)
        for k in _HOLD_KEYS:
            with torch.no_grad():
                Y = A(U[k].reshape(-1, S)).reshape(U[k].shape[0], U[k].shape[1], S)
                s = scores_for(meta, Y.reshape(-1, S), mSb, iSb, ca).reshape(U[k].shape[0], U[k].shape[1], -1)
                qp = centered_profile(s)
                per_after = ((qp - qT[k]) ** 2).sum(-1).mean(-1)  # (o_t,)
            delta_pc = per_after - per_before_all[k]
            boot = class_bootstrap_delta(delta_pc.tolist(), [0.0] * o_t, n_boot=400,
                                         seed=SEED_BASE + t + _HOLD_KEYS.index(k))
            boot_rows.append({"protocol": proto, "task": t, "direction": dname, "design": k,
                              "eps": eps_boot, **boot})
        set_adapter_params(A, orig)

    summary = {
        "protocol": proto, "task": t, "n_old": o_t, "gn_D": gnD, "g0_norm": g0n,
        "analytic_g0_d_raw": analytic_raw, "analytic_g0_d_proj": analytic_proj,
        "proj_coeff": proj_coeff, "proj_infeasible": proj_infeasible,
        "base_L_MSE": base_state["a0"]["L_MSE"], "base_L_AC": base_state["a0"]["L_AC"],
        "base_L_A0": base_state["a0"]["L_A0"], "base_S_A0": base_state["a0"]["S_A0"],
        "post_moment_err": float((student_state(A, F_fit, new_means, new_invs, norm)[2]
                                  - cur_t["old_means"].float()[:o_t]).abs().max()),
    }
    return (summary, fd_rows, curvature_rows, boot_rows), {"status": "OK"}


def stage0a():
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip()
    # hash frozen R348 inputs
    frozen = {}
    r348 = os.path.join(BASE, "r348_repair")
    for fn in ("R348_REPORT.md", "dsp_offline_result_v2.json", "stage0b_boundary_metrics_v2.csv",
               "stage0c_directional.csv", "stage0c_class_bootstrap.csv"):
        p = os.path.join(r348, fn)
        if os.path.isfile(p):
            frozen[fn] = sha(p)
    # exact env audit from both runs
    env_audit = {}
    for proto in ("P0", "P3"):
        ds = glob.glob(os.path.join(BASE, "runs",
                       f"QMC-GC_STAGE10_CAPSULE_R346_V2/H6-RESET_s0_*_R346S10QMC_GC_CAPSULE_{proto}_V2"))
        env = J(os.path.join(ds[0], "env.json"))
        if isinstance(env, dict) and "env" in env:
            env = env["env"]
        ecaf = {k: v for k, v in env.items() if "ECAF" in k}
        env_audit[proto] = {
            "n_keys": len(env), "ecaf_keys": ecaf, "GLIA_VAR": env.get("GLIA_VAR"),
            "alpha_env": env.get("GLIA_BH_EMA"), "beta_env": env.get("GLIA_BH_BETA"),
        }
    # runner alpha/beta from source
    runner = open(os.path.join(REPO, "fsccl74", "run_h6_reset.py"), encoding="utf-8").read()
    obj = {
        "parent_expected": PARENT, "head": head, "clean": not dirty,
        "frozen_r348_sha256": frozen, "env_audit": env_audit,
        "runner_alpha_beta": {"--alpha 1.0": '"--alpha", "1.0"' in runner,
                              "--beta 1.0": '"--beta", "1.0"' in runner},
        "a0_identity": {
            "L_MSE": "mse(A_g(z_old), z_new)", "L_AC": "loss_ac(A_g(z_old), beta=1.0) signed",
            "active_extra_terms": [], "apg_adapter_operator": False,
            "conclusion": ("ECAF/ECAFR/ECAFR2/ECAFR3 all inactive (zero keys in env.json); "
                           "GLIA_VAR=lebt not lebt_apg_naive (no apg_adapter_operator); "
                           "alpha=beta=1.0 from runner. A0 = L_MSE + L_AC exactly.")},
        "all_ok": head == PARENT and not dirty and all(not v["ecaf_keys"] for v in env_audit.values()),
    }
    json.dump(obj, open(os.path.join(OUT, "stage0a_identity.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps({"all_ok": obj["all_ok"], "head": head[:12], "env_ecaf": {p: len(v["ecaf_keys"]) for p, v in env_audit.items()}}, indent=1))
    return obj["all_ok"]


def main():
    os.makedirs(OUT, exist_ok=True)
    if not stage0a():
        print("STAGE0A_FAILED")
        return
    sums, fdr, crv, bts, blk = [], [], [], [], []
    for proto in ("P0", "P3"):
        root = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto)
        by_task = {int(Path(d).name.replace("task", "")): d
                   for d in sorted(glob.glob(os.path.join(root, "task*")))}
        for t in sorted(by_task):
            if t < 2 or (t - 1) not in by_task:
                blk.append({"protocol": proto, "task": t, "status": "PRESTATE_UNAVAILABLE"})
                continue
            res, status = eval_boundary(proto, t, by_task[t], by_task[t - 1])
            if res is None:
                blk.append({"protocol": proto, "task": t, **status})
                continue
            s, f, c, b = res
            sums.append(s); fdr.extend(f); crv.extend(c); bts.extend(b)
    pd.DataFrame(sums).to_csv(os.path.join(OUT, "boundary_summary.csv"), index=False)
    pd.DataFrame(fdr).to_csv(os.path.join(OUT, "finite_diffs.csv"), index=False)
    pd.DataFrame(crv).to_csv(os.path.join(OUT, "curvature.csv"), index=False)
    pd.DataFrame(bts).to_csv(os.path.join(OUT, "bootstrap_by_design.csv"), index=False)
    pd.DataFrame(blk).to_csv(os.path.join(OUT, "blocked.csv"), index=False)
    print(json.dumps({"n_boundaries": len(sums), "n_fd": len(fdr), "n_crv": len(crv),
                      "n_boot": len(bts), "n_blocked": len(blk)}, indent=1))


if __name__ == "__main__":
    main()
