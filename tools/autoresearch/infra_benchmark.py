#!/usr/bin/env python3
"""Micro-benchmarks for the H6 autoresearch infrastructure hand-off paths.

Compares the legacy (full-tree re-read/re-hash) in-memory git commit against
the incremental temp-index implementation, and the legacy full-file event-seq
scan against the tail-read cache.  Everything runs in temporary local git
repositories; no network, no GPU, no production state is touched.

Usage::

    python tools/autoresearch/infra_benchmark.py [--json out.json]

The output is used as evidence in INFRASTRUCTURE_TEST_REPORT.md.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import evidence_sync as E  # noqa: E402


def _git(repo, *args, **kw):
    return subprocess.run(["git"] + list(args), cwd=str(repo), check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw).stdout


def _init(repo):
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "bench@example.com")
    _git(repo, "config", "user.name", "bench")


def legacy_make_commit(repo, branch, files_fullpath, message):
    """Verbatim copy of the pre-hardening _make_commit (full tree read/hash)."""
    old = None
    rc, out, _ = E._git(["rev-parse", "--verify", "refs/heads/" + branch], repo, check=False)
    if rc == 0:
        old = out.decode().strip()
    existing = E._read_tree_files(repo, old)
    for path, data in files_fullpath.items():
        existing[path] = data if isinstance(data, bytes) else str(data).encode("utf-8")
    root = {}

    def blob_sha(data):
        _, out, _ = E._git(["hash-object", "-w", "--stdin"], repo, input_bytes=data)
        return out.decode().strip()

    for rel, data in existing.items():
        parts = rel.split("/")
        node = root
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = data

    def make_tree(node):
        entries = []
        for name in sorted(node):
            val = node[name]
            if isinstance(val, dict):
                entries.append("040000 tree %s\t%s" % (make_tree(val), name))
            else:
                entries.append("100644 blob %s\t%s" % (blob_sha(val), name))
        payload = ("\n".join(entries) + "\n").encode()
        _, out, _ = E._git(["mktree"], repo, input_bytes=payload)
        return out.decode().strip()

    tree = make_tree(root)
    args = ["commit-tree", tree, "-m", message]
    if old:
        args = ["commit-tree", tree, "-p", old, "-m", message]
    _, out, _ = E._git(args, repo)
    commit = out.decode().strip()
    _git(repo, "update-ref", "refs/heads/" + branch, commit)
    return commit


def bench_commit(n_files=120, bundle_files=14, rounds=2):
    tmp = tempfile.TemporaryDirectory(prefix="h6_bench_commit_")
    try:
        repo = pathlib.Path(tmp.name)
        _init(repo)
        for i in range(n_files):
            p = repo / "research" / "h6_autoresearch" / "candidates" / ("C%03d" % (i // 20)) / "10ep" / ("f%03d.json" % i)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"i": i, "payload": "x" * 8000}), encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "base")
        _git(repo, "branch", "bench-evidence")

        def bundle(i):
            return {"research/h6_autoresearch/candidates/CX/10ep/new_%02d.json" % i:
                    json.dumps({"i": i, "payload": "y" * 8000}).encode()}

        old_times = []
        new_times = []
        for r in range(rounds):
            _git(repo, "update-ref", "refs/heads/bench-evidence", _git(repo, "rev-parse", "HEAD").decode().strip())
            t0 = time.time(); legacy_make_commit(repo, "bench-evidence", bundle(r), "old"); old_times.append(time.time() - t0)
            _git(repo, "update-ref", "refs/heads/bench-evidence", _git(repo, "rev-parse", "HEAD").decode().strip())
            t0 = time.time(); E._make_commit(repo, "bench-evidence", bundle(r), "new"); new_times.append(time.time() - t0)
        return {
            "n_files": n_files, "bundle_files": bundle_files, "rounds": rounds,
            "legacy_seconds": round(sum(old_times) / len(old_times), 3),
            "incremental_seconds": round(sum(new_times) / len(new_times), 3),
            "speedup": round((sum(old_times) / len(old_times)) / max(1e-9, sum(new_times) / len(new_times)), 1),
        }
    finally:
        tmp.cleanup()


def bench_event_seq(events=20000, rounds=30):
    """Legacy _last_seq reads the whole file per event; new code reads the tail."""
    tmp = tempfile.TemporaryDirectory(prefix="h6_bench_seq_")
    try:
        path = pathlib.Path(tmp.name) / "EVENT_LOG.jsonl"
        with open(path, "w", encoding="utf-8") as fh:
            for i in range(events):
                fh.write(json.dumps({"seq": i + 1, "event": "E", "payload": "x" * 200}) + "\n")
        legacy_times = []
        for _ in range(rounds):
            t0 = time.time()
            data = path.read_bytes()
            last = 0
            for raw in reversed(data.splitlines()):
                try:
                    last = int(json.loads(raw.decode()).get("seq", 0))
                except Exception:
                    last = 0
                break
            legacy_times.append(time.time() - t0)
        import state_machine as SM
        cfg = {"live_policy": {"branch": "bench-live", "heartbeat_publish_seconds": 60, "heartbeat_stale_seconds": 900}}
        live = SM.LiveState(pathlib.Path(tmp.name), cfg=cfg, repo=pathlib.Path(tmp.name), publish_enabled=False)
        new_times = []
        for _ in range(rounds):
            live._seq = None
            t0 = time.time(); live._last_seq(); new_times.append(time.time() - t0)
        return {
            "events": events, "rounds": rounds,
            "legacy_seconds": round(sum(legacy_times) / len(legacy_times), 4),
            "tail_seconds": round(sum(new_times) / len(new_times), 4),
            "speedup": round((sum(legacy_times) / len(legacy_times)) / max(1e-9, sum(new_times) / len(new_times)), 1),
        }
    finally:
        tmp.cleanup()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args(argv)
    out = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "commit_benchmark": bench_commit(),
        "event_seq_benchmark": bench_event_seq(),
    }
    text = json.dumps(out, indent=1, sort_keys=True)
    print(text)
    if args.json:
        pathlib.Path(args.json).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
