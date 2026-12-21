#!/usr/bin/env python3
"""H6 multi-protocol 10ep search verify for codex-autoresearch.

Contract (codex-autoresearch metric command):
  * runs at a clean repository HEAD, leaves all git-visible files untouched;
  * exits 0 whenever measurement succeeds, even if the metrics are poor;
  * the final non-empty stdout line is a JSON object with a finite
    ``search_score`` field (--metric-key search_score).

Measurement: the H6-AR candidate arm is evaluated at 10 epochs, seed 0, on the
two repository-registered protocols P0 (T10) and P3 (T20), on the GPU server
through tools/autoresearch/remote_runner.py.  Canonical metrics are recomputed
from the raw task-level acc_tag matrices with src/official_metrics.py and
compared with the protocol/budget/seed-matched official B0-H6WEIGHT reference
stored in tools/autoresearch/reference/.  Full artifacts are written under
the git-ignored autoresearch-lifecycle/verify/<sha>/ directory.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402

STAGE = "10ep"
REQUIRED_CELLS = [("P0", 0), ("P3", 0)]


def fail(msg: str, code: int = 2):
    print("[h6_verify] ERROR: " + msg, flush=True)
    raise SystemExit(code)


def metrics_close(a, b, tol=2e-3):
    return all(abs(float(a[k]) - float(b[k])) <= tol for k in ("A_last", "A_inc", "F_last"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE, choices=[STAGE])
    ap.add_argument("--variant", default=C.CFG["candidate_variant"])
    args = ap.parse_args()

    t0 = time.time()
    head = C.git_head()
    branch = C.git_branch()
    if not C.repo_clean():
        fail("working tree is not clean; refusing to measure uncommitted source")
    manifest = C.source_manifest()
    print("[h6_verify] head=%s branch=%s manifest=%s n_files=%d" % (
        head, branch, manifest["manifest_sha256"][:16], manifest["n_files"]), flush=True)

    art_dir = C.ROOT / "autoresearch-lifecycle" / "verify" / head[:12]
    art_dir.mkdir(parents=True, exist_ok=True)
    result_path = art_dir / "result.json"

    # Idempotent reuse: verify is a pure function of (algorithm source
    # manifest, stage, variant).  A cached ok artifact for the same commit OR
    # for another commit whose measured source manifest is byte-identical
    # (e.g. a harness-only commit) is reused.  Provenance of the actual
    # measured commit is preserved in the artifact.
    def _cache_candidate():
        if result_path.is_file():
            try:
                cached0 = json.loads(result_path.read_text(encoding="utf-8"))
            except Exception:
                cached0 = None
            if (cached0 and cached0.get("ok") and cached0.get("head") == head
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
                if (c.get("ok") and c.get("manifest_sha256") == manifest["manifest_sha256"]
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
                "measured_head": measured_head,
                "reused_for_head": head,
                "reason": "identical algorithm source manifest; harness-only commit difference",
                "source_manifest_sha256": manifest["manifest_sha256"],
            }
            C.write_json_atomic(result_path, reused)
            cached = reused
            print("[h6_verify] reused measurement from %s for identical source manifest (measured_head=%s)" % (
                head[:12], str(measured_head)[:12]), flush=True)
        else:
            print("[h6_verify] reusing cached artifact for %s" % head[:12], flush=True)
        for proto in ("P0", "P3"):
            po = cached["protocols"][proto]
            cm = po["candidate_metrics"]
            sd = po["signed_deltas"]
            print("[h6_verify] %s s0 A_last=%.3f (d=%+.3f) A_inc=%.3f (d=%+.3f) F_last=%.3f (d=%+.3f) coverage=%d/%d" % (
                proto, cm["A_last"], sd["d_A_last"], cm["A_inc"], sd["d_A_inc"], cm["F_last"], sd["d_F_last"],
                po["terminal_coverage_count"], C.CFG["protocols"][proto]["num_tasks"]), flush=True)
        final = {
            "search_score": round(cached["search_score"], 6),
            "gate_pass": bool(cached.get("gate_pass_10ep")),
            "P0": {k: round(cached["protocols"]["P0"]["signed_deltas"][k], 4) for k in ("d_A_last", "d_A_inc", "d_F_last")},
            "P3": {k: round(cached["protocols"]["P3"]["signed_deltas"][k], 4) for k in ("d_A_last", "d_A_inc", "d_F_last")},
        }
        print("[h6_verify] search_score=%.6f gate_pass=%s artifact=%s" % (
            cached["search_score"], cached.get("gate_pass_10ep"), result_path), flush=True)
        print(json.dumps(final, separators=(",", ":"), sort_keys=True), flush=True)
        return 0

    # 1) Sync the exact commit to the server and materialize a clean worktree.
    wt = C.sync_worktree(head)
    short = head[:12]
    remote_out = "%s/%s/verify_%s_summary.json" % (C.SERVER["run_root"], short, STAGE)
    remote_mkdir = "mkdir -p %s/%s" % (C.SERVER["run_root"], short)
    C.ssh_run(remote_mkdir, timeout=60)
    py = C.server_python()
    cmd = (
        "cd {wt} && LD_LIBRARY_PATH={lib}:$LD_LIBRARY_PATH {py} tools/autoresearch/remote_runner.py "
        "--stage {stage} --variant {variant} --out {out} --protocols P0,P3 --seeds 0 "
        "--gpu-wait-seconds 7200"
    ).format(wt=wt, lib=C.SERVER["env_lib"], py=py, stage=STAGE, variant=args.variant, out=remote_out)
    rc, out, err = C.ssh_run_stream(cmd, timeout=5400, log_path=str(art_dir / "remote.log"))
    if rc != 0:
        fail("remote stage run exited %s; see %s" % (rc, art_dir / "remote.log"))
    try:
        remote = C.fetch_remote_json(remote_out)
    except Exception as exc:  # noqa: BLE001
        fail("cannot fetch remote summary: %r" % (exc,))

    cells = {(c["protocol"], int(c["seed"])): c for c in remote.get("cells", [])}
    missing = [k for k in REQUIRED_CELLS if k not in cells]
    if missing:
        fail("missing cells: %s (failed=%s)" % (missing, json.dumps(remote.get("failed"))))

    b0 = C.load_b0_reference(STAGE)
    protocols_out = {}
    all_signed_deltas = []
    for proto, seed in REQUIRED_CELLS:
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
        cc = C.protocol_class_counts(proto)
        k = C.CFG["protocols"][proto]["num_tasks"]
        if len(matrix) != k or any(len(r) != k for r in matrix):
            fail("cell %s s%d matrix shape invalid" % (proto, seed))
        if not all(math.isfinite(float(v)) for r in matrix for v in r):
            fail("cell %s s%d matrix has non-finite entries" % (proto, seed))
        canon = C.official_metrics(matrix, cc)
        summary_metrics = cell["metrics"]
        if not metrics_close(canon, summary_metrics):
            fail("canonical recompute disagrees with summary for %s s%d: %s vs %s" % (
                proto, seed, {x: canon[x] for x in ("A_last", "A_inc", "F_last")}, summary_metrics))

        b0_cell = b0[proto][str(seed)]
        b0_metrics = {x: float(b0_cell[x]) for x in ("A_last", "A_inc", "F_last")}
        b0_canon = C.official_metrics(b0_cell["matrix"], cc)
        if not metrics_close(b0_canon, b0_metrics):
            fail("B0 reference %s s%d fails canonical consistency" % (proto, seed))

        cand_metrics = {x: float(canon[x]) for x in ("A_last", "A_inc", "F_last")}
        deltas = {
            "d_A_last": cand_metrics["A_last"] - b0_metrics["A_last"],
            "d_A_inc": cand_metrics["A_inc"] - b0_metrics["A_inc"],
            "d_F_last": b0_metrics["F_last"] - cand_metrics["F_last"],
        }
        final_row = [float(v) for v in matrix[-1]]
        b0_final = [float(v) for v in b0_cell["matrix"][-1]]
        terminal_deltas = [final_row[i] - b0_final[i] for i in range(k)]
        coverage_count = sum(1 for d in terminal_deltas if d > 0.0)
        required = C.CFG["coverage_required"][proto]
        protocols_out[proto] = {
            "seed": seed,
            "candidate_metrics": cand_metrics,
            "b0_metrics": b0_metrics,
            "signed_deltas": deltas,
            "terminal_deltas": terminal_deltas,
            "terminal_coverage_count": coverage_count,
            "terminal_coverage_required": required,
            "terminal_coverage": coverage_count / float(k),
            "coverage_pass": coverage_count >= required,
            "metrics_pass": all(v > 0.0 for v in deltas.values()),
            "matrix": matrix,
            "b0_matrix": b0_cell["matrix"],
            "acc_tag_sha256": cell.get("acc_tag_sha256"),
            "run_dir": cell.get("run_dir"),
            "diag_counts": cell.get("diag_counts"),
            "identity_audit_subset": cell.get("identity_audit_subset"),
        }
        all_signed_deltas.extend(deltas.values())

    if len(all_signed_deltas) != 6:
        fail("expected 6 signed deltas, got %d" % len(all_signed_deltas))
    search_score = sum(all_signed_deltas) / float(len(all_signed_deltas))
    if not math.isfinite(search_score):
        fail("non-finite search_score")
    gate_pass = all(
        protocols_out[p]["metrics_pass"] and protocols_out[p]["coverage_pass"] for p in ("P0", "P3")
    )

    result = {
        "schema_version": 1,
        "ok": True,
        "stage": STAGE,
        "variant": args.variant,
        "head": head,
        "branch": branch,
        "manifest_sha256": manifest["manifest_sha256"],
        "manifest_n_files": manifest["n_files"],
        "worktree": wt,
        "remote_run": {
            "run_root": C.SERVER["run_root"],
            "started_utc": remote.get("started_utc"),
            "finished_utc": remote.get("finished_utc"),
        },
        "protocols": protocols_out,
        "search_score": search_score,
        "gate_pass_10ep": gate_pass,
        "gate_rule": "experiment_protocol_9.2 (all three metrics strictly > B0 and terminal coverage >= 70% on both P0 and P3; seed 0)",
        "measured_utc": C.utc_now(),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    C.write_json_atomic(result_path, result)

    for proto in ("P0", "P3"):
        po = protocols_out[proto]
        cm = po["candidate_metrics"]
        sd = po["signed_deltas"]
        print("[h6_verify] %s s0 A_last=%.3f (d=%+.3f) A_inc=%.3f (d=%+.3f) F_last=%.3f (d=%+.3f) coverage=%d/%d pass=%s" % (
            proto, cm["A_last"], sd["d_A_last"], cm["A_inc"], sd["d_A_inc"], cm["F_last"], sd["d_F_last"],
            po["terminal_coverage_count"], C.CFG["protocols"][proto]["num_tasks"],
            po["metrics_pass"] and po["coverage_pass"]), flush=True)
    print("[h6_verify] search_score=%.6f gate_pass=%s artifact=%s" % (search_score, gate_pass, result_path), flush=True)

    final = {
        "search_score": round(search_score, 6),
        "gate_pass": bool(gate_pass),
        "P0": {k: round(protocols_out["P0"]["signed_deltas"][k], 4) for k in ("d_A_last", "d_A_inc", "d_F_last")},
        "P3": {k: round(protocols_out["P3"]["signed_deltas"][k], 4) for k in ("d_A_last", "d_A_inc", "d_F_last")},
    }
    print(json.dumps(final, separators=(",", ":"), sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
