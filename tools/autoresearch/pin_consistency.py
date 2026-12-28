#!/usr/bin/env python3
"""Identity-pin consistency helper (CRLF->LF normalized SHA256).

Why this exists
---------------
`identity_pins.json` is copied into every candidate branch by the Controller's
harness sync.  `lifecycle.validate_candidate_diff` checks the candidate tree's
own pinned files against that same pins file.  If an infrastructure change edits
any pinned file (e.g. lifecycle.py / remote_runner.py) without refreshing the
pins, EVERY subsequent candidate is rejected at landing time with
`protected identity files modified`, even when the Worker touched nothing under
`tools/`.  Preflight does not run that check, so the failure only appears after
a full research round and spawns a doomed retry Worker session.

This module provides one shared, fail-closed consistency check used by:
  - Controller startup (non-critical drift auto-healed; critical drift blocks)
  - sync_harness_into_branch (never emit a candidate base with stale pins)
  - preflight_task (early Worker-side diagnostic)
  - refresh_identity_pins.py CLI (operator pre-commit check / refresh)
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import time

PINS_REL = "tools/autoresearch/identity_pins.json"
TOOLS_PREFIX = "tools/autoresearch/"


def add_tools_prefix(snapshot: dict) -> dict:
    """Re-key a harness-dir-relative snapshot to repo-relative paths.

    ``lifecycle._harness_snapshot()`` keys files relative to
    ``tools/autoresearch`` (e.g. ``lifecycle.py``), while pins and this module
    are repo-relative (``tools/autoresearch/lifecycle.py``).  Passing the raw
    snapshot to :func:`repair_snapshot` raised
    ``harness snapshot missing tools/autoresearch/identity_pins.json`` and took
    the Controller down (INFRA BLOCKED).  Callers must convert with this helper
    before pin checks and back with :func:`strip_tools_prefix` for file writes.
    """
    return {(k if k.startswith(TOOLS_PREFIX) else TOOLS_PREFIX + k): v
            for k, v in snapshot.items()}


def strip_tools_prefix(snapshot: dict) -> dict:
    """Inverse of :func:`add_tools_prefix` (keys relative to tools/autoresearch)."""
    return {(k[len(TOOLS_PREFIX):] if k.startswith(TOOLS_PREFIX) else k): v
            for k, v in snapshot.items()}


def normalized_sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def read_pins_from_snapshot(snapshot: dict) -> dict:
    raw = snapshot.get(PINS_REL)
    if raw is None:
        raise RuntimeError("harness snapshot missing %s" % PINS_REL)
    return json.loads(raw.decode("utf-8"))


def check_snapshot_pins(snapshot: dict) -> tuple[bool, list[tuple[str, str, str]]]:
    """Return (ok, [(rel, pinned_sha, actual_sha), ...]) for a harness snapshot."""
    pins = read_pins_from_snapshot(snapshot)
    bad = []
    for rel, expected in sorted((pins.get("files") or {}).items()):
        if not rel.startswith(TOOLS_PREFIX):
            # Harness snapshots only cover tools/autoresearch; repo-level pins
            # (src/, fsccl74/) are checked by check_tree_pins on full trees.
            continue
        data = snapshot.get(rel)
        if data is None:
            bad.append((rel, str(expected), "MISSING"))
            continue
        got = normalized_sha(data)
        if got != str(expected):
            bad.append((rel, str(expected), got))
    return (not bad), bad


def check_tree_pins(root: pathlib.Path) -> tuple[bool, list[tuple[str, str, str]]]:
    root = pathlib.Path(root)
    pins_p = root / PINS_REL
    if not pins_p.is_file():
        return False, [(PINS_REL, "present", "MISSING")]
    pins = json.loads(pins_p.read_text(encoding="utf-8"))
    bad = []
    for rel, expected in sorted((pins.get("files") or {}).items()):
        fp = root / rel
        if not fp.is_file():
            bad.append((rel, str(expected), "MISSING"))
            continue
        got = normalized_sha(fp.read_bytes())
        if got != str(expected):
            bad.append((rel, str(expected), got))
    return (not bad), bad


def refresh_pins_obj(pins: dict, data_reader, note: str | None = None) -> tuple[dict, list[tuple[str, str, str]]]:
    """Return refreshed pins dict and the list of updated (rel, old, new)."""
    pins = json.loads(json.dumps(pins))
    changed = []
    for rel, expected in sorted((pins.get("files") or {}).items()):
        data = data_reader(rel)
        if data is None:
            continue  # missing file is a separate fail-closed condition
        got = normalized_sha(data)
        if got != str(expected):
            changed.append((rel, str(expected), got))
            pins["files"][rel] = got
    if changed or note:
        pins["generated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        pins["note"] = (str(pins.get("note") or "") +
                        (" | " + note if note else "")).strip(" |")
    return pins, changed


def check_critical_mismatches(bad: list[tuple[str, str, str]], critical_paths) -> list[str]:
    crit = set(critical_paths or ())
    return [rel for rel, _exp, _got in bad if rel in crit]


def repair_snapshot(snapshot: dict, critical_paths, note: str) -> tuple[dict, list[tuple[str, str, str]]]:
    """Fail-closed on critical drift; auto-heal non-critical drift in snapshot."""
    ok, bad = check_snapshot_pins(snapshot)
    if ok:
        return snapshot, []
    crit = check_critical_mismatches(bad, critical_paths)
    if crit:
        raise RuntimeError("critical identity pin drift (scientific/evaluator semantics): %s" % crit)
    pins = read_pins_from_snapshot(snapshot)
    refreshed, changed = refresh_pins_obj(
        pins, lambda rel: snapshot.get(rel), note=note)
    snapshot = dict(snapshot)
    snapshot[PINS_REL] = (json.dumps(refreshed, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return snapshot, changed
