#!/usr/bin/env python3
"""R358 Stage C-2: boundary-local A-map measurements from R330 TALS bundles.

Provenance: R330 H6 C016/C017 30ep, older source e2e5ef5 (NOT R344 QMC-GC).
Tensor-only metrics for all 3 seeds; model-forward current-task probe metrics
for seed0 C016/C017 P0/P3. Read-only; verifies bundle manifest sha256 against
the R340-verified R330 evidence MANIFEST. Does not copy model checkpoints.
"""
import glob, hashlib, json, os, sys, time
import numpy as np
import torch

BASE = "/data/hxz/fsccl74_h6_autoresearch"
EVID = os.path.join(BASE, "r340_gaussian_closure", "inputs", "r330_evidence")
REPO_R330 = os.path.join(BASE, "repo_r330_v3")
OUT = os.path.join(BASE, "r358_forensics")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO_R330, "src"))
from approach.models.resnet18 import resnet18


def build_mlp_from_state(state):
    w0 = state["0.weight"]
    S = int(w0.shape[1]); hidden = int(w0.shape[0])
    m = torch.nn.Sequential(torch.nn.Linear(S, hidden), torch.nn.GELU(), torch.nn.Linear(hidden, S))
    m.load_state_dict(state, strict=True)
    return m.eval()


def A_map(x, net, P_A):
    with torch.no_grad():
        y = net(x)
        if P_A is None:
            return y
        return x + (y - x) @ P_A


def weight_dist(a, b):
    num = 0.0; den = 0.0
    for k in a:
        if k in b:
            num += float(((a[k].float() - b[k].float()) ** 2).sum())
            den += float((b[k].float() ** 2).sum())
    return float(np.sqrt(num) / max(np.sqrt(den), 1e-12))


def eff_rank(M):
    ev = torch.linalg.eigvalsh(0.5 * (M + M.t())).clamp_min(0.0)
    s = float(ev.sum())
    if s <= 1e-12:
        return 0.0
    p = ev / s; p = p[p > 1e-12]
    return float(torch.exp(-(p * p.log()).sum()))


def build_backbone():
    for is224 in (False, True):
        try:
            return resnet18(64, is_224=is224)
        except TypeError:
            continue
    raise RuntimeError("resnet18 constructor mismatch")


def load_state(model, state):
    model.load_state_dict(state, strict=True)
    return model.eval()


def main():
    man = json.load(open(os.path.join(EVID, "MANIFEST.json")))
    runs = [r for r in man["runs"] if r["arm"] in ("C016", "C017")]
    out = {"evidence_root": EVID, "runs": {}}
    t0 = time.time()
    for ri, r in enumerate(runs):
        proto = r["protocol"]; arm = r["arm"]; seed = int(r["seed"]); nc = 10 if proto == "P0" else 5
        K = 10 if proto == "P0" else 20
        key = f"{proto}_{arm}_s{seed}"
        tals = r["tals_dump_dir"]
        bm = r["bundle_manifests"]
        do_model = (seed == 0)
        rec = {"protocol": proto, "arm": arm, "seed": seed, "tals_dump_dir": tals,
               "commit": r.get("candidate_commit"), "config_hash": r.get("run_config_hash"),
               "model_forward": do_model, "boundaries": [], "integrity": []}
        prev_adapter = None; prev_PA = None
        for k in range(1, K):
            task = f"task{k:02d}"
            bdir = os.path.join(tals, task)
            mpath = os.path.join(bdir, "manifest.json")
            if not os.path.isfile(mpath):
                rec["integrity"].append({"task": k, "missing": True}); continue
            h = hashlib.sha256(open(mpath, "rb").read()).hexdigest()
            expected = (bm.get(task) or {}).get("sha256")
            integ = {"task": k, "manifest_sha256": h, "matches_manifest": (h == expected),
                     "complete": (bm.get(task) or {}).get("complete")}
            rec["integrity"].append(integ)
            if h != expected:
                raise RuntimeError(f"manifest sha mismatch {key} task{k}")
            flags = json.load(open(os.path.join(bdir, "loss_flags.json")))
            routed = bool(flags.get("transport", {}).get("routed"))
            router = torch.load(os.path.join(bdir, "router.pt"), map_location="cpu")
            P_A = router.get("P_A").float() if (routed and torch.is_tensor(router.get("P_A"))) else None
            tr = torch.load(os.path.join(bdir, "transport_adapter_state.pt"), map_location="cpu")
            net = build_mlp_from_state(tr)
            sd = {kk: v.float() for kk, v in tr.items()}
            st = torch.load(os.path.join(bdir, "stats_pre.pt"), map_location="cpu")
            sp = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
            pre_mu = st["means"].float(); pre_cov = st["covs"].float()
            post_mu = sp["means"].float(); post_cov = sp["covs"].float()
            n_pre = int(pre_mu.shape[0])
            row = {"task": k, "routed": routed, "n_old": n_pre,
                   "n_seen_after": int(post_mu.shape[0]),
                   "a_steps_per_boundary_30ep": 255 if proto == "P0" else 120,
                   "backbone_batches_per_task_30ep": 510 if proto == "P0" else 240,
                   "a_steps_per_backbone_batch": 0.5}
            # old Gaussian pre/post
            pm = post_mu[:n_pre]; pc = post_cov[:n_pre]
            dmu = (pm - pre_mu).norm(dim=-1)
            rel = dmu / pre_mu.norm(dim=-1).clamp_min(1e-12)
            cov_rel = torch.stack([(pc[c] - pre_cov[c]).norm() / pre_cov[c].norm().clamp_min(1e-12)
                                   for c in range(n_pre)])
            map_mu = A_map(pre_mu, net, P_A)
            map_disp_rel = (map_mu - pre_mu).norm(dim=-1) / pre_mu.norm(dim=-1).clamp_min(1e-12)
            closure_rel = (map_mu - pm).norm(dim=-1) / pm.norm(dim=-1).clamp_min(1e-12)
            ages = [k - (c // nc) for c in range(n_pre)]
            row.update({
                "gauss_mean_disp": float(dmu.mean()),
                "gauss_mean_disp_rel": float(rel.mean()),
                "gauss_cov_rel_fro": float(cov_rel.mean()),
                "map_disp_old_rel": float(map_disp_rel.mean()),
                "map_vs_post_mu_rel": float(closure_rel.mean()),
                "age_mean_rel_disp": {str(a): float(np.mean([float(rel[c]) for c in range(n_pre) if ages[c] == a]))
                                      for a in sorted(set(ages))},
                "age_cov_rel": {str(a): float(np.mean([float(cov_rel[c]) for c in range(n_pre) if ages[c] == a]))
                                for a in sorted(set(ages))},
            })
            if prev_adapter is not None:
                row["adapter_weight_rel_change"] = weight_dist(sd, prev_adapter)
            if routed and P_A is not None:
                row["P_A_trace"] = float(P_A.diagonal().sum())
                row["P_A_fro"] = float(P_A.norm())
                row["P_A_minus_I_fro"] = float((P_A - torch.eye(P_A.shape[0])).norm())
                row["P_A_eff_rank"] = eff_rank(P_A)
                if prev_PA is not None:
                    row["P_A_change_fro"] = float((P_A - prev_PA).norm())
                prev_PA = P_A
            prev_adapter = sd
            if do_model:
                model = load_state(build_backbone(), torch.load(os.path.join(bdir, "model_state.pt"), map_location="cpu"))
                old_model = load_state(build_backbone(), torch.load(os.path.join(bdir, "old_model_state.pt"), map_location="cpu"))
                pc_probe = torch.load(os.path.join(bdir, "probe_current.pt"), map_location="cpu")
                po_probe = torch.load(os.path.join(bdir, "probe_old.pt"), map_location="cpu")
                if pc_probe.get("x") is not None:
                    x = pc_probe["x"].float()
                    with torch.no_grad():
                        zo = old_model(x); zn = model(x)
                        pred = A_map(zo, net, P_A)
                    shift = (zn - zo).norm(dim=-1); res = (pred - zn).norm(dim=-1); disp = (pred - zo).norm(dim=-1)
                    row.update({
                        "probe_current_n": int(x.shape[0]),
                        "feature_shift_rel": float(shift.mean() / zo.norm(dim=-1).mean().clamp_min(1e-12)),
                        "feature_shift_rms_rel": float(torch.sqrt((shift ** 2).mean()) / torch.sqrt((zo.norm(dim=-1) ** 2).mean()).clamp_min(1e-12)),
                        "fit_rmse_cur": float(torch.sqrt((res ** 2).mean())),
                        "fit_rmse_cur_rel": float(res.mean() / zn.norm(dim=-1).mean().clamp_min(1e-12)),
                        "fit_mse_cur": float((res ** 2).mean()),
                        "identity_disp_cur_rel": float(disp.mean() / zo.norm(dim=-1).mean().clamp_min(1e-12)),
                    })
                if po_probe.get("x") is not None:
                    xo = po_probe["x"].float()
                    with torch.no_grad():
                        zo = old_model(xo); zn = model(xo)
                        pred = A_map(zo, net, P_A)
                    res = (pred - zn).norm(dim=-1); disp = (pred - zo).norm(dim=-1)
                    row.update({
                        "probe_old_n": int(xo.shape[0]),
                        "fit_rmse_old_rel": float(res.mean() / zn.norm(dim=-1).mean().clamp_min(1e-12)),
                        "fit_mse_old": float((res ** 2).mean()),
                        "identity_disp_old_rel": float(disp.mean() / zo.norm(dim=-1).mean().clamp_min(1e-12)),
                        "support_error_archived": float((res ** 2).mean()),
                    })
                del model, old_model
            rec["boundaries"].append(row)
            if do_model and (k % 5 == 0 or k == K - 1):
                print(f"  [{key}] done task {k}/{K-1} elapsed {time.time()-t0:.1f}s", flush=True)
        out["runs"][key] = rec
        print(f"finished {key}: {len(rec['boundaries'])} boundaries, integrity ok={all(x.get('matches_manifest') for x in rec['integrity'])}", flush=True)
    with open(os.path.join(OUT, "r330_boundary_metrics.json"), "w") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print("TOTAL elapsed", round(time.time() - t0, 1))


if __name__ == "__main__":
    main()
