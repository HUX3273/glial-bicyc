#!/usr/bin/env python3
"""Deterministic 30ep / 200ep validation for a promoted H6 candidate.

Stage-dependent seed policy v3 (effective 2026-12-22):
  * 30ep confirmation: P0/P3 x seed 0 ONLY = 2 training cells.
  * 200ep final validation: P0/P3 x seeds 0 and 1 = 4 training cells.
  * seed 1 is prohibited at 10ep/30ep; seed 2/3 are prohibited everywhere.
Runs the required cells at the chosen budget on the GPU server, recomputes
canonical metrics from raw acc_tag matrices, pairs them with the matched
official B0-H6WEIGHT cells, and evaluates the stage gate under the configured
gate policy (v3_strict: all six signed deltas strictly > 0 AND terminal task
coverage >= 80% on P0/P3, per-seed for 200ep).

Exit 0 whenever measurement completed (gate may be false); non-zero only on
measurement / identity faults.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import h6_verify as V  # noqa: E402

PROTOCOLS = ("P0", "P3")  # stage-specific seeds come from stage_config.json
FAIL_CTX = {"path": None, "stage": None, "candidate_id": None, "candidate_sha": None}


def fail(msg: str, failure_class: str = R.EXPERIMENT_INCOMPLETE):
    print("[stage_validate] ERROR (%s): %s" % (failure_class, msg), flush=True)
    p = FAIL_CTX.get("path")
    if p is not None:
        try:
            C.write_json_atomic(p, {
                "ok": False, "failure_class": failure_class, "error": msg,
                "stage": FAIL_CTX.get("stage"), "candidate_id": FAIL_CTX.get("candidate_id"),
                "candidate_sha": FAIL_CTX.get("candidate_sha"), "measured_utc": C.utc_now(),
            })
        except Exception as exc:  # noqa: BLE001
            print("[stage_validate] could not write failure artifact: %r" % (exc,), flush=True)
    raise SystemExit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--candidate-id", required=True)
    ap.add_argument("--stage", required=True, choices=["30ep", "200ep"])
    ap.add_argument("--variant", default=C.CFG["candidate_variant"])
    ap.add_argument("--gate-policy", default=str(C.CFG.get("gate_policy_version") or "v3_strict"),
                    choices=["v4_dual_channel", "v3_strict", "v2", "legacy_v1"])
    args = ap.parse_args()

    t0 = time.time()
    sha = args.candidate
    stage = args.stage
    ok_pol, pol_errs = R.validate_seed_policy(C.CFG)
    if not ok_pol:
        fail("stage seed policy config invalid: %s" % "; ".join(pol_errs))
    SEEDS = [int(x) for x in C.CFG["stages"][stage]["seeds"]]
    expected_by_stage = {"30ep": [0], "200ep": [0, 1]}
    if SEEDS != expected_by_stage[stage]:
        fail("seed policy violated for %s: config seeds=%s expected=%s" % (
            stage, SEEDS, expected_by_stage[stage]))
    epochs = C.CFG["stages"][stage]["epochs"]
    out_dir = C.ROOT / "autoresearch-lifecycle" / "validation" / args.candidate_id / stage
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path = out_dir / "result.json"
    FAIL_CTX.update({"path": result_path, "stage": stage, "candidate_id": args.candidate_id,
                     "candidate_sha": sha})
    # Verify the object exists and is a commit in this repository.
    try:
        C.git("cat-file", "-e", sha + "^{commit}")
    except Exception as exc:  # noqa: BLE001
        fail("candidate commit %s not found: %r" % (sha, exc))
    short = sha[:12]
    print("[stage_validate] %s %s candidate=%s epoch=%d" % (args.candidate_id, stage, short, epochs), flush=True)

    # Full experiment-identity cache check (never reuse by directory/sha alone).
    try:
        man_local = C.source_manifest_commit(sha)
        ident_local = V.experiment_identity(man_local, stage, args.variant, SEEDS, commit=sha)
    except Exception as exc:  # noqa: BLE001
        fail("cannot compute local experiment identity: %r" % (exc,), failure_class=R.IDENTITY_INVALID)
    if result_path.is_file():
        try:
            cached_res = json.loads(result_path.read_text(encoding="utf-8"))
        except Exception:
            cached_res = None
        if (isinstance(cached_res, dict) and cached_res.get("ok")
                and cached_res.get("candidate_sha") == sha
                and cached_res.get("stage") == stage
                and cached_res.get("variant") == args.variant
                and cached_res.get("manifest_sha256") == man_local.get("manifest_sha256")
                and cached_res.get("experiment_identity_hash") == ident_local.get("identity_hash")):
            verdict_c = R.evaluate_gate(stage, cached_res, C.CFG, policy=args.gate_policy)
            cached_res["gate_verdict"] = verdict_c["verdict"]
            cached_res["gate_reasons"] = verdict_c["reasons"]
            cached_res["gate_policy_version"] = args.gate_policy
            cached_res["gate_pass"] = verdict_c["verdict"] == R.STAGE_PASSED
            cached_res["vector"] = verdict_c["vector"]
            for field in ("channel", "strict_reasons", "tail_advantage", "research_asset", "promotion_priority"):
                if verdict_c.get(field) is not None:
                    cached_res[field] = verdict_c[field]
            cached_res["reused_from_cache"] = True
            C.write_json_atomic(result_path, cached_res)
            print("[stage_validate] cache HIT experiment_identity=%s; skipping remote run" % (
                ident_local["identity_hash"][:16]), flush=True)
            return

    V.cleanup_remote_for_sha(short)
    wt = C.sync_worktree(sha)
    remote_out = "%s/%s/validate_%s_summary.json" % (C.SERVER["run_root"], short, stage)
    C.ssh_run("mkdir -p %s/%s" % (C.SERVER["run_root"], short), timeout=60)
    cmd = (
        "cd {wt} && LD_LIBRARY_PATH={lib}:$LD_LIBRARY_PATH {py} tools/autoresearch/remote_runner.py "
        "--stage {stage} --variant {variant} --out {out} --protocols P0,P3 --seeds {seeds} "
        "--gpu-wait-seconds 604800"
    ).format(wt=wt, lib=C.SERVER["env_lib"], py=C.server_python(), stage=stage,
             variant=args.variant, out=remote_out, seeds=",".join(str(s) for s in SEEDS))
    try:
        rc, out, err = C.ssh_run_stream(cmd, timeout=8 * 24 * 3600, log_path=str(out_dir / "remote.log"))
    finally:
        V.cleanup_remote_for_sha(short)
    if rc == V.CANDIDATE_CRASH_EXIT:
        fail("CANDIDATE_RUNTIME_ERROR: deterministic candidate-code exception on server (see %s)" % (
            out_dir / "remote.log"), failure_class=R.CANDIDATE_RUNTIME_ERROR)
    if rc != 0:
        fail("remote validation stage exited %s; see %s" % (rc, out_dir / "remote.log"),
             failure_class=R.INFRA_RETRYING)
    try:
        remote = C.fetch_remote_json(remote_out)
    except Exception as exc:  # noqa: BLE001
        fail("cannot fetch remote summary: %r" % (exc,), failure_class=R.INFRA_RETRYING)
    cells = {(c["protocol"], int(c["seed"])): c for c in remote.get("cells", [])}
    missing = [(p, s) for p in PROTOCOLS for s in SEEDS if (p, s) not in cells]
    if missing:
        fail("missing cells %s (failed=%s)" % (missing, json.dumps(remote.get("failed"))),
             failure_class=R.EXPERIMENT_INCOMPLETE)
    extra = [(p, s) for (p, s) in cells if p not in PROTOCOLS or int(s) not in SEEDS]
    if extra:
        fail("unexpected cells violate stage seed/protocol policy: %s" % extra,
             failure_class=R.IDENTITY_INVALID)

    # Local manifest check against the server worktree HEAD (not the current checkout).
    local_wt_manifest = None
    remote_manifest = remote.get("manifest_sha256")
    if remote.get("sha") != sha:
        fail("remote runner sha mismatch: %s vs %s" % (remote.get("sha"), sha),
             failure_class=R.IDENTITY_INVALID)

    b0 = C.load_b0_reference(stage)
    protocols_out = {}
    overall_ok = True
    for proto in PROTOCOLS:
        cc = C.protocol_class_counts(proto)
        k = C.CFG["protocols"][proto]["num_tasks"]
        per_seed = []
        for seed in SEEDS:
            cell = cells[(proto, seed)]
            if not cell.get("ok"):
                fail("cell %s s%d not ok" % (proto, seed), failure_class=R.EXPERIMENT_INCOMPLETE)
            if cell.get("variant") != args.variant:
                fail("cell %s s%d wrong variant %r" % (proto, seed, cell.get("variant")),
                     failure_class=R.IDENTITY_INVALID)
            if cell.get("source_manifest_sha256") != remote_manifest:
                fail("cell %s s%d manifest mismatch" % (proto, seed), failure_class=R.IDENTITY_INVALID)
            if cell.get("remote_commit") != sha:
                fail("cell %s s%d commit mismatch" % (proto, seed), failure_class=R.IDENTITY_INVALID)
            canon = C.official_metrics(cell["matrix"], cc)
            sm = cell["metrics"]
            if any(abs(float(canon[m]) - float(sm[m])) > 2e-3 for m in ("A_last", "A_inc", "F_last")):
                fail("cell %s s%d canonical mismatch" % (proto, seed), failure_class=R.RESULT_INVALID)
            if not all(math.isfinite(float(v)) for row in cell["matrix"] for v in row):
                fail("cell %s s%d non-finite matrix" % (proto, seed), failure_class=R.RESULT_INVALID)
            b0_cell = b0[proto][str(seed)]
            b0_metrics = {m: float(b0_cell[m]) for m in ("A_last", "A_inc", "F_last")}
            cand = {m: float(canon[m]) for m in ("A_last", "A_inc", "F_last")}
            deltas = {
                "d_A_last": cand["A_last"] - b0_metrics["A_last"],
                "d_A_inc": cand["A_inc"] - b0_metrics["A_inc"],
                "d_F_last": b0_metrics["F_last"] - cand["F_last"],
            }
            term = [float(a) - float(b) for a, b in zip(cell["matrix"][-1], b0_cell["matrix"][-1])]
            per_seed.append({
                "seed": seed, "candidate_metrics": cand, "b0_metrics": b0_metrics,
                "signed_deltas": deltas, "terminal_deltas": term,
                # section 6.4: candidate final task accuracy >= matched B0 accuracy
                "coverage_count": sum(1 for d in term if d >= 0.0),
                "terminal_coverage_count": sum(1 for d in term if d >= 0.0),
                "matrix": cell["matrix"], "run_dir": cell.get("run_dir"),
                "diag_counts": cell.get("diag_counts"),
                "identity_audit_subset": cell.get("identity_audit_subset"),
            })
        mean_cand = {m: statistics.mean(x["candidate_metrics"][m] for x in per_seed)
                     for m in ("A_last", "A_inc", "F_last")}
        mean_deltas = {d: statistics.mean(x["signed_deltas"][d] for x in per_seed)
                       for d in ("d_A_last", "d_A_inc", "d_F_last")}
        term_mean = [statistics.mean(x["terminal_deltas"][i] for x in per_seed) for i in range(k)]
        cov_count = sum(1 for d in term_mean if d >= 0.0)
        required = C.CFG["coverage_required"][proto]
        metrics_pass = all(v > 0.0 for v in mean_deltas.values())
        per_seed_cov_counts = [int(x["coverage_count"]) for x in per_seed]
        per_seed_cov_ok = all(c >= int(required) for c in per_seed_cov_counts)
        if args.gate_policy in ("v3_strict",) + R.V4_POLICIES:
            # strict Channel A: every seed must individually reach >=80% terminal coverage
            coverage_pass = per_seed_cov_ok
        else:
            coverage_pass = cov_count >= required
        gate = metrics_pass and coverage_pass
        protocols_out[proto] = {
            "per_seed": per_seed,
            "mean_candidate_metrics": mean_cand,
            "mean_signed_deltas": mean_deltas,
            "mean_terminal_deltas": term_mean,
            "terminal_coverage_count": cov_count,
            "terminal_coverage_required": required,
            "terminal_coverage": cov_count / float(k),
            "per_seed_coverage_counts": per_seed_cov_counts,
            "per_seed_coverage_pass": per_seed_cov_ok,
            "metrics_pass": metrics_pass,
            "coverage_pass": coverage_pass,
            "gate_pass": gate,
            "std_deltas": {
                d: statistics.pstdev([x["signed_deltas"][d] for x in per_seed]) if len(per_seed) > 1 else 0.0
                for d in ("d_A_last", "d_A_inc", "d_F_last")
            },
        }

    result = {
        "schema_version": 1,
        "ok": True,
        "stage": stage,
        "candidate_id": args.candidate_id,
        "candidate_sha": sha,
        "variant": args.variant,
        "seeds": SEEDS,
        "seed_policy_version": "v3_stage_dependent",
        "evidence_scope": "single_seed_confirmation" if len(SEEDS) == 1 else "two_seed_confirmation",
        "manifest_sha256": remote_manifest,
        "experiment_identity": ident_local,
        "experiment_identity_hash": ident_local.get("identity_hash"),
        "worktree": wt,
        "epochs": epochs,
        "protocols": protocols_out,
        "measured_utc": C.utc_now(),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    verdict = R.evaluate_gate(stage, result, C.CFG, policy=args.gate_policy)
    result["gate_verdict"] = verdict["verdict"]
    result["gate_reasons"] = verdict["reasons"]
    result["gate_policy_version"] = args.gate_policy
    result["gate_pass"] = verdict["verdict"] == R.STAGE_PASSED
    result["vector"] = verdict["vector"]
    result["gate_rule"] = C.CFG["stages"][stage]["rule"]
    for field in ("channel", "strict_reasons", "tail_advantage", "research_asset", "promotion_priority"):
        if verdict.get(field) is not None:
            result[field] = verdict[field]
    result["config_sha256"] = (ident_local.get("file_hashes") or {}).get("stage_config") or C.sha256_text_normalized(C.TOOLS / "stage_config.json")
    overall_ok = bool(result["gate_pass"])
    C.write_json_atomic(result_path, result)
    try:
        meta = {"sha": sha, "branch": "", "manifest_sha256": remote_manifest,
                "config_sha256": result["config_sha256"],
                "result_sha256": C.sha256_text_normalized(result_path)}
        rep = R.format_stage_report(
            "H6 %s %s — %s" % (stage, "single-seed confirmation" if len(SEEDS) == 1 else "two-seed validation", sha[:12]),
            result, meta)
        (out_dir / "report.md").write_text(rep, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print("[stage_validate] report warning: %r" % (exc,), flush=True)
    for proto in PROTOCOLS:
        po = protocols_out[proto]
        md = po["mean_signed_deltas"]
        print("[stage_validate] %s %s mean deltas A_last=%+.3f A_inc=%+.3f F_last=%+.3f coverage=%d/%d gate=%s" % (
            args.candidate_id, proto, md["d_A_last"], md["d_A_inc"], md["d_F_last"],
            po["terminal_coverage_count"], C.CFG["protocols"][proto]["num_tasks"], po["gate_pass"]), flush=True)
    print(json.dumps({"gate_pass": bool(overall_ok), "gate_verdict": result.get("gate_verdict"),
                      "stage": stage, "candidate": args.candidate_id,
                      "artifact": str(result_path)}, separators=(",", ":"), sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
