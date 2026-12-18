#!/usr/bin/env python3
"""R341 Stage 0 non-training smoke: task-0 birth + one boundary transport.

No training, no optimizer, no backward pass, no images.  Exercises the real
QuadratureState code with the registered N=10000, S=64 and 100 classes, plus
the evaluation-only telemetry path on synthetic 64-D feature batches.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time

import numpy as np
import torch

ROOT = "/data/hxz/fsccl74_h6_autoresearch"
sys.path.insert(0, os.path.join(ROOT, "repo_r341_stage0", "src"))
from approach.pgq_state import (  # noqa: E402
    QuadratureState, cloud_shape_stats, derive_quadrature_seed,
    tensor_sha256,
)

OUT = os.path.join(ROOT, "r341_stage0_outputs")
os.makedirs(OUT, exist_ok=True)
DEVICE = torch.device("cpu")
RUN_SEED = 0
N, S = 10000, 64
N_CLASSES = 100


def rss_mb():
    with open("/proc/self/status", "r", encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("VmRSS:"):
                return float(line.split()[1]) / 1024.0
    return None


def make_gelu_map():
    """GELU MLP transport built from local RNG only (never advances global RNG)."""
    g = torch.Generator().manual_seed(17)
    W1 = torch.randn(32 * S, S, generator=g) / math.sqrt(S)
    b1 = torch.randn(32 * S, generator=g) / math.sqrt(S)
    W2 = torch.randn(S, 32 * S, generator=g) / math.sqrt(32 * S)
    b2 = torch.randn(S, generator=g) / math.sqrt(S)

    def A_g(z):
        return torch.nn.functional.linear(
            torch.nn.functional.gelu(torch.nn.functional.linear(z, W1, b1)), W2, b2)
    return A_g


def synthetic_classes(n, g):
    means, covs = [], []
    for _ in range(n):
        means.append(torch.randn(S, generator=g))
        A = torch.randn(S, S, generator=g) / math.sqrt(S)
        covs.append(A @ A.t() + 0.1 * torch.eye(S))
    return means, covs


def main():
    g = torch.Generator().manual_seed(1234)
    means, covs = synthetic_classes(N_CLASSES, g)
    py0, np0, th0 = random.getstate(), np.random.get_state(), torch.get_rng_state()
    rss0 = rss_mb()
    t_birth0 = time.time()
    pgq = QuadratureState("persistent", N, S, RUN_SEED, DEVICE,
                          diag_path=os.path.join(OUT, "smoke_pgq.jsonl"))
    qmc = QuadratureState("qmc_gaussian_closure", N, S, RUN_SEED, DEVICE,
                          diag_path=os.path.join(OUT, "smoke_qmc_gc.jsonl"))
    birth_meta = []
    for c in range(N_CLASSES):
        birth_meta.append(pgq.on_birth(c, means[c], covs[c], 0))
        qmc.on_birth(c, means[c], covs[c], 0)
    birth_wall = time.time() - t_birth0
    birth_hash_match = all(pgq.cloud_hashes[c] == qmc.cloud_hashes[c]
                           for c in range(N_CLASSES))
    max_mean_err = max(float(m["mean_err_norm"]) for m in birth_meta)
    max_cov_err = max(float(m["cov_fro_err"]) for m in birth_meta)
    pgq.record_task(0, "birth", {"n_seen": N_CLASSES, "n_new": N_CLASSES,
                                 "n_old": 0, "birth_wall_sec": birth_wall,
                                 "birth_mean_err_max": max_mean_err,
                                 "birth_cov_fro_err_max": max_cov_err})
    qmc.record_task(0, "birth", {"n_seen": N_CLASSES, "n_new": N_CLASSES,
                                 "n_old": 0, "birth_wall_sec": birth_wall,
                                 "birth_mean_err_max": max_mean_err,
                                 "birth_cov_fro_err_max": max_cov_err})
    rss_after_birth = rss_mb()

    # one boundary with the exact full-size GELU map; no training/backward
    A_g = make_gelu_map()
    t_map0 = time.time()
    new_means, new_covs = [], []
    mapped_hash_match = True
    shapes = []
    for c in range(N_CLASSES):
        Ya, _ = pgq.map_class(c, means[c], covs[c], A_g, DEVICE)
        Yb, _ = qmc.map_class(c, means[c], covs[c], A_g, DEVICE)
        mapped_hash_match = mapped_hash_match and tensor_sha256(Ya) == tensor_sha256(Yb)
        mu = Ya.mean(0)
        cov_raw = torch.cov(Ya.t())
        new_means.append(mu)
        new_covs.append(cov_raw + 1e-8 * torch.eye(S))  # shrink_cov(cov,0)
        shapes.append(cloud_shape_stats(Ya))
    map_wall = time.time() - t_map0
    pgq.record_task(1, "adapt", {
        "n_old": N_CLASSES, "n_seen": N_CLASSES, "transport_wall_sec": map_wall,
        "mapped_skew_absmean_mean": float(np.mean([x["skew_absmean"] for x in shapes])),
        "mapped_kurt_absmean_mean": float(np.mean([x["kurt_absmean"] for x in shapes])),
    })
    qmc.record_task(1, "adapt", {
        "n_old": N_CLASSES, "n_seen": N_CLASSES, "transport_wall_sec": map_wall,
        "mapped_skew_absmean_mean": float(np.mean([x["skew_absmean"] for x in shapes])),
        "mapped_kurt_absmean_mean": float(np.mean([x["kurt_absmean"] for x in shapes])),
    })

    # identity-adapter state-write parity on a fresh small pair (5 classes)
    ident_pgq = QuadratureState("persistent", N, S, RUN_SEED, DEVICE)
    ident_qmc = QuadratureState("qmc_gaussian_closure", N, S, RUN_SEED, DEVICE)
    for c in range(5):
        ident_pgq.on_birth(c, means[c], covs[c], 0)
        ident_qmc.on_birth(c, means[c], covs[c], 0)
    id_pairs = []
    for c in range(5):
        Pa, _ = ident_pgq.map_class(c, means[c], covs[c], lambda z: z, DEVICE)
        Pb, _ = ident_qmc.map_class(c, means[c], covs[c], lambda z: z, DEVICE)
        id_pairs.append({
            "hash_match": tensor_sha256(Pa) == tensor_sha256(Pb),
            "mean_absdiff": float((Pa.mean(0) - Pb.mean(0)).abs().max()),
            "cov_fro_diff": float((torch.cov(Pa.t()) - torch.cov(Pb.t())).norm()
                                  / max(float(torch.cov(Pa.t()).norm()), 1e-12)),
        })

    # evaluation-only telemetry (synthetic feature batches; no images stored)
    class DummyAppr:
        pass
    appr = DummyAppr()
    appr.device = DEVICE
    appr.is_normalization = True
    appr.model = torch.nn.Identity()
    appr.means = torch.stack(new_means, 0).detach().float()
    invs = torch.linalg.inv(torch.stack(new_covs, 0).float())
    appr.covs_inverted = invs
    appr.task_offset = [0, 50, 90]
    appr._pgq_stage_eval_active = True
    rng = torch.Generator().manual_seed(55)
    ids = list(range(0, 5)) + list(range(90, 95))
    xs, ys = [], []
    for c in ids:
        xs.append(appr.means[c] + 0.2 * torch.randn(S, generator=rng))
        ys.extend([c] * 20)
    X = torch.stack(xs, 0).repeat_interleave(20, dim=0)
    Y = torch.tensor(ys, dtype=torch.long)
    loader = [(X, Y)]
    pgq.eval_diag_path = os.path.join(OUT, "smoke_eval_pgq.jsonl")
    qmc.eval_diag_path = os.path.join(OUT, "smoke_eval_qmc_gc.jsonl")
    t_rec = pgq.maybe_record_eval_telemetry(appr, 2, loader, force_split="test")
    qrec = qmc.maybe_record_eval_telemetry(appr, 2, loader, force_split="test")

    rng_unchanged = bool(
        th0.equal(torch.get_rng_state())
        and np0[0] == np.random.get_state()[0]
        and np.array_equal(np0[1], np.random.get_state()[1])
        and py0 == random.getstate()
    )
    out = {
        "purpose": "R341 Stage 0 non-training smoke (task-0 birth + one boundary)",
        "device": "cpu", "run_seed": RUN_SEED, "derived_seed": derive_quadrature_seed(RUN_SEED, S),
        "N": N, "S": S, "n_classes": N_CLASSES,
        "design": pgq.design_meta,
        "birth": {"wall_sec": birth_wall, "hashes_identical_pgq_vs_qmc": birth_hash_match,
                  "max_mean_err_norm": max_mean_err, "max_cov_fro_err": max_cov_err,
                  "host_rss_before_mb": rss0, "host_rss_after_birth_mb": rss_after_birth},
        "boundary": {"wall_sec": map_wall, "per_class_wall_sec": map_wall / N_CLASSES,
                     "mapped_hashes_identical_pgq_vs_qmc": mapped_hash_match,
                     "mapped_skew_absmean_mean": float(np.mean([x["skew_absmean"] for x in shapes])),
                     "mapped_kurt_absmean_mean": float(np.mean([x["kurt_absmean"] for x in shapes])),
                     "state_sha256_pgq": pgq.state_sha256(),
                     "state_sha256_qmc_gc": qmc.state_sha256()},
        "identity_adapter_parity": id_pairs,
        "eval_telemetry": {"pgq": t_rec, "qmc_gc": qrec},
        "rng_unchanged": rng_unchanged,
        "memory": {"host_rss_before_mb": rss0, "host_rss_after_birth_mb": rss_after_birth,
                   "theoretical_cloud_bytes_100_classes": 100 * N * S * 4,
                   "theoretical_Z_bytes": N * S * 4,
                   "cuda_allocated": "not used in Stage 0 smoke (device=cpu)"},
        "assertions": {
            "birth_hashes_identical": bool(birth_hash_match),
            "hop1_mapped_hashes_identical": bool(mapped_hash_match),
            "identity_adapter_all_match": all(x["hash_match"] for x in id_pairs),
            "rng_isolated": rng_unchanged,
            "telemetry_finite": bool(t_rec and qrec and math.isfinite(t_rec["all_seen_acc"])),
            "no_training": True,
        },
    }
    out["all_ok"] = all(out["assertions"].values())
    with open(os.path.join(OUT, "stage0_smoke.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(json.dumps({"all_ok": out["all_ok"], "birth_wall_sec": birth_wall,
                      "map_wall_sec": map_wall, "rss_delta_mb": (rss_after_birth or 0) - (rss0 or 0),
                      "assertions": out["assertions"]}, indent=1))


if __name__ == "__main__":
    main()
