#!/usr/bin/env python3
"""R358 Stage C-1: boundary-local A-map measurements from R346 10ep QMC-GC capsules.

Provenance: R346 Stage0B P0/P3 10ep seed0 capsules (QMC-GC reference config
c161a2f7f5f7; commit b84ecc31fa92). These are NOT R344/R351 30ep CTRL state.
Read-only; verifies capsule file hashes via the R346 capsule loader.
"""
import glob, json, os, sys
import numpy as np
import torch
import torch.nn.functional as F

BASE = "/data/hxz/fsccl74_h6_autoresearch"
CAP_ROOT = os.path.join(BASE, "r346_stage0b_attempt2", "capsules")
OUT = os.path.join(BASE, "r358_forensics")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(BASE, "repo_r343_stage10", "research", "r346_capsules", "scripts"))
import capsule as caplib


def build_mlp(S=64, mult=32):
    return torch.nn.Sequential(torch.nn.Linear(S, mult * S), torch.nn.GELU(), torch.nn.Linear(mult * S, S))


def load_adapter(tensors):
    net = build_mlp()
    sd = {k[len("adapter_state."):]: v.float() for k, v in tensors.items() if k.startswith("adapter_state.")}
    net.load_state_dict(sd)
    net.eval()
    for p in net.parameters():
        p.requires_grad_(False)
    return net


def A_map(x, net, P_A):
    with torch.no_grad():
        y = net(x)
        if P_A is None:
            return y
        return x + (y - x) @ P_A


def weight_dist(sd_a, sd_b):
    num = 0.0
    den = 0.0
    for k in sd_a:
        if k not in sd_b:
            continue
        a = sd_a[k].float(); b = sd_b[k].float()
        num += float(((a - b) ** 2).sum())
        den += float((b ** 2).sum())
    return float(np.sqrt(num) / max(np.sqrt(den), 1e-12))


def eff_rank(M):
    ev = torch.linalg.eigvalsh(0.5 * (M + M.t())).clamp_min(0.0)
    s = float(ev.sum())
    if s <= 1e-12:
        return 0.0
    p = ev / s
    p = p[p > 1e-12]
    return float(torch.exp(-(p * p.log()).sum()))


def main():
    out = {"capsule_root": CAP_ROOT, "protocols": {}}
    for proto, nc in (("P0", 10), ("P3", 5)):
        dirs = sorted(glob.glob(os.path.join(CAP_ROOT, proto, "task*")))
        caps = {}
        integrity = []
        for d in dirs:
            meta, ten, complete = caplib.load_capsule(d)
            k = int(meta["meta"]["task"])
            caps[k] = (meta, ten)
            integrity.append({"task": k, "complete": bool(complete), "n_tensors": len(ten),
                              "config_hash": str(meta["meta"].get("config_hash"))[:120],
                              "source_manifest": str(meta["meta"].get("source_manifest_sha256"))[:16],
                              "run_id": meta["meta"].get("run_id")})
        rows = []
        prev_old_means = None; prev_old_covs = None; prev_sd = None; prev_PA = None; prev_Unew = None
        for k in sorted(caps):
            meta, ten = caps[k]
            net = load_adapter(ten)
            P_A = ten.get("P_A")
            routed = P_A is not None
            if routed:
                P_A = P_A.float()
            sd = {kk[len("adapter_state."):]: v.float() for kk, v in ten.items() if kk.startswith("adapter_state.")}
            z_old = ten["z_old_pairs"].float()
            z_new = ten["z_new_pairs"].float()
            pred = A_map(z_old, net, P_A)
            # current-task pair support metrics
            shift = (z_new - z_old).norm(dim=-1)
            res = (pred - z_new).norm(dim=-1)
            disp_cur = (pred - z_old).norm(dim=-1)
            z_old_norm = z_old.norm(dim=-1)
            z_new_norm = z_new.norm(dim=-1)
            row = {
                "protocol": proto, "task": k, "routed": bool(routed),
                "n_seen_classes": int(ten["old_means"].shape[0]),
                "n_old_classes": int(nc * k),
                "paired_count": int(z_old.shape[0]),
                "feature_shift_mean": float(shift.mean()),
                "feature_shift_rel": float(shift.mean() / z_old_norm.mean().clamp_min(1e-12)),
                "feature_shift_rms_rel": float(torch.sqrt((shift ** 2).mean()) / torch.sqrt((z_old_norm ** 2).mean()).clamp_min(1e-12)),
                "fit_mse_cur": float((res ** 2).mean()),
                "fit_rmse_cur": float(torch.sqrt((res ** 2).mean())),
                "fit_rmse_cur_rel": float(res.mean() / z_new_norm.mean().clamp_min(1e-12)),
                "identity_disp_cur_rel": float(disp_cur.mean() / z_old_norm.mean().clamp_min(1e-12)),
                "a_steps_per_boundary_10ep": 85 if proto == "P0" else 40,
                "backbone_batches_per_task_10ep": 170 if proto == "P0" else 80,
            }
            # old Gaussian pre/post transport (k>=2)
            if prev_old_means is not None:
                n_pre = int(prev_old_means.shape[0])
                pre_mu = prev_old_means.float(); pre_cov = prev_old_covs.float()
                post_mu = ten["old_means"].float()[:n_pre]
                post_cov = ten["old_covs"].float()[:n_pre]
                dmu = (post_mu - pre_mu).norm(dim=-1)
                rel = dmu / pre_mu.norm(dim=-1).clamp_min(1e-12)
                cov_rel = torch.stack([(post_cov[c] - pre_cov[c]).norm() / pre_cov[c].norm().clamp_min(1e-12)
                                       for c in range(n_pre)])
                map_mu = A_map(pre_mu, net, P_A)
                map_disp = (map_mu - pre_mu).norm(dim=-1)
                map_disp_rel = map_disp / pre_mu.norm(dim=-1).clamp_min(1e-12)
                closure_mu_rel = (map_mu - post_mu).norm(dim=-1) / post_mu.norm(dim=-1).clamp_min(1e-12)
                ages = [k - (c // nc) for c in range(n_pre)]
                age_rel = {}
                for c in range(n_pre):
                    age_rel.setdefault(str(ages[c]), []).append(float(rel[c]))
                row.update({
                    "n_old": n_pre,
                    "gauss_mean_disp": float(dmu.mean()),
                    "gauss_mean_disp_rel": float(rel.mean()),
                    "gauss_cov_rel_fro": float(cov_rel.mean()),
                    "map_disp_old_rel": float(map_disp_rel.mean()),
                    "map_vs_post_mu_rel": float(closure_mu_rel.mean()),
                    "age_mean_rel_disp": {a: float(np.mean(v)) for a, v in sorted(age_rel.items())},
                    "age_cov_rel": {str(a): float(np.mean([float(cov_rel[c]) for c in range(n_pre) if ages[c] == int(a)]))
                                    for a in sorted(set(ages))},
                })
            if prev_sd is not None:
                row["adapter_weight_rel_change"] = weight_dist(sd, prev_sd)
            if routed:
                row["P_A_trace"] = float(P_A.diagonal().sum())
                row["P_A_fro"] = float(P_A.norm())
                row["P_A_minus_I_fro"] = float((P_A - torch.eye(P_A.shape[0])).norm())
                row["P_A_eff_rank"] = eff_rank(P_A)
                row["P_A_offdiag_fro"] = float((P_A - torch.diag(P_A.diagonal())).norm())
                if prev_PA is not None:
                    row["P_A_change_fro"] = float((P_A - prev_PA).norm())
                Unew = ten.get("U_new"); Uold = ten.get("U_old")
                if Unew is not None and Uold is not None:
                    row["U_subspace_change_fro"] = float((Unew @ Unew.t() - Uold @ Uold.t()).norm())
                    if prev_Unew is not None:
                        row["U_new_change_fro"] = float((Unew @ Unew.t() - prev_Unew @ prev_Unew.t()).norm())
                    prev_Unew = Unew.float()
                prev_PA = P_A
            rows.append(row)
            prev_old_means = ten["old_means"].float()
            prev_old_covs = ten["old_covs"].float()
            prev_sd = sd
        out["protocols"][proto] = {"integrity": integrity, "boundaries": rows}
    with open(os.path.join(OUT, "r346_boundary_metrics.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    for proto in ("P0", "P3"):
        print("===", proto, "integrity all complete:", all(x["complete"] for x in out["protocols"][proto]["integrity"]))
        for r in out["protocols"][proto]["boundaries"]:
            print(f" t={r['task']:2d} routed={int(r['routed'])} shift_rel={r['feature_shift_rel']:.3f} "
                  f"fit_rel={r['fit_rmse_cur_rel']:.4f} fit_mse={r['fit_mse_cur']:.4f} id_disp={r['identity_disp_cur_rel']:.3f} "
                  + (f"g_disp_rel={r.get('gauss_mean_disp_rel', float('nan')):.3f} cov_rel={r.get('gauss_cov_rel_fro', float('nan')):.3f} "
                     f"map_old_rel={r.get('map_disp_old_rel', float('nan')):.3f} map_vs_post={r.get('map_vs_post_mu_rel', float('nan')):.3f} "
                     if 'gauss_mean_disp_rel' in r else "old_pre=n/a ")
                  + (f"wΔ={r.get('adapter_weight_rel_change', float('nan')):.3f} " if 'adapter_weight_rel_change' in r else "")
                  + (f"PAΔ={r.get('P_A_change_fro', float('nan')):.3f}" if 'P_A_change_fro' in r else ""))


if __name__ == "__main__":
    main()
