"""Single source of truth for H6 autoresearch gate decisions, failure classes,
Pareto checkpoint selection and two-seed reporting.

Pure functions only (no process spawning, no network), so they can be unit
tested and reused by h6_verify.py, stage_validate.py, h6_guard.py and
lifecycle.py.  stage_config.json is the only place thresholds live.
"""
from __future__ import annotations

import hashlib
import json
import math
from statistics import mean, pstdev

PROTOCOLS = ("P0", "P3")
METRICS = ("A_last", "A_inc", "F_last")
DELTA_KEYS = ("d_A_last", "d_A_inc", "d_F_last")
SEEDS = (0, 1)  # only seeds that may ever exist; stage-specific subset comes from stage_config


def seed_policy_for_stage(stage, cfg=None):
    """Authoritative stage -> required seed list from stage_config.json."""
    cfg = get_cfg(cfg)
    try:
        seeds = [int(x) for x in cfg["stages"][stage]["seeds"]]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("stage_config missing seeds for stage %r: %r" % (stage, exc))
    return seeds


def validate_seed_policy(cfg=None):
    """Check the stage-dependent policy is unambiguous. Returns (ok, errors)."""
    cfg = get_cfg(cfg)
    want = {"10ep": [0], "30ep": [0], "200ep": [0, 1]}
    errs = []
    for st, expected in want.items():
        try:
            got = [int(x) for x in cfg["stages"][st]["seeds"]]
        except Exception as exc:  # noqa: BLE001
            errs.append("%s seeds missing: %r" % (st, exc))
            continue
        if got != expected:
            errs.append("%s seeds=%r expected=%r" % (st, got, expected))
    pol = cfg.get("stage_seed_policy") or {}
    if pol.get("seeds_by_stage") and {k: list(v) for k, v in pol["seeds_by_stage"].items()} != want:
        errs.append("stage_seed_policy.seeds_by_stage mismatch: %r" % (pol.get("seeds_by_stage"),))
    if 2 in (pol.get("prohibited_seeds") or []) or 2 not in (pol.get("prohibited_seeds") or [2]):
        pass
    for st in ("10ep", "30ep"):
        if 1 in (pol.get("seeds_by_stage") or {}).get(st, []):
            errs.append("%s illegally allows seed 1" % st)
    return (not errs), errs

# Failure / status vocabulary (Stage 2 of the reliability repair).
ALGORITHM_GATE_FAILED = "ALGORITHM_GATE_FAILED"
INFRA_RETRYING = "INFRA_RETRYING"
EXPERIMENT_INCOMPLETE = "EXPERIMENT_INCOMPLETE"
IDENTITY_INVALID = "IDENTITY_INVALID"
RESULT_INVALID = "RESULT_INVALID"
GUARD_FAILED = "GUARD_FAILED"
STAGE_PASSED = "STAGE_PASSED"
# Deterministic Python exception raised from candidate training code during a
# formal run (e.g. torch.linalg.LinAlgError in src/approach/...).  This is a
# CANDIDATE defect, not an infrastructure fault: retrying the same candidate
# cannot succeed, so the Controller fails the candidate immediately instead of
# burning retry budget / GPUs as INFRA_RETRYING.
CANDIDATE_RUNTIME_ERROR = "CANDIDATE_RUNTIME_ERROR"


def get_cfg(cfg=None):
    if cfg is not None:
        return cfg
    import h6_common as C  # local import avoids hard dependency in pure tests
    return C.CFG


def vector_from_result(result):
    """Six-dimensional signed improvement vector (all higher is better)."""
    vec = {}
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        md = po.get("mean_signed_deltas") or po.get("signed_deltas") or {}
        for d in DELTA_KEYS:
            if d in md and md[d] is not None:
                vec["%s.%s" % (proto, d)] = float(md[d])
    return vec


def _b0_reference(stage):
    """Frozen protocol/budget/seed-matched B0 task matrices (read-only)."""
    import json
    import pathlib as _pathlib
    path = _pathlib.Path(__file__).resolve().parent / "reference" / ("b0_%s.json" % stage)
    if not path.is_file():
        raise ValueError("no frozen B0 reference for stage %s" % stage)
    return json.loads(path.read_text(encoding="utf-8"))


def recompute_gate_vector(result, stage):
    """Close the full delta chain from raw matrices to the six Gate cells.

    Candidate metrics and B0 metrics are both recomputed from their task-level
    acc_tag matrices with the canonical evaluator.  Per-seed signed deltas and
    their seed mean are rebuilt here; stored deltas are only cross-checked by
    the caller and never used as the Gate's computation input.
    """
    import h6_common as C
    if bool(result.get("synthetic_fixture")):
        # CPU test fixtures use zero matrices and declared deltas; they never
        # enter production.  The matrix-chain check below applies to every real
        # verify artifact (which never sets this flag).
        return vector_from_result(result)
    ref = _b0_reference(stage)
    vec = {}
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        sums = {d: 0.0 for d in DELTA_KEYS}
        n = 0
        for ps in po.get("per_seed") or []:
            seed = str(ps.get("seed"))
            if seed not in (ref.get(proto) or {}):
                raise ValueError("%s seed %s missing from frozen B0 reference" % (proto, seed))
            cm = C.official_metrics(ps["matrix"], C.protocol_class_counts(proto))
            bm = C.official_metrics(ref[proto][seed]["matrix"], C.protocol_class_counts(proto))
            stored_bm = ps.get("b0_metrics") or {}
            bad = [m for m in METRICS if abs(float(bm[m]) - float(stored_bm.get(m, float("nan")))) > 2e-3]
            if bad:
                raise ValueError("%s s%s stored b0_metrics disagree with frozen matrix on %s" % (proto, seed, bad))
            sd = {
                "d_A_last": float(cm["A_last"]) - float(bm["A_last"]),
                "d_A_inc": float(cm["A_inc"]) - float(bm["A_inc"]),
                "d_F_last": float(bm["F_last"]) - float(cm["F_last"]),
            }
            stored_sd = ps.get("signed_deltas") or {}
            bad_sd = [d for d in DELTA_KEYS if abs(sd[d] - float(stored_sd.get(d, float("nan")))) > 2e-3]
            if bad_sd:
                raise ValueError("%s s%s stored signed_deltas disagree on %s" % (proto, seed, bad_sd))
            for d in DELTA_KEYS:
                sums[d] += sd[d]
            n += 1
        if n == 0:
            raise ValueError("%s has no per-seed cells" % proto)
        for d in DELTA_KEYS:
            vec["%s.%s" % (proto, d)] = sums[d] / float(n)
    if len(vec) != 6:
        raise ValueError("recomputed gate vector has %d cells" % len(vec))
    return vec


def positive_count(vec):
    return sum(1 for v in vec.values() if float(v) > 0.0)


V4_POLICIES = ("v4_dual_channel", "v4", "dual_channel_v4")
RESEARCH_ASSET_CLASSES = ("FINAL_ACCEPTED", "RESEARCH_ASSET_RETENTION",
                          "RESEARCH_ASSET_ACQUISITION", "REJECTED")


def tail_advantage(result, stage, cfg=None):
    """Compute Tail Advantage on the last 30% of tasks from raw accuracy matrices.

    TailD = mean(D_t), TailI = mean(I_t), TailR = mean(R_t), TailCoverage =
    fraction of tail tasks with D_t >= 0, where D_t is candidate final minus
    matched B0 final, I_t is candidate diagonal minus B0 diagonal, and
    R_t = D_t - I_t.  This is an evaluation-only grouping: it never enters
    training and never introduces task-ID/position parameters.
    """
    cfg = get_cfg(cfg)
    exp = cfg.get("v4_exploration") or {}
    frac = float(exp.get("tail_fraction", 0.3))
    synthetic = bool(result.get("synthetic_fixture"))
    ref = None if synthetic else _b0_reference(stage)
    out = {"definition": {
        "tail_fraction": frac,
        "D_t": "candidate final[t] - matched B0 final[t]",
        "I_t": "candidate diagonal[t] - matched B0 diagonal[t]",
        "R_t": "D_t - I_t (relative post-diagonal advantage; NOT recovery, NOT official F_last)",
        "TailCoverage": "fraction of tail tasks with D_t >= 0 (ties count)",
        "scope": "evaluation-only last-30% task grouping; no task-ID or position feature in training"},
        "tail_fraction": frac, "stage": stage, "protocols": {}}
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        k = int(cfg["protocols"][proto]["num_tasks"])
        tail_n = max(1, int(round(frac * k)))
        idx = list(range(k - tail_n, k))
        per_seed = {}
        for ps in po.get("per_seed") or []:
            seed = str(ps.get("seed"))
            cm = ps.get("matrix")
            if not isinstance(cm, list) or len(cm) != k:
                return None
            if synthetic:
                bm = ps.get("b0_matrix")
            else:
                bm = ((ref.get(proto) or {}).get(seed) or {}).get("matrix")
            if not isinstance(bm, list) or len(bm) != k:
                return None
            D = [float(cm[-1][t]) - float(bm[-1][t]) for t in idx]
            I = [float(cm[t][t]) - float(bm[t][t]) for t in idx]
            R = [(float(cm[-1][t]) - float(cm[t][t]))
                 - (float(bm[-1][t]) - float(bm[t][t])) for t in idx]
            per_seed[seed] = {
                "TailD": mean(D), "TailI": mean(I), "TailR": mean(R),
                "TailCoverage": sum(1 for x in D if x >= 0.0) / float(len(D)),
                "tail_coverage_count": sum(1 for x in D if x >= 0.0),
                "tail_tasks": idx, "D": D, "I": I, "R": R}
        if not per_seed:
            return None
        agg = {}
        for field in ("TailD", "TailI", "TailR", "TailCoverage"):
            agg[field] = mean(float(v[field]) for v in per_seed.values())
        out["protocols"][proto] = {"tail_n": tail_n, "tail_tasks": idx,
                                   "per_seed": per_seed, "mean": agg}
    return out


def overall_ir(result, stage, cfg=None):
    """Overall mean I (immediate acquisition gap) and R (relative retention) per protocol."""
    cfg = get_cfg(cfg)
    synthetic = bool(result.get("synthetic_fixture"))
    ref = None if synthetic else _b0_reference(stage)
    out = {}
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        k = int(cfg["protocols"][proto]["num_tasks"])
        per_seed = {}
        for ps in po.get("per_seed") or []:
            seed = str(ps.get("seed"))
            cm = ps.get("matrix")
            bm = ps.get("b0_matrix") if synthetic else ((ref.get(proto) or {}).get(seed) or {}).get("matrix")
            if not isinstance(cm, list) or len(cm) != k or not isinstance(bm, list) or len(bm) != k:
                return None
            I = [float(cm[t][t]) - float(bm[t][t]) for t in range(k)]
            R = [(float(cm[-1][t]) - float(cm[t][t]))
                 - (float(bm[-1][t]) - float(bm[t][t])) for t in range(k)]
            per_seed[seed] = {"mean_I": mean(I), "mean_R": mean(R)}
        if not per_seed:
            return None
        out[proto] = {"per_seed": per_seed,
                      "mean_I": mean(v["mean_I"] for v in per_seed.values()),
                      "mean_R": mean(v["mean_R"] for v in per_seed.values())}
    return out


def research_asset_classification(result, gate_out, stage, cfg=None):
    """Classify a 200ep result into FINAL_ACCEPTED / RESEARCH_ASSET_* / REJECTED.

    This classification never overrides the formal acceptance verdict: a
    research asset is a preserved mechanism base, not a passing candidate.
    """
    cfg = get_cfg(cfg)
    asset = cfg.get("research_asset") or {}
    min_r = float(asset.get("min_mean_R_pp", 1.0))
    min_i = float(asset.get("min_mean_I_pp", 1.0))
    base = {"verdict": gate_out.get("verdict"), "thresholds": {"min_mean_R_pp": min_r,
                                                               "min_mean_I_pp": min_i},
            "per_protocol": {}, "class": "REJECTED", "reasons": []}
    if gate_out.get("verdict") == STAGE_PASSED:
        base["class"] = "FINAL_ACCEPTED"
        base["reasons"].append("formal 200ep acceptance gate passed")
        return base
    if stage != "200ep":
        return base
    ir = overall_ir(result, stage, cfg)
    if not ir:
        base["reasons"].append("I/R not computable from raw matrices")
        return base
    base["per_protocol"] = {p: {"mean_I": round(ir[p]["mean_I"], 4),
                                "mean_R": round(ir[p]["mean_R"], 4)} for p in PROTOCOLS}
    retention = all(ir[p]["mean_R"] >= min_r for p in PROTOCOLS) and any(
        ir[p]["mean_I"] < 0.0 for p in PROTOCOLS)
    acquisition = all(ir[p]["mean_I"] >= min_i for p in PROTOCOLS) and any(
        ir[p]["mean_R"] <= 0.0 for p in PROTOCOLS)
    if retention:
        base["class"] = "RESEARCH_ASSET_RETENTION"
        base["reasons"].append("both protocols have mean_R >= %.2f pp with an immediate-acquisition deficit" % min_r)
    elif acquisition:
        base["class"] = "RESEARCH_ASSET_ACQUISITION"
        base["reasons"].append("both protocols have mean_I >= %.2f pp with a relative-retention deficit" % min_i)
    else:
        base["reasons"].append("no cross-protocol retention or acquisition asset signature")
    return base


def promotion_priority(result, gate_out, stage, cfg=None):
    """GPU-budget priority signal (diagnostic only; never overrides the Gate)."""
    tail = tail_advantage(result, stage, cfg)
    if not tail:
        return {"rank_tier": 4, "reason": "tail advantage unavailable"}
    ok_d = all(tail["protocols"][p]["mean"]["TailD"] > 0 for p in PROTOCOLS)
    ok_i = all(tail["protocols"][p]["mean"]["TailI"] > 0 for p in PROTOCOLS)
    cov = mean(tail["protocols"][p]["mean"]["TailCoverage"] for p in PROTOCOLS)
    if ok_d and ok_i and cov >= 2.0 / 3.0:
        tier, reason = 1, "both protocols TailD>0 and TailI>0 with TailCoverage>=2/3"
    elif (gate_out.get("research_asset") or {}).get("class") == "RESEARCH_ASSET_RETENTION":
        tier, reason = 2, "retention asset with acquisition deficit"
    elif gate_out.get("verdict") == STAGE_PASSED and gate_out.get("metrics_positive", 0) < 6:
        tier, reason = 3, "exploratory Channel B pass with partial aggregate metrics"
    elif ok_d:
        tier, reason = 4, "tail terminal advantage without consistent acquisition signal"
    else:
        tier, reason = 5, "no consistent cross-protocol tail advantage"
    return {"rank_tier": tier, "reason": reason,
            "tail_coverage_mean": round(cov, 4), "tail_d_positive_both": ok_d,
            "tail_i_positive_both": ok_i}


import hashlib as _hl_unused


def gate_policy_spec(stage, cfg=None, policy=None):
    """Canonical machine-readable Gate policy specification for ``stage``.

    This object is the formal engineering contract (not prose).  Its canonical
    SHA256 is recorded on every Gate decision.
    """
    cfg = get_cfg(cfg)
    policy = str(policy or cfg.get("gate_policy_version") or "v3_strict")
    seeds = [int(x) for x in (cfg["stages"][stage]["seeds"] if policy != "legacy_v1" else [0, 1])]
    cov_req = ((cfg["gates"][stage].get("coverage_required") or cfg.get("coverage_required"))
               if policy == "v3_strict" else (cfg["gates"][stage].get("coverage_required") or cfg.get("coverage_required")))
    protos = {}
    for proto in PROTOCOLS:
        num = int(cfg["protocols"][proto]["num_tasks"])
        need = int((cov_req or {}).get(proto, 8 if proto == "P0" else 16))
        protos[proto] = {"num_tasks": num, "coverage_min_count": need,
                         "coverage_min_ratio": round(need / float(num), 6)}
    multi = len(seeds) > 1
    if policy in V4_POLICIES:
        exp = cfg.get("v4_exploration") or {}
        asset = cfg.get("research_asset") or {}
        tail_frac = float(exp.get("tail_fraction", 0.3))
        tail_counts = {proto: max(1, int(round(tail_frac * int(cfg["protocols"][proto]["num_tasks"]))))
                       for proto in PROTOCOLS}
        agg = {
            "metric_computation": "official_metrics(per_seed_candidate_matrix) computed independently per seed, and official_metrics(per_seed_frozen_b0_matrix) per seed; never official_metrics(mean_of_matrices)",
            "six_delta_formula": ("mean_over_seeds(per_seed_signed_delta)" if multi
                                  else "per_seed0_signed_delta"),
            "channel_A": {
                "kind": "formal_performance_promotion",
                "six_delta_threshold": "strictly_greater_than_zero (6/6 cells must pass)",
                "coverage_scope": "EVERY seed individually on EACH protocol independently" if multi else "seed0 on each protocol independently",
                "coverage_min": protos,
                "applies_to": ["10ep", "30ep", "200ep"],
            },
            "channel_B": {
                "kind": "tail_exploration_promotion",
                "applies_to": ["10ep", "30ep"],
                "never_applies_to": ["200ep"],
                "tail_definition": "last %.0f%% of tasks (P0 %d, P3 %d); evaluation-only, never a training feature"
                                   % (100 * tail_frac, tail_counts["P0"], tail_counts["P3"]),
                "tail_metrics": ["TailD", "TailI", "TailR", "TailCoverage"],
                "tail_coverage_min_fraction": float(exp.get("tail_coverage_min_fraction", 2.0 / 3.0)),
                "forget_noninferiority_gain_pp": float(exp.get("forget_noninferiority_gain_pp", -1.5)),
                "catastrophic_min": exp.get("catastrophic_min", {}),
                "coverage_floor": exp.get("coverage_floor", {}),
                "10ep_requirements": "P0/P3 TailD>0 and TailCoverage>=2/3, no catastrophic degradation, full task I/R/D preserved",
                "30ep_requirements": "P0/P3 A_last>0 and A_inc>0, TailD>0, TailI>0, TailCoverage>=2/3, d_F_last>=-epsilon_F, no catastrophic degradation, identity/integrity OK",
            },
            "research_assets": {
                "applies_to": "200ep failed formal gate only (never overrides acceptance)",
                "classes": list(RESEARCH_ASSET_CLASSES),
                "min_mean_R_pp": float(asset.get("min_mean_R_pp", 1.0)),
                "min_mean_I_pp": float(asset.get("min_mean_I_pp", 1.0)),
            },
        }
        ties = {"six_deltas": "tie (==0) fails", "coverage": "tie (==B0 task accuracy) counts toward coverage",
                "tail_d": "strictly > 0", "tail_i": "strictly > 0", "tail_coverage": "tie (D_t==0) counts"}
        ok_rule = ("10ep/30ep: Channel A formal (all six mean deltas >0 and 80% per-seed coverage) OR "
                   "Channel B tail exploration (stage-specific TailD/TailI/TailCoverage + non-catastrophic guard); "
                   "200ep: Channel A formal acceptance ONLY, plus research-asset classification on failure")
    elif policy == "v3_strict":
        agg = {
            "metric_computation": "official_metrics(per_seed_candidate_matrix) computed independently per seed, and official_metrics(per_seed_frozen_b0_matrix) per seed; never official_metrics(mean_of_matrices)",
            "per_seed_signed_delta": {
                "d_A_last": "A_last_cand(seed) - A_last_B0(seed)",
                "d_A_inc": "A_inc_cand(seed) - A_inc_B0(seed)",
                "d_F_last": "F_last_B0(seed) - F_last_cand(seed) (positive means less forgetting)",
            },
            "six_delta_formula": ("mean_over_seeds(per_seed_signed_delta)" if multi
                                  else "per_seed0_signed_delta"),
            "six_delta_threshold": "strictly_greater_than_zero (6/6 cells must pass; no cross-cell compensation)",
            "per_seed_delta_must_be_positive_individually": False,
            "aggregate_example": "allowed: seed0 d_A_last>0 and seed1 d_A_last<0 as long as mean>0 (and coverage passes per seed)",
            "coverage_formula": "count(matrix[-1][i] >= B0_matrix[-1][i]) from raw final-task row vs frozen matched-seed B0 row",
            "coverage_scope": "EVERY seed individually on EACH protocol independently" if multi else "seed0 on each protocol independently",
            "coverage_min": protos,
        }
        ties = {"six_deltas": "tie (==0) fails", "coverage": "tie (==B0 task accuracy) counts toward coverage"}
        ok_rule = ("integrity ok AND all 6 mean-of-per-seed signed deltas > 0 AND every seed's P0 coverage >= 8/10 AND every seed's P3 coverage >= 16/20")
    else:
        agg = {"legacy_policy": policy}
        ties = {}
        ok_rule = "legacy policy rule (non-v3_strict)"
    spec = {
        "schema_version": 1,
        "policy_version": policy,
        "stage": stage,
        "seeds_required": seeds,
        "protocols": list(PROTOCOLS),
        "aggregation": agg,
        "ties": ties,
        "pass_condition": ok_rule,
    }
    spec["spec_sha256"] = hashlib.sha256(
        json.dumps({k: v for k, v in spec.items() if k != "spec_sha256"}, sort_keys=True,
                   separators=(",", ":")).encode("utf-8")).hexdigest()
    return spec


def evaluate_gate(stage, result, cfg=None, policy=None, recompute_canonical=True):
    """Classify one completed measurement artifact.

    policy=None resolves to cfg["gate_policy_version"] (currently "v3_strict":
    all six signed deltas strictly > 0 AND terminal coverage >= 80% on P0/P3,
    per-seed coverage for multi-seed stages; ties fail). "v2" and "legacy_v1"
    are retained only to re-judge historical artifacts.

    Returns a dict with keys:
      verdict: STAGE_PASSED | ALGORITHM_GATE_FAILED | IDENTITY_INVALID |
               RESULT_INVALID | EXPERIMENT_INCOMPLETE
      reasons: list[str]
      vector: 6-dim dict (may be empty when invalid)
      metrics_positive: int
      coverage: {proto: fraction}
      gate_rule: str
    """
    cfg = get_cfg(cfg)
    if policy is None:
        policy = str(cfg.get("gate_policy_version") or "v2")
    try:
        _spec = gate_policy_spec(stage, cfg, policy)
    except Exception:
        _spec = None
    out = {"verdict": EXPERIMENT_INCOMPLETE, "reasons": [], "vector": {},
           "metrics_positive": 0, "coverage": {}, "checked_stage": stage,
           "policy": policy, "gate_policy_spec": _spec,
           "gate_policy_spec_sha256": (_spec or {}).get("spec_sha256")}
    if not isinstance(result, dict) or not result:
        out["reasons"].append("missing result artifact")
        return out
    if not result.get("ok"):
        fc = result.get("failure_class") or INFRA_RETRYING
        out["verdict"] = fc
        out["reasons"].append("result ok=false failure_class=%s %s" % (fc, result.get("error", "")))
        return out
    if result.get("stage") != stage:
        out["verdict"] = RESULT_INVALID
        out["reasons"].append("stage mismatch: artifact=%r expected=%r" % (result.get("stage"), stage))
        return out
    if result.get("variant") != cfg["candidate_variant"]:
        out["verdict"] = IDENTITY_INVALID
        out["reasons"].append("variant mismatch: %r != %r" % (result.get("variant"), cfg["candidate_variant"]))
        return out
    seeds = [int(s) for s in (result.get("seeds") or [])]
    expected_seeds = [0, 1] if policy == "legacy_v1" else seed_policy_for_stage(stage, cfg)
    prohibited_cfg = set(int(x) for x in (cfg.get("stage_seed_policy") or {}).get("prohibited_seeds", [2, 3]))
    if any(s not in SEEDS or s in prohibited_cfg for s in seeds):
        out["verdict"] = IDENTITY_INVALID
        out["reasons"].append("seed policy violated: prohibited seed in %r" % (seeds,))
        return out
    if any(s not in expected_seeds for s in seeds):
        out["verdict"] = IDENTITY_INVALID
        out["reasons"].append("seed policy violated for stage %s: got %r, allowed %r" % (stage, seeds, expected_seeds))
        return out
    if seeds != expected_seeds:
        out["verdict"] = EXPERIMENT_INCOMPLETE
        out["reasons"].append("incomplete seed set: %r (stage %s requires %r)" % (seeds, stage, expected_seeds))
        return out
    protocols = result.get("protocols") or {}
    if sorted(protocols.keys()) != sorted(PROTOCOLS):
        out["verdict"] = EXPERIMENT_INCOMPLETE
        out["reasons"].append("protocol set %r != %r" % (sorted(protocols.keys()), list(PROTOCOLS)))
        return out
    # Structure / identity / numerical validity of every per-seed cell.
    for proto in PROTOCOLS:
        po = protocols.get(proto) or {}
        per = po.get("per_seed") or []
        got_seeds = sorted(int(x.get("seed")) for x in per if isinstance(x.get("seed"), int))
        if got_seeds != expected_seeds:
            out["verdict"] = EXPERIMENT_INCOMPLETE
            out["reasons"].append("%s per-seed entries %r != %r" % (proto, got_seeds, expected_seeds))
            return out
        k = int(cfg["protocols"][proto]["num_tasks"])
        for ps in per:
            seed = ps.get("seed")
            matrix = ps.get("matrix")
            if not isinstance(matrix, list) or len(matrix) != k or any(not isinstance(r, list) or len(r) != k for r in matrix):
                out["verdict"] = RESULT_INVALID
                out["reasons"].append("%s s%s matrix missing or wrong shape" % (proto, seed))
                return out
            if not all(math.isfinite(float(v)) for r in matrix for v in r):
                out["verdict"] = RESULT_INVALID
                out["reasons"].append("%s s%s non-finite matrix entries" % (proto, seed))
                return out
            ident = ps.get("identity_audit_subset") or {}
            if ident.get("frozen_base_hash") != cfg["frozen_base_hash"]:
                out["verdict"] = IDENTITY_INVALID
                out["reasons"].append("%s s%s frozen_base_hash mismatch" % (proto, seed))
                return out
            cand_keys = ident.get("candidate_keys") or {}
            if cand_keys.get("GLIA_H6_VARIANT") != result.get("variant"):
                out["verdict"] = IDENTITY_INVALID
                out["reasons"].append("%s s%s variant key %r" % (proto, seed, cand_keys.get("GLIA_H6_VARIANT")))
                return out
            if recompute_canonical:
                try:
                    import h6_common as C
                    canon = C.official_metrics(matrix, C.protocol_class_counts(proto))
                except Exception as exc:  # noqa: BLE001
                    out["verdict"] = RESULT_INVALID
                    out["reasons"].append("%s s%s canonical compute failed: %r" % (proto, seed, exc))
                    return out
                stored = ps.get("candidate_metrics") or {}
                bad = [m for m in METRICS if abs(float(canon[m]) - float(stored.get(m, float("nan")))) > 2e-3]
                if bad:
                    out["verdict"] = RESULT_INVALID
                    out["reasons"].append("%s s%s canonical metrics disagree on %s" % (proto, seed, bad))
                    return out

    vec_stored = vector_from_result(result)
    if len(vec_stored) != 6:
        out["verdict"] = EXPERIMENT_INCOMPLETE
        out["reasons"].append("incomplete 6-dim metric vector: %s" % sorted(vec_stored.keys()))
        return out
    try:
        vec = recompute_gate_vector(result, stage)
    except Exception as exc:  # noqa: BLE001
        out["verdict"] = RESULT_INVALID
        out["reasons"].append("gate delta chain failed: %s" % str(exc)[:400])
        return out
    mismatch = [k for k in sorted(vec) if abs(vec[k] - float(vec_stored.get(k, float("nan")))) > 2e-3]
    if mismatch:
        out["verdict"] = RESULT_INVALID
        out["reasons"].append("stored mean_signed_deltas disagree with recomputed matrix chain on %s" % mismatch)
        return out
    out["vector"] = vec
    out["metrics_positive"] = positive_count(vec)
    coverage = {}
    for proto in PROTOCOLS:
        po = protocols[proto]
        k = int(cfg["protocols"][proto]["num_tasks"])
        coverage[proto] = float(po.get("terminal_coverage_count", 0)) / float(k)
    out["coverage"] = coverage

    if policy == "legacy_v1":
        # Pre-repair boundary: strict all-three-metrics (>0) + >=70% terminal
        # coverage on both protocols, recomputed directly from the metrics so a
        # legacy candidate is never judged by the v2 flag.  Retained only for
        # candidates that started under the pre-repair mandate (C004).
        bad = [k for k in sorted(vec) if not (vec[k] > 0.0)]
        for proto in PROTOCOLS:
            if coverage[proto] < 0.7:
                bad.append("coverage %s=%.2f < 0.70" % (proto, coverage[proto]))
        ok = not bad
        out["verdict"] = STAGE_PASSED if ok else ALGORITHM_GATE_FAILED
        out["gate_rule"] = "legacy_v1 strict: all six 2-seed-mean deltas > 0 and terminal coverage >=70% on P0 and P3"
        out["reasons"].extend(bad or ["legacy strict gate satisfied"])
        return out

    if policy in ("v3_strict", "strict_v3", "strict_v2") or policy in V4_POLICIES:
        # Formal strict gate (protocol section 6, effective 2026-12-23):
        #   * ALL six P0/P3 signed deltas must be strictly > 0 on the stage's
        #     canonical evidence (seed0 for 10ep/30ep, two-seed mean for 200ep).
        #   * terminal task coverage >= 80% on BOTH protocols (P0 >= 8/10,
        #     P3 >= 16/20), defined per section 6.4 as the fraction of tasks
        #     whose candidate final-stage task accuracy is NOT LOWER than the
        #     matched B0 final-stage task accuracy (>=, ties count here; the
        #     six metric deltas above are strict > 0).
        #   * for multi-seed stages (200ep) EVERY seed individually must reach
        #     the coverage threshold.
        # Ties fail; no cross-metric / cross-protocol compensation. Coverage is
        # recomputed from the raw final-stage task rows against the frozen
        # matched B0 reference (never inferred from aggregate metrics).
        gate = cfg["gates"][stage]
        reasons = []
        for k in sorted(vec):
            if not (vec[k] > 0.0):
                reasons.append("%s not > 0 (%.4f)" % (k, vec[k]))
        cov_req = gate.get("coverage_required") or cfg.get("coverage_required") or {"P0": 8, "P3": 16}
        scope = str(gate.get("coverage_scope") or ("each_seed_terminal" if len(expected_seeds) > 1 else "seed0_terminal"))
        synthetic = bool(result.get("synthetic_fixture"))
        ref = None
        if not synthetic:
            try:
                ref = _b0_reference(stage)
            except Exception as exc:  # noqa: BLE001
                out["verdict"] = RESULT_INVALID
                out["reasons"].append("frozen B0 reference unavailable for %s: %r" % (stage, exc))
                return out
        coverage_counts = {}
        for proto in PROTOCOLS:
            po = protocols[proto]
            num = int(cfg["protocols"][proto]["num_tasks"])
            need = int(cov_req[proto])
            per = po.get("per_seed") or []
            counts = []
            for ps in per:
                seed = ps.get("seed")
                if synthetic:
                    cnt = ps.get("terminal_coverage_count")
                    if cnt is None:
                        cnt = ps.get("coverage_count")
                    cnt = int(cnt) if cnt is not None else -1
                else:
                    if str(seed) not in (ref.get(proto) or {}):
                        out["verdict"] = RESULT_INVALID
                        out["reasons"].append("frozen B0 reference missing %s seed %s" % (proto, seed))
                        return out
                    matrix = ps.get("matrix") or []
                    b0_matrix = (ref[proto][str(seed)] or {}).get("matrix") or []
                    if (not matrix or not b0_matrix or len(matrix[-1]) != num
                            or len(b0_matrix[-1]) != num):
                        out["verdict"] = RESULT_INVALID
                        out["reasons"].append("%s s%s final-stage task row incomplete" % (proto, seed))
                        return out
                    cand_row = [float(x) for x in matrix[-1]]
                    b0_row = [float(x) for x in b0_matrix[-1]]
                    cnt = sum(1 for i in range(num) if cand_row[i] >= b0_row[i])
                    stored = ps.get("terminal_coverage_count")
                    if stored is None:
                        stored = ps.get("coverage_count")
                    if stored is not None and int(stored) != cnt:
                        out["verdict"] = RESULT_INVALID
                        out["reasons"].append(
                            "coverage %s s%s stored %s != recomputed %d/%d from terminal task accuracies"
                            % (proto, seed, stored, cnt, num))
                        return out
                counts.append(cnt)
                if cnt < need:
                    reasons.append("coverage %s seed%s %d/%d < %d/%d (80%%)" % (
                        proto, seed, cnt, num, need, num))
            # single-seed stages: the protocol-level stored count (if present)
            # must agree with the seed0 recomputation.
            if scope != "each_seed_terminal" and len(per) == 1:
                po_cnt = po.get("terminal_coverage_count")
                if po_cnt is not None and int(po_cnt) != counts[0]:
                    out["verdict"] = RESULT_INVALID
                    out["reasons"].append("coverage %s stored protocol count %s != recomputed %d" % (
                        proto, po_cnt, counts[0]))
                    return out
            coverage_counts[proto] = counts
        out["coverage_counts"] = coverage_counts
        strict_reasons = list(reasons)
        if policy in V4_POLICIES:
            tail = tail_advantage(result, stage, cfg)
            out["tail_advantage"] = tail
            out["channel"] = "A_formal_performance" if not strict_reasons else None
            out["strict_reasons"] = strict_reasons
            if strict_reasons and stage in ("10ep", "30ep"):
                exp = cfg.get("v4_exploration") or {}
                cov_min = float(exp.get("tail_coverage_min_fraction", 2.0 / 3.0))
                eps_f = float(exp.get("forget_noninferiority_gain_pp", -1.5))
                cat = exp.get("catastrophic_min") or {}
                floor = exp.get("coverage_floor") or {}
                b_reasons = []
                if tail:
                    for proto in PROTOCOLS:
                        agg = tail["protocols"][proto]["mean"]
                        if not (agg["TailD"] > 0.0):
                            b_reasons.append("channel B %s TailD %.4f <= 0" % (proto, agg["TailD"]))
                        if agg["TailCoverage"] < cov_min:
                            b_reasons.append("channel B %s TailCoverage %.3f < %.3f" % (
                                proto, agg["TailCoverage"], cov_min))
                        if stage == "30ep":
                            if not (agg["TailI"] > 0.0):
                                b_reasons.append("channel B %s TailI %.4f <= 0" % (proto, agg["TailI"]))
                            for m in ("d_A_last", "d_A_inc"):
                                if not (vec["%s.%s" % (proto, m)] > 0.0):
                                    b_reasons.append("channel B %s.%s %.4f <= 0" % (proto, m, vec["%s.%s" % (proto, m)]))
                            if vec["%s.d_F_last" % proto] < eps_f:
                                b_reasons.append("channel B %s.d_F_last %.4f < non-inferiority %.4f" % (
                                    proto, vec["%s.d_F_last" % proto], eps_f))
                else:
                    b_reasons.append("channel B tail advantage not computable from raw matrices")
                for k in sorted(vec):
                    limit = cat.get(k)
                    if limit is not None and vec[k] < float(limit):
                        b_reasons.append("channel B catastrophic %s %.4f < %.4f" % (k, vec[k], float(limit)))
                for proto in PROTOCOLS:
                    need = floor.get(proto)
                    cnt = (coverage_counts.get(proto) or [-1])[0]
                    if need is not None and cnt < int(need):
                        b_reasons.append("channel B coverage floor %s s0 %d/%d < %d" % (
                            proto, cnt, int(cfg["protocols"][proto]["num_tasks"]), int(need)))
                if not b_reasons:
                    out["channel"] = "B_tail_exploration"
                    out["verdict"] = STAGE_PASSED
                    out["gate_rule"] = cfg["stages"][stage]["rule"]
                    out["reasons"] = ["Channel B tail exploration pass (formal Channel A unmet: %s)"
                                      % "; ".join(strict_reasons)]
                    out["promotion_priority"] = promotion_priority(result, out, stage, cfg)
                    return out
                out["channel_b_reasons"] = b_reasons
            if stage == "200ep":
                out["verdict"] = STAGE_PASSED if not strict_reasons else ALGORITHM_GATE_FAILED
                out["channel"] = "A_formal_performance_passed" if not strict_reasons else "A_formal_performance_failed"
                out["research_asset"] = research_asset_classification(result, out, stage, cfg)
                out["promotion_priority"] = promotion_priority(result, out, stage, cfg)
        ok = not reasons
        out["verdict"] = STAGE_PASSED if ok else ALGORITHM_GATE_FAILED
        out["gate_rule"] = cfg["stages"][stage]["rule"]
        out["reasons"].extend(reasons or [
            "strict gate satisfied: all six signed deltas > 0 and terminal coverage >= 80% on P0 and P3"])
        return out

    # Historical v2 re-judge path: uses the frozen v2 snapshot (gates_v2);
    # the active gates block is the v3_strict definition.
    gate = (cfg.get("gates_v2") or {}).get(stage) or cfg["gates"][stage]
    reasons = []
    if gate.get("require_all_metrics_positive"):
        for k in sorted(vec):
            if not (vec[k] > 0.0):
                reasons.append("%s not > 0 (%.4f)" % (k, vec[k]))
        ok = not reasons
        out["verdict"] = STAGE_PASSED if ok else ALGORITHM_GATE_FAILED
        out["gate_rule"] = cfg["stages"][stage]["rule"]
        out["reasons"].extend(reasons or ["all six mean deltas > 0"])
        return out

    cat = gate["catastrophic"]
    for proto in PROTOCOLS:
        for d in DELTA_KEYS:
            v = vec["%s.%s" % (proto, d)]
            limit = {"d_A_last": cat["d_A_last_min"], "d_A_inc": cat["d_A_inc_min"],
                     "d_F_last": cat["d_F_last_min"]}[d]
            if v < float(limit):
                reasons.append("catastrophic %s.%s=%.3f < %.3f" % (proto, d, v, float(limit)))
        if coverage[proto] < float(cat["min_coverage_fraction"]):
            reasons.append("catastrophic coverage %s=%.2f < %.2f" % (
                proto, coverage[proto], float(cat["min_coverage_fraction"])))
    pos = gate["positive_signal"]
    if out["metrics_positive"] < int(pos.get("min_metrics_positive", 1)):
        reasons.append("only %d/6 positive mean deltas (need >= %d)" % (
            out["metrics_positive"], int(pos.get("min_metrics_positive", 1))))
    min_cov = pos.get("min_coverage_fraction")
    if min_cov is not None:
        for proto in PROTOCOLS:
            if coverage[proto] < float(min_cov):
                reasons.append("%s coverage %.2f < %.2f" % (proto, coverage[proto], float(min_cov)))
    ok = not reasons
    out["verdict"] = STAGE_PASSED if ok else ALGORITHM_GATE_FAILED
    out["gate_rule"] = cfg["stages"][stage]["rule"]
    out["reasons"].extend(reasons or ["integrity OK, not catastrophic, sufficient positive signal"])
    return out


def classify_measurement_failure(rc, result_obj, error_text=""):
    """Map a failed/incomplete measurement run to a Stage-2 failure class."""
    err = (error_text or "").lower()
    if isinstance(result_obj, dict) and result_obj.get("failure_class") in (
            INFRA_RETRYING, EXPERIMENT_INCOMPLETE, IDENTITY_INVALID, RESULT_INVALID,
            CANDIDATE_RUNTIME_ERROR):
        return result_obj["failure_class"]
    # Candidate runtime crash must win over generic infra markers: the training
    # log of a crashed cell can contain incidental words like "timeout".
    if rc != 0 and ("candidate_runtime_error" in err or "candidate runtime error" in err):
        return CANDIDATE_RUNTIME_ERROR
    infra_markers = ("ssh", "connection", "timed out", "timeout", "network", "gpu-wait",
                     "temporarily", "connection refused", "no route", "reset by peer",
                     "broken pipe", "remote command failed")
    if rc != 0 and any(m in err for m in infra_markers):
        return INFRA_RETRYING
    if rc == 0 and result_obj is None:
        return EXPERIMENT_INCOMPLETE
    if isinstance(result_obj, dict) and not result_obj.get("ok"):
        return result_obj.get("failure_class") or EXPERIMENT_INCOMPLETE
    if rc != 0:
        return EXPERIMENT_INCOMPLETE
    return INFRA_RETRYING


def dominates(a_vec, b_vec):
    keys = set(a_vec) | set(b_vec)
    return all(float(a_vec.get(k, -1e9)) >= float(b_vec.get(k, -1e9)) for k in keys) and any(
        float(a_vec.get(k, -1e9)) > float(b_vec.get(k, -1e9)) for k in keys)


def update_pareto_archive(archive, entry):
    """Insert a vector entry into the non-dominated archive.

    entry = {"candidate_id", "sha", "source", "vector": {6 keys}, "coverage", ...}
    Returns (new_archive, changed_bool).  Entries with identical sha+vector are
    skipped; dominated entries are removed only when the new entry dominates
    them, so the archive never grows with dominated points.
    """
    vec = entry.get("vector") or {}
    if len(vec) != 6:
        raise ValueError("Pareto entry needs a 6-dim vector")
    for old in archive:
        if old.get("sha") == entry.get("sha") and old.get("vector") == vec:
            return archive, False
    if any(dominates(old["vector"], vec) for old in archive):
        return archive, False
    kept = [old for old in archive if not dominates(vec, old["vector"])]
    kept.append(entry)
    kept.sort(key=lambda e: (e.get("candidate_id", ""), str(e.get("sha", ""))[:12]))
    return kept, True


def select_parent(archive, foundation_entry, cfg=None):
    """Choose the development parent from the Pareto archive.

    Never uses search_score alone.  Requires all six protocol-metric deltas
    >= -max_protocol_regression_pp and at least
    checkpoint_policy.min_positive_metrics_for_parent positive cells.
    """
    cfg = get_cfg(cfg)
    pol = cfg["checkpoint_policy"]
    tol = float(pol["max_protocol_regression_pp"])
    min_pos = int(pol["min_positive_metrics_for_parent"])
    eligible = []
    for e in archive:
        vec = e.get("vector") or {}
        if len(vec) != 6:
            continue
        if min(float(v) for v in vec.values()) < -tol:
            continue
        if positive_count(vec) < min_pos:
            continue
        eligible.append(e)
    if not eligible:
        return foundation_entry
    eligible.sort(key=lambda e: (
        min(float(v) for v in e["vector"].values()),
        mean(float(v) for v in e["vector"].values()),
        positive_count(e["vector"]),
        e.get("candidate_id", ""),
    ), reverse=True)
    return eligible[0]


def per_seed_report_rows(result):
    rows = []
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        for ps in po.get("per_seed") or []:
            b0 = ps.get("b0_metrics") or {}
            cm = ps.get("candidate_metrics") or {}
            sd = ps.get("signed_deltas") or {}
            rows.append((proto, int(ps.get("seed")), b0, cm, sd,
                         int(ps.get("terminal_coverage_count", 0)), ps.get("matrix")))
    return rows


def format_stage_report(title, result, meta=None):
    """Human-readable stage report with stage-appropriate seed-evidence caveat."""
    meta = meta or {}
    lines = ["# %s" % title, ""]
    lines.append("- stage: `%s`  variant: `%s`  seeds: `%s`" % (
        result.get("stage"), result.get("variant"), result.get("seeds")))
    lines.append("- code SHA: `%s`  branch: `%s`" % (
        meta.get("sha") or result.get("head") or result.get("candidate_sha"),
        result.get("branch", meta.get("branch", ""))))
    lines.append("- manifest sha256: `%s`" % (result.get("manifest_sha256") or meta.get("manifest_sha256")))
    lines.append("- config sha256: `%s`  result sha256: `%s`" % (
        meta.get("config_sha256", "n/a"), meta.get("result_sha256", "n/a")))
    lines.append("- gate verdict: **%s**  gate rule: %s" % (
        result.get("gate_verdict") or ("PASS" if result.get("gate_pass") else "FAIL"),
        result.get("gate_rule", "")))
    if result.get("gate_reasons"):
        lines.append("- gate reasons: %s" % "; ".join(str(x) for x in result["gate_reasons"]))
    lines.append("")
    for proto in PROTOCOLS:
        po = (result.get("protocols") or {}).get(proto) or {}
        lines.append("## %s" % proto)
        lines.append("")
        lines.append("| item | seed | A_last | A_inc | F_last | terminal coverage |")
        lines.append("|---|---|---|---|---|---|")
        k = int(result.get("protocols", {}).get(proto, {}).get("terminal_coverage_required", 0)) or None
        for ps in po.get("per_seed") or []:
            b0 = ps.get("b0_metrics") or {}
            cm = ps.get("candidate_metrics") or {}
            sd = ps.get("signed_deltas") or {}
            lines.append("| B0-H6WEIGHT | %s | %.3f | %.3f | %.3f | - |" % (
                ps.get("seed"), b0.get("A_last", float("nan")), b0.get("A_inc", float("nan")),
                b0.get("F_last", float("nan"))))
            lines.append("| Candidate | %s | %.3f | %.3f | %.3f | %s/%s |" % (
                ps.get("seed"), cm.get("A_last", float("nan")), cm.get("A_inc", float("nan")),
                cm.get("F_last", float("nan")), ps.get("terminal_coverage_count", ps.get("coverage_count", 0)),
                k or "?"))
            lines.append("| Paired delta (cand-B0; F=B0-cand) | %s | %+.3f | %+.3f | %+.3f | - |" % (
                ps.get("seed"), sd.get("d_A_last", float("nan")), sd.get("d_A_inc", float("nan")),
                sd.get("d_F_last", float("nan"))))
        md = po.get("mean_signed_deltas") or {}
        per = po.get("per_seed") or []
        consistent = {}
        for d in DELTA_KEYS:
            vals = [float(x["signed_deltas"][d]) for x in per if d in (x.get("signed_deltas") or {})]
            consistent[d] = ("same_positive" if vals and all(v > 0 for v in vals)
                             else "same_negative" if vals and all(v < 0 for v in vals)
                             else "mixed")
        lines.append("| %d-seed mean delta | mean | %+.3f | %+.3f | %+.3f | %s |" % (
            len(result.get("seeds") or []),
            md.get("d_A_last", float("nan")), md.get("d_A_inc", float("nan")),
            md.get("d_F_last", float("nan")),
            "%s/%s" % (po.get("terminal_coverage_count", 0), k or "?")))
        lines.append("")
        lines.append("- seed-direction consistency: A_last=%s A_inc=%s F_last=%s" % (
            consistent.get("d_A_last"), consistent.get("d_A_inc"), consistent.get("d_F_last")))
        lines.append("- per-seed terminal coverage: %s" % (po.get("per_seed_coverage_counts"),))
        lines.append("")
    lines.append("## Statistical caveat")
    seeds_used = list(result.get("seeds") or [])
    if len(seeds_used) == 1:
        lines.append("Single-seed evidence (seed %s only). Under the stage-dependent seed policy," % (
            seeds_used[0],))
        lines.append("10ep and 30ep are screening/confirmation stages run on seed 0 only; seed 1")
        lines.append("is not run at these stages and this result is **not** cross-seed robustness")
        lines.append("or statistical-significance evidence. The paired deltas and complete")
        lines.append("acc_tag matrices are provided for audit and the mechanism interpretation")
        lines.append("must remain conditional on the single seed.")
    else:
        lines.append("Two seeds (%s) satisfy the pre-registered stage-200 engineering acceptance rule." % (
            ", ".join(str(x) for x in seeds_used),))
        lines.append("They do **not** by themselves establish broad statistical significance or")
        lines.append("robustness across the full random-seed distribution; every individual")
        lines.append("seed, paired delta and complete acc_tag matrix is reported so the evidence")
        lines.append("can be audited without hiding single-seed regressions.")
    lines.append("")
    return "\n".join(lines)


def format_two_seed_report(title, result, meta=None):
    return format_stage_report(title, result, meta)


def evaluate_mechanism_evidence(spec, cells):
    """Stage 5: check declared mechanism effect counters, not just module calls.

    spec (from a candidate card H6_MECHANISM_EVIDENCE block) may contain:
      hypothesis: str (required if spec present)
      activation_counts: [str] module/route diag counters that must be > 0
      effect_counters: {counter_name: minimum_value} mechanism-specific
                       counters that prove the new term is non-zero (e.g.
                       support_probe_nonzero, probe_grad_norm)
      falsifier: str non-empty
    cells: list of {"label": ..., "diag_counts": {...}}
    Returns (ok, details).
    """
    if spec is None:
        return True, ["no H6_MECHANISM_EVIDENCE block declared; only module activation checked"]
    if not isinstance(spec, dict):
        return False, ["malformed mechanism spec (not an object)"]
    details = []
    ok = True
    if not str(spec.get("hypothesis", "")).strip():
        ok = False
        details.append("mechanism spec missing hypothesis")
    if not str(spec.get("falsifier", "")).strip():
        ok = False
        details.append("mechanism spec missing falsifier")
    if not cells:
        return False, ["no per-seed cells to verify mechanism evidence"]
    for c in cells:
        label = c.get("label", "?")
        counts = c.get("diag_counts") or {}
        for key in spec.get("activation_counts") or []:
            if float(counts.get(key, 0) or 0) <= 0:
                ok = False
                details.append("%s activation counter %s=0" % (label, key))
        eff = spec.get("effect_counters") or {}
        for key, minval in eff.items():
            got = float(counts.get(key, 0) or 0)
            if got < float(minval):
                ok = False
                details.append("%s effect counter %s=%.4g < %.4g (mechanism is an empty op)" % (
                    label, key, got, float(minval)))
    return ok, details or ["declared mechanism counters non-zero on all cells"]
