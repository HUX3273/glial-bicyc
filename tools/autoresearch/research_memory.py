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
import os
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
Develop H6 internal update and state-transition mechanisms whose
plasticity-stability trade-off remains effective under different task
granularities and accumulated task-boundary compositions.  The objective is
not to optimize a protocol-specific score, but protocol-invariant continual
learning across task splits and training budgets (Plasticity, Stability,
Protocol invariance, Long-horizon robustness).  The sole formal acceptance
baseline is official BiCyc B0 matched on protocol, budget, seed and evaluator.

## Registered protocols and seeds
- P0: T10 — 10 tasks x 10 classes; P3: T20 — 20 tasks x 5 classes (P1/P2 undefined).
- 10ep and 30ep: seed 0 only.  200ep: seeds [0, 1].  Seeds 2/3 are prohibited everywhere.
- Single-seed screening is never cross-seed robustness evidence.

## Gates (Controller-owned, sole authority)
All budgets, seeds, canonical metrics and Gate definitions are governed ONLY by
the current Controller configuration and deployed v3_strict implementation
(stage_config.json / h6_rules.gate_policy_spec).  The Agent must never modify,
redefine, relax or substitute a Gate, and never declare a candidate accepted
before Controller adjudication.

## Hard algorithm constraints
Must remain H6-based.  Never introduce: task_id dependence, task-position
dependence, future information, old-sample replay/exemplars, protocol-specific
manually tuned parameters, changes to official B0, task split/order, canonical
evaluator (src/official_metrics.py), or edits to protected harness files.
Workers never run GPU training themselves; Controller schedules all experiments.

## Roles
- Research Agent (Worker): scientific reasoning, candidate design, implementation prep.
- Controller: state machine, Git identity, experiments, Gate, evidence, retries.
- Research Brain: higher-level scientific direction (HOLD/STOP authority).

## Historical evidence is immutable
Frozen historical results (e.g. C001-C005) stay unchanged and are never relabeled.
"""

ARCHITECTURE = """# H6 Current Architecture (source-level reference)

Referenced candidate scope: `src/approach`, `fsccl74/run_h6_reset.py`, `tests`,
`research/h6_autoresearch`.  Protected/immutable: `tools/autoresearch/*`,
`src/official_metrics.py`, `src/datasets/dataset_config.py`,
`fsccl74/run_b0_official.py`.  The repository itself is the source of truth;
read the actual files before designing a mechanism.  Reading discipline:
read only the modules, callers, state read/write sites, gradient paths and
tests relevant to this candidate (plus both sides when crossing modules); do
not re-scan all of src/approach every round or treat this overview as code.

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

Index only: identities, direction and stage verdicts.  Full postmortems and
design knowledge live in `knowledge_archive/<candidate>.md` (read on demand);
immutable raw evidence lives on `autoresearch-evidence`.

| Candidate | Parent | Direction | Status | Code SHA | 10ep | 30ep | 200ep | Knowledge ref | 10ep evidence |
|---|---|---|---|---|---|---|---|---|---|
"""


def _history_table(state, lifecycle_dir=None):
    lines = [HISTORY_TEMPLATE.rstrip("\n")]
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for cid in sorted((state or {}).get("candidates") or {}):
        c = state["candidates"][cid] or {}
        def verdict(key):
            s = c.get(key)
            if not isinstance(s, dict):
                return "-"
            return "%s" % (s.get("gate_verdict") or ("STAGE_PASSED" if s.get("gate_pass") else "ALGORITHM_GATE_FAILED"))
        kref = "knowledge_archive/%s.md" % cid
        if lifecycle_dir is not None and not (pathlib.Path(lifecycle_dir) / "memory" / kref).is_file():
            kref = "-"
        ev10 = (((state.get("evidence_archive") or {}).get(cid) or {}).get("10ep") or {})
        ev_ref = str(ev10.get("remote_commit") or "-")[:12]
        lines.append("| %s | %s | %s | %s | `%s` | %s | %s | %s | %s | `%s` |" % (
            cid, str(c.get("parent_candidate") or c.get("parent_sha") or "-")[:16],
            c.get("direction") or "-", c.get("status") or "-",
            str(c.get("candidate_sha") or "-")[:12],
            verdict("stage10_summary"), verdict("stage30_summary"), verdict("stage200_summary"),
            kref, ev_ref))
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
        "CANDIDATE_HISTORY.md": _history_table(state, lifecycle_dir=lifecycle_dir),
    }
    for name in MEMORY_FILES:
        p = d / name
        if not p.is_file():
            txt = defaults[name]
            if name == "RESEARCH_KNOWLEDGE.md" and state:
                txt = insert_or_replace_frontier_block(txt, render_research_frontier_markdown(state))
            p.write_text(txt, encoding="utf-8")
    return d


def refresh_history(lifecycle_dir, state):
    d = ensure_memory(lifecycle_dir, state)
    p = d / "CANDIDATE_HISTORY.md"
    p.write_text(_history_table(state, lifecycle_dir=lifecycle_dir), encoding="utf-8")
    return p


def load_research_frontier(lifecycle_dir):
    """Return just the marked CURRENT_RESEARCH_FRONTIER block (or '')."""
    p = memory_dir(lifecycle_dir) / "RESEARCH_KNOWLEDGE.md"
    return extract_frontier_block(p.read_text(encoding="utf-8", errors="replace") if p.is_file() else "")


def load_memory(lifecycle_dir, max_chars=14000):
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
# Cross-window research continuity: CURRENT_RESEARCH_FRONTIER
# --------------------------------------------------------------------------

FRONTIER_BUDGET = 3200
_FRONTIER_BEGIN = "<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->"
_FRONTIER_END = "<!-- CURRENT_RESEARCH_FRONTIER_END -->"
_FP_KEYS = (
    "failure_source", "core_hypothesis", "intervened_mechanism",
    "key_math_change", "expected_path", "falsifying_prediction", "verification_result",
)
_ACTIVE_STATUSES = (
    "new", "agent_waiting", "agent_running", "agent_retry", "agent_paused",
    "stage10_running", "stage10_verify_retry", "stage10_infra_retry",
    "stage10_sync_pending", "stage10_paused", "stage30_running", "stage200_running",
)


def _fp_clip(value, limit=240):
    if isinstance(value, (list, tuple)):
        value = "; ".join(str(x).strip() for x in value if str(x).strip())
    s = str(value or "").strip().replace("\r", " ").replace("\n", " ")
    return s[:limit].strip()


def extract_candidate_fingerprint(c):
    """Return a compact 7-field mechanism fingerprint for a candidate record.

    Uses the Worker-supplied `mechanism_fingerprint` dict when present and
    deterministically synthesises missing fields from the candidate record so
    even historical candidates carry a comparable mechanism signature.
    """
    c = c or {}
    fp = c.get("mechanism_fingerprint") if isinstance(c.get("mechanism_fingerprint"), dict) else {}
    hyp = _fp_clip(c.get("scientific_hypothesis") or c.get("hypothesis") or fp.get("core_hypothesis"), 260)
    mech = _fp_clip(c.get("mechanism_design") or fp.get("intervened_mechanism"), 260)
    math_ch = _fp_clip(c.get("mathematical_derivation") or c.get("implementation_summary") or fp.get("key_math_change"), 220)
    fals = _fp_clip(c.get("falsification_conditions") or fp.get("falsifying_prediction"), 180)
    fail = _fp_clip(c.get("failure_source") or c.get("failure_reason") or fp.get("failure_source"), 220)
    out = {
        "failure_source": _fp_clip(fp.get("failure_source") or fail, 220),
        "core_hypothesis": _fp_clip(fp.get("core_hypothesis") or hyp, 260),
        "intervened_mechanism": _fp_clip(fp.get("intervened_mechanism") or mech, 260),
        "key_math_change": _fp_clip(fp.get("key_math_change") or math_ch, 220),
        "expected_path": _fp_clip(fp.get("expected_path"), 200),
        "falsifying_prediction": _fp_clip(fp.get("falsifying_prediction") or fals, 180),
        "verification_result": _fp_clip(fp.get("verification_result"), 180),
    }
    return out


def _verdict_line(c):
    parts = []
    for key, tag in (("stage10_summary", "10ep"), ("stage30_summary", "30ep"), ("stage200_summary", "200ep")):
        s = c.get(key)
        if isinstance(s, dict) and s.get("gate_verdict"):
            parts.append("%s:%s" % (tag, str(s["gate_verdict"])))
    return ",".join(parts) or "-"


def render_research_frontier_markdown(state, max_chars=FRONTIER_BUDGET):
    """Deterministic, bounded 'CURRENT_RESEARCH_FRONTIER' section for one state.

    No wall-clock timestamps inside the block so identical research state
    yields byte-identical text (content-addressed memory snapshots stay stable).
    """
    cands = (state or {}).get("candidates") or {}
    cids = sorted(cands)
    lines = [
        _FRONTIER_BEGIN,
        "## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)",
        "- 状态边界: candidates=%d; latest=%s; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。"
        % (len(cids), cids[-1] if cids else "none"),
        "- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。",
        "",
        "### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）",
    ]
    recent = [cid for cid in cids if (cands[cid] or {}).get("candidate_sha") or (cands[cid] or {}).get("hypothesis")][-8:]
    for cid in recent:
        c = cands[cid] or {}
        fp = extract_candidate_fingerprint(c)
        parts = [
            "- %s [%s|%s] sha=%s" % (cid, c.get("status") or "-", _verdict_line(c),
                                    str(c.get("candidate_sha") or "-")[:12]),
            "因果: %s" % (fp["core_hypothesis"][:58] or "-"),
            "干预: %s" % (fp["intervened_mechanism"][:62] or "-"),
        ]
        if fp["key_math_change"]:
            parts.append("变化: %s" % fp["key_math_change"][:48])
        lines.append(" | ".join(parts))
    if not recent:
        lines.append("- (尚无已记录候选)")

    def _recent_pm_items(field, limit=3):
        out, seen = [], set()
        for cid in reversed(cids):
            c = cands[cid] or {}
            pm = c.get("postmortem")
            if not isinstance(pm, dict):
                continue
            for item in (pm.get(field) or []):
                s = _fp_clip(item, 130)
                if s and s not in seen:
                    seen.add(s)
                    out.append("- [%s] %s" % (cid, s))
                if len(out) >= limit:
                    return out
        return out

    lines.append("")
    lines.append("### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）")
    bad = _recent_pm_items("falsified_hypotheses", 2) + _recent_pm_items("do_not_repeat", 2)
    lines.extend(bad[:4] or ["- (尚无记录；见 `knowledge_archive/` 与 `curated_knowledge.json`)"])

    lines.append("")
    lines.append("### 未解决问题与新假设线索（下一轮输入，非方向指令）")
    open_q = _recent_pm_items("unresolved_questions", 3)
    lines.extend(open_q or ["- (尚无记录；自主提问并说明证据缺口)"])

    lines.append("")
    lines.append("### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）")
    active = [cid for cid in cids if (cands[cid] or {}).get("status") in _ACTIVE_STATUSES][-4:]
    for cid in active:
        c = cands[cid] or {}
        lines.append("- %s [%s]: %s" % (cid, c.get("status") or "-",
                                       _fp_clip(c.get("scientific_hypothesis") or c.get("hypothesis"), 95) or "-"))
    if not active:
        lines.append("- (当前无在研候选)")

    lines.append(_FRONTIER_END)
    text = "\n".join(lines)
    if len(text) > max_chars:
        cut = text.rfind("\n", 0, max_chars - 120)
        text = text[:cut if cut > max_chars // 2 else max_chars - 120] + \
            "\n[frontier compacted; see mechanism_fingerprints.json]\n" + _FRONTIER_END
    return text


def extract_frontier_block(text):
    """Return the existing marked CURRENT_RESEARCH_FRONTIER block, or ''."""
    text = text or ""
    i = text.find(_FRONTIER_BEGIN)
    j = text.find(_FRONTIER_END)
    if i < 0 or j < 0 or j <= i:
        return ""
    return text[i:j + len(_FRONTIER_END)]


def insert_or_replace_frontier_block(knowledge_text, frontier_md):
    """Idempotently place the frontier block right after the H1 title."""
    text = knowledge_text or ""
    old = extract_frontier_block(text)
    if old:
        text = text.replace(old, "", 1)
    lines = text.lstrip("\n").splitlines()
    if lines and lines[0].startswith("# "):
        head = lines[0] + "\n\n"
        rest = "\n".join(lines[1:]).lstrip("\n")
    else:
        head, rest = "", text.lstrip("\n")
    return head + frontier_md + "\n\n" + rest


def update_research_frontier_in_knowledge(lifecycle_dir, state):
    """Keep live RESEARCH_KNOWLEDGE.md frontier current; return (frontier_md, changed)."""
    ensure_memory(lifecycle_dir, state)
    p = memory_dir(lifecycle_dir) / "RESEARCH_KNOWLEDGE.md"
    frontier_md = render_research_frontier_markdown(state)
    old = p.read_text(encoding="utf-8", errors="replace")
    if extract_frontier_block(old) == frontier_md:
        return frontier_md, False
    new = insert_or_replace_frontier_block(old, frontier_md)
    tmp = p.with_name(p.name + ".frontier.tmp")
    tmp.write_text(new, encoding="utf-8", newline="\n")
    os.replace(str(tmp), str(p))
    return frontier_md, True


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
    """Archive full postmortem per candidate + merge distilled entries into curated core.

    RESEARCH_KNOWLEDGE.md never accumulates raw postmortems; it is re-rendered
    deterministically from curated_knowledge.json within CORE_KNOWLEDGE_BUDGET.
    """
    ensure_knowledge_architecture(lifecycle_dir)
    pm = postmortem or {}
    cid = (cand or {}).get("id") or "UNKNOWN"
    code_sha = str(sha or (cand or {}).get("candidate_sha") or "")[:40]
    marker = "<!-- H6_KNOWLEDGE_INCREMENT candidate=%s stage=%s verdict=%s sha=%s -->" % (
        cid, stage, verdict, code_sha)
    store = _load_curated_store(lifecycle_dir)
    if marker in (store.get("applied_markers") or []):
        return {"appended": False, "duplicate": True, "marker": marker}

    apath = _candidate_archive_file(lifecycle_dir, cid)
    old = apath.read_text(encoding="utf-8") if apath.is_file() else ""
    entry = knowledge_entry_markdown(cand, stage, verdict, pm, sha=sha)
    header_extra = ("\n- Candidate SHA: `%s`\n" % code_sha) if code_sha else ""
    with open(apath, "a", encoding="utf-8", newline="\n") as fh:
        if not old:
            fh.write("# %s Knowledge Archive (full postmortems and design records)\n" % cid)
        fh.write(header_extra + entry + "\n")

    ref = "%s %s" % (cid, stage)
    store.setdefault("applied_markers", []).append(marker)
    for item in pm.get("validated_facts") or []:
        _store_add(store, "verified_findings", item, ref=ref, status="experimental_observation")
    for item in (list(pm.get("falsified_hypotheses") or []) + list(pm.get("active_but_ineffective_mechanisms") or [])):
        _store_add(store, "falsified_mechanisms", item, ref=ref)
    for item in pm.get("lessons") or []:
        _store_add(store, "lessons", item, ref=ref)
    for item in pm.get("unresolved_questions") or []:
        _store_add(store, "open_questions", item, ref=ref)
    for item in pm.get("do_not_repeat") or []:
        _store_add(store, "do_not_repeat", item, ref=ref)
    summary = str(pm.get("analysis_summary") or "").strip()
    store["latest_worker_diagnosis"] = {
        "ref": "%s %s (%s)" % (cid, stage, verdict),
        "text": (summary[:360] or "see candidate archive postmortem").strip(),
    }
    _save_curated_store(lifecycle_dir, store)
    _write_curated_knowledge(lifecycle_dir, store)
    return {"appended": True, "duplicate": False, "marker": marker,
            "digest": sha256_text(entry)[:16], "archive": str(apath)}


def append_initial_knowledge_from_candidate(lifecycle_dir, cand, output, sha=None):
    """Archive candidate-design knowledge (unvalidated hypotheses) separately from verified core."""
    kc = (output or {}).get("knowledge_contribution") or {}
    if not any(kc.get(k) for k in ("validated_facts", "new_hypotheses", "unresolved_questions", "do_not_repeat")):
        return {"appended": False, "reason": "empty knowledge_contribution"}
    ensure_knowledge_architecture(lifecycle_dir)
    cid = (cand or {}).get("id") or "UNKNOWN"
    code_sha = str(sha or (cand or {}).get("candidate_sha") or "")[:40]
    marker = "<!-- H6_KNOWLEDGE_DESIGN candidate=%s sha=%s -->" % (cid, code_sha)
    store = _load_curated_store(lifecycle_dir)
    if marker in (store.get("applied_markers") or []):
        return {"appended": False, "duplicate": True, "marker": marker}
    apath = _candidate_archive_file(lifecycle_dir, cid)
    old = apath.read_text(encoding="utf-8") if apath.is_file() else ""
    lines = ["", marker,
             "## %s — candidate design knowledge (hypotheses, not yet validated) (%s)" % (cid, _utc()), ""]
    if code_sha:
        lines += ["- Candidate SHA: `%s`" % code_sha, ""]
    for key, title in (("validated_facts", "Prior validated facts cited"),
                       ("new_hypotheses", "New hypotheses (unvalidated)"),
                       ("unresolved_questions", "Unresolved questions"),
                       ("do_not_repeat", "Do not repeat")):
        b = _bullets(kc.get(key))
        if b:
            lines.append("### %s" % title)
            lines += b
            lines.append("")
    with open(apath, "a", encoding="utf-8", newline="\n") as fh:
        if not old:
            fh.write("# %s Knowledge Archive (full postmortems and design records)\n" % cid)
        fh.write("\n".join(lines) + "\n")

    # Pre-experiment design notes are unvalidated hypotheses/intentions: archive them
    # verbatim, but NEVER promote them into core Verified findings or Do-not-repeat bans.
    store.setdefault("applied_markers", []).append(marker)
    _save_curated_store(lifecycle_dir, store)
    return {"appended": True, "duplicate": False, "marker": marker, "archive": str(apath),
            "core_updated": False}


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
    for sub in ("knowledge_archive", "directions"):
        sd = d / sub
        if sd.is_dir():
            for fp in sorted(sd.glob("*.md")):
                files["%s%s/%s" % (PREFIX, sub, fp.name)] = fp.read_bytes()
    try:
        old = E._git(["rev-parse", "--verify", "refs/heads/" + branch], repo, check=False)[1].decode().strip() or None
        current = E._read_tree_files(repo, old)
        if all(current.get(k) == v for k, v in files.items()) and old:
            # Local snapshot unchanged, but the remote branch may still lag
            # behind (e.g. pushes failed during a GitHub outage).  Push the
            # existing local commit and verify remote read-back instead of
            # reporting SYNCED without contacting GitHub.
            res = E._push_and_verify(repo, old, branch, files, remote_url=remote_url,
                                     token=token_override, verify=bool(require_remote_readback))
            if not res.get("ok"):
                raise RuntimeError(res.get("error") or "push/verify failed")
            return {"ok": True, "status": "SYNCED", "unchanged": True,
                    "branch": branch, "commit": res.get("remote_commit") or old,
                    "remote_verified": bool(res.get("remote_verified")),
                    "file_count": len(files)}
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
def _park_staging(staging, snap_root):
    """Move a staging snapshot dir aside instead of deleting it.

    Renames within the same volume are O(1) and never count as deletions, so
    the Controller cannot trip host bulk-delete guards while publishing memory.
    """
    try:
        trash = pathlib.Path(snap_root) / ".trash"
        trash.mkdir(parents=True, exist_ok=True)
        dst = trash / pathlib.Path(staging).name
        if dst.exists():
            dst = trash / (pathlib.Path(staging).name + "_" + uuid.uuid4().hex[:6])
        pathlib.Path(staging).rename(dst)
        return str(dst)
    except Exception:
        return None


def write_memory_snapshot(lifecycle_dir, extra_files=None, repo_root=None, state=None):
    """Persist an immutable, content-addressed snapshot of core + archive + briefs.

    Workers verify every file hash via manifest.json (stream-read, no context
    output), then read only Layer 1 core + needed Layer 2 archive/brief files.
    Core `memory_hashes` stays small (4 hashes); full hashes live in manifest.json.
    When ``state`` is provided, the live CURRENT_RESEARCH_FRONTIER block is
    refreshed first and a compact ``mechanism_fingerprints.json`` for all
    candidates is bundled so cross-window novelty checks can script-query it.
    """
    ensure_knowledge_architecture(lifecycle_dir, state=state, repo_root=repo_root)
    if state is not None:
        frontier_md, _ = update_research_frontier_in_knowledge(lifecycle_dir, state)
        extra = dict(extra_files or {})
        extra.setdefault("mechanism_fingerprints.json", json.dumps(
            {cid: extract_candidate_fingerprint(c)
             for cid, c in sorted((state.get("candidates") or {}).items())},
            ensure_ascii=False, indent=1))
        extra_files = extra
    else:
        frontier_md = load_research_frontier(lifecycle_dir)
    mdir = memory_dir(lifecycle_dir)
    contents = {}
    core_hashes = {}
    for name in MEMORY_FILES:
        p = mdir / name
        data = p.read_bytes() if p.is_file() else b""
        contents[name] = data
        core_hashes[name] = hashlib.sha256(data).hexdigest()
    all_hashes = dict(core_hashes)
    for sub in ("knowledge_archive", "directions"):
        sd = mdir / sub
        if sd.is_dir():
            for fp in sorted(sd.glob("*.md")):
                rel = "%s/%s" % (sub, fp.name)
                data = fp.read_bytes()
                contents[rel] = data
                all_hashes[rel] = hashlib.sha256(data).hexdigest()
    for name, text in (extra_files or {}).items():
        data = (text if isinstance(text, bytes) else str(text).encode("utf-8"))
        contents[name] = data
        all_hashes[name] = hashlib.sha256(data).hexdigest()
    canonical = json.dumps(all_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    snapshot_id = "ms_" + hashlib.sha256(canonical).hexdigest()[:16]
    snap_root = pathlib.Path(lifecycle_dir) / "memory_snapshots"
    snap_root.mkdir(parents=True, exist_ok=True)
    sdir = snap_root / snapshot_id
    if not (sdir / "manifest.json").is_file():
        import shutil as _sh
        staging = snap_root / (".tmp_" + snapshot_id + "_" + uuid.uuid4().hex[:8])
        staging.mkdir(parents=True, exist_ok=True)
        for rel, data in contents.items():
            fp = staging / rel
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_bytes(data)
        manifest = {
            "schema_version": 2, "snapshot_id": snapshot_id, "created_utc": _utc(),
            "core_files": list(MEMORY_FILES), "core_hashes": core_hashes,
            "files": all_hashes, "immutable": True,
            "frontier_sha256": hashlib.sha256(frontier_md.encode("utf-8")).hexdigest(),
            "mechanism_fingerprints_path": "mechanism_fingerprints.json",
            "note": "verify hashes via streaming sha256 against files map; never print all files to context",
        }
        C.write_json_atomic(staging / "manifest.json", manifest)
        # Never bulk-delete inside the Controller process: a recursive rmtree of
        # staging (100+ files) can trip the host safe-delete guard and kill the
        # whole lifecycle loop.  Publish by rename, and on any failure merge by
        # copy then park the staging dir in .trash/ (rename is O(1), no deletes).
        placed = False
        if not sdir.exists():
            try:
                staging.rename(sdir)
                placed = True
            except Exception:
                placed = False
        if not placed:
            if not (sdir / "manifest.json").is_file():
                try:
                    _sh.copytree(str(staging), str(sdir), dirs_exist_ok=True)
                except Exception:
                    pass
            _park_staging(staging, snap_root)
    return {
        "snapshot_id": snapshot_id,
        "snapshot_dir": str(sdir),
        "memory_hashes": core_hashes,
        "candidate_history_path": str(sdir / "candidate_history.json"),
        "manifest_path": str(sdir / "manifest.json"),
        "frontier_sha256": hashlib.sha256(frontier_md.encode("utf-8")).hexdigest(),
        "mechanism_fingerprints_path": str(sdir / "mechanism_fingerprints.json"),
        "frontier_updated_utc": _utc(),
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


# --------------------------------------------------------------------------
# Layered memory architecture (v4): curated core + per-candidate archive + briefs
# --------------------------------------------------------------------------
CORE_KNOWLEDGE_BUDGET = 12000
CURATED_STORE_NAME = "curated_knowledge.json"
ARCH_V2_MARKER = ".knowledge_arch_v2_migrated.json"

DIRECTION_BRIEF_FILES = {
    "A": "A_A_MAP.md", "a_map_continuity": "A_A_MAP.md",
    "C": "C_TRANSPORT.md", "transport_composition": "C_TRANSPORT.md",
    "D": "D_LEBT.md", "lebt_basis_geometry": "D_LEBT.md",
    "E": "E_APG.md", "apg_long_horizon": "E_APG.md",
    "F": "F_OPEN_DIRECTION.md", "open_direction": "F_OPEN_DIRECTION.md",
    "B": "B_ANCHOR.md", "affine_support_anchor": "B_ANCHOR.md",
}


def direction_brief_filename(direction_id_or_key):
    return DIRECTION_BRIEF_FILES.get(str(direction_id_or_key or "").strip(), "INDEX.md")


def _curated_store_path(lifecycle_dir):
    return memory_dir(lifecycle_dir) / CURATED_STORE_NAME


def _load_curated_store(lifecycle_dir):
    p = _curated_store_path(lifecycle_dir)
    if p.is_file():
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                for k in ("verified_findings", "falsified_mechanisms", "lessons",
                          "open_questions", "do_not_repeat", "applied_markers"):
                    obj.setdefault(k, [])
                return obj
        except Exception:
            pass
    return {"schema_version": 1, "bottleneck": "", "verified_findings": [],
            "falsified_mechanisms": [], "lessons": [], "open_questions": [],
            "do_not_repeat": [], "applied_markers": []}


def _save_curated_store(lifecycle_dir, store):
    C.write_json_atomic(_curated_store_path(lifecycle_dir), store)


def _store_add(store, bucket, text, ref="", status=None, max_len=360):
    t = str(text or "").strip().replace("\r\n", "\n")
    if not t:
        return
    if len(t) > max_len:
        t = t[:max_len].rsplit(" ", 1)[0] + " ..."
    norm = re.sub(r"\s+", " ", t.lower()).strip()
    did = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
    for e in store.setdefault(bucket, []):
        if e.get("id") == did:
            return
    rec = {"id": did, "text": t, "ref": str(ref or "")[:60]}
    if status:
        rec["status"] = status
    store[bucket].append(rec)


def _render_bullets(entries, budget_chars, reserve_ratio=0.25):
    """Fill budget prioritizing newest entries while reserving part for baseline priors."""
    out_ids = []
    used = 0
    primary_cap = budget_chars * (1.0 - reserve_ratio)
    for e in reversed(entries):
        line = "- %s [ref: %s]" % (e.get("text"), e.get("ref") or "-")
        if used + len(line) + 1 <= primary_cap or not out_ids:
            out_ids.append(e.get("id"))
            used += len(line) + 1
    # Reserve remaining budget for older/baseline priors not already included.
    for e in entries:
        if e.get("id") in out_ids:
            continue
        line = "- %s [ref: %s]" % (e.get("text"), e.get("ref") or "-")
        if used + len(line) + 1 <= budget_chars:
            out_ids.append(e.get("id"))
            used += len(line) + 1
    chosen = set(out_ids)
    return ["- %s [ref: %s]" % (e.get("text"), e.get("ref") or "-")
            for e in entries if e.get("id") in chosen]


def _write_curated_knowledge(lifecycle_dir, store, state_candidates=None):
    kp = memory_dir(lifecycle_dir) / "RESEARCH_KNOWLEDGE.md"
    prev_frontier = extract_frontier_block(
        kp.read_text(encoding="utf-8", errors="replace") if kp.is_file() else "")
    lines = [
        "# H6 Research Knowledge (curated core — bounded summary)",
        "",
        "Layer-1 summary only. Full candidate postmortems and unvalidated design",
        "records live in `knowledge_archive/<cid>.md` (read selectively on demand);",
        "direction briefs in `directions/`. Raw matrices live on `autoresearch-evidence`.",
        "Provenance: [ref: Cxxx <stage>] are Worker postmortem reports linked to archived",
        "evidence (attributed research reports to re-check, not Controller-invented theories);",
        "[ref: legacy ...] are curated historical priors. Controller only archives/indexes.",
        "Budget cap: %d chars." % CORE_KNOWLEDGE_BUDGET,
        "",
        "## Current scientific bottleneck (goal constraint vs attributed diagnosis)",
        "Project goal constraint (fixed governance, not a direction mandate): jointly improve A_last/A_inc",
        "with >=80% per-task terminal coverage (P0 >= 8/10, P3 >= 16/20) and long-horizon stability.",
    ]
    lwd = store.get("latest_worker_diagnosis")
    if lwd and lwd.get("text"):
        lines.append("- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: %s): \"%s\"" % (
            lwd.get("ref") or "unknown", str(lwd.get("text"))[:360].replace('"', "'")))
    else:
        lines.append("- Working summary from attributed history (verify against original evidence): %s" % str(
            store.get("bottleneck") or "mean-score gains have repeatedly failed to transfer to per-task terminal coverage and long-horizon stability.")[:600].replace('"', "'"))
    lines.append("")
    sections = [
        ("## Verified findings (evidence-linked observations & attributed priors, see provenance above)", "verified_findings", 2700),
        ("## Falsified mechanisms and failure boundaries", "falsified_mechanisms", 2600),
        ("## Cross-experiment lessons", "lessons", 1500),
        ("## Open questions", "open_questions", 1200),
        ("## Do-not-repeat (and conditions to revisit)", "do_not_repeat", 1500),
    ]
    for title, key, budget in sections:
        lines.append(title)
        bl = _render_bullets(store.get(key) or [], budget)
        if bl:
            lines.extend(bl)
        else:
            lines.append("- (none recorded yet; consult knowledge_archive/)")
        lines.append("")
    # Compact evidence index: last candidates with archive refs.
    lines.append("## Evidence index (knowledge_archive refs)")
    if state_candidates:
        ids = sorted(state_candidates.keys())[-12:]
        for cid in ids:
            ap = _candidate_archive_file(lifecycle_dir, cid)
            if ap.is_file():
                lines.append("- %s -> knowledge_archive/%s.md" % (cid, cid))
    else:
        cids = sorted(p.stem for p in archive_dir(lifecycle_dir).glob("C*.md"))[-12:]
        for cid in cids:
            lines.append("- %s -> knowledge_archive/%s.md" % (cid, cid))
    lines.append("")
    text = "\n".join(lines)
    if len(text) > CORE_KNOWLEDGE_BUDGET:
        # Hard safety clamp on line boundary; store/archive untouched.
        cut = text.rfind("\n- ", 0, CORE_KNOWLEDGE_BUDGET - 200)
        text = text[:cut if cut > CORE_KNOWLEDGE_BUDGET // 2 else CORE_KNOWLEDGE_BUDGET - 200] + \
            "\n\n[Older entries omitted from core budget; see knowledge_archive/ and curated_knowledge.json.]\n"
    # CURRENT_RESEARCH_FRONTIER lives outside the curated budget and is always
    # preserved/refreshed through curated re-renders (idempotent marker block).
    frontier = (render_research_frontier_markdown({"candidates": state_candidates})
                if state_candidates is not None else prev_frontier)
    if frontier:
        text = insert_or_replace_frontier_block(text, frontier)
    kp.write_text(text, encoding="utf-8")
    return text


def archive_dir(lifecycle_dir):
    return memory_dir(lifecycle_dir) / "knowledge_archive"


def _candidate_archive_file(lifecycle_dir, cid):
    ad = archive_dir(lifecycle_dir)
    ad.mkdir(parents=True, exist_ok=True)
    return ad / ("%s.md" % cid)


def _find_repo_doc(repo_root, name):
    cands = []
    if repo_root:
        cands.append(pathlib.Path(repo_root) / "research" / "h6_autoresearch" / name)
    cands.append(pathlib.Path(C.ROOT) / "research" / "h6_autoresearch" / name)
    # Also look in controller worktree (strict_wt) relative to this module.
    cands.append(HERE.parents[1] / "research" / "h6_autoresearch" / name)
    for c in cands:
        if c.is_file():
            return c
    return None


def ensure_direction_briefs(lifecycle_dir, repo_root=None):
    d = memory_dir(lifecycle_dir) / "directions"
    d.mkdir(parents=True, exist_ok=True)
    doc = _find_repo_doc(repo_root, "RESEARCH_DIRECTIONS.md")
    sections = {}
    failures = ""
    portfolio = ""
    if doc:
        txt = doc.read_text(encoding="utf-8", errors="replace")
        m_p = re.search(r"## Portfolio\s*(.*?)\n## ", txt, re.S)
        if m_p:
            portfolio = m_p.group(1).strip()
        m_f = re.search(r"## Historical failures.*?\n(.*?)\n## ", txt, re.S)
        if m_f:
            failures = m_f.group(1).strip()
        parts = re.split(r"\n(?=### )", txt[txt.find("## Direction details"):])
        for part in parts:
            m = re.match(r"### ([A-F])\. ", part)
            if m:
                sections[m.group(1)] = part.strip()
    map_names = {"A": "A_A_MAP.md", "C": "C_TRANSPORT.md", "D": "D_LEBT.md",
                 "E": "E_APG.md", "F": "F_OPEN_DIRECTION.md", "B": "B_ANCHOR.md"}
    for k, fname in map_names.items():
        body = sections.get(k) or "### %s direction\n(no source section found; consult task JSON)" % k
        brief = (body[:2100] + ("\n\n- Historical failures note:/n" + failures[:450] if failures and k != "F" else "")).strip() + "\n"
        (d / fname).write_text(brief, encoding="utf-8")
    index = "# Research Directions Index\n\n" + (portfolio[:1600] or "A/C/D/E/F/B directions") + \
        "\n\nDirection briefs: A_A_MAP.md (A), C_TRANSPORT.md (C), D_LEBT.md (D), E_APG.md (E), F_OPEN_DIRECTION.md (F), B_ANCHOR.md (B). " + \
        "Direction rotation is Controller's schedule, not a ban on evidence-backed pivot; justify any pivot in output.\n"
    (d / "INDEX.md").write_text(index, encoding="utf-8")

    ldoc = _find_repo_doc(repo_root, "LONG_HORIZON_DIAGNOSTICS.md")
    lh_core = (
        "# Long-Horizon Diagnostics Brief\n\n"
        "Core principle: local updates T_t compose as S_T = T_{T-1} o ... o T_0(S_0) with non-commuting errors; "
        "every candidate card must state >=1 concrete falsifiable long-horizon prediction with measurement "
        "definition, scope and expected sign (training-time telemetry or offline held-out diagnostics, never loss input, no replay).\n\n"
        "Six observable families (choose those tied to your mechanism):\n"
        "1. Support transport displacement: mean ||mu_old(after T) - mu_old(before T)|| under identity target (expect < 0 delta vs baseline).\n"
        "2. Transport composition / closure residual error across operator chains (expect lower).\n"
        "3. A-map composition contraction: composed A-map step norms vs sum of step norms (expect contraction without worse task fit).\n"
        "4. LEBT basis drift: principal-angle / effective-rank change across boundaries (expect reduced drift, separability kept).\n"
        "5. APG exposure interaction: refresh counts and old-class readout delta per refresh at fixed budget.\n"
        "6. Task-age tail curve: per-task terminal accuracy delta by task age (early-task collapse reduction, not newest-only gain).\n"
        "Read related module code in worktree for exact measurement hooks; full formula sheet in research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md if needed.\n"
    )
    (d / "LONG_HORIZON_BRIEF.md").write_text(lh_core, encoding="utf-8")
    return d


def _extract_section_bullets(markdown_text):
    """Yield (subsection_title, bullet_text) handling multi-line wrapped bullets."""
    cur_sec = ""
    cur_b = None
    out = []

    def flush():
        nonlocal cur_b
        if cur_b is not None:
            b = " ".join(cur_b).strip()
            b = re.sub(r"\s+", " ", b)
            if b and b != "(none reported)":
                out.append((cur_sec, b))
            cur_b = None

    for ln in markdown_text.splitlines():
        if ln.startswith("#"):
            flush()
            if ln.startswith("### "):
                cur_sec = ln[4:].strip()
            continue
        st = ln.strip()
        if not st:
            flush()
            continue
        if st.startswith("- "):
            flush()
            cur_b = [st[2:].strip()]
        elif cur_b is not None:
            cur_b.append(st)
        else:
            flush()
    flush()
    return out


def ensure_knowledge_architecture(lifecycle_dir, state=None, repo_root=None, force=False):
    """Idempotent migration: split giant append-only Knowledge into curated core + archives.

    Never discards historical text: legacy prefix goes to
    `knowledge_archive/legacy_baseline_and_brain_synthesis.md`, every candidate
    increment/design block goes verbatim into `knowledge_archive/<cid>.md`, and
    distilled reusable entries populate bounded `RESEARCH_KNOWLEDGE.md`.
    """
    d = ensure_memory(lifecycle_dir, state)
    marker_p = d / ARCH_V2_MARKER
    if marker_p.is_file() and _curated_store_path(lifecycle_dir).is_file() and not force:
        ensure_direction_briefs(lifecycle_dir, repo_root=repo_root)
        if state is not None:
            update_research_frontier_in_knowledge(lifecycle_dir, state)
        return {"migrated": False, "knowledge_chars": (d / "RESEARCH_KNOWLEDGE.md").stat().st_size}

    old_kp = d / "RESEARCH_KNOWLEDGE.md"
    old_text = old_kp.read_text(encoding="utf-8", errors="replace") if old_kp.is_file() else ""
    store = _load_curated_store(lifecycle_dir)
    markers = re.compile(r"<!-- H6_KNOWLEDGE_(?:INCREMENT|DESIGN) candidate=(C\d+) [^\n]*-->")
    ms = list(markers.finditer(old_text))
    n_inc, n_des = 0, 0
    prefix = old_text[:ms[0].start()] if ms else old_text
    if prefix.strip():
        lp = archive_dir(lifecycle_dir) / "legacy_baseline_and_brain_synthesis.md"
        lp.parent.mkdir(parents=True, exist_ok=True)
        lp.write_text(prefix.strip() + "\n", encoding="utf-8")
        for sub, b in _extract_section_bullets(prefix):
            low = sub.lower()
            ref = "legacy baseline/R3xx synthesis"
            if "verified" in low or "facts" in low:
                _store_add(store, "verified_findings", b, ref=ref)
            elif "falsified" in low or "unsupported" in low:
                _store_add(store, "falsified_mechanisms", b, ref=ref)
            elif "unresolved" in low:
                _store_add(store, "open_questions", b, ref=ref)
            elif "do not repeat" in low:
                _store_add(store, "do_not_repeat", b, ref=ref)
            elif "directions worth" in low:
                _store_add(store, "open_questions", b, ref=ref)
            else:
                # Brain synthesis bullets and general notes -> cross-experiment lessons.
                _store_add(store, "lessons", b, ref=ref)

    for i, m in enumerate(ms):
        cid = m.group(1)
        block = old_text[m.start():(ms[i + 1].start() if i + 1 < len(ms) else len(old_text))].strip()
        raw_marker = m.group(0)
        kind_inc = "H6_KNOWLEDGE_INCREMENT" in raw_marker
        apath = _candidate_archive_file(lifecycle_dir, cid)
        old_a = apath.read_text(encoding="utf-8") if apath.is_file() else ""
        if raw_marker not in old_a:
            with open(apath, "a", encoding="utf-8", newline="\n") as fh:
                if not old_a:
                    fh.write("# %s Knowledge Archive (full postmortems and design records)\n\n" % cid)
                fh.write(block + "\n\n")
        if raw_marker not in (store.get("applied_markers") or []):
            store.setdefault("applied_markers", []).append(raw_marker)
        sm = re.search(r"stage=([^\s]+)", raw_marker)
        ref = cid + (" " + sm.group(1) if sm else " design")
        if kind_inc:
            n_inc += 1
        else:
            n_des += 1
        for sub, b in _extract_section_bullets(block):
            low = sub.lower()
            if kind_inc:
                if "validated facts" in low:
                    _store_add(store, "verified_findings", b, ref=ref)
                elif "falsified" in low or "active but ineffective" in low:
                    _store_add(store, "falsified_mechanisms", b, ref=ref)
                elif sub.startswith("Lessons") or low.startswith("lessons"):
                    _store_add(store, "lessons", b, ref=ref)
                elif "unresolved" in low:
                    _store_add(store, "open_questions", b, ref=ref)
                elif "do not repeat" in low:
                    _store_add(store, "do_not_repeat", b, ref=ref)
            else:
                if "unresolved" in low:
                    _store_add(store, "open_questions", b, ref=ref)
                elif "do not repeat" in low:
                    _store_add(store, "do_not_repeat", b, ref=ref)

    if not store.get("bottleneck"):
        store["bottleneck"] = (
            "Raise A_last/A_inc jointly with >=80% per-task terminal coverage (P0 >= 8/10, P3 >= 16/20) "
            "and long-horizon robustness. Recent C020-C024 candidates repeatedly improved mean signed "
            "deltas while missing per-task terminal coverage (C022 closest: P0 9/10, P3 15/20); "
            "mean-score gains without coverage transfer are the active bottleneck.")
    # Tighten Constitution and Architecture once (they are seed-controlled defaults).
    (d / "RESEARCH_CONSTITUTION.md").write_text(CONSTITUTION, encoding="utf-8")
    arch_p = d / "H6_CURRENT_ARCHITECTURE.md"
    arch_txt = arch_p.read_text(encoding="utf-8", errors="replace") if arch_p.is_file() else ARCHITECTURE
    if "Reading discipline:" not in arch_txt:
        arch_txt = arch_txt.replace(
            "read the actual files before designing a mechanism.",
            "read the actual files before designing a mechanism.  Reading discipline: "
            "read only modules, callers, state read/write sites, gradient paths and tests "
            "relevant to this candidate (plus both sides for cross-module changes); never "
            "re-scan all of src/approach or treat this overview as code.")
    arch_p.write_text(arch_txt, encoding="utf-8")

    ensure_direction_briefs(lifecycle_dir, repo_root=repo_root)
    _save_curated_store(lifecycle_dir, store)
    _write_curated_knowledge(lifecycle_dir, store, state_candidates=(state or {}).get("candidates"))
    # Refresh candidate history index with knowledge_ref.
    st = state or {}
    (d / "CANDIDATE_HISTORY.md").write_text(_history_table(st, lifecycle_dir=lifecycle_dir), encoding="utf-8")
    info = {"migrated": True, "migrated_utc": _utc(), "legacy_knowledge_chars": len(old_text),
            "increments_archived": n_inc, "design_blocks_archived": n_des,
            "knowledge_chars": (d / "RESEARCH_KNOWLEDGE.md").stat().st_size}
    C.write_json_atomic(marker_p, info)
    return info
