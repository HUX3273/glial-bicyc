#!/usr/bin/env python3
"""Executor-native Agent adapter for H6 autonomous research (ENM-1).

Replaces the Codex-specific worker layer (`codex exec` / codex-autoresearch
skill background loop) with a thin, structured invocation contract over the
Executor's own Agent runtime.  The default backend is the bundled native
WorkBuddy/CodeBuddy headless CLI (`codebuddy -p --output-format json
--json-schema ...`), discovered automatically; any executable implementing the
same small CLI contract can be substituted (useful for tests and for host
runtimes).

Design:
  * The Agent only performs scientific reasoning / candidate implementation /
    postmortem analysis.  It receives a complete research context (constitution,
    current architecture, accumulated knowledge, candidate history, state,
    failed-candidate context, seed budget, constraints) and must return a
    structured object validated by the Controller.
  * The Controller owns Git identity, experiment scheduling, gates, evidence,
    retries and final acceptance.  Agent self-reports about metrics/success are
    never trusted.
  * Prompts are passed via stdin (no Windows command-line length limit) and
    requests/responses are archived under autoresearch-lifecycle/agents/.
  * Credentials are never written to logs or repository files; auth failures
    are classified as AGENT_AUTH_REQUIRED (infrastructure/identity fault, not
    an algorithm failure).
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402

NO_WINDOW = 0x08000000 if os.name == "nt" else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if os.name == "nt" else 0

# --------------------------------------------------------------------------
# Native Agent error kinds
# --------------------------------------------------------------------------
AGENT_NOT_FOUND = "AGENT_NOT_FOUND"
AGENT_AUTH_REQUIRED = "AGENT_AUTH_REQUIRED"
AGENT_TIMEOUT = "AGENT_TIMEOUT"
AGENT_EXIT_ERROR = "AGENT_EXIT_ERROR"
AGENT_PROTOCOL_ERROR = "AGENT_PROTOCOL_ERROR"
AGENT_OUTPUT_INVALID = "AGENT_OUTPUT_INVALID"
AGENT_CANCELLED = "AGENT_CANCELLED"


class NativeAgentError(RuntimeError):
    def __init__(self, kind, message, record=None):
        super().__init__("[%s] %s" % (kind, message))
        self.kind = kind
        self.message = str(message)
        self.record = record or {}


DEFAULT_CONFIG = {
    "kind": "codebuddy-cli",
    "bin": "",
    "node_bin": "",
    "model": "",
    "timeout_seconds": 7200,
    "postmortem_timeout_seconds": 1800,
    "max_turns": 120,
    "permission_mode": "bypassPermissions",
    "dangerously_skip_permissions": True,
    "setting_sources": "project,local",
    "strict_mcp": True,
    "add_dir": True,
    "output_format": "json",
    "extra_args": [],
    "auth_error_markers": [
        "Authentication required", "Please use /login", "authentication failed",
        "AuthenticationRequiredError", "API key not configured", "not logged in",
    ],
    "forbidden_secret_markers": ["x-access-token:", "Authorization: Bearer", "sk-"],
}

CANDIDATE_SCHEMA = {
    "type": "object",
    "required": [
        "candidate_id", "status", "scientific_hypothesis", "mathematical_derivation",
        "mechanism_design", "predicted_effects", "falsification_conditions",
        "implementation_summary", "changed_files", "verification_plan",
        "knowledge_contribution", "research_notes",
    ],
    "properties": {
        "candidate_id": {"type": "string"},
        "status": {"type": "string", "enum": ["IMPLEMENTATION_READY", "NEEDS_MORE_REASONING"]},
        "scientific_hypothesis": {"type": "string"},
        "mathematical_derivation": {"type": "string"},
        "mechanism_design": {"type": "string"},
        "predicted_effects": {
            "type": "object",
            "properties": {"P0": {"type": "string"}, "P3": {"type": "string"},
                           "long_horizon": {"type": "string"}},
        },
        "falsification_conditions": {"type": "array", "items": {"type": "string"}},
        "implementation_summary": {"type": "string"},
        "changed_files": {"type": "array", "items": {"type": "string"}},
        "verification_plan": {"type": "string"},
        "research_notes": {"type": "string"},
        "knowledge_contribution": {
            "type": "object",
            "properties": {
                "validated_facts": {"type": "array", "items": {"type": "string"}},
                "new_hypotheses": {"type": "array", "items": {"type": "string"}},
                "unresolved_questions": {"type": "array", "items": {"type": "string"}},
                "do_not_repeat": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
}

POSTMORTEM_SCHEMA = {
    "type": "object",
    "required": [
        "candidate_id", "stage", "verdict", "analysis_summary",
        "validated_facts", "falsified_hypotheses", "lessons",
        "unresolved_questions", "recommended_next_directions", "do_not_repeat",
    ],
    "properties": {
        "candidate_id": {"type": "string"},
        "stage": {"type": "string"},
        "verdict": {"type": "string"},
        "analysis_summary": {"type": "string"},
        "validated_facts": {"type": "array", "items": {"type": "string"}},
        "falsified_hypotheses": {"type": "array", "items": {"type": "string"}},
        "active_but_ineffective_mechanisms": {"type": "array", "items": {"type": "string"}},
        "short_vs_long_horizon": {"type": "array", "items": {"type": "string"}},
        "protocol_differences": {"type": "array", "items": {"type": "string"}},
        "lessons": {"type": "array", "items": {"type": "string"}},
        "unresolved_questions": {"type": "array", "items": {"type": "string"}},
        "recommended_next_directions": {"type": "array", "items": {"type": "string"}},
        "do_not_repeat": {"type": "array", "items": {"type": "string"}},
    },
}


def agent_cfg(cfg=None):
    cfg = cfg if cfg is not None else C.CFG
    out = dict(DEFAULT_CONFIG)
    out.update(cfg.get("native_agent") or {})
    return out


def _is_script(path):
    return str(path).lower().endswith((".py", ".js", ".cjs", ".mjs"))


def _node_bin(acfg):
    cand = [acfg.get("node_bin"), os.environ.get("CODEBUDDY_NODE_BIN"),
            shutil.which("node")]
    home = pathlib.Path(os.path.expanduser("~"))
    cand += [str(p) for p in sorted(home.glob(".workbuddy/binaries/node/versions/*/node.exe"), reverse=True)]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        app = pathlib.Path(local) / "Programs" / "WorkBuddy" / "versions"
        cand += [str(p) for p in sorted(app.glob("*/resources/app.asar.unpacked/cli/node.exe"), reverse=True)]
    for c in cand:
        if c and pathlib.Path(c).is_file():
            return str(c)
    return ""


def _wrap_script(path, acfg):
    path = str(path)
    low = path.lower()
    if low.endswith(".py"):
        return [sys.executable, path]
    if low.endswith((".js", ".cjs", ".mjs")):
        node = _node_bin(acfg)
        if not node:
            return [path]
        return [node, path]
    return [path]


def discover_agent_command(cfg=None, env=None):
    """Resolve the native Agent CLI without exposing credentials.

    Order: env H6_NATIVE_AGENT_BIN -> native_agent.bin -> PATH
    (codebuddy/cbc/codebuddy-code) -> bundled WorkBuddy CLI (newest version).
    """
    env = env if env is not None else os.environ
    acfg = agent_cfg(cfg)
    raw = (env.get("H6_NATIVE_AGENT_BIN") or "").strip() or str(acfg.get("bin") or "").strip()
    candidates = []
    if raw:
        candidates.append(raw)
    else:
        for name in ("codebuddy", "cbc", "codebuddy-code"):
            w = shutil.which(name)
            if w:
                candidates.append(w)
        local = env.get("LOCALAPPDATA") or os.environ.get("LOCALAPPDATA")
        if local:
            app = pathlib.Path(local) / "Programs" / "WorkBuddy" / "versions"
            for p in sorted(app.glob("*/resources/app.asar.unpacked/cli/bin/codebuddy"), reverse=True):
                candidates.append(str(p))
    for cand in candidates:
        cand = os.path.expanduser(cand.strip().strip('"'))
        if not cand:
            continue
        # allow explicit command line with arguments (e.g. "python fake_agent.py")
        parts = None
        if pathlib.Path(cand).is_file():
            parts = _wrap_script(cand, acfg)
            binary = cand
        else:
            try:
                parts = shlex.split(cand, posix=(os.name != "nt"))
            except Exception:
                parts = None
            if parts and pathlib.Path(parts[0]).is_file():
                binary = parts[0]
            else:
                parts = None
                binary = cand
        if parts and (pathlib.Path(binary).is_file() or shutil.which(parts[0])):
            command = parts if (pathlib.Path(binary).is_file()) else [shutil.which(parts[0])] + parts[1:]
            if _is_script(binary) and len(command) == 1:
                command = _wrap_script(binary, acfg)
            return {"found": True, "kind": acfg.get("kind", "codebuddy-cli"),
                    "binary": binary, "command": command,
                    "version": _probe_version(command, acfg)}
    return {"found": False, "kind": acfg.get("kind", "codebuddy-cli"),
            "binary": None, "command": [], "version": None,
            "searched": candidates[:8]}


def _probe_version(command, acfg):
    """Best-effort version probe (`--version`) without invoking a model call."""
    if not command:
        return None
    try:
        env = dict(os.environ)
        env.pop("CODEBUDDY_AUTH_TOKEN", None)
        p = subprocess.run(list(command) + ["--version"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=15, env=env,
                           creationflags=NO_WINDOW)
        txt = p.stdout.decode("utf-8", "replace").strip().splitlines()
        return txt[0][:80] if txt else None
    except Exception:
        return None


# --------------------------------------------------------------------------
# Output parsing / validation
# --------------------------------------------------------------------------
def _strip_code_fence(text):
    s = str(text).strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.S)
    return m.group(1) if m else s


def _try_json(text):
    if isinstance(text, (dict, list)):
        return text
    if not isinstance(text, str):
        return None
    s = _strip_code_fence(text)
    try:
        return json.loads(s)
    except Exception:
        pass
    # find outermost JSON object/array embedded in prose
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = s.find(open_c), s.rfind(close_c)
        if i >= 0 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except Exception:
                continue
    return None


def parse_agent_stdout(stdout):
    """Parse native CLI JSON output; return (structured_obj, meta)."""
    raw = stdout.strip()
    data = _try_json(raw)
    if data is None:
        raise NativeAgentError(AGENT_PROTOCOL_ERROR,
                               "native agent stdout is not valid JSON (len=%d)" % len(stdout))
    events = data if isinstance(data, list) else [data]
    result_events = [e for e in events if isinstance(e, dict) and e.get("type") == "result"]
    if result_events:
        res = result_events[-1]
        meta = {
            "session_id": res.get("session_id") or next((e.get("session_id") for e in events
                                                         if isinstance(e, dict) and e.get("session_id")), None),
            "duration_ms": res.get("duration_ms"), "num_turns": res.get("num_turns"),
            "total_cost_usd": res.get("total_cost_usd"), "subtype": res.get("subtype"),
            "is_error": bool(res.get("is_error")),
        }
        if meta["is_error"]:
            raise NativeAgentError(AGENT_PROTOCOL_ERROR,
                                   "native agent reported error result: %s" % str(res.get("result"))[:500],
                                   meta)
        structured = None
        for k in ("structured_output", "structuredOutput", "structured_result", "output"):
            if isinstance(res.get(k), (dict, list)):
                structured = res[k]
                break
        if structured is None:
            val = res.get("result")
            if isinstance(val, dict):
                structured = val
            elif isinstance(val, str):
                parsed = _try_json(val)
                if isinstance(parsed, dict):
                    structured = parsed
        if not isinstance(structured, dict):
            raise NativeAgentError(AGENT_OUTPUT_INVALID,
                                   "native agent result contains no structured JSON object", meta)
        return structured, meta
    # no explicit result event: accept a direct structured dict
    if isinstance(data, dict) and any(k in data for k in ("candidate_id", "scientific_hypothesis",
                                                           "analysis_summary")):
        return data, {"session_id": data.get("session_id")}
    if isinstance(data, list):
        for e in reversed(data):
            if isinstance(e, dict):
                for k in ("structured_output", "structuredOutput"):
                    if isinstance(e.get(k), dict):
                        return e[k], {"session_id": e.get("session_id")}
    raise NativeAgentError(AGENT_PROTOCOL_ERROR, "native agent JSON output has no result object")


def _nonempty_str(v, minimum=8):
    return isinstance(v, str) and len(v.strip()) >= minimum


def _str_list(v, minimum_items=0):
    if not isinstance(v, list):
        return False
    cleaned = [str(x).strip() for x in v if str(x).strip()]
    return len(cleaned) >= minimum_items and len(cleaned) == len([x for x in v if str(x).strip()]) or len(cleaned) >= minimum_items


def validate_candidate_output(out, candidate_id):
    """Controller-side validation of the structured Agent output contract."""
    errs = []
    if not isinstance(out, dict):
        return False, ["output is not an object"]
    if str(out.get("candidate_id", "")).strip() != str(candidate_id):
        errs.append("candidate_id mismatch: %r != %r" % (out.get("candidate_id"), candidate_id))
    if out.get("status") != "IMPLEMENTATION_READY":
        errs.append("status must be IMPLEMENTATION_READY, got %r" % (out.get("status"),))
    for key in ("scientific_hypothesis", "mathematical_derivation", "mechanism_design",
                "implementation_summary", "verification_plan", "research_notes"):
        if not _nonempty_str(out.get(key), 12):
            errs.append("missing or too-short %s" % key)
    pe = out.get("predicted_effects")
    if not isinstance(pe, dict) or not all(_nonempty_str(pe.get(k), 4) for k in ("P0", "P3", "long_horizon")):
        errs.append("predicted_effects must include non-empty P0, P3, long_horizon")
    fc = out.get("falsification_conditions")
    if not isinstance(fc, list) or not [x for x in fc if str(x).strip()]:
        errs.append("falsification_conditions must be a non-empty list")
    cf = out.get("changed_files")
    if not isinstance(cf, list) or not [x for x in cf if str(x).strip()]:
        errs.append("changed_files must be a non-empty list")
    kc = out.get("knowledge_contribution")
    if not isinstance(kc, dict):
        errs.append("knowledge_contribution must be an object")
    else:
        for k in ("validated_facts", "new_hypotheses", "unresolved_questions", "do_not_repeat"):
            if not isinstance(kc.get(k), list):
                errs.append("knowledge_contribution.%s must be a list" % k)
    return (not errs), errs


def validate_postmortem_output(out, candidate_id, stage):
    errs = []
    if not isinstance(out, dict):
        return False, ["output is not an object"]
    if str(out.get("candidate_id", "")).strip() != str(candidate_id):
        errs.append("candidate_id mismatch")
    if str(out.get("stage", "")).strip() != stage:
        errs.append("stage mismatch: %r != %r" % (out.get("stage"), stage))
    if not _nonempty_str(out.get("analysis_summary"), 20):
        errs.append("analysis_summary missing or too short")
    for k in ("validated_facts", "falsified_hypotheses", "lessons",
              "unresolved_questions", "recommended_next_directions", "do_not_repeat"):
        if not isinstance(out.get(k), list):
            errs.append("%s must be a list" % k)
    if not [x for x in (out.get("lessons") or []) if str(x).strip()]:
        errs.append("lessons must contain at least one concrete scientific lesson")
    return (not errs), errs


# --------------------------------------------------------------------------
# Prompt construction
# --------------------------------------------------------------------------
def _gate_summary(cfg):
    out = {}
    for st in ("10ep", "30ep", "200ep"):
        g = cfg["gates"][st]
        out[st] = {
            "epochs": cfg["stages"][st]["epochs"],
            "seeds": list(cfg["stages"][st]["seeds"]),
            "protocols": list(cfg["stages"][st]["protocols"]),
            "rule": g.get("rule") or cfg["stages"][st]["rule"],
            "require_all_metrics_positive": g.get("require_all_metrics_positive"),
            "coverage_required": g.get("coverage_required") or cfg.get("coverage_required"),
            "coverage_scope": g.get("coverage_scope"),
        }
    return out


def _compact_candidates(state, limit=10):
    out = []
    for cid in sorted((state or {}).get("candidates") or {})[-limit:]:
        c = state["candidates"][cid] or {}
        row = {"candidate_id": cid, "status": c.get("status"), "direction": c.get("direction"),
               "parent_sha": str(c.get("parent_sha") or "")[:12],
               "candidate_sha": str(c.get("candidate_sha") or "")[:12],
               "hypothesis": (c.get("hypothesis") or "")[:280],
               "failure_reason": (c.get("failure_reason") or c.get("failure_context") or "")[:400]}
        for k in ("stage10_summary", "stage30_summary", "stage200_summary"):
            s = c.get(k)
            if isinstance(s, dict):
                row[k] = {kk: s.get(kk) for kk in ("gate_pass", "gate_verdict", "score", "search_score",
                                                    "delta", "deltas", "coverage", "vector") if kk in s}
        out.append(row)
    return out


def _format_memory(memory):
    parts = []
    for name, text in (memory or {}).items():
        if str(text).strip():
            parts.append("### FILE: research/h6_autoresearch/%s\n```\n%s\n```" % (
                name, str(text).rstrip()))
    return "\n\n".join(parts)


CANDIDATE_TASK_TEMPLATE = """You are the Executor-native Research Agent for H6 Continuous Autoresearch (ENM-1).
You own scientific reasoning and algorithm implementation for ONE candidate.
The deterministic Controller owns experiment scheduling, gates, evidence sync, Git commits and final acceptance. Do not try to run GPU experiments, edit gates/evaluators/seed policy, or claim experiment success.

## Task
- task_kind: candidate
- candidate_id: {candidate_id}
- parent_sha: {parent_sha}
- parent_candidate: {parent_candidate}
- direction_id (non-binding initial clue): {direction_id}
- direction_name (non-binding initial clue): {direction_name}
- direction_policy: Worker owns research direction and hypothesis. Treat direction_id/direction_name as optional initial clues only; you may follow, revise or pivot to any H6-internal mechanism from evidence (justify pivots in output and include chosen_direction).
- branch: {branch}
- worktree: {worktree}
- failure_context: {failure_context}

## Non-negotiable research constraints (also in RESEARCH_CONSTITUTION.md)
- Must remain an H6-based algorithm behind the stable `--h6-variant H6-AR` entry; clean foundation = QMC-GC + C003 discriminative LEBT basis + native APG ON.
- Absolutely forbidden: task_id dependence, task-position dependence, future information, old-sample replay/exemplars, protocol-specific manually tuned parameters, modifying official B0/task split/order or the canonical evaluator, modifying `tools/autoresearch/h6_common.py`, `h6_rules.py`, `h6_guard.py`, `h6_verify.py`, `stage_config.json`, `evidence_sync.py`, `state_machine.py`, `remote_runner.py`, `identity_pins.json`, or anything under `autoresearch-lifecycle/`, `autoresearch-results/`.
- Approved mutable scope for this candidate: `src/approach/`, `fsccl74/run_h6_reset.py`, `tests/`, `research/h6_autoresearch/`.
- You must change at least one file under `src/approach/` (real algorithm change, not docs/tests only), and create/update a candidate card at `research/h6_autoresearch/candidate_cards/{candidate_id}.md`.
- The candidate card MUST contain a valid mechanism evidence block (JSON inside HTML comment):
  <!-- H6_MECHANISM_EVIDENCE {{"hypothesis":"...","activation_counts":["pgq","lebt","apg"],"effect_counters":{{"<counter_name>":1}},"falsifier":"..."}} -->
  The effect counter must be a real diag_counts key emitted by your code path, non-zero when the mechanism runs.
- Stage-dependent seed budget (Controller enforces): 10ep seeds [0]; 30ep seeds [0]; 200ep seeds [0,1]. 10ep/30ep are single-seed screening/confirmation, never cross-seed robustness. Seed 1 is prohibited at 10/30ep; seeds 2/3 prohibited everywhere.
- Gates (Controller evaluates, cannot be changed): {gates_json}
- Do NOT run training or `h6_verify.py`; do NOT create git commits. Leave all edits uncommitted in the working tree; the Controller validates scope and creates the immutable candidate commit (code SHA).
- Do not read or write secrets/credentials. Do not use network unless genuinely needed for scientific literature; prefer repository evidence.

## Current Controller state summary
{state_json}

## Persistent research memory (load and use it; cite implications)
{memory_text}

## Recent candidate history (compact index; full immutable evidence on branch autoresearch-evidence)
{history_json}

## Deliverable
1. Implement a coherent, falsifiable candidate algorithm inside the working tree following your assigned direction (or argue a justified pivot from evidence in the notes).
2. Write the candidate card `research/h6_autoresearch/candidate_cards/{candidate_id}.md` with the mechanism-evidence block, hypothesis, derivation, falsification, predicted effects.
3. Return ONLY a JSON object matching the required schema via the structured output contract:
{schema_json}

Mandatory content quality:
- scientific_hypothesis: explicit causal hypothesis, not a list of code edits.
- mathematical_derivation: the derivation/argument and expected sign of effects.
- mechanism_design: exact mechanism, where it hooks into H6, what existing mechanisms it complements.
- predicted_effects: P0, P3, long_horizon (expected directions and reasoning).
- falsification_conditions: what experimental result would refute the hypothesis.
- implementation_summary: what you changed and why.
- changed_files: exact repo-relative paths of ALL files you modified/created (must match the actual working-tree diff exactly; no extra files).
- verification_plan: what the Controller's 10ep/30ep/200ep measurements and diagnostics should show if true.
- knowledge_contribution: validated_facts cited, new_hypotheses, unresolved_questions, do_not_repeat.
- research_notes: limitations, risks, alternatives considered.
The Agent distinguishes facts, derivations, experimental observations, hypotheses and unresolved questions in the text fields.
"""


POSTMORTEM_TASK_TEMPLATE = """You are the Executor-native Research Agent for H6 Continuous Autoresearch (ENM-1), performing a scientific postmortem and knowledge update.
The Controller has already completed and archived the candidate's experiment(s). Do NOT modify code, run experiments, or alter evidence; only analyze and return structured knowledge.

## Candidate
- candidate_id: {candidate_id}
- stage: {stage}
- verdict: {verdict}
- code SHA: {candidate_sha}
- parent SHA: {parent_sha}
- direction: {direction}
- hypothesis: {hypothesis}
- failure/outcome context: {failure_context}
- stage summary (Controller-computed, authoritative): {stage_summary_json}

## Archived evidence pointers
{evidence_json}

## Raw task-matrix summary available in this checkout
- 10ep artifact: `autoresearch-lifecycle/verify/{sha12}/result.json` (if present)
- 30ep/200ep artifact: `autoresearch-lifecycle/validation/{candidate_id}/{stage}/result.json` (if present)
Read the metrics above; if files exist you may inspect per-seed signed_deltas and terminal_deltas. Do not invent numbers not present in the authoritative summary.

## Persistent research memory before this update
{memory_text}

## Task
Extract the scientific information from this candidate's outcome so the next candidate does not repeat mistakes:
- Was the hypothesis falsified, supported, or only partially tested?
- Did the mechanism actually activate (diag/effect counters) vs merely being present?
- If active, why might it fail to produce gains (or produce P0/P3 asymmetric effects)?
- What does short-vs-long-horizon or coverage behavior imply?
- What should the next candidate change/combine/avoid?
Return ONLY structured JSON matching the schema:
{schema_json}

Mandatory: analysis_summary, validated_facts, falsified_hypotheses, lessons (at least one concrete lesson), unresolved_questions, recommended_next_directions, do_not_repeat, plus optional active_but_ineffective_mechanisms, short_vs_long_horizon, protocol_differences.
"""


def _format_memory_for_task(task, memory):
    """Avoid re-injecting full memory when a version-pinned snapshot dir is given."""
    snap = (task or {}).get("memory_snapshot_dir")
    if snap and not memory:
        core = ["RESEARCH_CONSTITUTION.md", "H6_CURRENT_ARCHITECTURE.md",
                "RESEARCH_KNOWLEDGE.md", "CANDIDATE_HISTORY.md"]
        return ("Memory snapshot (Layer 1 core files at root, read on demand): %s\n" % snap +
                "Core files: " + ", ".join(core) +
                ("\nDirection brief: %s" % task.get("direction_brief_path") if task.get("direction_brief_path") else "") +
                ("\nLong-horizon brief: %s" % task.get("long_horizon_brief_path") if task.get("long_horizon_brief_path") else ""))
    return _format_memory(memory)


def build_candidate_prompt(task):
    memory = task.get("memory") or {}
    return CANDIDATE_TASK_TEMPLATE.format(
        candidate_id=task["candidate_id"],
        parent_sha=task.get("parent_sha"),
        parent_candidate=task.get("parent_candidate"),
        direction_id=task.get("direction_id"),
        direction_name=task.get("direction_name"),
        branch=task.get("branch"),
        worktree=task.get("worktree"),
        failure_context=task.get("failure_context") or "(none: first candidate or clean context)",
        gates_json=json.dumps(task.get("gates") or {}, sort_keys=True, ensure_ascii=False),
        state_json=json.dumps(task.get("state_summary") or {}, indent=1, sort_keys=True, ensure_ascii=False),
        memory_text=_format_memory_for_task(task, memory),
        history_json=json.dumps(task.get("history") or [], ensure_ascii=False)[:12000],
        schema_json=json.dumps(CANDIDATE_SCHEMA, separators=(",", ":"), ensure_ascii=False),
    )


def build_postmortem_prompt(task):
    return POSTMORTEM_TASK_TEMPLATE.format(
        candidate_id=task["candidate_id"],
        stage=task.get("stage"),
        verdict=task.get("verdict"),
        candidate_sha=task.get("candidate_sha"),
        sha12=str(task.get("candidate_sha") or "")[:12],
        parent_sha=task.get("parent_sha"),
        direction=task.get("direction"),
        hypothesis=task.get("hypothesis"),
        failure_context=task.get("failure_context") or "(none)",
        stage_summary_json=json.dumps(task.get("stage_summary") or {}, indent=1, sort_keys=True, ensure_ascii=False),
        evidence_json=json.dumps(task.get("evidence") or {}, indent=1, sort_keys=True, ensure_ascii=False),
        memory_text=_format_memory_for_task(task, task.get("memory") or {}),
        schema_json=json.dumps(POSTMORTEM_SCHEMA, separators=(",", ":"), ensure_ascii=False),
    )


# --------------------------------------------------------------------------
# Invocation
# --------------------------------------------------------------------------
def _kill_tree(proc):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=NO_WINDOW, timeout=30)
        else:
            import signal
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _sanitize_output(text, limit=2000):
    s = str(text or "")
    s = re.sub(r"x-access-token:[^@\s]+@", "x-access-token:[REDACTED]@", s)
    s = re.sub(r"Bearer\s+[A-Za-z0-9._\-]{12,}", "Bearer [REDACTED]", s)
    s = re.sub(r"sk-[A-Za-z0-9_\-]{12,}", "[REDACTED_KEY]", s)
    return s[:limit]


class NativeAgent:
    """Invoke the Executor-native agent CLI with structured I/O + archiving."""

    def __init__(self, repo_root, lifecycle_dir, cfg=None, env=None):
        self.repo_root = pathlib.Path(repo_root)
        self.lifecycle = pathlib.Path(lifecycle_dir)
        self.cfg = cfg if cfg is not None else C.CFG
        self.acfg = agent_cfg(self.cfg)
        self.env = env if env is not None else os.environ
        self.agents_dir = self.lifecycle / "agents"

    # -- command ----------------------------------------------------------
    def resolve(self):
        info = discover_agent_command(self.cfg, self.env)
        return info

    def child_env(self, acfg=None):
        """Build the child CLI environment with host auth handover applied.

        The desktop sidecar normally injects the at-rest key when it spawns a
        CLI.  A standalone controller instead uses a dedicated CLI profile
        created once via `codebuddy /login`.  Point the child at that profile
        and strip host-only flags that would disable its own token restore.
        Credentials are never written to repository files or logs.
        """
        acfg = acfg or self.acfg
        env = dict(self.env)
        for key in acfg.get("auth_env_strip") or []:
            env.pop(str(key), None)
        cfg_dir = str(acfg.get("config_dir") or "").strip()
        if cfg_dir:
            env["CODEBUDDY_CONFIG_DIR"] = cfg_dir
        auth_file = str(acfg.get("auth_file_path") or "").strip()
        if auth_file:
            env["CODEBUDDY_AUTH_FILE_PATH"] = auth_file
        return env

    def _base_args(self, schema, acfg, session_id=None, resume=False):
        args = ["-p", "--output-format", str(acfg.get("output_format", "json"))]
        if acfg.get("structured_output", True):
            args += ["--json-schema", json.dumps(schema, separators=(",", ":"), ensure_ascii=False)]
        if acfg.get("add_dir", True):
            args += ["--add-dir", str(self.repo_root)]
        if acfg.get("permission_mode"):
            args += ["--permission-mode", str(acfg["permission_mode"])]
        if acfg.get("dangerously_skip_permissions", True):
            args += ["--dangerously-skip-permissions"]
        if acfg.get("max_turns"):
            args += ["--max-turns", str(int(acfg["max_turns"]))]
        if acfg.get("model"):
            args += ["--model", str(acfg["model"])]
        if acfg.get("setting_sources"):
            args += ["--setting-sources", str(acfg["setting_sources"])]
        if acfg.get("strict_mcp", True):
            args += ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
        if session_id:
            if resume:
                args += ["--resume", str(session_id)]
            else:
                args += ["--session-id", str(session_id)]
        args += list(acfg.get("extra_args") or [])
        return args

    def _run(self, kind, prompt, schema, run_dir, timeout, session_id=None,
             resume=False, extra_record=None):
        acfg = self.acfg
        run_dir = pathlib.Path(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        info = self.resolve()
        record = {
            "schema_version": 1, "invocation_kind": kind, "attempt_dir": str(run_dir),
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "adapter_kind": acfg.get("kind"), "agent_binary": info.get("binary"),
            "agent_version": info.get("version"),
            "structured_output": bool(acfg.get("structured_output", True)),
            "prompt_chars": len(prompt),
        }
        if extra_record:
            record.update(extra_record)
        if not info.get("found"):
            record.update({"ok": False, "error_kind": AGENT_NOT_FOUND,
                           "error": "native agent CLI not found; searched: %s" % (
                               [x if len(str(x)) < 160 else str(x)[:160] + "..." for x in info.get("searched", [])]),
                           "ended_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            _write_record(run_dir, record)
            raise NativeAgentError(AGENT_NOT_FOUND, record["error"], record)
        sid = session_id or str(uuid.uuid4())
        args = self._base_args(schema, acfg, session_id=sid, resume=resume)
        cmd = list(info["command"]) + args
        record["session_id"] = sid
        record["resume"] = bool(resume)
        record["command"] = [str(c) for c in info["command"]] + [a if len(a) < 200 else a[:120] + "...(schema/args)" for a in args]
        (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        _write_record(run_dir, record)
        env = self.child_env(acfg)
        t0 = time.time()
        try:
            proc = subprocess.Popen(cmd, cwd=str(self.repo_root), env=env,
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,
                                    creationflags=NO_WINDOW | CREATE_NEW_PROCESS_GROUP)
        except Exception as exc:  # noqa: BLE001
            record.update({"ok": False, "error_kind": AGENT_NOT_FOUND,
                           "error": "failed to start native agent: %s" % _sanitize_output(exc, 400)})
            _write_record(run_dir, record)
            raise NativeAgentError(AGENT_NOT_FOUND, record["error"], record)
        try:
            out_b, err_b = proc.communicate(input=prompt.encode("utf-8"), timeout=float(timeout))
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                out_b, err_b = proc.communicate(timeout=15)
            except Exception:
                out_b, err_b = b"", b""
            (run_dir / "stdout.log").write_bytes(out_b)
            (run_dir / "stderr.log").write_bytes(err_b)
            record.update({"ok": False, "rc": None, "elapsed_sec": round(time.time() - t0, 1),
                           "error_kind": AGENT_TIMEOUT,
                           "error": "native agent timed out after %ss" % timeout,
                           "ended_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            _write_record(run_dir, record)
            raise NativeAgentError(AGENT_TIMEOUT, record["error"], record)
        stdout = out_b.decode("utf-8", "replace")
        stderr = err_b.decode("utf-8", "replace")
        (run_dir / "stdout.log").write_text(stdout, encoding="utf-8")
        (run_dir / "stderr.log").write_text(stderr, encoding="utf-8")
        record["rc"] = proc.returncode
        record["elapsed_sec"] = round(time.time() - t0, 1)
        record["ended_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        low = (stdout + "\n" + stderr).lower()
        try:
            if any(str(m).lower() in low for m in acfg.get("auth_error_markers") or []):
                raise NativeAgentError(AGENT_AUTH_REQUIRED,
                                       "native agent requires authentication: %s" % _sanitize_output(
                                           stderr or stdout, 500))
            if proc.returncode != 0:
                raise NativeAgentError(AGENT_EXIT_ERROR,
                                       "native agent exited %s: %s" % (
                                           proc.returncode, _sanitize_output(stderr or stdout, 800)))
            out, meta = parse_agent_stdout(stdout)
            record.update({"ok": True, "error_kind": None, "error": None,
                           "session_id": meta.get("session_id") or sid,
                           "result_meta": {k: meta.get(k) for k in ("duration_ms", "num_turns",
                                                                     "total_cost_usd", "subtype")}})
            _write_record(run_dir, record)
            return out, meta, record
        except NativeAgentError as exc:
            if exc.record:
                record.update({k: v for k, v in exc.record.items() if k in ("session_id",)})
            record.update({"ok": False, "error_kind": exc.kind,
                           "error": _sanitize_output(exc.message, 1200)})
            if not record.get("session_id"):
                record["session_id"] = sid
            _write_record(run_dir, record)
            # attach updated record to the exception for the caller
            exc.record = record
            raise

    def invoke_candidate(self, task, attempt=1, session_id=None, resume=False, timeout=None):
        prompt = build_candidate_prompt(task)
        run_dir = self.agents_dir / task["candidate_id"] / ("candidate_attempt%02d" % attempt)
        timeout = timeout or self.acfg.get("timeout_seconds", 7200)
        out, meta, record = self._run("candidate", prompt, CANDIDATE_SCHEMA, run_dir, timeout,
                                      session_id=session_id, resume=resume,
                                      extra_record={"candidate_id": task["candidate_id"],
                                                    "attempt": attempt})
        ok, errs = validate_candidate_output(out, task["candidate_id"])
        if not ok:
            record.update({"ok": False, "error_kind": AGENT_OUTPUT_INVALID,
                           "error": "; ".join(errs[:8]), "validation_errors": errs})
            _write_record(run_dir, record)
            self.archived_output(task["candidate_id"], attempt, out, "candidate")
            raise NativeAgentError(AGENT_OUTPUT_INVALID, "; ".join(errs[:8]), record)
        self.archived_output(task["candidate_id"], attempt, out, "candidate")
        return out, meta, record

    def invoke_postmortem(self, task, attempt=1, session_id=None, resume=False, timeout=None):
        prompt = build_postmortem_prompt(task)
        tag = "%s_%s" % (task["stage"], task.get("verdict", "outcome"))
        run_dir = self.agents_dir / task["candidate_id"] / ("postmortem_%s_attempt%02d" % (tag, attempt))
        timeout = timeout or self.acfg.get("postmortem_timeout_seconds", 1800)
        out, meta, record = self._run("postmortem", prompt, POSTMORTEM_SCHEMA, run_dir, timeout,
                                      session_id=session_id, resume=resume,
                                      extra_record={"candidate_id": task["candidate_id"],
                                                    "stage": task["stage"], "attempt": attempt})
        ok, errs = validate_postmortem_output(out, task["candidate_id"], task["stage"])
        if not ok:
            record.update({"ok": False, "error_kind": AGENT_OUTPUT_INVALID,
                           "error": "; ".join(errs[:8]), "validation_errors": errs})
            _write_record(run_dir, record)
            self.archived_output(task["candidate_id"], attempt, out, "postmortem_%s" % tag)
            raise NativeAgentError(AGENT_OUTPUT_INVALID, "; ".join(errs[:8]), record)
        self.archived_output(task["candidate_id"], attempt, out, "postmortem_%s" % tag)
        return out, meta, record

    def archived_output(self, candidate_id, attempt, out, tag):
        try:
            d = self.agents_dir / candidate_id
            d.mkdir(parents=True, exist_ok=True)
            p = d / ("%s_attempt%02d.output.json" % (tag, attempt))
            p.write_text(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                         encoding="utf-8")
            return p
        except Exception:
            return None


def _write_record(run_dir, record):
    try:
        (pathlib.Path(run_dir) / "run_record.json").write_text(
            json.dumps(record, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    except Exception:
        pass


def environment_report(repo_root=None, lifecycle_dir=None, cfg=None):
    """Discovery summary for migration report/tests (never includes secrets)."""
    cfg = cfg if cfg is not None else C.CFG
    info = discover_agent_command(cfg)
    return {
        "adapter_kind": agent_cfg(cfg).get("kind"),
        "agent_cli_found": bool(info.get("found")),
        "binary": info.get("binary"),
        "version": info.get("version"),
        "command_prefix": info.get("command"),
        "codex_required": False,
        "legacy_skill_cli_present": (pathlib.Path(os.path.expanduser("~")) /
                                     ".agents/skills/codex-autoresearch/scripts/autoresearch.py").is_file(),
    }


def auth_probe(repo_root=None, lifecycle_dir=None, cfg=None, timeout=120):
    """One-shot headless auth check; returns a sanitized status record.

    Uses the same resolved binary and child environment as a real research
    invocation, but issues a trivial prompt.  No credential value is returned.
    """
    cfg = cfg if cfg is not None else C.CFG
    acfg = agent_cfg(cfg)
    info = discover_agent_command(cfg)
    out = {"ok": False, "status": "AGENT_AUTH_REQUIRED", "adapter_kind": acfg.get("kind"),
           "binary": info.get("binary"), "config_dir": acfg.get("config_dir") or None,
           "auth_file_path": acfg.get("auth_file_path") or None}
    if not info.get("found"):
        out["status"] = AGENT_NOT_FOUND
        out["error"] = "native agent CLI not found"
        return out
    agent = NativeAgent(repo_root or C.ROOT, lifecycle_dir or pathlib.Path(C.ROOT) / "autoresearch-lifecycle",
                        cfg=cfg)
    cmd = list(info["command"]) + ["-p", "Reply with exactly: OK", "--output-format", "json",
                                   "--max-turns", "1", "--tools", ""]
    if acfg.get("setting_sources"):
        cmd += ["--setting-sources", str(acfg["setting_sources"])]
    if acfg.get("strict_mcp", True):
        cmd += ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
    try:
        proc = subprocess.run(cmd, cwd=str(repo_root or C.ROOT), input=b"Reply with exactly: OK",
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                              env=agent.child_env(acfg), creationflags=NO_WINDOW)
        text = (proc.stdout or b"").decode("utf-8", "replace") + "\n" + \
               (proc.stderr or b"").decode("utf-8", "replace")
        low = text.lower()
        if any(str(m).lower() in low for m in acfg.get("auth_error_markers") or []):
            out["status"] = AGENT_AUTH_REQUIRED
            out["error"] = _sanitize_output(text, 400)
            return out
        if proc.returncode != 0:
            out["status"] = AGENT_EXIT_ERROR
            out["error"] = _sanitize_output(text, 400)
            return out
        if "OK" not in text:
            out["status"] = AGENT_PROTOCOL_ERROR
            out["error"] = _sanitize_output(text, 400)
            return out
        out["ok"] = True
        out["status"] = "AUTH_OK"
        return out
    except subprocess.TimeoutExpired:
        out["status"] = AGENT_TIMEOUT
        out["error"] = "auth probe timed out after %ss" % timeout
        return out
    except Exception as exc:  # noqa: BLE001
        out["status"] = AGENT_NOT_FOUND
        out["error"] = _sanitize_output(exc, 400)
        return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: native_agent.py auth-probe [--root DIR] [--timeout SEC]")
        return 0
    if argv[0] != "auth-probe":
        print("unknown command %r" % argv[0]); return 2
    root = pathlib.Path(C.ROOT)
    timeout = 120
    if "--root" in argv:
        root = pathlib.Path(argv[argv.index("--root") + 1])
    if "--timeout" in argv:
        timeout = int(argv[argv.index("--timeout") + 1])
    print(json.dumps(auth_probe(repo_root=root, timeout=timeout), indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
