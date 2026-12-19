#!/usr/bin/env python3
"""R352: paired readout counterfactual on frozen R346 capsule states.

For each post-LEBT boundary t:
  - queries: deterministic samples from the PRE-adaptation old Gaussians
    (prev capsule task t-1: old_means/old_covs), o_t classes;
  - state: post-task capsule t (means of all seen classes, covs_inverted precision);
  - compute BOTH on the identical queries/means/precision:
      raw  d_R = (z - mu)^T Lambda (z - mu)
      norm d_N = (z/||z|| - mu/||mu||)^T Lambda (z/||z|| - mu/||mu||)
"""
import os, sys
import torch

sys.path.insert(0, "/data/hxz/fsccl74_h6_autoresearch/repo_r343_stage10/research/r346_capsules/scripts")
import capsule as C

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r352_runs")
S = 64
EPS = 1e-8


def sample_queries(means, covs, K, seed):
    g = torch.Generator().manual_seed(int(seed))
    z = torch.randn(K, S, generator=g)
    out = []
    for c in range(means.shape[0]):
        cov = 0.5 * (covs[c] + covs[c].t())
        ev, U = torch.linalg.eigh(cov)
        L = U @ torch.diag(ev.clamp_min(1e-8).sqrt())
        out.append(means[c].unsqueeze(0) + z @ L.t())
    X = torch.stack(out, 0)
    labels = torch.arange(means.shape[0]).unsqueeze(1).expand(means.shape[0], K).reshape(-1)
    return X.reshape(-1, S), labels


def readout_scores(features, means, invs, kind):
    if kind == "norm":
        fn = features / (features.norm(dim=-1, keepdim=True) + EPS)
        mn = means / (means.norm(dim=-1, keepdim=True) + EPS)
        diff = fn.unsqueeze(1) - mn.unsqueeze(0)
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return -res.squeeze(2).squeeze(2)


def main():
    rows = []
    for proto in ("P0", "P3"):
        max_t = 10 if proto == "P0" else 20
        for t in range(5, max_t):
            d_cur = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto, f"task{t:02d}")
            d_prev = os.path.join(BASE, "r346_stage0b_attempt2", "capsules", proto, f"task{t-1:02d}")
            if not (os.path.isdir(d_cur) and os.path.isdir(d_prev)):
                continue
            mc, tc, okc = C.load_capsule(d_cur)
            mp, tp, okp = C.load_capsule(d_prev)
            if not (okc and okp):
                continue
            o_t = int(tc["task_offset"][t])
            nc = int(tc["classes_in_tasks"][t])
            n_seen = int(tc["old_means"].shape[0])
            assert n_seen == o_t + nc, (proto, t, n_seen, o_t, nc)
            # queries from pre-adaptation old Gaussians (prev capsule, o_t classes)
            pre_m = tp["old_means"].float()
            pre_c = tp["old_covs"].float()
            assert pre_m.shape[0] == o_t, (proto, t, pre_m.shape, o_t)
            X, lab = sample_queries(pre_m, pre_c, 64, seed=1000 + t)
            means = tc["old_means"].float()
            invs = tc["covs_inverted"].float()
            fmed = float(X.norm(dim=-1).median())
            fq10 = float(torch.quantile(X.norm(dim=-1), 0.1))
            fq90 = float(torch.quantile(X.norm(dim=-1), 0.9))
            pmed = float(means.norm(dim=-1).median())
            pq10 = float(torch.quantile(means.norm(dim=-1), 0.1))
            pq90 = float(torch.quantile(means.norm(dim=-1), 0.9))
            for kind in ("raw", "norm"):
                sc = readout_scores(X, means, invs, kind)
                pred = sc.argmax(-1)
                old_mask = lab < o_t
                new_mask = lab >= o_t
                old_acc = (pred[old_mask] == lab[old_mask]).float().mean().item()
                new_acc = (pred[new_mask] == lab[new_mask]).float().mean().item() if new_mask.any() else float("nan")
                old_pred_new = ((pred >= o_t) & old_mask).float().sum().item()
                old_tot = int(old_mask.sum().item())
                # old-only accuracy: restrict competitors to old prototypes
                pred_old = sc[:, :o_t].argmax(-1)
                old_only = (pred_old[old_mask] == lab[old_mask]).float().mean().item()
                # true-class margin stats (top1 - top2 among all seen)
                top2 = torch.topk(sc, 2, dim=-1).values
                marg = top2[:, 0] - top2[:, 1]
                rows.append({
                    "protocol": proto, "task": t, "n_old": o_t, "n_new": nc, "n_seen": n_seen,
                    "readout": kind,
                    "old_query_all_proto_acc": old_acc,
                    "old_query_old_only_acc": old_only,
                    "new_query_acc": new_acc,
                    "old_to_new_takeover": old_pred_new / max(old_tot, 1),
                    "old_to_new_count": int(old_pred_new), "old_total": old_tot,
                    "margin_med": float(marg.median()),
                    "margin_mean": float(marg.mean()),
                    "margin_q10": float(torch.quantile(marg, 0.1)),
                    "feat_norm_med": fmed, "feat_norm_q10": fq10, "feat_norm_q90": fq90,
                    "proto_norm_med": pmed, "proto_norm_q10": pq10, "proto_norm_q90": pq90,
                })
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "counterfactual_readout.csv"), index=False)
    for proto in ("P0", "P3"):
        for kind in ("raw", "norm"):
            s = df[(df.protocol == proto) & (df.readout == kind)]
            print(proto, kind, "old_all", round(s.old_query_all_proto_acc.mean(), 4),
                  "old_only", round(s.old_query_old_only_acc.mean(), 4),
                  "new", round(s.new_query_acc.mean(), 4),
                  "takeover", round(s.old_to_new_takeover.mean(), 4))
    print("wrote", os.path.join(OUT, "counterfactual_readout.csv"))


if __name__ == "__main__":
    main()
