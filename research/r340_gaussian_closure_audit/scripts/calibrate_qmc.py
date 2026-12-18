#!/usr/bin/env python3
"""R340 Phase 2: finite-sample / source-parity calibration of the QMC closure audit.

1. Stratified subset spanning early/middle/late class births and both protocols
   (9 class-hop pairs per run): compare one-hop projected-QMC moments (512/1024/2048
   prefix sizes of the fixed scrambled-Sobol design) with the exact saved
   post-transport statistics; estimate the original N=10000 Monte-Carlo sampling
   variability by repeating N-point Gaussian draw -> saved A_g -> moments.
2. Design-null non-Gaussianity of birth Gaussian banks (same Z design) for Level A
   exceedance thresholds.
3. Identity-map design floor of the two-path recursion (same Z design) for Level B.
"""
from __future__ import annotations

import concurrent.futures
import csv
import multiprocessing as mp
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402

QMC_SIZES = (512, 1024, 2048)
_DESIGN_CACHE = {}


def load_design(path):
    if path not in _DESIGN_CACHE:
        d = np.load(path)
        _DESIGN_CACHE[path] = (torch.from_numpy(d["Z"]), torch.from_numpy(d["U"]),
                               torch.from_numpy(d["Z_null"]))
    return _DESIGN_CACHE[path]


def select_pairs(meta):
    T, nc = meta["T"], meta["nc"]
    pairs = []
    for b in sorted({0, (T - 1) // 3, 2 * (T - 1) // 3}):
        if b > T - 2:
            continue
        maxh = T - 1 - b
        hops = sorted({1, max(1, maxh // 2), maxh})
        c = b * nc
        for h in hops:
            pairs.append((c, b, h, b + h))
    return pairs


def process_pair(job):
    torch.set_num_threads(int(os.environ.get('R340_THREADS', '8')))
    meta, c, b, h, k, idx, design_path = job
    Z, _, _ = load_design(design_path)
    bdir = os.path.join(meta["tals_dump_dir"], f"task{k:02d}")
    out = {"run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
           "arm": meta["arm"], "seed": meta["seed"], "class": c, "birth": b,
           "hop": h, "boundary": k}
    try:
        A_g, _, info = L.load_transport(bdir)
        pre = torch.load(os.path.join(bdir, "stats_pre.pt"), map_location="cpu")
        post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
        prev = torch.load(os.path.join(meta["tals_dump_dir"], f"task{k-1:02d}", "stats_post.pt"),
                          map_location="cpu")
        # pre-chain check for this class
        chain_mu = float((pre["means"][c] - prev["means"][c]).abs().max())
        chain_cov = float((pre["covs"][c] - prev["covs"][c]).abs().max())
        out["pre_chain_diff"] = max(chain_mu, chain_cov)
        mu_pre = pre["means"][c].float()
        cov_pre = pre["covs"][c].float()
        mu_saved = post["means"][c].float()
        cov_saved = post["covs"][c].float()
        cov_raw_saved = post["covs_raw"][c].float()
        # covs_raw is the separately stored raw covariance; the source only refreshes it
        # for old classes on the routed path (H6 t>=5). It is NEVER the sampling cov.
        out["cov_saved_minus_covraw_1e8_max"] = float(
            (cov_saved - (cov_raw_saved + L.STATE_EPS * torch.eye(cov_pre.shape[0]))).abs().max())
        birth_post = torch.load(os.path.join(meta["tals_dump_dir"], f"task{b:02d}", "stats_post.pt"),
                                map_location="cpu")
        out["birth_cov_processing_diff"] = float(
            (birth_post["covs"][c].float()
             - (birth_post["covs_raw"][c].float() + L.STATE_EPS * torch.eye(cov_pre.shape[0]))).abs().max())
        out["cov_pre_cond"] = float(torch.linalg.cond(L.symmetrize(cov_pre)))
        out["cov_pre_mineig"] = float(torch.linalg.eigvalsh(L.symmetrize(cov_pre)).min())
        Lmat, jit, fb = L.safe_cholesky(L.symmetrize(cov_pre))
        out["cholesky_jitter"] = jit
        out["cholesky_fallback"] = bool(fb)
        tr_saved = float(torch.trace(cov_saved))
        norm_denom = float(np.sqrt(max(tr_saved, 0.0) + L.EPS))

        # QMC one-hop at three nested prefix sizes
        with torch.no_grad():
            qmc_res = {}
            for n in QMC_SIZES:
                Xn = mu_pre.unsqueeze(0) + Z[:n] @ Lmat.t()
                Yn = A_g(Xn)
                mun = Yn.mean(0)
                covn = torch.cov(Yn.t())
                e_mu = float((mun - mu_saved).norm() / norm_denom)
                e_cov = float((covn - cov_saved).norm() / (cov_saved.norm() + 1e-12))
                qmc_res[n] = (mun, covn, e_mu, e_cov)
                out[f"qmc{n}_e_mu_vs_saved"] = e_mu
                out[f"qmc{n}_e_cov_vs_saved"] = e_cov

            # MC variability: R repeats of N=10000 draw -> A_g -> moments
            g = torch.Generator().manual_seed(340000 + idx)
            mus, covs = [], []
            for r in range(L.MC_REPEATS):
                eps = torch.randn((L.MC_N, cov_pre.shape[0]), generator=g)
                Xr = mu_pre.unsqueeze(0) + eps @ Lmat.t()
                Yr = A_g(Xr)
                mus.append(Yr.mean(0))
                covs.append(torch.cov(Yr.t()))
            mu_bar = torch.stack(mus, 0).mean(0)
            cov_bar = torch.stack(covs, 0).mean(0)
            e_mu_r, e_cov_r = [], []
            for r in range(L.MC_REPEATS):
                e_mu_r.append(float((mus[r] - mu_bar).norm() / norm_denom))
                e_cov_r.append(float((covs[r] - cov_bar).norm() / (cov_bar.norm() + 1e-12)))
            mc_scale_mu = float(np.sqrt(np.mean(np.square(e_mu_r))))
            mc_scale_cov = float(np.sqrt(np.mean(np.square(e_cov_r))))
            out["mc_scale_mu"] = mc_scale_mu
            out["mc_scale_cov"] = mc_scale_cov
            out["mc_mean_e_mu"] = float(np.mean(e_mu_r))
            out["mc_mean_e_cov"] = float(np.mean(e_cov_r))
            # saved state is one N=10000 MC draw: compare it and QMC estimates to MC mean
            out["saved_e_mu_vs_mcmean"] = float((mu_saved - mu_bar).norm() / norm_denom)
            out["saved_e_cov_vs_mcmean"] = float((cov_saved - cov_bar).norm() / (cov_bar.norm() + 1e-12))
            for n in QMC_SIZES:
                mun, covn, _, _ = qmc_res[n]
                out[f"qmc{n}_e_mu_vs_mcmean"] = float((mun - mu_bar).norm() / norm_denom)
                out[f"qmc{n}_e_cov_vs_mcmean"] = float((covn - cov_bar).norm() / (cov_bar.norm() + 1e-12))
            # z-scores of QMC and saved parity against N=10000 MC variability
            for n in QMC_SIZES:
                out[f"qmc{n}_z_mu_vs_saved"] = out[f"qmc{n}_e_mu_vs_saved"] / max(mc_scale_mu, 1e-12)
                out[f"qmc{n}_z_cov_vs_saved"] = out[f"qmc{n}_e_cov_vs_saved"] / max(mc_scale_cov, 1e-12)
            out["saved_z_mu_vs_mcmean"] = out["saved_e_mu_vs_mcmean"] / max(mc_scale_mu, 1e-12)
            out["saved_z_cov_vs_mcmean"] = out["saved_e_cov_vs_mcmean"] / max(mc_scale_cov, 1e-12)
        out["ok"] = True
    except Exception as exc:
        out["ok"] = False
        out["error"] = f"{type(exc).__name__}:{exc}"
    return out


def design_null_job(job):
    torch.set_num_threads(int(os.environ.get('R340_THREADS', '8')))
    meta, c, b, design_path = job
    Z, U, Z_null = load_design(design_path)
    bdir = os.path.join(meta["tals_dump_dir"], f"task{b:02d}")
    post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
    mu = post["means"][c].float()
    cov = post["covs"][c].float()
    # null: an independent finite Gaussian design cloud with the same target moments,
    # compared against the moment-matched Gaussian generated with the fixed base design Z
    X, Lm, jit, fb = L.gaussian_bank(mu, cov, Z_null)
    sm = L.shape_metrics(X, Z, U)
    out = {"run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
           "arm": meta["arm"], "seed": meta["seed"], "class": c, "birth": b,
           "cholesky_jitter": jit, "cholesky_fallback": bool(fb)}
    out.update(sm)
    return out


def identity_floor_job(job):
    torch.set_num_threads(int(os.environ.get('R340_THREADS', '8')))
    meta, c, b, design_path = job
    Z, U, Z_ref = load_design(design_path)
    T = meta["T"]
    bdir = os.path.join(meta["tals_dump_dir"], f"task{b:02d}")
    post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
    mu = post["means"][c].float()
    cov = post["covs"][c].float()
    Xc, Lm, jit, fb = L.gaussian_bank(mu, cov, Z)
    mu_p, cov_p = mu.clone(), cov.clone()
    rows = []
    maxh = T - 1 - b
    hops = sorted({1, 2, 3, maxh})
    for h in range(1, maxh + 1):
        # identity map: continuous cloud unchanged; projected state = empirical moments of previous bank
        mu_p = mu_p  # placeholder (identity map on projected bank below)
        # regenerate projected bank from current projected state, apply identity, estimate moments
        Xp, _, _, _ = L.gaussian_bank(mu_p, cov_p, Z)
        mu_new = Xp.mean(0)
        cov_raw = torch.cov(Xp.t())
        cov_new = L.state_process_cov(cov_raw)
        if h in hops:
            mu_c = Xc.mean(0)
            cov_c = torch.cov(Xc.t())
            cm = L.closure_metrics(mu_c, cov_c, mu_new, cov_new)
            G, _, _, _, _ = L.moment_match_gaussian(Xc, Z_ref)
            tr = float(torch.trace(cov_c))
            scale = float(np.sqrt(max(tr, 0.0) / Xc.shape[1]))
            w1 = L.sliced_wasserstein(Xc, G, U)
            cm.update({"sw1_norm": w1 / (scale + 1e-12)})
            row = {"run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
                   "arm": meta["arm"], "seed": meta["seed"], "class": c, "birth": b,
                   "hop": h}
            row.update(cm)
            rows.append(row)
        mu_p, cov_p = mu_new, cov_new
    return rows


def main():
    man = L.load_json(os.path.join(L.EVIDENCE, "MANIFEST.json"))
    metas = [L.run_meta(r) for r in man["runs"]]
    Z = L.qmc_design()
    Z_null = L.qmc_design(seed=L.QMC_SEED + 1)
    U = L.projection_directions()
    os.makedirs(os.path.join(L.OUTPUTS, "calibration"), exist_ok=True)
    # save design + hash
    design_path = os.path.join(L.OUTPUTS, "calibration", "qmc_design.npz")
    np.savez(design_path, Z=Z.numpy(), U=U.numpy(), Z_null=Z_null.numpy(),
             Z_sha256=np.array(L.sha256_bytes(Z.numpy().tobytes())),
             Z_null_sha256=np.array(L.sha256_bytes(Z_null.numpy().tobytes())),
             U_sha256=np.array(L.sha256_bytes(U.numpy().tobytes())),
             qmc_seed=np.array(L.QMC_SEED), dir_seed=np.array(L.DIR_SEED),
             n=np.array(L.QMC_N), d=np.array(L.QMC_DIM), k=np.array(L.N_DIRECTIONS))
    design_meta = {
        "design": ("scipy.stats.qmc.Sobol(d=64, scramble=True, seed=20261218), random_base2(11), "
                   "ndtri clipped [1e-12,1-1e-12], then moment-matched to exact zero mean and "
                   "unbiased sample covariance I (float64 whitening, cast float32)"),
        "n_particles": L.QMC_N, "dim": L.QMC_DIM, "seed": L.QMC_SEED,
        "Z_sha256": L.sha256_bytes(Z.numpy().tobytes()),
        "Z_null_sha256": L.sha256_bytes(Z_null.numpy().tobytes()),
        "Z_null_description": "independent scrambled Sobol-normal design (seed=20261219) whitened identically; used only for design-null calibration",
        "Z_mean_absmax": float(Z.mean(0).abs().max()),
        "Z_cov_fro_dev": float((torch.cov(Z.t()) - torch.eye(L.QMC_DIM)).norm() / np.sqrt(L.QMC_DIM)),
        "Z_prefix_cov_fro_dev": {str(n): float((torch.cov(Z[:n].t()) - torch.eye(L.QMC_DIM)).norm() / np.sqrt(L.QMC_DIM)) for n in QMC_SIZES},
        "Z_prefix_mean_absmax": {str(n): float(Z[:n].mean(0).abs().max()) for n in QMC_SIZES},
        "projection_directions": L.N_DIRECTIONS,
        "U_sha256": L.sha256_bytes(U.numpy().tobytes()),
        "U_unit_norm_err": float((U.norm(dim=0) - 1.0).abs().max()),
        "prefix_sizes": list(QMC_SIZES),
    }
    L.write_json(os.path.join(L.OUTPUTS, "calibration", "qmc_design.json"), design_meta)

    jobs = []
    idx = 0
    for meta in metas:
        for c, b, h, k in select_pairs(meta):
            jobs.append((meta, c, b, h, k, idx, design_path))
            idx += 1
    print("calibration pairs:", len(jobs))
    torch.set_num_threads(int(os.environ.get("R340_THREADS", "8")))
    with concurrent.futures.ProcessPoolExecutor(max_workers=int(os.environ.get("R340_WORKERS", "6")), mp_context=mp.get_context("spawn")) as ex:
        rows = list(ex.map(process_pair, jobs))
    keys = sorted({k for r in rows for k in r.keys()})
    with open(os.path.join(L.OUTPUTS, "calibration", "qmc_calibration.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    ok = [r for r in rows if r.get("ok")]
    summ = {"n_pairs": len(rows), "n_ok": len(ok),
            "by_protocol_arm_seed_size": {}, "n_qmc": {}}
    for n in QMC_SIZES:
        vals_mu = [r[f"qmc{n}_e_mu_vs_saved"] for r in ok]
        vals_cov = [r[f"qmc{n}_e_cov_vs_saved"] for r in ok]
        zm = [r[f"qmc{n}_z_mu_vs_saved"] for r in ok]
        zc = [r[f"qmc{n}_z_cov_vs_saved"] for r in ok]
        summ["n_qmc"][str(n)] = {
            "e_mu_vs_saved_mean": float(np.mean(vals_mu)),
            "e_mu_vs_saved_median": float(np.median(vals_mu)),
            "e_mu_vs_saved_p95": float(np.percentile(vals_mu, 95)),
            "e_cov_vs_saved_mean": float(np.mean(vals_cov)),
            "e_cov_vs_saved_median": float(np.median(vals_cov)),
            "e_cov_vs_saved_p95": float(np.percentile(vals_cov, 95)),
            "z_mu_mean": float(np.mean(zm)), "z_mu_p95": float(np.percentile(zm, 95)),
            "z_cov_mean": float(np.mean(zc)), "z_cov_p95": float(np.percentile(zc, 95)),
            "frac_z_mu_le_3": float(np.mean(np.array(zm) <= 3.0)),
            "frac_z_cov_le_3": float(np.mean(np.array(zc) <= 3.0)),
        }
    summ["mc_scale_mu_mean"] = float(np.mean([r["mc_scale_mu"] for r in ok]))
    summ["mc_scale_cov_mean"] = float(np.mean([r["mc_scale_cov"] for r in ok]))
    summ["saved_vs_mcmean_z_mu_mean"] = float(np.mean([r["saved_z_mu_vs_mcmean"] for r in ok]))
    summ["saved_vs_mcmean_z_cov_mean"] = float(np.mean([r["saved_z_cov_vs_mcmean"] for r in ok]))
    summ["saved_vs_mcmean_frac_z_le_3_mu"] = float(np.mean([r["saved_z_mu_vs_mcmean"] <= 3 for r in ok]))
    summ["saved_vs_mcmean_frac_z_le_3_cov"] = float(np.mean([r["saved_z_cov_vs_mcmean"] <= 3 for r in ok]))
    summ["max_pre_chain_diff"] = float(max(r["pre_chain_diff"] for r in ok))
    summ["max_birth_cov_processing_diff"] = float(max(r["birth_cov_processing_diff"] for r in ok))
    summ["n_cholesky_jitter_nonzero"] = sum(1 for r in ok if r["cholesky_jitter"] != 0.0)
    summ["n_cholesky_fallback"] = sum(1 for r in ok if r["cholesky_fallback"])
    summ["max_cholesky_jitter"] = float(max(r["cholesky_jitter"] for r in ok))
    L.write_json(os.path.join(L.OUTPUTS, "calibration", "qmc_calibration_summary.json"), summ)

    # design null for birth Gaussian banks (all classes)
    djobs = []
    for meta in metas:
        for c in range(meta["n_classes"]):
            b = c // meta["nc"]
            djobs.append((meta, c, b, design_path))
    print("design-null jobs:", len(djobs))
    with concurrent.futures.ProcessPoolExecutor(max_workers=int(os.environ.get("R340_WORKERS", "6")), mp_context=mp.get_context("spawn")) as ex:
        dnull = list(ex.map(design_null_job, djobs))
    keys2 = sorted({k for r in dnull for k in r.keys()})
    with open(os.path.join(L.OUTPUTS, "calibration", "design_null_birth.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys2)
        w.writeheader()
        w.writerows(dnull)
    sw = np.array([r["sw1_norm"] for r in dnull])
    dnull_sum = {
        "n_classes": len(dnull),
        "sw1_norm_mean": float(sw.mean()), "sw1_norm_p50": float(np.percentile(sw, 50)),
        "sw1_norm_p95": float(np.percentile(sw, 95)), "sw1_norm_p99": float(np.percentile(sw, 99)),
        "sw1_norm_max": float(sw.max()),
        "skew_dim_absmean_mean": float(np.mean([r["skew_dim_absmean"] for r in dnull])),
        "kurt_dim_absmean_mean": float(np.mean([r["kurt_dim_absmean"] for r in dnull])),
        "skew_proj_absmean_mean": float(np.mean([r["skew_proj_absmean"] for r in dnull])),
        "kurt_proj_absmean_mean": float(np.mean([r["kurt_proj_absmean"] for r in dnull])),
    }
    L.write_json(os.path.join(L.OUTPUTS, "calibration", "design_null_summary.json"), dnull_sum)

    # identity-map design floor of two-path recursion (all classes, sampled hops)
    ijobs = []
    for meta in metas:
        for c in range(meta["n_classes"]):
            b = c // meta["nc"]
            if b <= meta["T"] - 2:
                ijobs.append((meta, c, b, design_path))
    print("identity-floor jobs:", len(ijobs))
    with concurrent.futures.ProcessPoolExecutor(max_workers=int(os.environ.get("R340_WORKERS", "6")), mp_context=mp.get_context("spawn")) as ex:
        ifloor = []
        for rows_ in ex.map(identity_floor_job, ijobs):
            ifloor.extend(rows_)
    keys3 = sorted({k for r in ifloor for k in r.keys()})
    with open(os.path.join(L.OUTPUTS, "calibration", "design_floor_identity.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys3)
        w.writeheader()
        w.writerows(ifloor)
    ifsum = {"n_rows": len(ifloor), "by_hop": {}}
    for h in sorted({r["hop"] for r in ifloor}):
        sub = [r for r in ifloor if r["hop"] == h]
        ifsum["by_hop"][str(h)] = {
            "n": len(sub),
            "d_mu_p50": float(np.percentile([r["d_mu"] for r in sub], 50)),
            "d_mu_p95": float(np.percentile([r["d_mu"] for r in sub], 95)),
            "cov_fro_p50": float(np.percentile([r["cov_fro"] for r in sub], 50)),
            "cov_fro_p95": float(np.percentile([r["cov_fro"] for r in sub], 95)),
            "bures_norm_p50": float(np.percentile([r["bures_norm"] for r in sub], 50)),
            "bures_norm_p95": float(np.percentile([r["bures_norm"] for r in sub], 95)),
            "sw1_norm_p50": float(np.percentile([r["sw1_norm"] for r in sub], 50)),
            "sw1_norm_p95": float(np.percentile([r["sw1_norm"] for r in sub], 95)),
        }
    L.write_json(os.path.join(L.OUTPUTS, "calibration", "design_floor_summary.json"), ifsum)
    print(json.dumps({"calibration": summ["n_qmc"], "design_null": dnull_sum}, indent=1)[:2500])


if __name__ == "__main__":
    main()
