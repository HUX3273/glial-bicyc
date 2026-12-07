"""FSCCL-61 strict, fail-closed selectors.

Pure functions only: no filesystem, no environment, no training imports.  The
pipeline can call these on parsed result dictionaries, and the unit tests can
exercise every boundary without a GPU.

All thresholds are in percentage points (pp).  ``as_percent`` is the single
conversion entry point; callers must not pre-scale values.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Sequence, Tuple

SEEDS_10 = ("0", "1")
SEEDS_30 = ("0", "1", "2")


def _finite(x) -> bool:
    try:
        return math.isfinite(float(x))
    except Exception:
        return False


def as_percent(x) -> float:
    """Convert a metric to percentage points exactly once.

    Values with ``abs(x) <= 1.0`` are treated as fractions (0.345 -> 34.5).
    Larger values are already percentages (34.5 -> 34.5).  NaN/inf raise.
    """
    v = float(x)
    if not math.isfinite(v):
        raise ValueError(f"non-finite metric: {x!r}")
    return v * 100.0 if abs(v) <= 1.0 else v


def _task_vector(row: Dict, key: str, n: int = 10) -> List[float]:
    vals = row.get(key)
    if vals is None:
        raise ValueError(f"missing {key}")
    out = [as_percent(v) for v in vals]
    if len(out) != n:
        raise ValueError(f"{key} must have {n} tasks, got {len(out)}")
    return out


def _seed_final(row: Dict, seed: str, n: int = 10) -> List[float]:
    seeds = row.get("seeds") or {}
    if seed not in seeds:
        raise ValueError(f"missing seed {seed}")
    return _task_vector(seeds[seed], "final", n)


def _seed_task_end(row: Dict, seed: str, n: int = 10) -> List[float]:
    seeds = row.get("seeds") or {}
    if seed not in seeds:
        raise ValueError(f"missing seed {seed}")
    return _task_vector(seeds[seed], "task_end", n)


def _mean(xs: Sequence[float]) -> float:
    return float(sum(xs) / max(len(xs), 1))


def _basic_metrics_ok(candidate: Dict, base: Dict,
                      a_last_tol: float, a_inc_tol: float,
                      forget_tol: float) -> Tuple[bool, str]:
    for key in ("A_last", "A_inc", "Forget"):
        if not _finite(candidate.get(key)):
            return False, f"missing_or_nonfinite:{key}"
    if as_percent(candidate["A_last"]) < as_percent(base["A_last"]) - a_last_tol:
        return False, "A_last"
    if as_percent(candidate["A_inc"]) < as_percent(base["A_inc"]) - a_inc_tol:
        return False, "A_inc"
    if as_percent(candidate["Forget"]) > as_percent(base["Forget"]) + forget_tol:
        return False, "Forget"
    return True, "ok"


def check_10ep(candidate: Dict, base: Dict) -> Tuple[bool, Dict]:
    """Task-book 10ep gate.  Returns (pass, reason_dict)."""
    reason: Dict = {"arm": candidate.get("arm"), "pass": False, "checks": {}}
    try:
        ok, why = _basic_metrics_ok(candidate, base, 0.30, 0.30, 0.50)
        reason["checks"]["metrics"] = why
        if not ok:
            return False, reason

        if not candidate.get("runtime_identity_ok", False):
            reason["checks"]["runtime_identity"] = "failed"
            return False, reason

        if not candidate.get("mechanism_active", False):
            reason["checks"]["mechanism_active"] = "false"
            return False, reason

        # A real mechanism must differ from fixed-base in behaviour, not only
        # in action variance.  This is a behavioural distance supplied by the
        # controller (e.g. mean absolute action deviation from BASE_ACTION).
        beh = candidate.get("fixed_base_behavior_delta")
        if not _finite(beh) or float(beh) < 1e-6:
            reason["checks"]["fixed_base_behavior"] = "no_difference"
            return False, reason

        if candidate.get("functional_prediction_valid") is False:
            reason["checks"]["functional_prediction"] = "invalid"
            return False, reason

        cand_final = _task_vector(candidate, "mean_final")
        base_final = _task_vector(base, "mean_final")
        worst = min(c - b for c, b in zip(cand_final, base_final))
        reason["worst_task_gap_vs_H6"] = round(worst, 4)
        if worst < -1.0:
            reason["checks"]["per_task_final"] = "below_-1.0pp"
            return False, reason

        for s in SEEDS_10:
            cf = _seed_final(candidate, s)
            bf = _seed_final(base, s)
            gap = min(c - b for c, b in zip(cf, bf))
            if gap < -1.0:
                reason["checks"][f"seed_{s}_per_task"] = round(gap, 4)
                return False, reason

        reason["pass"] = True
        return True, reason
    except Exception as exc:  # schema errors are rejections, never promotions
        reason["checks"]["exception"] = f"{type(exc).__name__}:{exc}"
        return False, reason


def select_10ep(candidates: Iterable[Dict], base: Dict) -> Tuple[List[str], Dict]:
    """Strict 10ep selection.  Empty list is a valid result."""
    cand_list = list(candidates)
    keep: List[str] = []
    reasons: Dict = {}
    for c in cand_list:
        ok, why = check_10ep(c, base)
        arm = str(c.get("arm", ""))
        reasons[arm] = why
        if ok and arm:
            keep.append(arm)
    by_arm = {str(c.get("arm")): c for c in cand_list}
    # deterministic order by score, never by fallback
    keep.sort(key=lambda a: (
        as_percent(by_arm[a]["A_last"]),
        as_percent(by_arm[a]["A_inc"]),
    ), reverse=True)
    return keep, reasons


def check_30ep(candidate: Dict, base: Dict) -> Tuple[bool, Dict]:
    """Task-book 30ep strict Keep gate.  All conditions must hold."""
    reason: Dict = {"arm": candidate.get("arm"), "pass": False, "checks": {}}
    try:
        ok, why = _basic_metrics_ok(candidate, base, 0.15, 0.20, 0.20)
        reason["checks"]["metrics"] = why
        if not ok:
            return False, reason

        if not candidate.get("runtime_identity_ok", False):
            reason["checks"]["runtime_identity"] = "failed"
            return False, reason
        if not candidate.get("mechanism_active", False):
            reason["checks"]["mechanism_active"] = "false"
            return False, reason
        if candidate.get("state_conditioned") is not True:
            reason["checks"]["state_conditioned"] = "not_proven"
            return False, reason

        cand_final = _task_vector(candidate, "mean_final")
        base_final = _task_vector(base, "mean_final")
        worst = min(c - b for c, b in zip(cand_final, base_final))
        reason["worst_task_gap_vs_H6"] = round(worst, 4)
        if worst < -0.50:
            reason["checks"]["per_task_final"] = "below_-0.50pp"
            return False, reason

        # task-end acquisition, per task mean
        cand_te = [0.0] * 10
        base_te = [0.0] * 10
        for s in SEEDS_30:
            for i, v in enumerate(_seed_task_end(candidate, s)):
                cand_te[i] += v / 3.0
            for i, v in enumerate(_seed_task_end(base, s)):
                base_te[i] += v / 3.0
        worst_te = min(c - b for c, b in zip(cand_te, base_te))
        reason["worst_task_end_gap_vs_H6"] = round(worst_te, 4)
        if worst_te < -0.75:
            reason["checks"]["task_end"] = "below_-0.75pp"
            return False, reason

        # no single-seed support: at least two seeds must be non-negative
        # against the paired baseline on mean final.
        seed_deltas = []
        for s in SEEDS_30:
            cf = _seed_final(candidate, s)
            bf = _seed_final(base, s)
            seed_deltas.append(_mean([c - b for c, b in zip(cf, bf)]))
        reason["seed_deltas"] = [round(x, 4) for x in seed_deltas]
        if sum(1 for d in seed_deltas if d >= -0.05) < 2:
            reason["checks"]["single_seed_support"] = "only_one_seed"
            return False, reason

        # at least one of t2/t7/t5 improved by >= 0.20pp
        short = {2: cand_final[2] - base_final[2],
                 7: cand_final[7] - base_final[7],
                 5: cand_final[5] - base_final[5]}
        reason["short_task_gaps"] = {str(k): round(v, 4) for k, v in short.items()}
        if max(short.values()) < 0.20:
            reason["checks"]["short_task_improvement"] = "none"
            return False, reason

        reason["pass"] = True
        return True, reason
    except Exception as exc:
        reason["checks"]["exception"] = f"{type(exc).__name__}:{exc}"
        return False, reason


def select_30ep(candidates: Iterable[Dict], base: Dict) -> Tuple[List[str], Dict]:
    """Strict 30ep selection.  Empty list is a valid result."""
    cand_list = list(candidates)
    keep: List[str] = []
    reasons: Dict = {}
    for c in cand_list:
        ok, why = check_30ep(c, base)
        arm = str(c.get("arm", ""))
        reasons[arm] = why
        if ok and arm:
            keep.append(arm)
    by_arm = {str(c.get("arm")): c for c in cand_list}
    keep.sort(key=lambda a: as_percent(by_arm[a]["A_last"]), reverse=True)
    return keep, reasons


def check_200ep(candidate: Dict, official5: Dict) -> Tuple[bool, Dict]:
    """Formal acceptance: all 10 task means > Official5, and >=2/3 seeds win."""
    reason: Dict = {"arm": candidate.get("arm"), "pass": False, "tasks": {}}
    try:
        cand = _task_vector(candidate, "mean_final")
        off = _task_vector(official5, "mean_final")
        all_mean = True
        all_pairs = True
        for i in range(10):
            mean_ok = cand[i] > off[i]
            wins = 0
            for s in SEEDS_30:
                cf = _seed_final(candidate, s)
                of = _seed_final(official5, s)
                if cf[i] > of[i]:
                    wins += 1
            pair_ok = wins >= 2
            reason["tasks"][str(i)] = {
                "candidate_mean": round(cand[i], 3),
                "official_mean": round(off[i], 3),
                "mean_ok": bool(mean_ok),
                "paired_wins": int(wins),
                "paired_ok": bool(pair_ok),
            }
            all_mean = all_mean and mean_ok
            all_pairs = all_pairs and pair_ok
        reason["all_task_means"] = bool(all_mean)
        reason["all_paired_wins"] = bool(all_pairs)
        reason["pass"] = bool(all_mean and all_pairs)
        return bool(reason["pass"]), reason
    except Exception as exc:
        reason["exception"] = f"{type(exc).__name__}:{exc}"
        return False, reason


