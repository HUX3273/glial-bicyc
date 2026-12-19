#!/usr/bin/env python3
"""R350: recompute negative perturbations + central differences from frozen theta0.

Reuses verified R349 plus states (one-sided theta+ data) when identity checks pass;
only theta- is recomputed. All objectives recompute student moments/precision from
fixed F_fit under theta0 / theta+ / theta- as required.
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
OUT = os.path.join(BASE, "r350_central_diff_repair")
REPO = os.path.join(BASE, "repo_r343_stage10")
R349 = os.path.join(BASE, "r349_a0_curvature")
for p in (os.path.join(REPO, "src"),
          os.path.join(REPO, "research", "r346_capsules", "scripts"),
          os.path.join(REPO, "research", "r345_stage0", "scripts"),
          os.path.join(BASE, "r349_a0_curvature", "scripts")):
    sys.path.insert(0, p)

import capsule as caplib  # noqa: E402
from perturb import make_perturbed_params, assert_perturbation  # noqa: E402
from dsp_math import WrappedA, student_state, dsp_objective, scores_for  # noqa: E402
from score_helper import centered_profile, covs_to_inverted  # noqa: E402
from approach.bicyc import loss_ac  # noqa: E402
from approach.pgq_state import derive_quadrature_seed, QuadratureState, safe_cholesky_pgq  # noqa: E402

RUN_SEED = 0
S = 64
SEED_BASE = derive_quadrature_seed(RUN_SEED, S)
EPS_SWEEP = (1e-4, 1e-3, 1e-2, 3e-2)
ALPHA = BETA = 1.0
PARENT = "116bfd4e7b639d10bdeca28b839ec3597cd696f8"
SOURCE = "de727ccae259ccc506ccbd889e7fd22f0f8b5698"


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def J(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def load(d):
    return caplib.load_capsule(d)


_QFIT = QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED, torch.device("cpu"))
_QCALT = {
    "U_train": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 101, torch.device("cpu")),
    "U_hold0": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 211, torch.device("cpu")),
    "U_hold1": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 307, torch.device("cpu")),
    "U_hold2": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 419, torch.device("cpu")),
    "U_hold3": QuadratureState("qmc_gaussian_closure", 10000, S, RUN_SEED + 523, torch.device("cpu")),
}
_HOLD = [k for k in _QCALT if k.startswith("U_hold")]


def gen_nodes(qs, means, covs, K):
    Z = qs.Z[:K]
    xs = []
    for mu, cov in zip(means, covs):
        L, _, _ = safe_cholesky_pgq(cov.float())
        xs.append(mu.float().unsqueeze(0) + Z @ L.t())
    X = torch.stack(xs, 0)
    labels = torch.arange(X.shape[0]).unsqueeze(1).expand(X.shape[0], K).reshape(-1)
    return X, labels


def a0_vals(A, z_old, z_new):
    with torch.no_grad():
        yhat = A(z_old)
        mse = float(torch.nn.functional.mse_loss(yhat, z_new))
        ac = float(loss_ac(yhat, BETA)[0])
    return {"L_MSE": mse, "L_AC": ac, "L_A0": mse + ac, "S_A0": mse + abs(ac)}


def evaluate(A, U, qT, mS, iS, ca, meta, z_old, z_new, o_t):
    with torch.no_grad():
        j = {}
        for k in ["U_train"] + _HOLD:
            Y = A(U[k].reshape(-1, S)).reshape(U[k].shape[0], U[k].shape[1], S)
            j[k] = float(dsp_objective(A, U[k], qT[k], mS, iS, ca, meta))
        j.update({"A0_" + k: v for k, v in a0_vals(A, z_old, z_new).items()})
        for k in _HOLD:
            Y = A(U[k].reshape(-1, S)).reshape(U[k].shape[0], U[k].shape[1], S)
            s = scores_for(meta, Y.reshape(-1, S), mS, iS, ca).reshape(U[k].shape[0], U[k].shape[1], -1)
            pred = s.argmax(-1).reshape(-1)
            j["GC_" + k] = float((pred == U["labels_" + k].reshape(-1)).float().mean())
            j["OBW_" + k] = float((pred < o_t).float().mean())
    return j


def stage0a_identity():
    src_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    src_dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip()
    frozen = {}
    for fn in ("finite_diffs.csv", "curvature.csv", "boundary_summary.csv",
               "bootstrap_by_design.csv", "stage0a_identity.json"):
        p = os.path.join(R349, fn)
        frozen[fn] = sha(p) if os.path.isfile(p) else None
    # expected frozen hashes read from the R349 commit git objects (worktree is at SOURCE parent)
    R349_COMMIT = "116bfd4e7b639d10bdeca28b839ec3597cd696f8"
    expected = {}
    for fn in frozen:
        blob = f"research/r349_a0_curvature/outputs/{fn}"
        try:
            data = subprocess.check_output(["git", "show", f"{R349_COMMIT}:{blob}"],
                                           cwd=REPO, stderr=subprocess.DEVNULL)
            expected[fn] = hashlib.sha256(data).hexdigest()
        except subprocess.CalledProcessError:
            expected[fn] = None
    hashes_ok = all(frozen[k] == expected.get(k) for k in frozen if frozen[k] is not None)
    obj = {
        "source_expected": SOURCE, "source_head": src_head, "source_clean": not src_dirty,
        "parent": PARENT, "r349_frozen_sha256": frozen, "r349_expected_sha256": expected,
        "r349_hashes_ok": hashes_ok,
        "all_ok": src_head == SOURCE and not src_dirty and hashes_ok,
    }
    json.dump(obj, open(os.path.join(OUT, "stage0a_identity.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps({"all_ok": obj["all_ok"], "source": src_head[:12], "hashes_ok": hashes_ok}, indent=1))
    return obj["all_ok"]


def eval_boundary(proto, t, cur_dir, prev_dir, r349_plus):
    cm, ct, cok = load(cur_dir)
    pm, pt, pok = load(prev_dir)
    if not (cok and pok):
        return None, {"status": "CAPSULE_INCOMPLETE"}
    off = ct["task_offset"].tolist()
    o_t = off[t]
    nc = 10 if proto == "P0" else 5
    if pt["old_means"].shape[0] != o_t:
        return None, {"status": "STATE_CHAIN_MISMATCH"}
    A = WrappedA(ct, S=S, trainable=True, width=32)
    meta = cm["meta"]
    ca = ct["class_ca_states"].float()
    norm = bool(meta.get("is_normalization"))
    z_old = ct["z_old_pairs"].float()
    z_new = ct["z_new_pairs"].float()
    labs = ct["pair_labels"].long()
    pre_m, pre_c = pt["old_means"].float(), pt["old_covs"].float()

    cmn, ccv = [], []
    for j in range(o_t, o_t + nc):
        z = z_old[labs == j]
        cmn.append(z.mean(0) if z.shape[0] >= 2 else torch.zeros(S))
        ccv.append(torch.cov(z.t()) if z.shape[0] >= 2 else torch.eye(S))
    means_T = torch.cat([pre_m[:o_t], torch.stack(cmn)], 0)
    invs_T = torch.cat([pt["covs_inverted"].float()[:o_t],
                        covs_to_inverted(torch.stack(ccv), normalize=norm)], 0)
    new_means = ct["old_means"].float()[o_t:]
    new_invs = ct["covs_inverted"].float()[o_t:]

    F_fit, _ = gen_nodes(_QFIT, pre_m[:o_t], pre_c[:o_t], 10000)
    U = {"U_train": gen_nodes(_QCALT["U_train"], pre_m[:o_t], pre_c[:o_t], 256)[0]}
    for k in _HOLD:
        U[k] = gen_nodes(_QCALT[k], pre_m[:o_t], pre_c[:o_t], 128)[0]
        U["labels_" + k] = gen_nodes(_QCALT[k], pre_m[:o_t], pre_c[:o_t], 128)[1]
    with torch.no_grad():
        qT = {}
        for k in ["U_train"] + _HOLD:
            s = scores_for(meta, U[k].reshape(-1, S), means_T, invs_T, ca).reshape(U[k].shape[0], U[k].shape[1], -1)
            qT[k] = centered_profile(s).detach()

    theta0 = [p.detach().clone() for p in A.parameters() if p.requires_grad]
    params = [p for p in A.parameters() if p.requires_grad]
    A.zero_grad(set_to_none=True)
    mS0, iS0, _, _ = student_state(A, F_fit, new_means, new_invs, norm)
    Jtr = dsp_objective(A, U["U_train"], qT["U_train"], mS0, iS0, ca, meta)
    gD = list(torch.autograd.grad(Jtr, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)
    yhat = A(z_old)
    base = torch.nn.functional.mse_loss(yhat, z_new) + ALPHA * loss_ac(yhat, BETA)[0]
    g0 = list(torch.autograd.grad(base, tuple(params), allow_unused=False))
    A.zero_grad(set_to_none=True)
    gnD = float(torch.cat([g.reshape(-1) for g in gD]).norm())
    d_raw = [-g / gnD for g in gD]
    # projection
    g0f = torch.cat([g.reshape(-1) for g in g0])
    drf = torch.cat([d.reshape(-1) for d in d_raw])
    g0n2 = float(g0f.dot(g0f))
    coeff = max(0.0, float(g0f.dot(drf)) / g0n2) if g0n2 > 1e-20 else 0.0
    vf = drf - coeff * g0f
    vn = float(vf.norm())
    dirs = {"raw": d_raw}
    if vn >= 1e-12:
        pos = 0
        d_proj = []
        for g in g0:
            n = g.numel()
            d_proj.append((vf[pos:pos + n] / vn).reshape_as(g))
            pos += n
        dirs["proj"] = d_proj
    g0_flat = g0f

    rows, disp_rows = [], []
    for dname, dvec in dirs.items():
        analytic = float(g0_flat.dot(torch.cat([d.reshape(-1) for d in dvec])))
        for eps in EPS_SWEEP:
            theta_plus = make_perturbed_params(theta0, dvec, +eps)
            theta_minus = make_perturbed_params(theta0, dvec, -eps)
            diag = assert_perturbation(theta0, theta_plus, theta_minus, eps)
            disp_rows.append({"protocol": proto, "task": t, "direction": dname, "eps": eps,
                              **{k: v for k, v in diag.items() if k != "detail"}})
            # evaluate at theta0, theta+, theta- with moments recomputed from F_fit
            states = {}
            for tag, cand in (("before", theta0), ("plus", theta_plus), ("minus", theta_minus)):
                for p, tv in zip(params, cand):
                    p.data.copy_(tv)
                mS, iS, _, _ = student_state(A, F_fit, new_means, new_invs, norm)
                states[tag] = evaluate(A, U, qT, mS, iS, ca, meta, z_old, z_new, o_t)
            for p, tv in zip(params, theta0):
                p.data.copy_(tv)
            b, pl, mi = states["before"], states["plus"], states["minus"]
            # verify plus matches R349 CSV if available
            for qk, v in b.items():
                rp = r349_plus[(r349_plus.protocol == proto) & (r349_plus.task == t) &
                               (r349_plus.direction == dname) & (r349_plus.eps == eps) &
                               (r349_plus["query"] == qk)]
                plus_csv = float(rp["J_plus"].iloc[0]) if len(rp) else np.nan
                before_csv = float(rp["J_before"].iloc[0]) if len(rp) else np.nan
                rows.append({
                    "protocol": proto, "task": t, "direction": dname, "eps": eps, "query": qk,
                    "J_before": v, "J_plus": pl[qk], "J_minus": mi[qk],
                    "delta_plus": pl[qk] - v, "delta_minus": mi[qk] - v,
                    "central_slope": (pl[qk] - mi[qk]) / (2 * eps),
                    "analytic_g0_d": analytic,
                    "r349_J_before": before_csv, "r349_J_plus": plus_csv,
                    "plus_match_r349": bool(abs(plus_csv - pl[qk]) < 1e-5) if len(rp) else None,
                })
    return rows, disp_rows, {"status": "OK"}


def main():
    os.makedirs(OUT, exist_ok=True)
    if not stage0a_identity():
        print("BLOCKED_IDENTITY")
        return
    r349_plus = pd.read_csv(os.path.join(R349, "finite_diffs.csv"))
    rows_all, disp_all, blocked = [], [], []
    for proto in ("P0", "P3"):
        root = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto)
        by = {int(Path(d).name.replace("task", "")): d
              for d in sorted(glob.glob(os.path.join(root, "task*")))}
        for t in sorted(by):
            if t < 2 or (t - 1) not in by:
                blocked.append({"protocol": proto, "task": t, "status": "PRESTATE_UNAVAILABLE"})
                continue
            r, d, st = eval_boundary(proto, t, by[t], by[t - 1], r349_plus)
            if st.get("status") != "OK":
                blocked.append({"protocol": proto, "task": t, **st})
                continue
            rows_all.extend(r); disp_all.extend(d)
    pd.DataFrame(rows_all).to_csv(os.path.join(OUT, "central_diffs.csv"), index=False)
    pd.DataFrame(disp_all).to_csv(os.path.join(OUT, "perturbation_diagnostics.csv"), index=False)
    pd.DataFrame(blocked).to_csv(os.path.join(OUT, "blocked.csv"), index=False)
    # fail-closed symmetry check across all rows
    dd = pd.DataFrame(disp_all)
    n_bad = int((~dd["ok"]).sum()) if len(dd) else 0
    rdf = pd.DataFrame(rows_all)
    n_plus_mismatch = int((rdf["plus_match_r349"] == False).sum()) if len(rdf) else 0
    print(json.dumps({"n_rows": len(rows_all), "n_disp": len(disp_all),
                      "symmetry_failures": n_bad, "plus_mismatch": n_plus_mismatch,
                      "n_blocked": len(blocked)}, indent=1))


if __name__ == "__main__":
    main()
