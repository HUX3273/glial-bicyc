#!/usr/bin/env python3
"""Persistent scientific research memory for Executor-native Autoresearch.

Four durable documents are loaded into every research-agent invocation and
updated only from validated, Controller-checked agent outputs:

  RESEARCH_CONSTITUTION.md    permanent goals, constraints, evaluation contract
  H6_CURRENT_ARCHITECTURE.md  actual current H6 source-level architecture
  RESEARCH_KNOWLEDGE.md       accumulated validated/falsified findings, pitfalls,
                              unresolved questions, directions not to repeat
  CANDIDATE_HISTORY.md        concise index of every candidate, code identity,
                              stages, outcomes and immutable evidence locations

Canonical local copies live in the git-ignored lifecycle area
(``autoresearch-lifecycle/memory/``).  They are snapshotted to the dedicated
GitHub branch ``autoresearch-memory`` under ``research/h6_autoresearch/`` via
in-memory git trees (no working-tree mutation), with the same remote read-back
verification used by evidence_sync.  They are NEVER mixed with immutable raw
experiment evidence or with the frequently updated live status snapshot.

Append-only discipline for knowledge: new increments are appended with a
deterministic marker per (candidate, stage, result digest); duplicates are
ignored; historical increments are never rewritten.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import evidence_sync as E  # noqa: E402

MEMORY_FILES = [
    "RESEARCH_CONSTITUTION.md",
    "H6_CURRENT_ARCHITECTURE.md",
    "RESEARCH_KNOWLEDGE.md",
    "CANDIDATE_HISTORY.md",
]
BRANCH_DEFAULT = "autoresearch-memory"
PREFIX = "research/h6_autoresearch/"


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def memory_dir(lifecycle_dir):
    return pathlib.Path(lifecycle_dir) / "memory"


def _cfg():
    return (C.CFG.get("research_memory") or {})


def _branch():
    return _cfg().get("branch", BRANCH_DEFAULT)


def sha256_text(text):
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# Seed documents
# --------------------------------------------------------------------------
CONSTITUTION = """# H6 Research Constitution

Permanent non-negotiable contract for autonomous H6 research.

## Research target
H6-based continual-learning algorithm that improves cross-protocol
generalization and long-horizon stability over the frozen B0-H6WEIGHT model
(matched official evaluator, protocol, budget and seed).  Improvements on one
protocol or short budget are not generalization evidence.

## Registered protocols
- P0: T10 — 10 tasks x 10 classes.
- P3: T20 — 20 tasks x 5 classes.
- P1/P2 are not defined by this repository and must never be used.

## Stage-dependent experiment budget (authoritative: stage_config.json)
| stage | seeds | cells |
|---|---|---|
| 10ep screening | [0] | P0_s0, P3_s0 |
| 30ep confirmation | [0] | P0_s0, P3_s0 |
| 200ep final validation | [0, 1] | P0_s0, P0_s1, P3_s0, P3_s1 |

Seed 1 is prohibited at 10ep/30ep; seeds 2/3 are prohibited everywhere.
Candidate and official B0 must be paired on protocol, budget and seed.
10ep/30ep are single-seed screening/confirmation evidence only and must never
be described as cross-seed robustness or statistical significance.

## Gates (Controller-owned, authoritative; Agent cannot change them)
Strict gate policy v3_strict (effective 2026-12-23; applies at 10ep, 30ep and 200ep):
- All six P0/P3 signed deltas (A_last, A_inc, F_last) must be strictly > 0
  (A_last/A_inc above matched B0-H6WEIGHT, F_last below it) AND terminal task
  coverage must be >= 80% on both protocols (P0 >= 8/10, P3 >= 16/20).
- 10ep: seed0 only; any tie or single negative metric fails.
- 30ep: seed0 only; any tie or single negative metric fails.
- 200ep: two-seed (0,1) mean all six deltas strictly > 0 AND each seed
  individually >= 80% terminal coverage on P0 and P3.
Ties fail; there is no partial-victory threshold and no cross-protocol or
cross-metric compensation. The v2 staged gates (catastrophic margins, partial
positive counts, 50% coverage) are superseded and kept only to re-judge
archived artifacts.
Report per-seed numbers and raw acc_tag matrices; never substitute
F9/F10/F19/F20 for F_last.

## Hard algorithm constraints
Must remain H6-based.  Never introduce: task_id dependence, task-position
dependence, future information, old-sample replay/exemplars, protocol-specific
manually tuned parameters, changes to official B0, changes to official task
split/order, replacement of the canonical evaluator (src/official_metrics.py),
or edits to immutable harness/config files.  Do not run GPU training yourself:
the Controller schedules registered experiments.

## Roles
- Executor-native Agent: scientific reasoning, candidate design, implementation.
- Controller: deterministic process/state machine, Git identity, experiments,
  gates, evidence sync, retries and final acceptance.
- Research Brain: higher-level scientific direction, can HOLD/STOP at any time.

## Historical evidence is immutable
C001-C005 results are frozen historical records (C005: recovered read-only from
original two-seed artifacts; never rerun or relabeled under newer seed policy).
"""

ARCHITECTURE = """# H6 Current Architecture (source-level reference)

Referenced candidate scope: `src/approach`, `fsccl74/run_h6_reset.py`, `tests`,
`research/h6_autoresearch`.  Protected/immutable: `tools/autoresearch/*`,
`src/official_metrics.py`, `src/datasets/dataset_config.py`,
`fsccl74/run_b0_official.py`.  The repository itself is the source of truth;
read the actual files before designing a mechanism.

## Entry and arm identity
- `fsccl74/run_h6_reset.py` constructs the H6 arm; `--h6-variant H6-AR` is the
  research entry.  The clean foundation is QMC-GC + C003 discriminative LEBT
  basis + native APG ON.  Any algorithm change must preserve the registered
  variant key `GLIA_H6_VARIANT` identity for the official metrics audit.

## Mechanism modules (inspect current code for exact signatures)
- `src/approach/bicyc_lebt.py`, `bicyc_lebt_apg.py`: boundary-local A-map /
  optimizer continuity, LEBT basis geometry, native APG routing.
- `src/approach/pgq_state.py`: prototypical Gaussian queue state, support
  routing, old-class Gaussian transport and moment accumulation.
- `src/approach/` may contain additional modules added by candidates; read the
  current diff from the foundation rather than relying on this summary.
- `fsccl61/pipeline` / `fsccl74`: training pipeline and evaluation glue; do
  not edit these unless explicitly inside approved mutable scope (only
  `fsccl74/run_h6_reset.py` is approved).

## Evaluation identity
- Canonical metrics are recomputed from raw task-level `acc_tag` matrices by
  `src/official_metrics.py`; `metric_definition_version` and `frozen_base_hash`
  live in `tools/autoresearch/stage_config.json`.
- Mechanism telemetry (`diag_counts`) must show that the new term is actually
  non-zero (activation counters plus effect counters on every per-seed cell).
- Candidate card must declare `<!-- H6_MECHANISM_EVIDENCE {...} -->` with
  hypothesis, activation_counts, effect_counters and falsifier.

## Known engineering pitfalls from earlier candidates
- Optimizer/scheduler reset and per-boundary step partition differ between
  protocols (P0 9x255 vs P3 19x120); mechanism must be protocol-generic.
- Fit/apply support mismatch (fitting A on current-task pairs then applying to
  old-Gaussian support) produced regressions; check support extrapolation.
- Scalar search_score can look positive while one protocol regresses; gates
  evaluate all six protocol-metric cells.
- Evidence sync uses branch `autoresearch-evidence`; live status uses branch
  `autoresearch-live`; never edit historical bundles.
"""

KNOWLEDGE_INITIAL = """# H6 Research Knowledge (accumulated, append-only increments)

This document records scientific knowledge, not raw experimental data.  Every
claim must distinguish verified fact, derivation, experimental observation,
hypothesis and unresolved question.  Raw matrices remain on
`autoresearch-evidence`.

## Baseline knowledge (from frozen historical candidates C001-C005)

### Verified experimental facts (historical policies, do not relabel)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed
  30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003,
  F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372,
  F_last +0.095 (coverage 13/20).  Affine anchor re-parameterization did not
  produce protocol-general long-horizon gains.
- C005 (A-map continuity / momentum-carry family, v2 policy, historical 2-seed):
  10ep PASSED (P0/P3 all six mean deltas positive, coverage 7/10 and 15/20);
  30ep FAILED confirmation: P0 mean A_last -0.290, A_inc +0.022, F_last -0.590,
  coverage 4/10 (0.40 < 0.50); P3 mean A_last +0.960, A_inc +0.358,
  F_last +0.035, coverage 13/20.  Lesson: short-horizon screening gain did not
  survive 30ep; P0 long-horizon degradation and terminal coverage loss are the
  bottleneck, not P3.
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6
  positive and no catastrophic metric threshold, but P0 coverage 50% exactly;
  demonstrates coverage/terminal stability is a recurring failure axis.
- C005 mechanism telemetry: momentum-carry counters were non-zero on all cells
  (restored buffers / optimizer steps), so activation alone is not sufficient
  evidence of benefit.

### Falsified or unsupported hypotheses
- "Re-parameterizing affine support anchors repeatedly" is not a path to
  protocol-general improvement (C001-C004).
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005).

### Unresolved scientific questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and
  F_last without terminal coverage collapse?
- How to measure composition error of Gaussian transport chains directly
  (optimizer continuity vs transport composition vs expressive basis)?
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap,
  long-horizon update-direction drift)?

### Directions worth pursuing
- A: boundary-local A-map optimizer continuity (beyond C005 carry).
- C: composition-aware Gaussian transport and moment-closure error control.
- D: discriminative LEBT/LEBT basis geometry.
- E: APG long-horizon diagnostics/interaction.
- B: affine support-extrapolation anchoring (lowest priority; family largely
  exhausted unless a materially new argument appears).

### Do not repeat
- Do not repeat plain affine anchor re-parameterization without new mechanism.
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere.
- Do not describe single-seed screening as cross-seed robustness.

## Knowledge increments (appended by Controller from validated agent postmortems)
"""

HISTORY_TEMPLATE = """# H6 Candidate History (Controller-generated index)

Immutable per-candidate experiment evidence lives on branch
`autoresearch-evidence`; live controller state lives on `autoresearch-live`.
This file only indexes candidates, identities and outcomes.

| Candidate | Parent | Direction | Status | Code SHA | 10ep | 30ep | 200ep |
|---|---|---|---|---|---|---|---|
"""


def _history_table(state):
    lines = [HISTORY_TEMPLATE.rstrip("\n")]
    lines.append("|---|---|---|---|---|---|---|---|")
    for cid in sorted((state or {}).get("candidates") or {}):
        c = state["candidates"][cid] or {}
        def verdict(key):
            s = c.get(key)
            if not isinstance(s, dict):
                return "-"
            return "%s" % (s.get("gate_verdict") or ("STAGE_PASSED" if s.get("gate_pass") else "ALGORITHM_GATE_FAILED"))
        lines.append("| %s | %s | %s | %s | `%s` | %s | %s | %s |" % (
            cid, str(c.get("parent_candidate") or c.get("parent_sha") or "-")[:28],
            c.get("direction") or "-", c.get("status") or "-",
            str(c.get("candidate_sha") or "-")[:12],
            verdict("stage10_summary"), verdict("stage30_summary"), verdict("stage200_summary")))
    arch = (state or {}).get("evidence_archive") or {}
    if arch:
        lines += ["", "## Evidence locations", "",
                  "| Candidate | Stage | Evidence commit (autoresearch-evidence) | Files |",
                  "|---|---|---|---|"]
        for cid in sorted(arch):
            for st in sorted(arch[cid] or {}):
                r = arch[cid][st] or {}
                lines.append("| %s | %s | `%s` | %s |" % (
                    cid, st, str(r.get("remote_commit") or "-")[:40], r.get("file_count") or "-"))
    lines.append("")
    return "\n".join(lines)


def ensure_memory(lifecycle_dir, state=None):
    """Create the four memory files if absent; refresh CANDIDATE_HISTORY from state."""
    d = memory_dir(lifecycle_dir)
    d.mkdir(parents=True, exist_ok=True)
    defaults = {
        "RESEARCH_CONSTITUTION.md": CONSTITUTION,
        "H6_CURRENT_ARCHITECTURE.md": ARCHITECTURE,
        "RESEARCH_KNOWLEDGE.md": KNOWLEDGE_INITIAL,
        "CANDIDATE_HISTORY.md": _history_table(state),
    }
    for name in MEMORY_FILES:
        p = d / name
        if not p.is_file():
            p.write_text(defaults[name], encoding="utf-8")
    return d


def refresh_history(lifecycle_dir, state):
    d = ensure_memory(lifecycle_dir, state)
    p = d / "CANDIDATE_HISTORY.md"
    p.write_text(_history_table(state), encoding="utf-8")
    return p


def load_memory(lifecycle_dir, max_chars=24000):
    """Return {filename: text} for prompt context (bounded per file)."""
    d = memory_dir(lifecycle_dir)
    out = {}
    for name in MEMORY_FILES:
        p = d / name
        text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        if len(text) > max_chars:
            text = text[:max_chars] + "\n...[truncated for prompt; full file on disk]...\n"
        out[name] = text
    return out


# --------------------------------------------------------------------------
# Knowledge increments + postmortem normalization
# --------------------------------------------------------------------------
def _bullets(items, limit=30):
    out = []
    for x in (items or [])[:limit]:
        s = str(x).strip()
        if s:
            out.append("  - " + s.replace("\n", " "))
    return out


def knowledge_entry_markdown(cand, stage, verdict, postmortem, sha=None):
    """Render one append-only knowledge increment (structured fields)."""
    pm = postmortem or {}
    def block(title, items):
        lines = ["### %s" % title]
        b = _bullets(items)
        if b:
            lines += b
        else:
            lines.append("  - (none reported)")
        return lines
    lines = [
        "",
        "<!-- H6_KNOWLEDGE_INCREMENT candidate=%s stage=%s verdict=%s sha=%s -->" % (
            (cand or {}).get("id"), stage, verdict, str(sha or (cand or {}).get("candidate_sha") or "")[:40]),
        "## %s — %s: %s (%s)" % ((cand or {}).get("id"), stage, verdict, _utc()),
        "",
        "**Analysis summary:** %s" % str(pm.get("analysis_summary", "")).strip(),
        "",
    ]
    lines += block("Validated facts / experimental observations", pm.get("validated_facts"))
    lines += block("Falsified hypotheses", pm.get("falsified_hypotheses"))
    lines += block("Active but ineffective mechanisms", pm.get("active_but_ineffective_mechanisms"))
    lines += block("Short-horizon vs long-horizon behavior", pm.get("short_vs_long_horizon"))
    lines += block("Protocol P0 vs P3 differences", pm.get("protocol_differences"))
    lines += block("Lessons", pm.get("lessons"))
    lines += block("Unresolved questions", pm.get("unresolved_questions"))
    lines += block("Recommended next research directions", pm.get("recommended_next_directions"))
    lines += block("Do not repeat", pm.get("do_not_repeat"))
    lines.append("")
    return "\n".join(lines)


def append_knowledge_increment(lifecycle_dir, cand, stage, verdict, postmortem, sha=None):
    """Append one increment; idempotent on (candidate, stage, verdict, digest)."""
    d = ensure_memory(lifecycle_dir)
    p = d / "RESEARCH_KNOWLEDGE.md"
    text = p.read_text(encoding="utf-8", errors="replace")
    marker = "<!-- H6_KNOWLEDGE_INCREMENT candidate=%s stage=%s verdict=%s sha=%s -->" % (
        (cand or {}).get("id"), stage, verdict, str(sha or (cand or {}).get("candidate_sha") or "")[:40])
    if marker in text:
        return {"appended": False, "duplicate": True, "marker": marker}
    entry = knowledge_entry_markdown(cand, stage, verdict, postmortem, sha=sha)
    if not text.endswith("\n"):
        text += "\n"
    p.write_text(text + entry, encoding="utf-8")
    return {"appended": True, "duplicate": False, "marker": marker,
            "digest": sha256_text(entry)[:16]}


def append_initial_knowledge_from_candidate(lifecycle_dir, cand, output, sha=None):
    """Record candidate-design knowledge contribution (hypothesis stage)."""
    kc = (output or {}).get("knowledge_contribution") or {}
    if not any(kc.get(k) for k in ("validated_facts", "new_hypotheses", "unresolved_questions", "do_not_repeat")):
        return {"appended": False, "reason": "empty knowledge_contribution"}
    d = ensure_memory(lifecycle_dir)
    p = d / "RESEARCH_KNOWLEDGE.md"
    text = p.read_text(encoding="utf-8", errors="replace")
    marker = "<!-- H6_KNOWLEDGE_DESIGN candidate=%s sha=%s -->" % (
        (cand or {}).get("id"), str(sha or (cand or {}).get("candidate_sha") or "")[:40])
    if marker in text:
        return {"appended": False, "duplicate": True}
    lines = ["", marker,
             "## %s — candidate design knowledge (hypotheses, not yet validated) (%s)" % (
                 (cand or {}).get("id"), _utc()), ""]
    for key, title in (("validated_facts", "Prior validated facts cited"),
                       ("new_hypotheses", "New hypotheses (unvalidated)"),
                       ("unresolved_questions", "Unresolved questions"),
                       ("do_not_repeat", "Do not repeat")):
        b = _bullets(kc.get(key))
        if b:
            lines.append("### %s" % title)
            lines += b
            lines.append("")
    p.write_text(text + "\n".join(lines) + "\n", encoding="utf-8")
    return {"appended": True, "duplicate": False, "marker": marker}


def sync_memory_branch(lifecycle_dir, repo_root, remote_url=None, branch=None,
                       require_remote_readback=True, token_override=None):
    """Publish local memory docs as a branch snapshot with verified read-back.

    Uses in-memory git tree/commit (never touches worktree/HEAD).  On failure
    returns status SYNC_PENDING with local files intact (retry-safe).
    """
    repo = pathlib.Path(repo_root)
    branch = branch or _branch()
    d = ensure_memory(lifecycle_dir)
    files = {}
    for name in MEMORY_FILES:
        p = d / name
        data = p.read_bytes() if p.is_file() else b""
        files[PREFIX + name] = data
    try:
        old = E._git(["rev-parse", "--verify", "refs/heads/" + branch], repo, check=False)[1].decode().strip() or None
        current = E._read_tree_files(repo, old)
        if all(current.get(k) == v for k, v in files.items()) and old:
            return {"ok": True, "status": "SYNCED", "unchanged": True,
                    "branch": branch, "commit": old, "remote_verified": True}
        # only write when content changes
        msg = "research memory snapshot (%s)" % _utc()
        commit, prev = E._make_commit(repo, branch, files, msg)
        res = E._push_and_verify(repo, commit, branch, files, remote_url=remote_url,
                                 token=token_override, verify=bool(require_remote_readback))
        if not res.get("ok"):
            raise RuntimeError(res.get("error") or "push/verify failed")
        return {"ok": True, "status": "SYNCED", "branch": branch,
                "commit": res.get("remote_commit") or commit,
                "remote_verified": bool(res.get("remote_verified")),
                "file_count": len(files)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": "SYNC_PENDING", "branch": branch,
                "error": E._redact(str(exc))[:500], "file_count": len(files)}


# --------------------------------------------------------------------------
# Immutable memory snapshots + version-pinned protocol mirror (v3 hardening)
# --------------------------------------------------------------------------
def write_memory_snapshot(lifecycle_dir, extra_files=None):
    """Persist an immutable, content-addressed snapshot of research memory.

    Workers read ONLY this snapshot (never the mutable memory/ directory), so
    an old task resumed later sees the exact memory bytes it was created with.
    """
    mdir = memory_dir(lifecycle_dir)
    ensure_memory(lifecycle_dir, {})
    contents = {}
    hashes = {}
    for name in MEMORY_FILES:
        p = mdir / name
        data = p.read_bytes() if p.is_file() else b""
        contents[name] = data
        hashes[name] = hashlib.sha256(data).hexdigest()
    for name, text in (extra_files or {}).items():
        data = (text if isinstance(text, bytes) else str(text).encode("utf-8"))
        contents[name] = data
        hashes[name] = hashlib.sha256(data).hexdigest()
    canonical = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    snapshot_id = "ms_" + hashlib.sha256(canonical).hexdigest()[:16]
    snap_root = pathlib.Path(lifecycle_dir) / "memory_snapshots"
    sdir = snap_root / snapshot_id
    manifest_path = sdir / "manifest.json"
    if not manifest_path.is_file():
        staging = snap_root / (".tmp_" + snapshot_id + "_" + uuid.uuid4().hex[:8])
        staging.mkdir(parents=True, exist_ok=True)
        for name, data in contents.items():
            (staging / name).write_bytes(data)
        manifest = {
            "schema_version": 1, "snapshot_id": snapshot_id, "created_utc": _utc(),
            "memory_hashes": hashes, "files": list(contents.keys()),
            "immutable": True, "note": "do not edit; create a new snapshot for new memory",
        }
        C.write_json_atomic(staging / "manifest.json", manifest)
        try:
            import os as _os
            # os.replace on existing non-empty dir fails on Windows; rename only if absent.
            if sdir.exists():
                import shutil as _sh
                _sh.rmtree(staging, ignore_errors=True)
            else:
                staging.rename(sdir)
        except Exception:
            import shutil as _sh
            _sh.copytree(str(staging), str(sdir), dirs_exist_ok=True)
    return {
        "snapshot_id": snapshot_id,
        "snapshot_dir": str(sdir),
        "memory_hashes": hashes,
        "candidate_history_path": str(sdir / "candidate_history.json"),
    }


DEFAULT_PROTOCOL_URL = "https://aka.doubaocdn.com/s/FhHelOfUIz"


def ensure_protocol_mirror(lifecycle_dir, url=DEFAULT_PROTOCOL_URL):
    """Ensure a version-pinned local mirror of the Worker protocol exists.

    Never overwrites an existing mirror silently (upstream updates require an
    explicit audited refresh).  Returns metadata including mirror sha256.
    """
    import os as _os
    import urllib.request as _req
    pdir = pathlib.Path(lifecycle_dir) / "protocol"
    pdir.mkdir(parents=True, exist_ok=True)
    mpath = pdir / "executor_protocol.md"
    spath = pdir / "executor_protocol.sha256"
    metapath = pdir / "protocol_metadata.json"
    meta = {}
    if metapath.is_file():
        try:
            meta = json.loads(metapath.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    seed_source = None
    if not mpath.is_file():
        # Prefer previously audited local mirror copy before network.
        repo_root = pathlib.Path(lifecycle_dir).resolve().parent
        candidates = [
            repo_root.parent / "work_gate0" / "protocol" / "executor_protocol.md",
        ]
        data = None
        for c in candidates:
            if c.is_file():
                data = c.read_bytes()
                seed_source = "audited_seed:%s" % str(c)
                break
        if data is None:
            with _req.urlopen(url, timeout=45) as resp:
                data = resp.read()
            seed_source = "live_fetch:%s" % url
        tmp = mpath.with_suffix(".tmp")
        tmp.write_bytes(data)
        _os.replace(str(tmp), str(mpath))
    data = mpath.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    spath.write_text(digest + "\n", encoding="utf-8")
    meta.update({
        "source_url": meta.get("source_url") or url,
        "fetched_utc": meta.get("fetched_utc") or _utc(),
        "bytes": len(data),
        "sha256": digest,
        "mirror_sha256": digest,
        "version": meta.get("version") or ("protocol-%s" % digest[:12]),
        "local_file": "executor_protocol.md",
        "mirror_path": str(mpath),
        "applies_to": "session-agent Worker (candidate/postmortem/evolve)",
        "seed_source": seed_source or meta.get("seed_source"),
        "note": "Version-pinned local mirror of Worker protocol; historical tasks keep their bound protocol_version/sha256.",
    })
    C.write_json_atomic(metapath, meta)
    return meta
