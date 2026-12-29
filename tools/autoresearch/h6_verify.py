#!/usr/bin/env python3
"""H6 multi-protocol / stage-dependent-seed 10ep verify for Executor-native autoresearch (formerly codex-autoresearch).

Seed policy v3 (stage-dependent, effective 2026-12-22, supersedes the
uniform 2-seed rule): 10ep and 30ep run seed 0 ONLY; 200ep runs seeds 0 and 1.
Seed 1 is prohibited at 10ep/30ep; seed 2/3 are prohibited everywhere.
Candidate and official B0 are paired on the same (protocol, budget, seed).

Measurement: H6-AR candidate arm at 10 epochs (screening) on P0 (T10) and
P3 (T20) with seed 0 only (2 training cells), executed on the GPU server
through tools/autoresearch/remote_runner.py.  Canonical metrics are
recomputed from the raw task-level acc_tag matrices with src/official_metrics.py
and compared with the matched official B0-H6WEIGHT reference cells.

Contract: exit 0 whenever measurement succeeds; the final non-empty stdout
line is a JSON object with a finite ``search_score`` field.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import shlex
import statistics
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402

# Keep in sync with remote_runner.CANDIDATE_CRASH_EXIT.  A non-zero exit code
# from the remote runner that carries a deterministic candidate-code exception
# is a candidate defect, NOT an infra fault, so no retry can ever fix it.
CANDIDATE_CRASH_EXIT = 77

STAGE = "10ep"
PROTOCOLS = ("P0", "P3")
METRICS = ("A_last", "A_inc", "F_last")
DELTA_KEYS = ("d_A_last", "d_A_inc", "d_F_last")


def _commit_blob_sha(commit, rel):
    """CRLF-normalized sha256 of a file's exact git blob bytes at ``commit``."""
    proc = subprocess.run(
        ["git", "show", "%s:%s" % (commit, rel)], cwd=str(C.ROOT),
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        return None
    return hashlib.sha256(proc.stdout.replace(b"\r\n", b"\n")).hexdigest()


def experiment_identity(manifest, stage, variant, seeds, commit=None):
    """Complete identity of a formal measurement for cache safety.

    A result may only be reused when the algorithm source manifest, stage
    config, canonical evaluator, dataset config, B0 reference, harness code,
    stage, variant and seed set are all identical.  The legacy cache keyed only
    on candidate source manifest could reuse a stale result after a config or
    evaluator change.

    When ``commit`` is given, harness/evaluator hashes are read from that exact
    commit's git blobs (not from any mutable working tree), so the Controller
    and isolated candidate worktrees always compute the identical identity.
    """
    def _norm_sha(path):
        p = pathlib.Path(path)
        if not p.is_file():
            return None
        return C.sha256_text_normalized(p)

    if commit is not None:
        file_hashes = {
            "stage_config": _commit_blob_sha(commit, "tools/autoresearch/stage_config.json"),
            "evaluator": _commit_blob_sha(commit, "src/official_metrics.py"),
            "dataset_config": _commit_blob_sha(commit, "src/datasets/dataset_config.py"),
            "h6_common": _commit_blob_sha(commit, "tools/autoresearch/h6_common.py"),
            "h6_rules": _commit_blob_sha(commit, "tools/autoresearch/h6_rules.py"),
            "h6_verify": _commit_blob_sha(commit, "tools/autoresearch/h6_verify.py"),
            "remote_runner": _commit_blob_sha(commit, "tools/autoresearch/remote_runner.py"),
            "b0_reference": _commit_blob_sha(commit, "tools/autoresearch/reference/b0_%s.json" % stage),
        }
    else:
        file_hashes = {
            "stage_config": _norm_sha(C.TOOLS / "stage_config.json"),
            "evaluator": _norm_sha(C.ROOT / "src" / "official_metrics.py"),
            "dataset_config": _norm_sha(C.ROOT / "src" / "datasets" / "dataset_config.py"),
            "h6_common": _norm_sha(C.TOOLS / "h6_common.py"),
            "h6_rules": _norm_sha(C.TOOLS / "h6_rules.py"),
            "h6_verify": _norm_sha(C.TOOLS / "h6_verify.py"),
            "remote_runner": _norm_sha(C.TOOLS / "remote_runner.py"),
            "b0_reference": _norm_sha(C.TOOLS / "reference" / ("b0_%s.json" % stage)),
        }
    payload = {
        "schema_version": 1,
        "stage": stage,
        "variant": variant,
        "seeds": [int(s) for s in seeds],
        "source_manifest_sha256": manifest.get("manifest_sha256"),
        "source_manifest_n_files": manifest.get("n_files"),
        "file_hashes": file_hashes,
        "gate_policy_version": str(C.CFG.get("gate_policy_version") or "v3_strict"),
    }
    payload["identity_hash"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return payload


def fail(msg: str, code: int = 2):
    print("[h6_verify] ERROR: " + msg, flush=True)
    raise SystemExit(code)


def cleanup_remote_for_sha(short):
    """Best-effort kill of leftover remote_runner / training processes for this
    candidate sha on the GPU server.

    A local timeout kills only the SSH client; the remote runner and its child
    training processes otherwise survive, and a subsequent Controller retry
    starts a SECOND runner on the same worktree / output dir (duplicate GPU
    training + result races).  Call before launching a new remote run AND in a
    finally block after any remote run exits or times out.  Scoped strictly to
    this candidate's worktree/run-root paths so concurrent candidates and other
    users' jobs are never touched.
    """
    script = (
        "import os,sys,signal,time\n"
        "short=sys.argv[1]\n"
        "pats=['ar_worktrees/'+short,'ar_runs/'+short+'/']\n"
        "me=os.getpid();pp=os.getppid()\n"
        "def hit(pid):\n"
        " try:\n"
        "  f=open('/proc/'+str(pid)+'/cmdline','rb')\n"
        "  c=f.read().replace(b'\\x00',b' ').decode('utf-8','replace');f.close()\n"
        " except Exception: return False\n"
        " return any(p in c for p in pats)\n"
        "pids=[]\n"
        "for n in os.listdir('/proc'):\n"
        " if not n.isdigit(): continue\n"
        " pid=int(n)\n"
        " if pid in (me,pp): continue\n"
        " if hit(pid): pids.append(pid)\n"
        "if pids:\n"
        " print('[remote-cleanup] killing '+str(pids),flush=True)\n"
        "for sig in (signal.SIGTERM,signal.SIGKILL):\n"
        " for pid in pids:\n"
        "  try: os.kill(pid,sig)\n"
        "  except Exception: pass\n"
        " time.sleep(0.5)\n"
        " pids=[p for p in pids if os.path.exists('/proc/'+str(p))]\n"
        " if not pids: break\n"
    )
    try:
        cmd = "python3 -c %s %s" % (shlex.quote(script), shlex.quote(str(short)))
        C.ssh_run(cmd, timeout=60, check=False)
    except Exception as exc:  # noqa: BLE001
        print("[h6_verify] remote cleanup warning (%s): %r" % (short, exc), flush=True)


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
        out.append("[h6_verify] %s mean(%d seeds) d_A_last=%+.4f d_A_inc=%+.4f d_F_last=%+.4f coverage=%d/%d pass=%s" % (
            proto, len(po.get("seeds") or []), md["d_A_last"], md["d_A_inc"], md["d_F_last"],
            po["terminal_coverage_count"], C.CFG["coverage_required"][proto],
            po["metrics_pass"] and po["coverage_pass"]))
    return out


def final_payload(result):
    return {
        "search_score": round(result["search_score"], 6),
        "gate_pass": bool(result.get("gate_pass_10ep")),
        "gate_verdict": result.get("gate_verdict"),
        "P0": {k: round(result["protocols"]["P0"]["mean_signed_deltas"][k], 4) for k in DELTA_KEYS},
        "P3": {k: round(result["protocols"]["P3"]["mean_signed_deltas"][k], 4) for k in DELTA_KEYS},
    }


def apply_gate_policy(result):
    """Attach the configured gate verdict (v3_strict after 2026-12-23) + per-seed consistency + report."""
    policy = str(C.CFG.get("gate_policy_version") or "v2")
    verdict = R.evaluate_gate(STAGE, result, C.CFG, policy=policy)
    result["gate_verdict"] = verdict["verdict"]
    result["gate_reasons"] = verdict["reasons"]
    result["gate_policy_version"] = policy
    result["gate_pass_10ep"] = verdict["verdict"] == R.STAGE_PASSED
    result["vector"] = verdict["vector"]
    for field in ("channel", "strict_reasons", "tail_advantage", "research_asset", "promotion_priority"):
        if verdict.get(field) is not None:
            result[field] = verdict[field]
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


# Backward-compatible alias (old name retained for external callers/tests).
apply_v2_gate = apply_gate_policy

def write_report(result_path, result, head):
    try:
        meta = {"sha": head, "branch": result.get("branch"),
                "manifest_sha256": result.get("manifest_sha256")}
        cfg_path = C.TOOLS / "stage_config.json"
        meta["config_sha256"] = C.sha256_text_normalized(cfg_path) if cfg_path.is_file() else "n/a"
        meta["result_sha256"] = C.sha256_text_normalized(result_path) if pathlib.Path(result_path).is_file() else "n/a"
        scope = "single-seed screening" if len(result.get("seeds") or []) == 1 else "two-seed validation"
        rep = R.format_stage_report("H6 10ep %s — %s" % (scope, head[:12]), result, meta)
        pathlib.Path(result_path).with_name("report.md").write_text(rep, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print("[h6_verify] report warning: %r" % (exc,), flush=True)


def _refresh_coverage_fields(out, policy=None):
    """Recompute stored coverage counts with the section 6.4 >= definition.

    Older cached artifacts counted coverage with strict > (ties excluded).  The
    v3_strict gate recomputes coverage from the raw terminal task rows against
    the frozen B0 reference and rejects a stored count that disagrees, so a
    reused projection must refresh the stored counts first.  Synthetic fixtures
    keep their precomputed terminal_deltas-based counts.
    """
    policy = policy or C.CFG.get("gate_policy_version") or "v3_strict"
    synthetic = bool(out.get("synthetic_fixture"))
    ref = None if synthetic else C.load_b0_reference(STAGE)
    for proto in PROTOCOLS:
        po = out["protocols"][proto]
        per = po.get("per_seed") or []
        k = C.CFG["protocols"][proto]["num_tasks"]
        for x in per:
            seed = int(x.get("seed"))
            cnt = None
            if not synthetic:
                matrix = x.get("matrix") or []
                b0_matrix = ((ref.get(proto) or {}).get(str(seed)) or {}).get("matrix") or []
                if matrix and b0_matrix and len(matrix[-1]) == k and len(b0_matrix[-1]) == k:
                    cnt = sum(1 for i in range(k)
                              if float(matrix[-1][i]) >= float(b0_matrix[-1][i]))
            if cnt is None:
                cnt = sum(1 for d in (x.get("terminal_deltas") or []) if float(d) >= 0.0)
            x["coverage_count"] = cnt
            x["terminal_coverage_count"] = cnt
        term_mean = po.get("mean_terminal_deltas") or []
        cov = sum(1 for d in term_mean if float(d) >= 0.0)
        req = C.CFG["coverage_required"][proto]
        per_counts = [int(x.get("coverage_count", 0)) for x in per]
        per_ok = all(c >= int(req) for c in per_counts)
        po["terminal_coverage_count"] = cov
        po["terminal_coverage_required"] = req
        po["terminal_coverage"] = cov / float(k)
        po["per_seed_coverage_counts"] = per_counts
        po["per_seed_coverage_pass"] = per_ok
        po["coverage_pass"] = per_ok if policy in ("v3_strict",) + R.V4_POLICIES else cov >= req
        po["gate_pass"] = all(float(v) > 0.0 for v in (po.get("mean_signed_deltas") or {}).values()) and po["coverage_pass"]
    return out


def project_cached_seeds(cached, required_seeds, policy=None):
    """Derive a stage-policy artifact by selecting the required seeds from a
    superset cached measurement (e.g. seed 0 from a historical 2-seed run).
    No measurements are invented or retrained; raw per-seed entries are copied.
    """
    import copy as _copy
    if list(cached.get("seeds") or []) == list(required_seeds):
        return _refresh_coverage_fields(_copy.deepcopy(cached), policy=policy)
    orig_seeds = [int(x) for x in cached.get("seeds") or []]
    if not set(required_seeds).issubset(set(orig_seeds)):
        return None
    out = _copy.deepcopy(cached)
    out["seeds"] = [int(x) for x in required_seeds]
    out["derived_from_seed_policy"] = {
        "original_seeds": orig_seeds, "derived_seeds": [int(x) for x in required_seeds],
        "measured_head": cached.get("head"),
        "provenance": cached.get("provenance"),
        "note": "Filtered from a cached superset measurement; no retraining, no invented measurements.",
    }
    for proto in PROTOCOLS:
        po = out["protocols"][proto]
        per = [x for x in (po.get("per_seed") or []) if int(x.get("seed")) in required_seeds]
        per.sort(key=lambda x: int(x.get("seed")))
        if [int(x.get("seed")) for x in per] != [int(x) for x in required_seeds]:
            return None
        po["seeds"] = [int(x) for x in required_seeds]
        po["per_seed"] = per
        po["mean_candidate_metrics"] = {m: statistics.mean(x["candidate_metrics"][m] for x in per)
                                        for m in METRICS}
        po["mean_signed_deltas"] = {d: statistics.mean(x["signed_deltas"][d] for x in per)
                                    for d in DELTA_KEYS}
        k = C.CFG["protocols"][proto]["num_tasks"]
        term_mean = [statistics.mean(x["terminal_deltas"][i] for x in per) for i in range(k)]
        cov = sum(1 for d in term_mean if d > 0.0)
        req = C.CFG["coverage_required"][proto]
        po["mean_terminal_deltas"] = term_mean
        po["terminal_coverage_count"] = cov
        po["terminal_coverage_required"] = req
        po["terminal_coverage"] = cov / float(k)
        po["per_seed_coverage_counts"] = [x["terminal_coverage_count"] for x in per]
        po["metrics_pass"] = all(v > 0.0 for v in po["mean_signed_deltas"].values())
        po["coverage_pass"] = cov >= req
        po["gate_pass"] = po["metrics_pass"] and po["coverage_pass"]
    return _refresh_coverage_fields(out, policy=policy)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE, choices=[STAGE])
    ap.add_argument("--variant", default=C.CFG["candidate_variant"])
    args = ap.parse_args()

    t0 = time.time()
    ok_pol, pol_errs = R.validate_seed_policy(C.CFG)
    if not ok_pol:
        fail("stage seed policy config invalid: %s" % "; ".join(pol_errs))
    seeds = seeds_for_stage(STAGE)
    if seeds != [0]:
        fail("seed policy violated: stage %s seeds=%s (v3 requires [0])" % (STAGE, seeds))
    head = C.git_head()
    branch = C.git_branch()
    if not C.repo_clean():
        fail("working tree is not clean; refusing to measure uncommitted source")
    manifest = C.source_manifest()
    identity = experiment_identity(manifest, STAGE, args.variant, seeds, commit=head)
    print("[h6_verify] head=%s branch=%s manifest=%s n_files=%d seeds=%s identity=%s" % (
        head, branch, manifest["manifest_sha256"][:16], manifest["n_files"], seeds,
        identity["identity_hash"][:16]), flush=True)

    art_dir = C.ROOT / "autoresearch-lifecycle" / "verify" / head[:12]
    art_dir.mkdir(parents=True, exist_ok=True)
    result_path = art_dir / "result.json"

    # Idempotent reuse only when the COMPLETE experiment identity matches
    # (source manifest + config + evaluator + dataset + B0 + harness + seeds).
    # Old artifacts lacking identity_hash are never reused.
    def _cache_candidate():
        if result_path.is_file():
            try:
                cached0 = json.loads(result_path.read_text(encoding="utf-8"))
            except Exception:
                cached0 = None
            if (cached0 and cached0.get("ok") and cached0.get("schema_version") in (2, 3, 4)
                    and cached0.get("head") == head
                    and set(seeds).issubset(set(int(x) for x in (cached0.get("seeds") or [])))
                    and cached0.get("experiment_identity_hash") == identity["identity_hash"]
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
                if (c.get("ok") and c.get("schema_version") in (2, 3, 4)
                        and set(seeds).issubset(set(int(x) for x in (c.get("seeds") or [])))
                        and c.get("experiment_identity_hash") == identity["identity_hash"]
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
        projected = project_cached_seeds(cached, seeds, policy=C.CFG.get("gate_policy_version"))
        if projected is None:
            fail("cached artifact cannot satisfy stage seed set %r" % (seeds,))
        if list(projected.get("seeds") or []) != list(seeds):
            print("[h6_verify] projected cached measurement seeds %r -> %r (no retraining)" % (
                cached.get("seeds"), seeds), flush=True)
        cached = projected
        cached["schema_version"] = 4
        cached["seed_policy_version"] = "v3_stage_dependent"
        cached["evidence_scope"] = "single_seed_screening" if len(seeds) == 1 else "two_seed_confirmation"
        cached["experiment_identity"] = identity
        cached["experiment_identity_hash"] = identity["identity_hash"]
        apply_gate_policy(cached)
        C.write_json_atomic(result_path, cached)
        write_report(result_path, cached, head)
        for line in summary_lines(cached):
            print(line, flush=True)
        print("[h6_verify] search_score=%.6f gate_pass=%s artifact=%s" % (
            cached["search_score"], cached.get("gate_pass_10ep"), result_path), flush=True)
        print(json.dumps(final_payload(cached), separators=(",", ":"), sort_keys=True), flush=True)
        return 0

    # 1) Sync exact commit to server, run all (protocol, seed) cells.
    print("[h6_verify] %s begin stage=%s head=%s" % (C.utc_now(), STAGE, head[:12]), flush=True)
    short = head[:12]
    # Kill any leftover remote runner for this sha from a prior timed-out /
    # cancelled attempt BEFORE touching the worktree so two runners never share
    # the same worktree / output dir.
    cleanup_remote_for_sha(short)
    t_sync = time.time()
    wt = C.sync_worktree(head)
    print("[h6_verify] worktree ready in %.1fs: %s" % (time.time() - t_sync, wt), flush=True)
    remote_out = "%s/%s/verify_%s_summary.json" % (C.SERVER["run_root"], short, STAGE)
    C.ssh_run("mkdir -p %s/%s" % (C.SERVER["run_root"], short), timeout=60)
    py = C.server_python()
    cmd = (
        "cd {wt} && LD_LIBRARY_PATH={lib}:$LD_LIBRARY_PATH {py} tools/autoresearch/remote_runner.py "
        "--stage {stage} --variant {variant} --out {out} --protocols {protos} --seeds {seeds} "
        "--gpu-wait-seconds 7200"
    ).format(wt=wt, lib=C.SERVER["env_lib"], py=py, stage=STAGE, variant=args.variant, out=remote_out,
             protos=",".join(PROTOCOLS), seeds=",".join(str(s) for s in seeds))
    try:
        rc, out, err = C.ssh_run_stream(cmd, timeout=7000, log_path=str(art_dir / "remote.log"))
    finally:
        # Local SSH client death / timeout does NOT kill the remote runner.
        # Always reap remote processes for this sha on exit so retries never
        # start a duplicate runner (duplicate training + result races).
        cleanup_remote_for_sha(short)
    if rc == CANDIDATE_CRASH_EXIT:
        fail("CANDIDATE_RUNTIME_ERROR: deterministic candidate-code exception on server (see %s)" % (
            art_dir / "remote.log"))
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
                "terminal_deltas": term,
                # section 6.4: candidate final task accuracy >= matched B0 accuracy
                "terminal_coverage_count": sum(1 for d in term if d >= 0.0),
                "matrix": matrix, "b0_matrix": b0_cell["matrix"],
                "acc_tag_sha256": cell.get("acc_tag_sha256"), "run_dir": cell.get("run_dir"),
                "diag_counts": cell.get("diag_counts"), "identity_audit_subset": cell.get("identity_audit_subset"),
            })
            all_signed.extend(sd.values())

        mean_cand = {m: statistics.mean(x["candidate_metrics"][m] for x in per_seed) for m in METRICS}
        mean_deltas = {d: statistics.mean(x["signed_deltas"][d] for x in per_seed) for d in DELTA_KEYS}
        term_mean = [statistics.mean(x["terminal_deltas"][i] for x in per_seed) for i in range(k)]
        cov_count = sum(1 for d in term_mean if d >= 0.0)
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
        "schema_version": 4, "ok": True, "stage": STAGE, "variant": args.variant,
        "seed_policy_version": "v3_stage_dependent",
        "evidence_scope": "single_seed_screening" if len(seeds) == 1 else "two_seed_confirmation",
        "seeds": seeds, "head": head, "branch": branch,
        "manifest_sha256": manifest["manifest_sha256"], "manifest_n_files": manifest["n_files"],
        "experiment_identity": identity, "experiment_identity_hash": identity["identity_hash"],
        "worktree": wt,
        "remote_run": {"run_root": C.SERVER["run_root"], "started_utc": remote.get("started_utc"),
                       "finished_utc": remote.get("finished_utc")},
        "protocols": protocols_out, "search_score": search_score,
        "measured_utc": C.utc_now(), "elapsed_sec": round(time.time() - t0, 1),
    }
    apply_gate_policy(result)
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
