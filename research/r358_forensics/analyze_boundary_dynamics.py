#!/usr/bin/env python3
"""R358: offline reconstruction of H6 task-boundary / APG exposure.

Reads only committed R351/R344/R354 canonical matrices and R357 diagnostics.
No training, model loading, hyperparameter search, or source modification.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "research"
OUT = R / "r358_forensics" / "outputs"
OUT.mkdir(parents=True, exist_ok=True)


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_cells(path: Path) -> list[dict]:
    return [x for x in read_json(path) if "matrix" in x]


def pick(cells: list[dict], *, role: str, protocol: str,
         seed: int | None = None, flag: str | None = None) -> dict:
    hits = []
    for x in cells:
        if x.get("role") != role or x.get("protocol") != protocol:
            continue
        if seed is not None and int(x.get("seed", -1)) != seed:
            continue
        if flag is not None and x.get("flag") != flag:
            continue
        hits.append(x)
    if len(hits) != 1:
        raise RuntimeError(
            f"Expected one cell role={role}, protocol={protocol}, "
            f"seed={seed}, flag={flag}; found {len(hits)}"
        )
    return hits[0]


def stage_rows(ctrl: np.ndarray, b0: np.ndarray, protocol: str,
               budget: int, seed: int) -> list[dict]:
    if ctrl.shape != b0.shape or ctrl.ndim != 2 or ctrl.shape[0] != ctrl.shape[1]:
        raise ValueError(f"Bad matrix shapes: CTRL={ctrl.shape}, B0={b0.shape}")
    k = ctrl.shape[0]
    d = ctrl - b0
    rows = []
    for i in range(k):
        rec = {
            "protocol": protocol,
            "budget_ep": budget,
            "seed": seed,
            "task_1based": i + 1,
            "old_classes_before": i * (10 if protocol == "P0" else 5),
            "new_classes": 10 if protocol == "P0" else 5,
            "new_base_delta_pp": float(d[i, i]),
            "old_base_delta_pp": float(d[i, :i].mean()) if i else None,
            "row_base_delta_pp": float(d[i, :i + 1].mean()),
            "old_boundary_did_pp": (
                float(((ctrl[i, :i] - ctrl[i - 1, :i]) -
                       (b0[i, :i] - b0[i - 1, :i])).mean())
                if i else None
            ),
        }
        rows.append(rec)
    return rows


def apg_exposure(run_key: str, d: dict) -> dict:
    init = d.get("apg_init") or {}
    summary = d.get("summary") or {}
    k = int(summary.get("num_tasks", 0))
    nc = int(summary.get("nc_first_task", 0))
    n_epoch = int(init.get("nepochs", 0))
    batches = int(init.get("batches_per_task", 0))
    start = int(init.get("start_task", 0))
    end = min(k - 1, int(init.get("end_task", 10**9))) if k else -1
    first = max(0, start)
    active_tasks = max(0, end - first + 1)
    refresh = max(1, int(init.get("refresh_eff", init.get("refresh", 1))))
    adapt_epochs = n_epoch // 2
    batches_per_epoch = batches // n_epoch if n_epoch else 0
    adapter_steps_per_boundary = adapt_epochs * batches_per_epoch
    boundaries = max(0, k - 1)
    # For t >= start_task, every task has the same loader length; task 0's
    # rotation wrapper is before the gate and is therefore not counted here.
    active_batches = active_tasks * batches
    expected_refresh_per_active_task = batches // refresh
    return {
        "run_key": run_key,
        "protocol": summary.get("protocol"),
        "budget_ep": n_epoch,
        "seed": summary.get("seed"),
        "num_tasks": k,
        "classes_per_task": nc,
        "apg_start_task_0based": start,
        "apg_active_tasks": active_tasks,
        "apg_active_task_fraction": active_tasks / k if k else None,
        "batches_per_task": batches,
        "apg_potential_routed_batches": active_batches,
        "apg_nominal_total_batches": k * batches,
        "apg_potential_routed_fraction_nominal": active_batches / (k * batches) if k and batches else None,
        "apg_refresh_every_batches": refresh,
        "expected_refreshes_per_active_task_floor": expected_refresh_per_active_task,
        "expected_active_operator_refreshes_floor": active_tasks * expected_refresh_per_active_task,
        "apg_rho": init.get("rho"),
        "apg_alpha": init.get("alpha"),
        "apg_horizon_tasks": init.get("horizon_tasks"),
        "apg_refresh_mode": init.get("refresh_mode"),
        "apg_diag_event_records_not_route_steps": d.get("apg_n_batch_events"),
        "adapter_epochs_per_boundary": adapt_epochs,
        "backbone_batches_per_epoch": batches_per_epoch,
        "adapter_steps_per_boundary": adapter_steps_per_boundary,
        "adapter_boundaries": boundaries,
        "adapter_total_steps_nominal": boundaries * adapter_steps_per_boundary,
        "optimizer_reinitializations_nominal": boundaries,
        "gaussian_class_transport_ops": nc * k * (k - 1) // 2,
        "mean_transport_hops_per_class": (k - 1) / 2 if k else None,
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    cells10_on = load_cells(R / "r354_rapg" / "outputs" / "canonical_cells_full.json")
    cells10_ctrl = load_cells(R / "r351_stage0" / "outputs" / "canonical_cells_full.json")
    cells30_on = load_cells(R / "r354_rapg" / "outputs" / "canonical_cells_full_30ep.json")
    cells30_ctrl = load_cells(R / "r344_stage2" / "outputs" / "analysis" / "canonical_cells_full.json")
    diag = read_json(R / "r357_forensics" / "collected_diag.json")

    exposure = []
    stage = []
    matrices: dict[tuple[int, str, int], tuple[np.ndarray, np.ndarray]] = {}

    # 10ep: seed 0 only. 30ep: paired seeds 0,1,2.
    for protocol in ("P0", "P3"):
        c10 = pick(cells10_ctrl, role="control_qmc", protocol=protocol)
        b10 = pick(cells10_on, role="B0", protocol=protocol, flag="b0")
        m_ctrl = np.asarray(c10["matrix"], dtype=float)
        m_b0 = np.asarray(b10["matrix"], dtype=float)
        matrices[(10, protocol, 0)] = (m_ctrl, m_b0)
        stage.extend(stage_rows(m_ctrl, m_b0, protocol, 10, 0))

        dkey = f"R351_ctrl10_{protocol}_s0"
        if dkey not in diag:
            raise RuntimeError(f"Missing diagnostic record {dkey}")
        exposure.append(apg_exposure(dkey, diag[dkey]))

        for seed in (0, 1, 2):
            c30 = pick(cells30_ctrl, role="candidate", protocol=protocol, seed=seed)
            b30 = pick(cells30_on, role="B0", protocol=protocol, seed=seed)
            mc = np.asarray(c30["matrix"], dtype=float)
            mb = np.asarray(b30["matrix"], dtype=float)
            matrices[(30, protocol, seed)] = (mc, mb)
            stage.extend(stage_rows(mc, mb, protocol, 30, seed))

            dkey = f"R344_ctrl30_{protocol}_s{seed}"
            if dkey not in diag:
                raise RuntimeError(f"Missing diagnostic record {dkey}")
            exposure.append(apg_exposure(dkey, diag[dkey]))

    # Same-seed0 budget comparison and equal-old-class-count P0/P3 comparison.
    matched = []
    for budget in (10, 30):
        seeds = (0,) if budget == 10 else (0, 1, 2)
        for seed in seeds:
            p0 = next(r for r in stage if r["protocol"] == "P0" and
                      r["budget_ep"] == budget and r["seed"] == seed)
            # P0 task i+1 and P3 task 2i+1 have the same number of old classes.
            p0_rows = [r for r in stage if r["protocol"] == "P0" and
                       r["budget_ep"] == budget and r["seed"] == seed]
            p3_rows = [r for r in stage if r["protocol"] == "P3" and
                       r["budget_ep"] == budget and r["seed"] == seed]
            for i in range(1, len(p0_rows)):
                j = 2 * i
                if j >= len(p3_rows):
                    continue
                a, b = p0_rows[i], p3_rows[j]
                matched.append({
                    "budget_ep": budget,
                    "seed": seed,
                    "old_classes_before": a["old_classes_before"],
                    "P0_task_1based": a["task_1based"],
                    "P3_task_1based": b["task_1based"],
                    "P0_row_base_delta_pp": a["row_base_delta_pp"],
                    "P3_row_base_delta_pp": b["row_base_delta_pp"],
                    "P0_new_base_delta_pp": a["new_base_delta_pp"],
                    "P3_new_base_delta_pp": b["new_base_delta_pp"],
                    "P0_old_base_delta_pp": a["old_base_delta_pp"],
                    "P3_old_base_delta_pp": b["old_base_delta_pp"],
                })

    write_csv(OUT / "apg_transport_exposure.csv", exposure)
    write_csv(OUT / "stagewise_h6_minus_b0.csv", stage)
    write_csv(OUT / "matched_old_class_count.csv", matched)

    summary = {
        "scope": "offline_only_existing_committed_artifacts",
        "training_performed": False,
        "source_cells": {
            "10ep_CTRL": "research/r351_stage0/outputs/canonical_cells_full.json",
            "10ep_B0": "research/r354_rapg/outputs/canonical_cells_full.json",
            "30ep_CTRL": "research/r344_stage2/outputs/analysis/canonical_cells_full.json",
            "30ep_B0": "research/r354_rapg/outputs/canonical_cells_full_30ep.json",
            "telemetry": "research/r357_forensics/collected_diag.json",
        },
        "important_caveat": (
            "apg_n_batch_events is the number of emitted diagnostic records, "
            "not the number of routed training batches. Potential routed batches "
            "are derived from the observed start_task and per-task loader length; "
            "verify against raw APG JSONL route counters before causal claims."
        ),
        "exposure_rows": exposure,
        "stage_rows": len(stage),
        "matched_rows": len(matched),
    }
    (OUT / "r358_offline_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps({
        "exposure_rows": len(exposure),
        "stage_rows": len(stage),
        "matched_rows": len(matched),
        "outputs": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
