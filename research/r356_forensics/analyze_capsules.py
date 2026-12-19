#!/usr/bin/env python3
"""R356 Stage 1C: baseline H6 A-transport analysis from R346 capsules (offline only)."""
import glob, json, os, sys
import numpy as np
import torch
import torch.nn.functional as F

BASE = "/data/hxz/fsccl74_h6_autoresearch"
CAP_ROOT = os.path.join(BASE, "r346_stage0b_attempt2", "capsules")
OUT = os.path.join(BASE, "r356_forensics")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(BASE, "repo_r343_stage10", "research", "r346_capsules", "scripts"))
import capsule as caplib


def build_mlp(S=64, mult=32):
    return torch.nn.Sequential(
        torch.nn.Linear(S, mult * S), torch.nn.GELU(), torch.nn.Linear(mult * S, S))


def load_adapter(tensors, S=64, mult=32):
    net = build_mlp(S, mult)
    sd = {}
    for k, v in tensors.items():
        if k.startswith("adapter_state."):
            sd[k[len("adapter_state."):]] = v
    net.load_state_dict(sd)
    net.eval()
    for p in net.parameters():
        p.requires_grad_(False)
    return net


def wrapped_A(x, net, P_A):
    if P_A is None:
        return net(x)
    return x + (net(x) - x) @ P_A


def bures_dist(A, B):
    """Bures distance between PSD covariances A,B: sqrt(tr A + tr B - 2 tr((A^{1/2} B A^{1/2})^{1/2}))."""
    A = 0.5 * (A + A.t()); B = 0.5 * (B + B.t())
    wA, VA = torch.linalg.eigh(A)
    wA = wA.clamp_min(0.0)
    A12 = (VA * wA.sqrt()) @ VA.t()
    M = A12 @ B @ A12
    wM = torch.linalg.eigvalsh(0.5 * (M + M.t())).clamp_min(0.0)
    return float((A.diagonal().sum() + B.diagonal().sum() - 2.0 * wM.sqrt().sum()).clamp_min(0.0).sqrt())


def readout_margins(means, covs_inv, normalize=True):
    """Per-class margin = min_{j!=c} d_j^2(mu_c) - d_c^2(mu_c) under official readout."""
    C, S = means.shape
    nz = F.normalize(means, p=2, dim=-1) if normalize else means
    # d2[c, j] = (nz_c - nz_j)^T P_j (nz_c - nz_j)
    margins = []
    for c in range(C):
        best = None
        for j in range(C):
            diff = nz[c] - nz[j]
            d2 = float((diff @ covs_inv[j] * diff).sum())
            if j == c:
                self_d = d2
            elif best is None or d2 < best:
                best = d2
        margins.append((best - self_d) if best is not None else float("nan"))
    return margins


def main():
    result = {"capsule_root": CAP_ROOT, "protocols": {}}
    for proto, nc in (("P0", 10), ("P3", 5)):
        dirs = sorted(glob.glob(os.path.join(CAP_ROOT, proto, "task*")))
        caps = {}
        for d in dirs:
            meta, tensors, complete = caplib.load_capsule(d)
            if meta is None:
                continue
            t = int(meta["meta"]["task"])
            caps[t] = (meta, tensors)
        tasks = sorted(caps.keys())
        boundary_rows = []
        for t in tasks:
            meta, ten = caps[t]
            net = load_adapter(ten)
            P_A = ten.get("P_A")
            wrapped = P_A is not None
            P_A = P_A.float() if wrapped else None
            S = int(net[0].in_features)
            # forward parity check: wrapped A fingerprint + probe sanity
            zp = ten["wrapped_probe"].float()
            with torch.no_grad():
                out_p = wrapped_A(zp, net, P_A)
            probe_finite = bool(torch.isfinite(out_p).all())
            # current-task paired residual (fit support)
            z_old = ten["z_old_pairs"].float()
            z_new = ten["z_new_pairs"].float()
            with torch.no_grad():
                pred = wrapped_A(z_old, net, P_A)
                res = pred - z_new
                mse_cur = float((res ** 2).mean())
                res_norm = res.norm(dim=-1)
            row = {
                "task": int(t),
                "wrapped": bool(wrapped),
                "n_seen": int(ten["old_means"].shape[0]),
                "paired": int(z_old.shape[0]),
                "pair_mse_cur": mse_cur,
                "pair_res_med": float(res_norm.median()),
                "probe_finite": probe_finite,
            }
            if t - 1 in caps:
                # pre-adapt old state = previous capsule post-task state
                _, ten_prev = caps[t - 1]
                n_pre = int(ten_prev["old_means"].shape[0])
                pre_mu = ten_prev["old_means"].float()
                pre_cov = ten_prev["old_covs"].float()
                pre_inv = ten_prev["covs_inverted"].float()
                post_mu = ten["old_means"].float()[:n_pre]
                post_cov = ten["old_covs"].float()[:n_pre]
                post_inv = ten["covs_inverted"].float()[:n_pre]
                with torch.no_grad():
                    mu_map = wrapped_A(pre_mu, net, P_A)
                disp = (post_mu - pre_mu).norm(dim=-1)
                disp_map = (mu_map - pre_mu).norm(dim=-1)
                rel_disp = disp / pre_mu.norm(dim=-1).clamp_min(1e-8)
                cov_rel = []
                bures = []
                for c in range(n_pre):
                    num = (post_cov[c] - pre_cov[c]).norm()
                    den = pre_cov[c].norm().clamp_min(1e-8)
                    cov_rel.append(float(num / den))
                    bures.append(bures_dist(pre_cov[c], post_cov[c]))
                m_pre = readout_margins(pre_mu, pre_inv, normalize=True)
                m_post = readout_margins(post_mu, post_inv, normalize=True)
                ages = [t - (c // nc) for c in range(n_pre)]
                row.update({
                    "n_old": int(n_pre),
                    "mean_disp_mean": float(disp.mean()),
                    "mean_disp_map_mean": float(disp_map.mean()),
                    "mean_rel_disp_mean": float(rel_disp.mean()),
                    "cov_rel_err_mean": float(np.mean(cov_rel)),
                    "cov_rel_err_med": float(np.median(cov_rel)),
                    "bures_mean": float(np.mean(bures)),
                    "bures_med": float(np.median(bures)),
                    "margin_pre_mean": float(np.nanmean(m_pre)),
                    "margin_post_mean": float(np.nanmean(m_post)),
                    "margin_delta_mean": float(np.nanmean(np.array(m_post) - np.array(m_pre))),
                    "margin_frac_decreased": float(np.mean(np.array(m_post) < np.array(m_pre))),
                    "ages": ages,
                    "mean_disp_per_class": disp.tolist(),
                    "cov_rel_per_class": cov_rel,
                    "bures_per_class": bures,
                    "margin_delta_per_class": (np.array(m_post) - np.array(m_pre)).tolist(),
                })
            boundary_rows.append(row)
        result["protocols"][proto] = {"tasks": tasks, "boundaries": boundary_rows}
    with open(os.path.join(OUT, "capsule_analysis.json"), "w") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
    # compact print
    for proto in ("P0", "P3"):
        print("=== " + proto + " ===")
        for r in result["protocols"][proto]["boundaries"]:
            if "n_old" in r:
                print(f" t={r['task']:2d} n_old={r['n_old']:2d} disp={r['mean_disp_mean']:.3f} "
                      f"rel={r['mean_rel_disp_mean']:.3f} cov_rel={r['cov_rel_err_mean']:.3f} "
                      f"bures={r['bures_mean']:.3f} margΔ={r['margin_delta_mean']:+.3f} "
                      f"frac↓={r['margin_frac_decreased']:.2f} pair_mse={r['pair_mse_cur']:.4f}")
            else:
                print(f" t={r['task']:2d} n_seen={r['n_seen']} pair_mse={r['pair_mse_cur']:.4f} (no prior capsule)")


if __name__ == "__main__":
    main()
