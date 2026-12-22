#!/usr/bin/env python3
"""H6 multi-protocol / two-seed 10ep search verify for codex-autoresearch.

Seed policy (effective 2026-12-22, supersedes the earlier 3-seed protocol):
every budget (10ep / 30ep / 200ep) uses ONLY seeds 0 and 1.  Seed 2 is
prohibited.  Candidate and official B0 are paired on the same
(protocol, budget, seed).

Measurement: H6-AR candidate arm at 10 epochs on the two repository-registered
protocols P0 (T10) and P3 (T20) and seeds 0,1 (4 training cells), executed on
the GPU server through tools/autoresearch/remote_runner.py.  Canonical metrics
are recomputed from the raw task-level acc_tag matrices with
src/official_metrics.py and compared with the protocol/budget/seed-matched
official B0-H6WEIGHT reference in tools/autoresearch/reference/.

Contract: exit 0 whenever measurement succeeds; the final non-empty stdout
line is a JSON object with a finite ``search_score`` field.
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

STAGE = "10ep"
PROTOCOLS = ("P0", "P3")
METRICS = ("A_last", "A_inc", "F_last")
DELTA_KEYS = ("d_A_last", "d_A_inc", "d_F_last")


def fail(msg: str, code: int = 2):
    print("[h6_verify] ERROR: " + msg, flush=True)
    raise SystemExit(code)


def metrics_close(a, b, tol=2e-3):
    return all(abs(float(a[k]) - float(b[k])) <= tol for k in METRICS)


def seeds_for_stage(stage):
    return [int(s) for s in C.CFG["stages"][stage]["seeds"]]


def summary_lines(result):
    out = []
    for proto in PROTOCOLS:
        po = result["protocols"][proto]
        for ps in po["per_seed"]:
            cm = ps["candidate_metrics"]
            sd = ps["signed_deltas"]
            out.append("[h6_verify] %s s%d A_last=%.3f (d=%+.3f) A_inc=%.3f (d=%+.3f) F_last=%.3f (d=%+.3f) coverage=%d/%d" % (
                proto, ps["seed"], cm["A_last"], sd["d_A_last"], cm["A_inc"], sd["d_A_inc"],
                cm["F_last"], sd["d_F_last"], ps["terminal_coverage_count"],
                C.CFG["protocols"][proto]["num_tasks"]))
        md = po["mean_signed_deltas"]
        out.append("[h6_verify] %s mean(2 seeds) d_A_last=%+.4f d_A_inc=%+.4f d_F_last=%+.4f coverage=%d/%d pass=%s" % (
            proto, md["d_A_last"], md["d_A_inc"], md["d_F_last"], po["terminal_coverage_count"],
            C.CFG["coverage_required"][proto], po["metrics_pass"] and po["coverage_pass"]))
    return out


def final_payload(result):
    return {
        "search_score": round(result["search_score"], 6),
        "gate_pass": bool(result.get("gate_pass_10ep")),
        "gate_verdict": result.get("gate_verdict"),
        "P0": {k: round(result["protocols"]["P0"]["mean_signed_deltas"][k], 4) for k in DELTA_KEYS},
        "P3": {k: round(result["protocols"]["P3"]["mean_signed_deltas"][k], 4) for k in DELTA_KEYS},
    }


def apply_v2_gate(result):
    """Attach the Stage-1 v2 screening verdict + per-seed consistency + report."""
    verdict = R.evaluate_gate(STAGE, result, C.CFG, policy="v2")
    result["gate_verdict"] = verdict["verdict"]
    result["gate_reasons"] = verdict["reasons"]
    result["gate_policy_version"] = "v2"
    result["gate_pass_10ep"] = verdict["verdict"] == R.STAGE_PASSED
    result["vector"] = verdict["vector"]
    for proto in PROTOCOLS:
        po = result["protocols"][proto]
        per = po.get("per_seed") or []
        cons = {}
        for d in DELTA_KEYS:
            vals = [float(x["signed_deltas"][d]) for x in per]
            cons[d] = ("same_positive" if all(v > 0 for v in vals)
                       else "same_negative" if all(v < 0 for v in vals) else "mixed")
        po["seed_direction_consistency"] = cons
    result["gate_rule"] = C.CFG["stages"][STAGE]["rule"]
    return result


def write_report(result_path, result, head):
    try:
        meta = {"sha": head, "branch": result.get("branch"),
                "manifest_sha256": result.get("manifest_sha256")}
        cfg_path = C.TOOLS / "stage_config.json"
        meta["config_sha256"] = C.sha256_text_normalized(cfg_path) if cfg_path.is_file() else "n/a"
        meta["result_sha256"] = C.sha256_text_normalized(result_path) if pathlib.Path(result_path).is_file() else "n/a"
        rep = R.format_two_seed_report("H6 10ep two-seed screening — %s" % head[:12], result, meta)
        pathlib.Path(result_path).with_name("report.md").write_text(rep, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print("[h6_verify] report warning: %r" % (exc,), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE, choices=[STAGE])
    ap.add_argument("--variant", default=C.CFG["candidate_variant"])
    args = ap.parse_args()

    t0 = time.time()
    seeds = seeds_for_stage(STAGE)
    if seeds != [0, 1]:
        fail("seed policy violated: stage %s seeds=%s (must be [0,1])" % (STAGE, seeds))
    head = C.git_head()
    branch = C.git_branch()
    if not C.repo_clean():
        fail("working tree is not clean; refusing to measure uncommitted source")
    manifest = C.source_manifest()
    print("[h6_verify] head=%s branch=%s manifest=%s n_files=%d seeds=%s" % (
        head, branch, manifest["manifest_sha256"][:16], manifest["n_files"], seeds), flush=True)

    art_dir = C.ROOT / "autoresearch-lifecycle" / "verify" / head[:12]
    art_dir.mkdir(parents=True, exist_ok=True)
    result_path = art_dir / "result.json"

    # Idempotent reuse: verify is a pure function of (algorithm source manifest,
    # stage, variant, seed policy).  Old-schema (seed-0-only) artifacts are
    # never reused.
    def _cache_candidate():
        if result_path.is_file():
            try:
                cached0 = json.loads(result_path.read_text(encoding="utf-8"))
            except Exception:
                cached0 = None
            if (cached0 and cached0.get("ok") and cached0.get("schema_version") in (2, 3)
                    and cached0.get("head") == head and cached0.get("seeds") == seeds
                    and cached0.get("manifest_sha256") == manifest["manifest_sha256"]
                    and cached0.get("variant") == args.variant and cached0.get("stage") == STAGE):
                return cached0, False
        base = C.ROOT / "autoresearch-lifecycle" / "verify"
        if base.is_dir():
            for d in sorted(base.iterdir()):
                p = d / "result.json"
                if not p.is_file() or p == result_path:
                    continue
                try:
                    c = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if (c.get("ok") and c.get("schema_version") in (2, 3) and c.get("seeds") == seeds
                        and c.get("manifest_sha256") == manifest["manifest_sha256"]
                        and c.get("variant") == args.variant and c.get("stage") == STAGE
                        and c.get("head") != head):
                    return c, True
        return None, False

    cached, from_other_head = _cache_candidate()
    if cached is not None:
        if from_other_head:
            measured_head = cached.get("head")
            reused = json.loads(json.dumps(cached))
            reused["head"] = head
            reused["branch"] = branch
            reused["measured_utc_original"] = cached.get("measured_utc")
            reused["measured_utc"] = C.utc_now()
            reused["provenance"] = {
                "measured_head": measured_head, "reused_for_head": head,
                "reason": "identical algorithm source manifest; harness-only commit difference",
                "source_manifest_sha256": manifest["manifest_sha256"],
            }
            cached = reused
            print("[h6_verify] reused measurement from %s (measured_head=%s), identical source manifest" % (
                head[:12], str(measured_head)[:12]), flush=True)
        else:
            print("[h6_verify] reusing cached artifact for %s" % head[:12], flush=True)
        cached["schema_version"] = 3
        apply_v2_gate(cached)
        C.write_json_atomic(result_path, cached)
        write_report(result_path, cached, head)
        for line in summary_lines(cached):
            print(line, flush=True)
        print("[h6_verify] search_score=%.6f gate_pass=%s artifact=%s" % (
            cached["search_score"], cached.get("gate_pass_10ep"), result_path), flush=True)
        print(json.dumps(final_payload(cached), separators=(",", ":"), sort_keys=True), flush=True)
        return 0

    # 1) Sync exact commit to server, run all (protocol, seed) cells.
    wt = C.sync_worktree(head)
    short = head[:12]
    remote_out = "%s/%s/verify_%s_summary.json" % (C.SERVER["run_root"], short, STAGE)
    C.ssh_run("mkdir -p %s/%s" % (C.SERVER["run_root"], short), timeout=60)
    py = C.server_python()
    cmd = (
        "cd {wt} && LD_LIBRARY_PATH={lib}:$LD_LIBRARY_PATH {py} tools/autoresearch/remote_runner.py "
        "--stage {stage} --variant {variant} --out {out} --protocols {protos} --seeds {seeds} "
        "--gpu-wait-seconds 7200"
    ).format(wt=wt, lib=C.SERVER["env_lib"], py=py, stage=STAGE, variant=args.variant, out=remote_out,
             protos=",".join(PROTOCOLS), seeds=",".join(str(s) for s in seeds))
    rc, out, err = C.ssh_run_stream(cmd, timeout=7000, log_path=str(art_dir / "remote.log"))
    if rc != 0:
        fail("remote stage run exited %s; see %s" % (rc, art_dir / "remote.log"))
    try:
        remote = C.fetch_remote_json(remote_out)
    except Exception as exc:  # noqa: BLE001
        fail("cannot fetch remote summary: %r" % (exc,))

    cells = {(c["protocol"], int(c["seed"])): c for c in remote.get("cells", [])}
    missing = [(p, s) for p in PROTOCOLS for s in seeds if (p, s) not in cells]
    if missing:
        fail("missing cells: %s (failed=%s)" % (missing, json.dumps(remote.get("failed"))))

    b0 = C.load_b0_reference(STAGE)
    protocols_out = {}
    all_signed = []
    for proto in PROTOCOLS:
        cc = C.protocol_class_counts(proto)
        k = C.CFG["protocols"][proto]["num_tasks"]
        per_seed = []
        for seed in seeds:
            cell = cells[(proto, seed)]
            if not cell.get("ok"):
                fail("cell %s s%d not ok: %s" % (proto, seed, cell.get("error")))
            if cell.get("variant") != args.variant:
                fail("cell %s s%d ran variant %r, expected %r" % (proto, seed, cell.get("variant"), args.variant))
            if cell.get("source_manifest_sha256") != manifest["manifest_sha256"]:
                fail("cell %s s%d source manifest mismatch: server %s local %s" % (
                    proto, seed, cell.get("source_manifest_sha256"), manifest["manifest_sha256"]))
            if cell.get("remote_commit") != head:
                fail("cell %s s%d commit mismatch: server %s local %s" % (proto, seed, cell.get("remote_commit"), head))
            matrix = cell["matrix"]
            if len(matrix) != k or any(len(r) != k for r in matrix):
                fail("cell %s s%d matrix shape invalid" % (proto, seed))
            if not all(math.isfinite(float(v)) for r in matrix for v in r):
                fail("cell %s s%d matrix has non-finite entries" % (proto, seed))
            canon = C.official_metrics(matrix, cc)
            sm = cell["metrics"]
            if not metrics_close(canon, sm):
                fail("canonical recompute disagrees with summary for %s s%d: %s vs %s" % (
                    proto, seed, {m: canon[m] for m in METRICS}, sm))
            b0_cell = b0[proto][str(seed)]
            b0_m = {m: float(b0_cell[m]) for m in METRICS}
            b0_canon = C.official_metrics(b0_cell["matrix"], cc)
            if not metrics_close(b0_canon, b0_m):
                fail("B0 reference %s s%d fails canonical consistency" % (proto, seed))
            cm = {m: float(canon[m]) for m in METRICS}
            sd = {
                "d_A_last": cm["A_last"] - b0_m["A_last"],
                "d_A_inc": cm["A_inc"] - b0_m["A_inc"],
                "d_F_last": b0_m["F_last"] - cm["F_last"],
            }
            term = [float(matrix[-1][i]) - float(b0_cell["matrix"][-1][i]) for i in range(k)]
            per_seed.append({
                "seed": seed, "candidate_metrics": cm, "b0_metrics": b0_m, "signed_deltas": sd,
                "terminal_deltas": term, "terminal_coverage_count": sum(1 for d in term if d > 0.0),
                "matrix": matrix, "b0_matrix": b0_cell["matrix"],
                "acc_tag_sha256": cell.get("acc_tag_sha256"), "run_dir": cell.get("run_dir"),
                "diag_counts": cell.get("diag_counts"), "identity_audit_subset": cell.get("identity_audit_subset"),
            })
            all_signed.extend(sd.values())

        mean_cand = {m: statistics.mean(x["candidate_metrics"][m] for x in per_seed) for m in METRICS}
        mean_deltas = {d: statistics.mean(x["signed_deltas"][d] for x in per_seed) for d in DELTA_KEYS}
        term_mean = [statistics.mean(x["terminal_deltas"][i] for x in per_seed) for i in range(k)]
        cov_count = sum(1 for d in term_mean if d > 0.0)
        required = C.CFG["coverage_required"][proto]
        metrics_pass = all(mean_deltas[d] > 0.0 for d in DELTA_KEYS)
        coverage_pass = cov_count >= required
        protocols_out[proto] = {
            "seeds": seeds, "per_seed": per_seed, "mean_candidate_metrics": mean_cand,
            "mean_signed_deltas": mean_deltas, "mean_terminal_deltas": term_mean,
            "terminal_coverage_count": cov_count, "terminal_coverage_required": required,
            "terminal_coverage": cov_count / float(k),
            "per_seed_coverage_counts": [x["terminal_coverage_count"] for x in per_seed],
            "metrics_pass": metrics_pass, "coverage_pass": coverage_pass,
            "gate_pass": metrics_pass and coverage_pass,
        }

    expected_deltas = len(PROTOCOLS) * len(seeds) * len(METRICS)
    if len(all_signed) != expected_deltas:
        fail("expected %d signed deltas, got %d" % (expected_deltas, len(all_signed)))
    search_score = sum(all_signed) / float(len(all_signed))
    if not math.isfinite(search_score):
        fail("non-finite search_score")

    result = {
        "schema_version": 3, "ok": True, "stage": STAGE, "variant": args.variant,
        "seeds": seeds, "head": head, "branch": branch,
        "manifest_sha256": manifest["manifest_sha256"], "manifest_n_files": manifest["n_files"],
        "worktree": wt,
        "remote_run": {"run_root": C.SERVER["run_root"], "started_utc": remote.get("started_utc"),
                       "finished_utc": remote.get("finished_utc")},
        "protocols": protocols_out, "search_score": search_score,
        "measured_utc": C.utc_now(), "elapsed_sec": round(time.time() - t0, 1),
    }
    apply_v2_gate(result)
    C.write_json_atomic(result_path, result)
    write_report(result_path, result, head)
    gate_pass = bool(result["gate_pass_10ep"])

    for line in summary_lines(result):
        print(line, flush=True)
    print("[h6_verify] search_score=%.6f gate_pass=%s gate_verdict=%s artifact=%s" % (
        search_score, gate_pass, result.get("gate_verdict"), result_path), flush=True)
    print(json.dumps(final_payload(result), separators=(",", ":"), sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
