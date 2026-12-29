#!/usr/bin/env python3
"""Manual-research verification anchors and strict-order enforcement.

Why this exists
---------------
In the 2026-12-29 SCC manual round, Brain's manual request named "C101 H6-AR-SCC"
(`candidate/H6-AR-SymmetricConflict` @ 57dd9d82, config `H6-AR-SCC`, module
`src/approach/h6_symmetric_conflict.py`, telemetry `h6_symmetric_conflict`).
Auto research had independently created an auto candidate also numbered C101
(PVQ readout), which passed 10ep and failed 30ep.  The Worker read "C101 failed"
in the manual text's fallback clause, concluded the manually requested algorithm
had failed, and delivered two unrelated objectives (DMA / UAC) instead of porting
SCC.  The manual requirements were correctly injected but not compliance-checked
at submission time.

This module provides:
  - deterministic extraction of verifiable anchors from manual requirements text;
  - fail-closed submission validation so a non-compliant bundle is rejected before
    it reaches GPU verification;
  - an unambiguous priority note attached to every manual task so numeric candidate
    IDs assigned by the Controller are never mistaken for the manual algorithm's ID
    and auto-research outcomes never substitute for evaluating the manual target.
"""
from __future__ import annotations

import re

_FILE_PAT = re.compile(r"\b((?:src/approach|tests)/[A-Za-z0-9_./-]*h6_[a-z0-9_]+\.py)\b")
_BRANCH_PAT = re.compile(r"\b((?:candidate|research)/[A-Za-z0-9][A-Za-z0-9_.-]+)\b")
_SHA_PAT = re.compile(r"\b([0-9a-f]{40})\b")
_CONFIG_PAT = re.compile(r"\b(H6-AR-[A-Z0-9][A-Z0-9-]+)\b")
_TELEM_PAT = re.compile(r"`(h6_[a-z0-9_]+)`")


def extract_anchors(text: str) -> dict:
    """Extract machine-checkable anchors from manual research requirements.

    Returns a JSON-serialisable dict; empty lists/strings are omitted.  When no
    concrete branch/config/module anchor is present (e.g. a purely conceptual
    request), enforcement is a no-op so older manual rounds remain compatible.
    """
    text = str(text or "")
    anchors = {}
    branches = [b for b in _BRANCH_PAT.findall(text) if b.startswith("candidate/")]
    if branches:
        anchors["source_branch"] = branches[0]
    shas = _SHA_PAT.findall(text)
    if shas:
        anchors["source_commit"] = shas[0]
    files = sorted(set(_FILE_PAT.findall(text)))
    if files:
        anchors["required_files"] = files
    configs = sorted(set(_CONFIG_PAT.findall(text)))
    if configs:
        anchors["required_config"] = configs[0]
    telems = sorted(set(_TELEM_PAT.findall(text)))
    if telems:
        anchors["required_telemetry"] = telems[0]
        if len(telems) > 1:
            anchors["required_telemetry_all"] = telems
    return anchors


def priority_note() -> str:
    """Unambiguous priority clause injected into task.manual_research.note."""
    return (
        " | STRICT MANUAL TARGET RULE (infrastructure-enforced): The algorithm, branch, config "
        "and module named in user_requirements are the exact MANUAL target of this round, "
        "NOT Controller-assigned candidate IDs. Numeric C0xx IDs (e.g. an auto-research C101) "
        "are labels only; an auto candidate with the same number is a DIFFERENT algorithm and "
        "its pass/fail outcome MUST NOT be treated as evidence about the manually requested "
        "algorithm. Implement and verify the exact manual target FIRST (Stage 0 CPU tests + "
        "required telemetry, then Controller-scheduled 10ep). Fallback clauses inside "
        "user_requirements may be considered ONLY AFTER the manual target itself has been "
        "implemented and evaluated by the Controller. If verification_anchors are present, "
        "every required file / config / telemetry anchor must appear in the submitted bundle "
        "or submission is rejected (MANUAL_ANCHOR_MISSING)."
    )


def _variants(rec_or_out):
    task = (rec_or_out or {}).get("task") or {}
    out = task.get("output") if "output" in task else rec_or_out
    if isinstance(out, dict) and isinstance(out.get("variants"), list):
        return out["variants"]
    return [out]


def _bundle_text(variants):
    chunks = []
    for v in variants:
        if not isinstance(v, dict):
            continue
        for k in ("scientific_hypothesis", "hypothesis", "mechanism_design", "implementation_summary",
                  "research_notes", "analysis_summary", "lessons", "candidate_card", "title"):
            val = v.get(k)
            if isinstance(val, str):
                chunks.append(val)
            elif isinstance(val, list):
                chunks.extend(str(x) for x in val)
            elif isinstance(val, dict):
                chunks.append(str(val))
    return "\n".join(chunks)


def _changed_files(variants):
    files = set()
    for v in variants:
        if isinstance(v, dict):
            for f in (v.get("changed_files") or []):
                files.add(str(f).replace("\\", "/").lstrip("./"))
    return files


def validate_manual_anchors(task_rec, output) -> tuple[bool, list[str]]:
    """Fail-closed check that a submitted manual bundle actually implements its target.

    Returns (ok, errors).  Only called when the task carries manual_research with
    non-empty verification_anchors; otherwise returns (True, []).
    """
    task = (task_rec or {}).get("task") or {}
    mr = task.get("manual_research") or {}
    anchors = mr.get("verification_anchors") or {}
    if not isinstance(anchors, dict) or not anchors:
        return True, []
    variants = _variants(output)
    files = _changed_files(variants)
    blob = _bundle_text(variants)
    errs = []
    for f in (anchors.get("required_files") or []):
        f = str(f).replace("\\", "/").lstrip("./")
        if f not in files:
            errs.append("MANUAL_ANCHOR_MISSING: required file %s not in submitted changed_files" % f)
    cfg = anchors.get("required_config")
    if cfg and str(cfg) not in blob:
        errs.append("MANUAL_ANCHOR_MISSING: required config %s not referenced in submitted output" % cfg)
    tels = anchors.get("required_telemetry_all") or ([anchors["required_telemetry"]]
                                                     if anchors.get("required_telemetry") else [])
    for tel in tels:
        if str(tel) not in blob:
            errs.append("MANUAL_ANCHOR_MISSING: required telemetry %s not referenced in submitted output" % tel)
    branch = anchors.get("source_branch")
    if branch and str(branch) not in blob:
        errs.append("MANUAL_ANCHOR_MISSING: source branch %s not referenced in submitted output" % branch)
    commit = anchors.get("source_commit")
    if commit and str(commit)[:12].lower() not in blob.lower():
        errs.append("MANUAL_ANCHOR_MISSING: source commit %s not referenced in submitted output" % str(commit)[:12])
    return (not errs), errs
