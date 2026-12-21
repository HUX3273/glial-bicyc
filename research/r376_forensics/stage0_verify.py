#!/usr/bin/env python3
"""R376 Stage 0 implementation-validity checks (no training).

Verifies identity, config isolation, runner allowlists, LBMT math/gradient
locality, dose matching and the static integration contract.  If three extra
arguments are given (env.json, pgq_s0.jsonl, pgq_eval_s0.jsonl) it also checks
the zero-epoch identity probe artifacts.
"""
import json
import os
import subprocess
import sys

import torch
import torch.nn as nn

REPO = os.environ.get("R376_REPO", "/data/hxz/fsccl74_h6_autoresearch/repo_r376")
sys.path.insert(0, os.path.join(REPO, "src"))

from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.h6_margin_transport import (
    build_margin_reference,
    balanced_readout_margin_cycle_loss,
)
from approach.lebt_controller import LEBTController
from approach.pgq_state import validate_quadrature_config

VAR = "QMC-GC-C016-RMT-LBMT"
out = {}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True).strip()


out["repo"] = {
    "head": git("rev-parse", "HEAD"),
    "status_porcelain": git("status", "--porcelain"),
    "base_brain_head": "a96bfcb7a1f7fde28a7800100fad6abb2df226dc",
    "fix_commit": "ad137371a1f37a85d02e3715cf90184cb2f39c4d",
    "log": git("log", "--oneline", "-3").splitlines(),
}

# ---- candidate registration and config isolation -------------------------
ids = candidate_h6_config_ids()
out["candidate_registered"] = VAR in ids
cfg = candidate_h6_config(VAR)
cfg_r375 = candidate_h6_config("QMC-GC-C016-RMT")
out["config"] = {
    "quadrature_state_mode": cfg.quadrature_state_mode,
    "spectral_basis_mode": cfg.spectral_basis_mode,
    "use_adaptive_rank": cfg.use_adaptive_rank,
    "min_rank": cfg.min_rank,
    "max_rank": cfg.max_rank,
    "use_soft_spectral_mask": cfg.use_soft_spectral_mask,
    "use_readout_moment_transport": cfg.use_readout_moment_transport,
    "use_long_horizon_margin_transport": cfg.use_long_horizon_margin_transport,
    "disable_apg_routing": cfg.disable_apg_routing,
    "use_sgcp": getattr(cfg, "use_sgcp", False),
    "use_sbgcp": getattr(cfg, "use_sbgcp", False),
    "use_qmc_joint_decision_loss": getattr(cfg, "use_qmc_joint_decision_loss", False),
    "use_qmc_decision_transport_loss": getattr(cfg, "use_qmc_decision_transport_loss", False),
    "use_continuous_gate": cfg.use_continuous_gate,
    "use_drift_refresh": cfg.use_drift_refresh,
}
a, b = dict(cfg.__dict__), dict(cfg_r375.__dict__)
out["config_diff_vs_r375"] = sorted(k for k in a if a[k] != b.get(k))
out["variant_validation"] = validate_quadrature_config(
    VAR, "qmc_gaussian_closure", 512, 8, "full", "2", "0")

# ---- runner allowlists and source contract -------------------------------
runner = open(os.path.join(REPO, "fsccl74", "run_h6_reset.py"), encoding="utf-8").read()
lines = runner.splitlines()
seed_idx = next(i for i, l in enumerate(lines) if "GLIA_H6_RUN_SEED" in l)
seed_line = next(l for l in lines[:seed_idx][::-1] if l.strip().startswith("if ") and "in (" in l)
diag_idx = next(i for i, l in enumerate(lines)
                if "GLIA_PGQ_DIAG_PATH" in l and "os.environ" in l)
diag_line = next(l for l in lines[:diag_idx][::-1]
                 if l.strip().startswith("if ") and "in (" in l)
out["runner_allowlists"] = {
    "seed_line": seed_line.strip(),
    "diag_line": diag_line.strip(),
    "variant_in_seed": VAR in seed_line,
    "variant_in_diag": VAR in diag_line,
    "lambda_bi_2.95": "default=2.95" in runner,
}

lebt = open(os.path.join(REPO, "src", "approach", "lebt_controller.py"), encoding="utf-8").read()
bicyc = open(os.path.join(REPO, "src", "approach", "bicyc_lebt.py"), encoding="utf-8").read()
mt = open(os.path.join(REPO, "src", "approach", "h6_margin_transport.py"), encoding="utf-8").read()
import ast
_mt_tree = ast.parse(mt)
_mt_imports = []
for _n in ast.walk(_mt_tree):
    if isinstance(_n, ast.Import):
        _mt_imports.extend(a.name for a in _n.names)
    elif isinstance(_n, ast.ImportFrom):
        _mt_imports.append(_n.module or "")
_mt_imports = sorted(set(_mt_imports))
_mt_defs = sorted(n.name for n in _mt_tree.body
                  if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
out["source_contract"] = {
    "lbmt_call_site": "ctl.long_horizon_margin_transport_loss(" in bicyc,
    "dose_reference_detached": "A_g, D_g, L_new2old.detach())" in bicyc,
    "d_anchor_half_average": "L_new2old = 0.5 * (L_new2old + _lbmt)" in bicyc,
    "probe_reset_per_build": lebt.count("self._lbmt_probe = {} if _lbmt_on else None") == 1
    and lebt.count("self._lbmt_state = {} if _lbmt_on else None") == 1,
    "fail_closed_reference_coverage": "R376 margin reference does not cover all old classes" in lebt,
    "fail_closed_live_probe": "R376 live margin probe" in lebt,
    "margin_module_imports": _mt_imports,
    "margin_module_defs": _mt_defs,
    "no_replay_or_images": set(_mt_imports) <= {"__future__", "typing", "torch",
                                                "torch.nn.functional"},
    "official_readout_untouched": not any(tok in mt for tok in
                                          ("covs_inverted =", "torch.linalg.inv")),
}
changed = git("diff", "--name-only",
              "71da5015ddd77b5835c348161c8c5ac52d322582", "HEAD")
out["changed_files_vs_r375"] = changed.splitlines()
forbidden = {"src/approach/bicyc.py", "src/official_metrics.py", "fsccl74/main_incremental.py"}
out["evaluator_untouched"] = not (set(changed.splitlines()) & forbidden)

# ---- LBMT math / gradient / dose checks ----------------------------------
torch.manual_seed(376)
C, S = 12, 16
mu_raw = torch.randn(C, S) * 1.3
q_raw = torch.randn(C, S, S)
prec = (q_raw @ q_raw.transpose(1, 2) / S + 0.5 * torch.eye(S)).contiguous()
mu_g = mu_raw.clone().requires_grad_(True)
q_g = prec.clone().requires_grad_(True)
ref = build_margin_reference(mu_g, q_g, normalize=True, max_competitors=4)
out["reference"] = {
    "n_classes": ref["n_classes"],
    "n_competitors": int(ref["neighbor_idx"].shape[1]),
    "expected_competitors": min(4, C - 1),
    "all_classes_covered": int(ref["neighbor_idx"].shape[0]) == C,
    "no_self_competitor": bool(all(int(ref["neighbor_idx"][i].ne(i).all()) for i in range(C))),
    "no_duplicate_competitor": bool(all(
        len(set(ref["neighbor_idx"][i].tolist())) == ref["neighbor_idx"].shape[1]
        for i in range(C))),
    "means_requires_grad": bool(ref["means"].requires_grad),
    "precision_requires_grad": bool(ref["precision"].requires_grad),
    "margin_ref_requires_grad": bool(ref["margin_ref"].requires_grad),
    "neighbor_idx_grad_fn": ref["neighbor_idx"].grad_fn is not None,
    "margin_ref_finite": bool(torch.isfinite(ref["margin_ref"]).all()),
    "margin_scale_min": float(ref["margin_scale"].min()),
    "normalize": ref["normalize"],
}

# live A -> D cycle using the controller method with realistic MLPs
A = nn.Sequential(nn.Linear(S, 2 * S), nn.ReLU(), nn.Linear(2 * S, S))
D = nn.Sequential(nn.Linear(S, 2 * S), nn.ReLU(), nn.Linear(2 * S, S))
ctl = LEBTController.__new__(LEBTController)
nn.Module.__init__(ctl)
ctl._lbmt_active = True
ctl._lbmt_reference = ref
ctl._lbmt_state = {}
ctl._lbmt_probe = {}
dose_ref = torch.tensor(3.0)
loss, stats = ctl.long_horizon_margin_transport_loss(A, D, dose_ref)
out["loss_stats"] = stats
out["loss_is_finite"] = bool(torch.isfinite(loss))
out["stats_all_finite"] = all(
    isinstance(v, (int, float)) and torch.isfinite(torch.tensor(float(v))).item()
    for k, v in stats.items() if k != "lbmt_active")
out["dose_match"] = {
    "raw": stats["lbmt_raw"],
    "scale": stats["lbmt_scale"],
    "scaled": stats["lbmt_scaled"],
    "expected_first_scale": 3.0 / max(stats["lbmt_raw"], 1e-8),
    "scaled_matches_raw_times_scale": abs(stats["lbmt_scaled"] - stats["lbmt_raw"] * stats["lbmt_scale"]) < 1e-5,
    "scaled_near_reference": abs(stats["lbmt_scaled"] - 3.0) < 1e-4,
    "raw_equals_mean_plus_var": abs(
        stats["lbmt_raw"] - (stats["lbmt_class_loss_mean"] + stats["lbmt_class_loss_std"] ** 2)) < 1e-5,
    "cap_respected": stats["lbmt_scale"] <= 1e4,
}
loss.backward()
out["gradient_checks"] = {
    "adapter_grads_all_present_finite": all(
        p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in A.parameters()),
    "distiller_grads_all_present_finite": all(
        p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in D.parameters()),
    "adapter_grad_norm": float(sum(float(p.grad.norm() ** 2) for p in A.parameters()) ** 0.5),
    "distiller_grad_norm": float(sum(float(p.grad.norm() ** 2) for p in D.parameters()) ** 0.5),
    "old_means_grad_none": mu_g.grad is None,
    "old_precision_grad_none": q_g.grad is None,
    "reference_tensors_leaf_false": all(
        not ref[k].requires_grad for k in ("means", "precision", "margin_ref", "margin_scale")),
}

# dose EMA: second call keeps scale finite and close after EMA update
loss2, stats2 = ctl.long_horizon_margin_transport_loss(A, D, dose_ref)
out["dose_ema"] = {
    "scale_2": stats2["lbmt_scale"],
    "scaled_2": stats2["lbmt_scaled"],
    "finite": bool(torch.isfinite(loss2) and torch.isfinite(torch.tensor(stats2["lbmt_scale"]))),
    "n_probe_batches": len(ctl._lbmt_probe.get("lbmt_raw", [])),
}

# identity map gives exact zero margin loss (normalized readout)
ident = nn.Identity()
ref_id = build_margin_reference(mu_raw, prec, normalize=True)
l_id, s_id = balanced_readout_margin_cycle_loss(
    ident, ident, ref_id, {}, torch.tensor(1.0))
out["identity_zero"] = {
    "loss": float(l_id), "class_loss_max": s_id["lbmt_class_loss_max"],
}

# cap saturation at absurd reference (unit-level cap behavior only)
l_cap, s_cap = balanced_readout_margin_cycle_loss(
    A, D, ref, {}, torch.tensor(1e9))
out["dose_cap_unit"] = {"scale": s_cap["lbmt_scale"], "capped_at_1e4": abs(s_cap["lbmt_scale"] - 1e4) < 1e-6}

assert out["candidate_registered"]
assert out["config"]["quadrature_state_mode"] == "qmc_gaussian_closure"
assert out["config"]["spectral_basis_mode"] == "mahalanobis_predictive_fisher"
assert out["config"]["use_readout_moment_transport"] is True
assert out["config"]["use_long_horizon_margin_transport"] is True
assert out["config"]["disable_apg_routing"] is False
assert out["config"]["use_sgcp"] is False and out["config"]["use_sbgcp"] is False
assert out["config_diff_vs_r375"] == ["use_long_horizon_margin_transport"]
assert out["variant_validation"]["run_seed"] == 2
assert out["runner_allowlists"]["variant_in_seed"] and out["runner_allowlists"]["variant_in_diag"]
assert all(v for k, v in out["source_contract"].items() if isinstance(v, bool))
assert out["evaluator_untouched"]
assert out["reference"]["n_competitors"] == 4 and out["reference"]["all_classes_covered"]
assert out["reference"]["no_self_competitor"] and out["reference"]["no_duplicate_competitor"]
assert not out["reference"]["means_requires_grad"]
assert not out["reference"]["precision_requires_grad"]
assert not out["reference"]["margin_ref_requires_grad"]
assert out["loss_is_finite"] and out["stats_all_finite"]
assert out["gradient_checks"]["adapter_grads_all_present_finite"]
assert out["gradient_checks"]["distiller_grads_all_present_finite"]
assert out["gradient_checks"]["adapter_grad_norm"] > 0
assert out["gradient_checks"]["distiller_grad_norm"] > 0
assert out["gradient_checks"]["old_means_grad_none"]
assert out["gradient_checks"]["old_precision_grad_none"]
assert out["dose_match"]["scaled_near_reference"]
assert out["identity_zero"]["loss"] < 1e-10

if len(sys.argv) > 3:
    env = json.load(open(sys.argv[1], encoding="utf-8"))
    out["env_json"] = {
        "GLIA_H6_VARIANT": env.get("GLIA_H6_VARIANT"),
        "GLIA_H6_RUN_SEED": env.get("GLIA_H6_RUN_SEED"),
        "GLIA_H6_MARGIN_ARM": env.get("GLIA_H6_MARGIN_ARM"),
        "GLIA_H6_A_SUPPORT_PROBES": env.get("GLIA_H6_A_SUPPORT_PROBES"),
        "GLIA_H6_A_RMAR": env.get("GLIA_H6_A_RMAR"),
    }
    out["diag_files_exist"] = {
        os.path.basename(sys.argv[2]): os.path.exists(sys.argv[2]),
        os.path.basename(sys.argv[3]): os.path.exists(sys.argv[3]),
    }
    assert out["env_json"]["GLIA_H6_VARIANT"] == VAR
    assert str(out["env_json"]["GLIA_H6_RUN_SEED"]) == "0"
    assert all(out["diag_files_exist"].values())

print(json.dumps(out, indent=1, sort_keys=True))
