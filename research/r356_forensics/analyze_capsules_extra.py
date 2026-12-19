#!/usr/bin/env python3
"""R356 Stage 1C extra: age/boundary trends, margin decomposition, metric alignment, later accuracy."""
import glob, json, os, sys
import numpy as np
import torch
import torch.nn.functional as F

BASE = "/data/hxz/fsccl74_h6_autoresearch"
CAP_ROOT = os.path.join(BASE, "r346_stage0b_attempt2", "capsules")
OUT = os.path.join(BASE, "r356_forensics")
sys.path.insert(0, os.path.join(BASE, "repo_r343_stage10", "research", "r346_capsules", "scripts"))
import capsule as caplib
sys.path.insert(0, os.path.join(BASE, "repo_r343_stage10", "src"))
from official_metrics import compute_official_metrics


def build_mlp(S=64, mult=32):
    return torch.nn.Sequential(torch.nn.Linear(S, mult * S), torch.nn.GELU(), torch.nn.Linear(mult * S, S))


def load_adapter(tensors, S=64, mult=32):
    net = build_mlp(S, mult)
    sd = {k[len("adapter_state."):]: v for k, v in tensors.items() if k.startswith("adapter_state.")}
    net.load_state_dict(sd); net.eval()
    for p in net.parameters(): p.requires_grad_(False)
    return net


def wrapped_A(x, net, P_A):
    if P_A is None:
        return net(x)
    return x + (net(x) - x) @ P_A


def readout_margin(means, covs_inv, c, normalize=True):
    C = means.shape[0]
    nz = F.normalize(means, p=2, dim=-1) if normalize else means
    self_d = None; best = None
    for j in range(C):
        diff = nz[c] - nz[j]
        d2 = float((diff @ covs_inv[j] * diff).sum())
        if j == c: self_d = d2
        elif best is None or d2 < best: best = d2
    return (best - self_d) if best is not None else float("nan")


def margin_all(means, covs_inv, normalize=True):
    C = means.shape[0]
    nz = F.normalize(means, p=2, dim=-1) if normalize else means
    out = np.zeros(C)
    for c in range(C):
        self_d = None; best = None
        for j in range(C):
            diff = nz[c] - nz[j]
            d2 = float((diff @ covs_inv[j] * diff).sum())
            if j == c: self_d = d2
            elif best is None or d2 < best: best = d2
        out[c] = (best - self_d) if best is not None else np.nan
    return out


def main():
    report = {"protocols": {}}
    for proto, nc in (("P0", 10), ("P3", 5)):
        dirs = sorted(glob.glob(os.path.join(CAP_ROOT, proto, "task*")))
        caps = {}
        for d in dirs:
            meta, ten, complete = caplib.load_capsule(d)
            if meta is None: continue
            caps[int(meta["meta"]["task"])] = (meta, ten)
        # canonical acc_tag of R346 run
        run_dirs = glob.glob(os.path.join(BASE, "runs", "QMC-GC_STAGE10_CAPSULE_R346_V2",
                                          f"H6-RESET_s0_*_R346S10QMC_GC_CAPSULE_{proto}_V2"))
        accs = glob.glob(os.path.join(run_dirs[0], "**", "acc_tag-*.txt"), recursive=True)
        accs.sort(key=os.path.getmtime)
        mat = np.loadtxt(accs[-1]) * 100.0
        terminal = mat[-1].tolist()
        rows = []
        age_disp = {}; age_cov = {}
        for t in sorted(caps):
            meta, ten = caps[t]
            net = load_adapter(ten); P_A = ten.get("P_A")
            if P_A is not None: P_A = P_A.float()
            # pair residual norm
            z_old = ten["z_old_pairs"].float(); z_new = ten["z_new_pairs"].float()
            with torch.no_grad():
                pred = wrapped_A(z_old, net, P_A)
                pres = (pred - z_new).norm(dim=-1)
            r = {"task": t, "pair_res_med": float(pres.median()), "pair_res_mean": float(pres.mean())}
            if t - 1 in caps:
                _, tp = caps[t - 1]
                n_pre = int(tp["old_means"].shape[0])
                pre_mu = tp["old_means"].float(); pre_cov = tp["old_covs"].float(); pre_inv = tp["covs_inverted"].float()
                post_mu = ten["old_means"].float()[:n_pre]; post_cov = ten["old_covs"].float()[:n_pre]
                post_inv = ten["covs_inverted"].float()[:n_pre]
                disp = (post_mu - pre_mu).norm(dim=-1)
                rel = disp / pre_mu.norm(dim=-1).clamp_min(1e-8)
                cov_rel = torch.stack([(post_cov[c] - pre_cov[c]).norm() / pre_cov[c].norm().clamp_min(1e-8)
                                       for c in range(n_pre)])
                # margin decomposition: four combinations
                m_pp = margin_all(pre_mu, pre_inv)
                m_post_prec = margin_all(post_mu, pre_inv)      # mean change only (old precision)
                m_pre_postprec = margin_all(pre_mu, post_inv)   # precision change only (old means)
                m_postpost = margin_all(post_mu, post_inv)
                # per-class age
                cls_task = torch.tensor([c // nc for c in range(n_pre)])
                ages = (t - cls_task).tolist()
                for c in range(n_pre):
                    age_disp.setdefault(int(ages[c]), []).append(float(rel[c]))
                    age_cov.setdefault(int(ages[c]), []).append(float(cov_rel[c]))
                # current-task Qbar for metric alignment
                cur_idx = list(range(n_pre, n_pre + nc))
                cur_prec = ten["covs_inverted"].float()[cur_idx]      # (nc,S,S)
                if nc > 1:
                    tot = cur_prec.sum(0)
                    qbar = torch.stack([cur_prec[y] + (tot - cur_prec[y]) / (nc - 1) for y in range(nc)])
                    tr = torch.diagonal(qbar, dim1=1, dim2=2).sum(-1, keepdim=True).unsqueeze(-1)
                    qbar = qbar / (tr / qbar.shape[-1])
                else:
                    qbar = cur_prec
                qbar_mean = qbar.mean(0)
                # energy ratio of old displacement under current-task Qbar vs Euclidean
                er = []
                for c in range(n_pre):
                    v = post_mu[c] - pre_mu[c]
                    nv2 = float((v * v).sum())
                    if nv2 > 1e-12:
                        er.append(float(v @ qbar_mean @ v) / nv2)
                # old class covariance eigen-directions energy under qbar
                ce = []
                for c in range(n_pre):
                    ev, V = torch.linalg.eigh(0.5 * (pre_cov[c] + pre_cov[c].t()))
                    top = V[:, -1]
                    ce.append(float(top @ qbar_mean @ top))
                r.update({
                    "n_old": int(n_pre),
                    "disp_mean": float(disp.mean()), "rel_mean": float(rel.mean()),
                    "cov_rel_mean": float(cov_rel.mean()),
                    "margin_pre_mean": float(np.nanmean(m_pp)),
                    "margin_postpost_mean": float(np.nanmean(m_postpost)),
                    "margin_delta_mean": float(np.nanmean(m_postpost - m_pp)),
                    "margin_delta_mean_only": float(np.nanmean(m_post_prec - m_pp)),
                    "margin_delta_prec_only": float(np.nanmean(m_pre_postprec - m_pp)),
                    "metric_energy_ratio_mean": float(np.mean(er)) if er else None,
                    "metric_energy_ratio_med": float(np.median(er)) if er else None,
                    "old_top_cov_energy_mean": float(np.mean(ce)),
                    "qbar_eig_min": float(torch.linalg.eigvalsh(qbar_mean).min()),
                    "qbar_eig_max": float(torch.linalg.eigvalsh(qbar_mean).max()),
                })
                # per-task mean distortion for later-accuracy relation
                for u in range(t):  # task u classes
                    idx = [c for c in range(n_pre) if c // nc == u]
                    if idx:
                        r.setdefault("per_task_disp", {})[str(u)] = float(rel[idx].mean())
                        r.setdefault("per_task_covrel", {})[str(u)] = float(cov_rel[idx].mean())
            rows.append(r)
        # age aggregation
        age_summary = {str(k): {"n": len(v), "rel_disp_mean": float(np.mean(v))} for k, v in sorted(age_disp.items())}
        age_cov_summary = {str(k): {"n": len(v), "cov_rel_mean": float(np.mean(v))} for k, v in sorted(age_cov.items())}
        report["protocols"][proto] = {
            "terminal_row": terminal,
            "boundaries": rows,
            "age_rel_disp": age_summary,
            "age_cov_rel": age_cov_summary,
        }
    with open(os.path.join(OUT, "capsule_analysis_extra.json"), "w") as fh:
        json.dump(report, fh, indent=1, sort_keys=True)
    for proto in ("P0", "P3"):
        print("=== " + proto + " ===")
        print(" terminal row:", [round(x, 1) for x in report["protocols"][proto]["terminal_row"]])
        for r in report["protocols"][proto]["boundaries"]:
            if "n_old" in r:
                print(f" t={r['task']:2d} disp={r['disp_mean']:.2f} rel={r['rel_mean']:.3f} "
                      f"covrel={r['cov_rel_mean']:.3f} margΔ={r['margin_delta_mean']:+.3f} "
                      f"(mean-only {r['margin_delta_mean_only']:+.3f}, prec-only {r['margin_delta_prec_only']:+.3f}) "
                      f"metricER={r['metric_energy_ratio_mean']:.2f} pair_res_med={r['pair_res_med']:.2f}")
        print(" age rel_disp:", report["protocols"][proto]["age_rel_disp"])
        print(" age cov_rel:", report["protocols"][proto]["age_cov_rel"])


if __name__ == "__main__":
    main()
