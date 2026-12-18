#!/usr/bin/env python3
"""R340 Phase 3: main two-path closure sweep for one R330 run.

Continuous path : birth Gaussian -> same QMC particles pushed through saved A_g,k
                  maps with NO intermediate Gaussian projection.
Projected path  : same birth Gaussian -> at every boundary apply A_g,k, estimate
                  mean/unbiased cov, apply exact state covariance processing
                  (shrink_cov(cov, 0.0) = cov + 1e-8 I), regenerate Gaussian bank
                  from the same fixed Z design.

Outputs per run (under outputs/results/):
  closure_moments_shape__<label>.csv
  readout_class_metrics__<label>.csv
  readout_boundary_summary__<label>.csv
  confusion__<label>.npz
  run_summary__<label>.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402


def load_bundle_stats(bdir):
    pre = torch.load(os.path.join(bdir, "stats_pre.pt"), map_location="cpu")
    post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
    inv = torch.load(os.path.join(bdir, "covs_inverted.pt"), map_location="cpu")
    return pre, post, inv


def process_run(label, Z, Z_ref, U):
    man = L.load_json(os.path.join(L.EVIDENCE, "MANIFEST.json"))
    meta = None
    for r in man["runs"]:
        m = L.run_meta(r)
        if m["label"] == label:
            meta = m
            break
    if meta is None:
        raise SystemExit(f"unknown run label {label}")
    T, nc, n_classes = meta["T"], meta["nc"], meta["n_classes"]
    N, S = Z.shape
    t_start = time.time()
    resdir = os.path.join(L.OUTPUTS, "results")
    os.makedirs(resdir, exist_ok=True)

    rows_mom = []
    rows_ro = []
    rows_bs = []
    confusion = {}
    mu_c_list, mu_p_list, cov_c_list, cov_p_list = [], [], [], []
    row_keys = []
    diag = {"label": label, "protocol": meta["protocol"], "arm": meta["arm"],
            "seed": meta["seed"], "run_id": meta["run_id"], "run_root": meta["run_root"],
            "n_particles": int(N), "T": T, "nc": nc,
            "jitter_nonzero_birth": 0, "fallback_birth": 0,
            "jitter_nonzero_proj": 0, "fallback_proj": 0,
            "shape_gauss_fallback": 0, "shape_gauss_jitter_nonzero": 0,
            "max_readout_inv_diff": 0.0, "min_eig_cov_p": 1e9, "max_cond_cov_p": 0.0,
            "min_eig_cov_c": 1e9, "normalize_flags": [], "routed_tasks": []}

    # ---------------- birth at boundary 0 ----------------
    bdir0 = os.path.join(meta["tals_dump_dir"], "task00")
    _, post0, _ = load_bundle_stats(bdir0)
    cont = {}
    proj_bank = {}
    proj_mu = {}
    proj_cov = {}
    for c in range(nc):
        mu = post0["means"][c].float()
        cov = post0["covs"][c].float()
        X, Lm, jit, fb = L.gaussian_bank(mu, cov, Z)
        if jit != 0.0:
            diag["jitter_nonzero_birth"] += 1
        if fb:
            diag["fallback_birth"] += 1
        cont[c] = X
        proj_bank[c] = X.clone()
        proj_mu[c] = mu
        proj_cov[c] = cov

    for k in range(1, T):
        tk = time.time()
        bdir = os.path.join(meta["tals_dump_dir"], f"task{k:02d}")
        pre, post, inv_saved = load_bundle_stats(bdir)
        A_g, D_g, info = L.load_transport(bdir)
        flags = info["flags"]
        normalize = bool(flags["loss"]["normalize"])
        diag["normalize_flags"].append(normalize)
        diag["routed_tasks"].append(int(k) if info["routed"] else 0)
        n_old = k * nc
        n_seen = (k + 1) * nc

        # ---- map all old classes (continuous + projected banks) ----
        old_ids = list(range(n_old))
        Xc_in = torch.cat([cont[c] for c in old_ids], 0)
        Xp_in = torch.cat([proj_bank[c] for c in old_ids], 0)
        with torch.no_grad():
            Yc = A_g(Xc_in)
            Yp = A_g(Xp_in)
            Dcyc_p = D_g(Yp)
            Dcyc_c = D_g(Yc)
        Yc = Yc.view(n_old, N, S)
        Yp = Yp.view(n_old, N, S)
        Dcyc_p = Dcyc_p.view(n_old, N, S)
        Dcyc_c = Dcyc_c.view(n_old, N, S)
        da_num_p = ((Dcyc_p - Xp_in.view(n_old, N, S)) ** 2).sum(-1).mean(1)
        da_den_p = (Xp_in.view(n_old, N, S) ** 2).sum(-1).mean(1)
        da_num_c = ((Dcyc_c - Xc_in.view(n_old, N, S)) ** 2).sum(-1).mean(1)
        da_den_c = (Xc_in.view(n_old, N, S) ** 2).sum(-1).mean(1)

        for i, c in enumerate(old_ids):
            Xc_new = Yc[i]
            Yp_i = Yp[i]
            mu_c = Xc_new.mean(0)
            cov_c = torch.cov(Xc_new.t())
            mu_p = Yp_i.mean(0)
            cov_raw_p = torch.cov(Yp_i.t())
            cov_p = L.state_process_cov(cov_raw_p)
            cm = L.closure_metrics(mu_c, cov_c, mu_p, cov_p)
            sm = L.shape_metrics(Xc_new, Z_ref, U)
            if sm["shape_gauss_fallback"]:
                diag["shape_gauss_fallback"] += 1
            if sm["shape_gauss_jitter"] != 0.0:
                diag["shape_gauss_jitter_nonzero"] += 1
            ev_c = torch.linalg.eigvalsh(L.symmetrize(cov_c.double()))
            ev_p = torch.linalg.eigvalsh(L.symmetrize(cov_p.double()))
            mineig_c, maxeig_c = float(ev_c.min()), float(ev_c.max())
            mineig_p, maxeig_p = float(ev_p.min()), float(ev_p.max())
            diag["min_eig_cov_p"] = min(diag["min_eig_cov_p"], mineig_p)
            diag["min_eig_cov_c"] = min(diag["min_eig_cov_c"], mineig_c)
            diag["max_cond_cov_p"] = max(diag["max_cond_cov_p"], maxeig_p / max(mineig_p, 1e-12))
            birth = c // nc
            hops = k - birth
            row = {
                "run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
                "arm": meta["arm"], "seed": meta["seed"], "boundary": k,
                "class": c, "birth": birth, "hops": hops, "n_old": n_old, "n_seen": n_seen,
                "mu_c_norm": float(mu_c.norm()), "mu_p_norm": float(mu_p.norm()),
                "mu_diff_norm": float((mu_c - mu_p).norm()),
                "trace_c": float(torch.trace(cov_c)), "trace_p": float(torch.trace(cov_p)),
                "cov_c_mineig": mineig_c, "cov_c_maxeig": maxeig_c,
                "cov_p_mineig": mineig_p, "cov_p_maxeig": maxeig_p,
                "da_cycle_rel_proj": float(da_num_p[i] / (da_den_p[i] + 1e-12)),
                "da_cycle_rel_cont": float(da_num_c[i] / (da_den_c[i] + 1e-12)),
            }
            row.update(cm)
            row.update(sm)
            # generate next projected bank and record jitter
            Xp_new, Lp, jit_p, fb_p = L.gaussian_bank(mu_p, cov_p, Z)
            if jit_p != 0.0:
                diag["jitter_nonzero_proj"] += 1
            if fb_p:
                diag["fallback_proj"] += 1
            row["proj_cholesky_jitter"] = jit_p
            row["proj_cholesky_fallback"] = bool(fb_p)
            rows_mom.append(row)
            mu_c_list.append(mu_c.numpy().astype(np.float32))
            mu_p_list.append(mu_p.numpy().astype(np.float32))
            cov_c_list.append(cov_c.numpy().astype(np.float32))
            cov_p_list.append(cov_p.numpy().astype(np.float32))
            row_keys.append((k, c, hops))
            cont[c] = Xc_new
            proj_bank[c] = Xp_new
            proj_mu[c] = mu_p
            proj_cov[c] = cov_p

        # ---- birth of current-task classes at boundary k ----
        for c in range(n_old, n_seen):
            mu = post["means"][c].float()
            cov = post["covs"][c].float()
            X, Lm, jit, fb = L.gaussian_bank(mu, cov, Z)
            if jit != 0.0:
                diag["jitter_nonzero_birth"] += 1
            if fb:
                diag["fallback_birth"] += 1
            cont[c] = X
            proj_bank[c] = X.clone()
            proj_mu[c] = mu
            proj_cov[c] = cov

        # ---- readout diagnostics at boundary k (all classes then present) ----
        cont_all = torch.stack([cont[c] for c in range(n_seen)], 0)
        proj_all = torch.stack([proj_bank[c] for c in range(n_seen)], 0)
        means_act = post["means"][:n_seen].float()
        inv_act = inv_saved[:n_seen].float()
        # verify saved covs_inverted equals exact readout preparation of stored covs
        _, inv_chk = L.readout_prepare(means_act, post["covs"][:n_seen].float(), normalize)
        inv_diff = float((inv_chk - inv_act).abs().max())
        diag["max_readout_inv_diff"] = max(diag["max_readout_inv_diff"], inv_diff)
        # counterfactual readout from continuous-particle statistics of all classes
        means_cf = cont_all.mean(1)
        covs_cf = torch.stack([torch.cov(cont_all[c].t()) for c in range(n_seen)], 0)
        covs_cf_stored = L.shrink_cov(covs_cf, L.SHRINK_STATE)
        _, inv_cf = L.readout_prepare(means_cf, covs_cf_stored, normalize)

        for rname, means_r, inv_r in (("actual", means_act, inv_act),
                                      ("counterfactual_cont", means_cf, inv_cf)):
            mn = F.normalize(means_r, p=2, dim=-1) if normalize else means_r
            for qname, bank in (("cont", cont_all), ("proj", proj_all)):
                conf_all = np.zeros((n_seen, n_seen), dtype=np.int16)
                conf_old = np.zeros((n_old, n_old), dtype=np.int16)
                hits_all = np.zeros(n_seen)
                hits_old_only = np.zeros(n_old)
                hits_old_vs_all = np.zeros(n_old)
                m_all, m_old_only, m_old_vs_all = [], [], []
                fracpos_all = np.zeros(n_seen)
                fracpos_old_only = np.zeros(n_old)
                for c in range(n_seen):
                    D = L.readout_distances(bank[c], mn, inv_r, normalize)
                    ms = L.margin_summary(D, c)
                    conf_all[c] = ms["counts"].astype(np.int16)
                    hits_all[c] = ms["hit"]
                    m_all.append(ms["margin_mean"])
                    fracpos_all[c] = ms["margin_frac_pos"]
                    row = {
                        "run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
                        "arm": meta["arm"], "seed": meta["seed"], "boundary": k,
                        "class": c, "birth": c // nc, "hops": k - c // nc,
                        "n_seen": n_seen, "n_old": n_old, "query": qname, "readout": rname,
                        "hit_all": ms["hit"],
                        "margin_all_mean": ms["margin_mean"], "margin_all_q10": ms["margin_q10"],
                        "margin_all_q50": ms["margin_q50"], "margin_all_q90": ms["margin_q90"],
                        "margin_all_fracpos": ms["margin_frac_pos"],
                    }
                    if c < n_old:
                        D_old = D[:, :n_old]
                        mso = L.margin_summary(D_old, c)
                        conf_old[c] = mso["counts"].astype(np.int16)
                        hits_old_only[c] = mso["hit"]
                        hits_old_vs_all[c] = ms["hit"]
                        m_old_only.append(mso["margin_mean"])
                        m_old_vs_all.append(ms["margin_mean"])
                        fracpos_old_only[c] = mso["margin_frac_pos"]
                        row.update({
                            "hit_old_only": mso["hit"],
                            "margin_old_only_mean": mso["margin_mean"],
                            "margin_old_only_q10": mso["margin_q10"],
                            "margin_old_only_q50": mso["margin_q50"],
                            "margin_old_only_q90": mso["margin_q90"],
                            "margin_old_only_fracpos": mso["margin_frac_pos"],
                        })
                    else:
                        row.update({"hit_old_only": float("nan"),
                                    "margin_old_only_mean": float("nan"),
                                    "margin_old_only_q10": float("nan"),
                                    "margin_old_only_q50": float("nan"),
                                    "margin_old_only_q90": float("nan"),
                                    "margin_old_only_fracpos": float("nan")})
                    rows_ro.append(row)
                rows_bs.append({
                    "run": os.path.basename(meta["run_root"]), "protocol": meta["protocol"],
                    "arm": meta["arm"], "seed": meta["seed"], "boundary": k,
                    "n_seen": n_seen, "n_old": n_old, "query": qname, "readout": rname,
                    "bal_hit_all": float(hits_all.mean()),
                    "bal_hit_old_only": float(hits_old_only.mean()),
                    "bal_hit_old_vs_all": float(hits_old_vs_all.mean()),
                    "margin_all_mean": float(np.mean(m_all)),
                    "margin_old_only_mean": float(np.mean(m_old_only)),
                    "margin_old_vs_all_mean": float(np.mean(m_old_vs_all)),
                    "fracpos_all_mean": float(fracpos_all.mean()),
                    "fracpos_old_only_mean": float(fracpos_old_only.mean()),
                    "readout_inv_consistency_maxdiff": inv_diff,
                })
                confusion[f"k{k:02d}__{qname}__{rname}__all"] = conf_all
                confusion[f"k{k:02d}__{qname}__{rname}__old"] = conf_old
        print(f"[{label}] boundary {k} done in {time.time()-tk:.1f}s", flush=True)

    # write per-run files
    def write_csv(path, rows):
        keys = sorted({kk for r in rows for kk in r.keys()})
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)

    write_csv(os.path.join(resdir, f"closure_moments_shape__{label}.csv"), rows_mom)
    write_csv(os.path.join(resdir, f"readout_class_metrics__{label}.csv"), rows_ro)
    write_csv(os.path.join(resdir, f"readout_boundary_summary__{label}.csv"), rows_bs)
    np.savez_compressed(os.path.join(resdir, f"confusion__{label}.npz"), **confusion)
    full_path = os.path.join(resdir, f"moments_full__{label}.npz")
    np.savez_compressed(
        full_path,
        mu_c=np.stack(mu_c_list, 0), mu_p=np.stack(mu_p_list, 0),
        cov_c=np.stack(cov_c_list, 0), cov_p=np.stack(cov_p_list, 0),
        row_boundary=np.array([x[0] for x in row_keys], dtype=np.int32),
        row_class=np.array([x[1] for x in row_keys], dtype=np.int32),
        row_hops=np.array([x[2] for x in row_keys], dtype=np.int32),
    )
    diag["elapsed_sec"] = time.time() - t_start
    diag["n_moment_rows"] = len(rows_mom)
    diag["n_readout_class_rows"] = len(rows_ro)
    diag["n_boundary_rows"] = len(rows_bs)
    diag["moments_full_path"] = full_path
    diag["moments_full_sha256"] = L.sha256_file(full_path)
    diag["moments_full_bytes"] = os.path.getsize(full_path)
    L.write_json(os.path.join(resdir, f"run_summary__{label}.json"), diag)
    print(f"[{label}] DONE rows={len(rows_mom)} elapsed={diag['elapsed_sec']:.1f}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    Z = L.qmc_design()
    Z_ref = L.qmc_design(seed=L.QMC_SEED + 1)
    U = L.projection_directions()
    torch.set_num_threads(int(os.environ.get("R340_THREADS", "8")))
    process_run(args.run, Z, Z_ref, U)


if __name__ == "__main__":
    main()
