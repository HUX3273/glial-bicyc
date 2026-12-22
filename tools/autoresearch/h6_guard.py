#!/usr/bin/env python3
"""H6 correctness guard for Executor-native autoresearch (formerly codex-autoresearch).

Runs only after verify reports an improved search_score.  It protects code and
evaluation identity, mechanism activation, numerical validity and unit-test
health.  A merely poor metric is NOT a guard failure; discarded hypotheses are
normal research outcomes.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402

STAGE = "10ep"
FORBIDDEN_PATTERNS = [
    ("task_id", re.compile(r"\btask_id\b")),
    ("task_position", re.compile(r"\btask_position\b")),
    ("old_images", re.compile(r"\bold_images?\b")),
    ("exemplar_memory", re.compile(r"\bexemplar_memory\b")),
    ("tiny_imagenet", re.compile(r"\b(TinyImageNet|tiny_imagenet)\b")),
    ("task_count_protocol_branch", re.compile(r"\bnum_tasks\s*==\s*(10|20)\b")),
    ("protocol_literal_branch", re.compile(r"(==|!=)\s*[\"']P[03][\"']|[\"']P[03][\"']\s*(==|!=)")),
]
MUTABLE_PREFIXES = tuple(C.CFG["mutable_scope"])


def fail(msg: str, code: int = 1):
    print("[h6_guard] FAIL: " + msg, flush=True)
    raise SystemExit(code)


def scan_diff(head: str):
    diff = C.git("diff", "--unified=0", "HEAD~1", "HEAD", "--", "src/approach", "fsccl74")
    hits = []
    cur_file = ""
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        added = line[1:]
        stripped = added.lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        for name, rx in FORBIDDEN_PATTERNS:
            if rx.search(added):
                hits.append({"file": cur_file, "pattern": name, "line": added[:200]})
    return hits


def changed_paths(head: str):
    out = C.git("diff", "--name-only", "HEAD~1", "HEAD")
    return [p.strip() for p in out.splitlines() if p.strip()]


def load_mechanism_spec(head: str):
    """Read the H6_MECHANISM_EVIDENCE JSON block from candidate cards in the diff."""
    out = C.git("diff", "--name-only", "HEAD~1", "HEAD")
    cards = [p.strip() for p in out.splitlines() if p.strip().startswith("research/h6_autoresearch/candidate_cards/") and p.strip().endswith(".md")]
    specs = []
    for rel in cards:
        try:
            text = C.git("show", "%s:%s" % (head, rel))
        except Exception:
            continue
        m = re.search(r"<!--\s*H6_MECHANISM_EVIDENCE\s*(\{.*?\})\s*-->", text, re.S)
        if not m:
            continue
        try:
            specs.append((rel, json.loads(m.group(1))))
        except Exception as exc:  # noqa: BLE001
            specs.append((rel, {"__parse_error__": str(exc)}))
    if not specs:
        return None, []
    return specs[-1][1], specs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default=STAGE, choices=[STAGE])
    args = ap.parse_args()
    t0 = time.time()
    head = C.git_head()
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        print("[h6_guard] %-28s %s %s" % (name, "PASS" if ok else "FAIL", detail), flush=True)
        return bool(ok)

    art_dir = C.ROOT / "autoresearch-lifecycle" / "verify" / head[:12]
    rpath = art_dir / "result.json"
    result = None
    if rpath.is_file():
        result = json.loads(rpath.read_text(encoding="utf-8"))
    ok_all = check("verify_artifact", bool(result and result.get("ok") and result.get("head") == head),
                   str(rpath))
    if not ok_all:
        fail("verify artifact missing or mismatched for HEAD %s" % head)

    # 1) protected identity pins
    pins_path = C.TOOLS / "identity_pins.json"
    pins = json.loads(pins_path.read_text(encoding="utf-8"))
    bad = []
    for rel, expected in sorted(pins["files"].items()):
        p = C.ROOT / rel
        actual = C.sha256_text_normalized(p) if p.is_file() else "<missing>"
        if actual != expected:
            bad.append("%s: %s != %s" % (rel, actual[:12], expected[:12]))
    check("identity_pins", not bad, "; ".join(bad) if bad else "%d files pinned" % len(pins["files"]))

    # 2) change scope + forbidden-pattern scan.
    # During baseline verification (skill init, before run.json exists) HEAD is
    # the foundation/setup commit, whose parent legitimately contains harness
    # files outside the worker scope; the scope check therefore only applies
    # to trial commits of an active run.
    baseline_mode = not (C.ROOT / "autoresearch-results" / "run.json").is_file()
    names = changed_paths(head)
    if baseline_mode:
        check("scope_paths", True, "baseline commit (scope check applies to trial commits only)")
    else:
        outside = [n for n in names if not any(n == p or n.startswith(p.rstrip("/") + "/") or n.startswith(p) for p in MUTABLE_PREFIXES)]
        check("scope_paths", not outside, "changed=%d outside=%s" % (len(names), outside[:5]))
    hits = scan_diff(head)
    check("forbidden_scan", not hits, json.dumps(hits[:4]))

    # 3) per-protocol / per-seed identity, activation and result validity
    ok_proto = True
    detail = []
    seeds_cfg = R.seed_policy_for_stage("10ep", C.CFG)
    if seeds_cfg != [0] or [int(x) for x in (result.get("seeds") or [])] != seeds_cfg:
        ok_proto = False
        detail.append("seed policy mismatch: result=%r cfg=%r (10ep requires [0])" % (result.get("seeds"), seeds_cfg))
    for proto in ("P0", "P3"):
        po = (result.get("protocols") or {}).get(proto)
        if not po:
            ok_proto = False
            detail.append("%s missing" % proto)
            continue
        cc = C.protocol_class_counts(proto)
        per = po.get("per_seed") or []
        got_seeds = sorted(int(x.get("seed")) for x in per)
        if got_seeds != sorted(seeds_cfg):
            ok_proto = False
            detail.append("%s per_seed seeds %r != %r" % (proto, got_seeds, seeds_cfg))
            continue
        for ps in per:
            seed = ps.get("seed")
            ident = ps.get("identity_audit_subset") or {}
            if ident.get("frozen_base_hash") != C.CFG["frozen_base_hash"]:
                ok_proto = False
                detail.append("%s s%s frozen_base_hash mismatch" % (proto, seed))
            cand_keys = ident.get("candidate_keys") or {}
            if cand_keys.get("GLIA_H6_VARIANT") != result.get("variant"):
                ok_proto = False
                detail.append("%s s%s variant key %r" % (proto, seed, cand_keys.get("GLIA_H6_VARIANT")))
            counts = ps.get("diag_counts") or {}
            if not all(int(counts.get(k, 0)) > 0 for k in ("pgq", "pgq_eval", "lebt", "apg")):
                ok_proto = False
                detail.append("%s s%s inactive diag %s" % (proto, seed, counts))
            m = ps.get("candidate_metrics") or {}
            try:
                canon = C.official_metrics(ps["matrix"], cc)
            except Exception as exc:  # noqa: BLE001
                ok_proto = False
                detail.append("%s s%s canonical error %r" % (proto, seed, exc))
                continue
            if any(abs(float(canon[k]) - float(m.get(k, float("nan")))) > 2e-3 for k in ("A_last", "A_inc", "F_last")):
                ok_proto = False
                detail.append("%s s%s metric mismatch" % (proto, seed))
    check("protocol_identity_activation", ok_proto, "; ".join(detail) if detail else "P0,P3 ok")

    # 3b) algorithm-change presence (a pure docs/tools edit is never a candidate)
    src_changes = [n for n in names if n.startswith("src/approach/")]
    if baseline_mode:
        check("algorithm_change_present", True, "baseline commit (no candidate mechanism required)")
    else:
        check("algorithm_change_present", bool(src_changes),
              "%d src/approach files changed: %s" % (len(src_changes), src_changes[:5]))

    # 3c) mechanism-effect evidence: declared counters must be non-zero on all cells
    spec, all_specs = load_mechanism_spec(head)
    malformed = [p for p, sp in all_specs if isinstance(sp, dict) and sp.get("__parse_error__")]
    cells = []
    for proto in ("P0", "P3"):
        po = (result.get("protocols") or {}).get(proto) or {}
        for ps in po.get("per_seed") or []:
            cells.append({"label": "%s s%s" % (proto, ps.get("seed")), "diag_counts": ps.get("diag_counts") or {}})
    mech_ok, mech_detail = R.evaluate_mechanism_evidence(spec, cells)
    if malformed:
        mech_ok = False
        mech_detail.append("malformed spec block in %s" % malformed)
    check("mechanism_effect_evidence", mech_ok, "; ".join(str(x) for x in mech_detail)[:800])

    # 4) CPU test suite on the server worktree (the exact synced source)
    wt = result.get("worktree")
    test_cmd = (
        "cd {wt} && PYTHONPATH=src LD_LIBRARY_PATH={lib}:$LD_LIBRARY_PATH {py} -m unittest discover -s tests"
    ).format(wt=wt, lib=C.SERVER["env_lib"], py=C.server_python())
    rc, out, err = C.ssh_run_stream(test_cmd, timeout=2400, log_path=str(art_dir / "guard_tests.log"), prefix="[tests]", quiet=True)
    tail = (out.strip().splitlines() or [""])[-1]
    check("unit_tests", rc == 0, "rc=%s %s" % (rc, tail[-160:]))

    ok_all = all(c["ok"] for c in checks)
    summary = {"guard": "pass" if ok_all else "fail", "head": head, "checks": checks,
               "elapsed_sec": round(time.time() - t0, 1)}
    C.write_json_atomic(art_dir / "guard.json", summary)
    print(json.dumps({"guard": summary["guard"], "failed": [c["name"] for c in checks if not c["ok"]]},
                     separators=(",", ":"), sort_keys=True), flush=True)
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
