#!/usr/bin/env python3
"""Outer candidate lifecycle controller for H6 continuous autoresearch.

Seed policy v3 (stage-dependent, effective 2026-12-22; supersedes the uniform
two-seed rule): 10ep = seed 0 only; 30ep = seed 0 only; 200ep = seeds 0 and 1.
Seed 1 is prohibited at 10ep/30ep; seed 2/3 are prohibited everywhere.  See
stage_config.json (stage_seed_policy) as the single source of truth.

Inner loop  : Executor-native research agent (ENM-1, native_agent.py) designs
              and implements one candidate on its development branch; the
              Controller owns Git identity, validation and experiments.
Outer loop  : this controller.  For every candidate Cxxx:
                native agent design/implementation (structured output +
                Controller commit validation) -> 10ep verification directly
                (h6_verify.py, seed 0 only, P0/P3 = 2 training cells)
                  -> promote when the artifact passes the configured strict
                     gate (v3_strict: seed0 P0/P3 all six signed deltas
                     strictly > 0 AND terminal coverage >= 80% on both
                     protocols) + compliance/mechanism guard
                30ep confirmation (P0/P3 x seed 0, 2 cells; same strict gate)
                200ep validation (P0/P3 x seeds 0,1, 4 cells; two-seed mean
                     all six deltas strictly > 0 AND each seed's own terminal
                     coverage >= 80% on P0 and P3)
Every completed/failed stage exports a verified GitHub evidence bundle before
the lifecycle may advance (evidence_sync.py; SYNC_PENDING on failure).
                  -> RESEARCH_ACCEPTED if all pass; otherwise archive the
                     candidate, record the failure analysis, start Cxxx+1.

Each candidate is assigned a primary research direction from the
multi-mechanism portfolio below (least-used rotation), so the search does not
collapse into repeatedly re-parameterising one mechanism family.

There is no fixed candidate or iteration limit.  Persistent state lives in
the git-ignored autoresearch-lifecycle/ directory; the controller resumes
from it after a crash or restart (idempotent stage validation).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import traceback
import threading
import uuid
import signal
import socket
from datetime import datetime, timezone

ROOT = pathlib.Path(os.environ.get("H6_AR_ROOT") or pathlib.Path(__file__).resolve().parents[2])
# H6_AR_ROOT lets the controller be executed from an alternate code checkout
# that still manages this repository's working tree and lifecycle state.
HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import evidence_sync as E  # noqa: E402
import state_machine as SM  # noqa: E402
import native_agent as NA  # noqa: E402
import session_agent as SA  # noqa: E402
import research_memory as RM  # noqa: E402
import experiment_supervisor as ES
import gpu_check as GC  # noqa: E402
import pin_consistency as PC  # noqa: E402
import manual_anchors as MA  # noqa: E402

LIFECYCLE = ROOT / "autoresearch-lifecycle"
STATE_PATH = LIFECYCLE / "state.json"
LOGS = LIFECYCLE / "logs"
REPORTS = LIFECYCLE / "reports"
LEDGER = LIFECYCLE / "LEDGER.md"
EVENTS = LIFECYCLE / "events.jsonl"
HEARTBEAT = LIFECYCLE / "heartbeat.json"
PY = sys.executable
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
LIVE = None  # explicit state machine + GitHub live observation interface
_SUPERVISOR = None  # async ExperimentSupervisor (Stage 1C)
_GPU_PROBE_RUN_CMD = None  # test/staging nvidia-smi command injection hook
ACTIVE_STATE = None  # lifecycle state dict currently managed by this process
_PUBLISH_WAKE = threading.Event()
_PUBLISH_STOP = threading.Event()
_PUBLISH_THREAD = None
# Waiting telemetry is deduplicated in-process: one event per (task, status)
# transition instead of one event per poll (the historical busy loop wrote
# >12k EVOLVE_TASK_WAITING events into the live ledger).
_WAIT_TELEMETRY = {}


def _live():
    """Lazy LiveState accessor (safe in unit tests that call helpers directly)."""
    global LIVE
    if LIVE is None:
        LIVE = SM.LiveState(LIFECYCLE, cfg=C.CFG, repo=ROOT)
    return LIVE


def live_event(event, **kw):
    try:
        return _live().emit(event, **kw)
    except Exception as exc:  # noqa: BLE001
        log("live event warning %s: %r" % (event, exc))
        return None


def _live_transition_path(cur, target):
    """Shortest legal controller-state path from cur to target (BFS).

    The lifecycle loop can resume or advance directly into any in-flight
    phase (e.g. IDLE -> RUNNING_10EP after a restart, or
    IDLE -> IMPLEMENTING_CANDIDATE when picking up a candidate).  The
    explicit state machine intentionally forbids most direct jumps, so we
    walk its ALLOWED_TRANSITIONS graph through intermediate states instead
    of dropping the transition (which used to leave the live snapshot stuck
    at IDLE while the controller was actually running a stage).
    """
    if target == cur:
        return [cur]
    allowed = SM.ALLOWED_TRANSITIONS
    if target not in SM.CONTROLLER_STATES:
        return None
    queue = [[cur]]
    seen = {cur}
    while queue:
        path = queue.pop(0)
        for nxt in sorted(allowed.get(path[-1], set())):
            if nxt in seen:
                continue
            if nxt == target:
                return path + [nxt]
            seen.add(nxt)
            queue.append(path + [nxt])
    return None


def live_transition(state, status, force=False, error=None, detail=None):
    """Explicit controller-state transition (best effort; never kills research)."""
    try:
        live = _live()
        cur = live._current.get("controller_status") or "INITIALIZING"
        if not force and status != cur:
            allowed = SM.ALLOWED_TRANSITIONS.get(cur, set())
            if status not in allowed:
                path = _live_transition_path(cur, status)
                if not path:
                    raise SM.InvalidTransition(
                        "no legal controller-state path %s -> %s" % (cur, status))
                for step in path[1:-1]:
                    live.transition(step, detail={"reason": "resume_path", "target": status,
                                                  "from": cur})
                live.transition(status, error=error, detail=detail)
                state["controller_state"] = status
                return status
        cur = live.transition(status, force=force, error=error, detail=detail)
        state["controller_state"] = cur
        return cur
    except Exception as exc:  # noqa: BLE001
        log("live transition warning %s: %r" % (status, exc))
        return None


def _evidence_retry_sleep():
    """Seconds between evidence SYNC_PENDING retries (configurable)."""
    try:
        v = float((C.CFG.get("evidence_policy") or {}).get("retry_sleep_seconds", 10))
        return max(1.0, v)
    except Exception:
        return 10.0


def _github_continue_enabled():
    """Whether research continues on locally-committed evidence when GitHub is blocked."""
    try:
        return bool((C.CFG.get("evidence_policy") or {}).get("continue_when_github_blocked", True))
    except Exception:
        return True


def _deferred_sync_retry_seconds():
    try:
        v = float((C.CFG.get("evidence_policy") or {}).get("deferred_sync_retry_seconds", 30))
        return max(5.0, v)
    except Exception:
        return 30.0


def _deferred_sync_max_backoff_seconds():
    try:
        v = float((C.CFG.get("evidence_policy") or {}).get("deferred_sync_max_backoff_seconds", 900))
        return max(60.0, v)
    except Exception:
        return 900.0


def _evidence_local_ready(ev):
    """True when a not-yet-pushed sync record has a complete locally-committed bundle.

    A GitHub push/readback failure returns ok=False, but the bundle has already
    been validated and committed on the local evidence branch.  Gate decisions
    may be evaluated against those immutable commit bytes while the remote push
    is deferred and retried in the background.
    """
    if not isinstance(ev, dict) or ev.get("ok"):
        return False
    files = ev.get("files") or {}
    return bool(ev.get("commit")) and bool(ev.get("bundle_root")) and \
        bool(files) and "manifest.json" in files


def _evidence_usable(ev):
    return isinstance(ev, dict) and (bool(ev.get("ok")) or _evidence_local_ready(ev))


def _evidence_local_commit_check(ev):
    """Cheap fail-closed check: local evidence commit exists and core blobs match record."""
    try:
        commit = ev.get("commit")
        broot = (ev.get("bundle_root") or "").rstrip("/") + "/"
        files = ev.get("files") or {}
        if not commit or not broot or not files:
            return False
        for rel in ("result.json", "manifest.json"):
            want = files.get(rel)
            if not want:
                return False
            proc = subprocess.run(["git", "show", "%s:%s%s" % (commit, broot, rel)],
                                  cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  timeout=30, creationflags=NO_WINDOW)
            if proc.returncode != 0:
                return False
            if hashlib.sha256(proc.stdout).hexdigest() != want:
                return False
        return True
    except Exception:
        return False


def _mark_evidence_deferred(state, cand, stage, ev):
    """Record a locally-committed evidence bundle whose GitHub push is deferred.

    Gate decisions proceed on the immutable local commit; the background
    outbox retry pushes the same commit SHA when GitHub is reachable again and
    only then flips remote_verified=True.
    """
    cid = cand["id"]
    ev = dict(ev or {})
    ev["sync_deferred"] = True
    ev["local_commit_verified"] = True
    ev.setdefault("deferred_since_utc", utc())
    ev["updated_utc"] = utc()
    state.setdefault("evidence_archive", {}).setdefault(cid, {})[stage] = ev
    cand["evidence_deferred_remote_sync"] = {
        "stage": stage, "commit": ev.get("commit"),
        "since_utc": ev.get("deferred_since_utc"),
    }
    log_event(state, "evidence_sync_deferred", candidate_id=cid, stage=stage,
              event_result="LOCAL_EVIDENCE_DEFERRED_REMOTE_SYNC",
              commit=ev.get("commit"), error=str(ev.get("error") or "")[:400])
    live_event("EVIDENCE_SYNC_DEFERRED", candidate_id=cid, stage=stage,
               evidence_commit=ev.get("commit"), outcome="DEFERRED_REMOTE_SYNC",
               error=str(ev.get("error") or "")[:400],
               details={"local_commit": ev.get("commit"), "branch": ev.get("branch")})
    log("evidence remote sync deferred for %s %s (local commit %s verified; research continues): %s" % (
        cid, stage, str(ev.get("commit"))[:12], str(ev.get("error") or "")[:200]))
    save_state(state)
    return ev


def _loop_idle_sleep():
    """Seconds slept by the main loop when one pass made no progress."""
    try:
        v = float((C.CFG.get("infra_policy") or {}).get("idle_loop_sleep_seconds", 3))
        return max(0.5, v)
    except Exception:
        return 3.0


def live_maybe_publish(force=False):
    """Queue a live publish; never block a research state transition on GitHub.

    A dedicated single-flight publisher thread performs the network push +
    remote read-back.  ``force=True`` remains synchronous for shutdown and
    brain HOLD/STOP snapshots where the caller must know the state is durable.
    """
    try:
        if force:
            if ACTIVE_STATE is not None:
                _live().attach_state(ACTIVE_STATE)
            return _live().maybe_publish(force=True)
        _PUBLISH_WAKE.set()
        return {"ok": True, "status": "QUEUED"}
    except Exception as exc:  # noqa: BLE001
        log("live publish warning: %r" % (exc,))
        return None


def _publish_worker_loop():
    """Single-flight live publisher; all network I/O stays off the main loop."""
    while not _PUBLISH_STOP.is_set():
        try:
            _PUBLISH_WAKE.wait(timeout=1.0)
            _PUBLISH_WAKE.clear()
            if _PUBLISH_STOP.is_set():
                break
            snap = None
            if ACTIVE_STATE is not None:
                try:
                    # Snapshot avoids reading a dict that the main thread is
                    # mutating while the dashboard is rendered.
                    snap = json.loads(json.dumps(ACTIVE_STATE, ensure_ascii=False))
                except Exception:
                    snap = None
            live = _live()
            if snap is not None:
                live.attach_state(snap)
            live.maybe_publish()
        except Exception as exc:  # noqa: BLE001
            log("publish worker warning: %r" % (exc,))
            time.sleep(1.0)


def start_publish_worker():
    global _PUBLISH_THREAD
    if _PUBLISH_THREAD is not None and _PUBLISH_THREAD.is_alive():
        return _PUBLISH_THREAD
    _PUBLISH_STOP.clear()
    _PUBLISH_WAKE.clear()
    _PUBLISH_THREAD = threading.Thread(target=_publish_worker_loop, name="h6-live-publisher", daemon=True)
    _PUBLISH_THREAD.start()
    return _PUBLISH_THREAD


def _emit_wait_once(key, event, **kw):
    """Emit a WAITING telemetry event only when the observed queue status changes."""
    details = kw.get("details") or {}
    observed = details.get("queue_status") or details.get("task_id")
    if _WAIT_TELEMETRY.get(key) == observed:
        return False
    _WAIT_TELEMETRY[key] = observed
    live_event(event, **kw)
    return True


def live_sync_candidate(cand, stage=None, error=None):
    try:
        _live().refresh_candidate(cand, stage=stage, error=error)
    except Exception as exc:  # noqa: BLE001
        log("live candidate view warning: %r" % (exc,))


def live_card(cand):
    try:
        return _live().write_candidate_card(cand)
    except Exception as exc:  # noqa: BLE001
        log("live candidate card warning: %r" % (exc,))
        return None


def live_evidence(status, cand, stage, commit=None, error=None, force=False):
    """Update live evidence state (deduplicated)."""
    try:
        live = _live()
        if live._current.get("evidence_sync_status") == status and error is None:
            return
        live.set_evidence_state(status, stage, candidate_id=(cand or {}).get("id"),
                                commit=commit, error=error,
                                force=bool(force or status == "SYNC_PENDING"))
    except Exception as exc:  # noqa: BLE001
        log("live evidence state warning %s: %r" % (status, exc))


# --------------------------------------------------------------------------
# Lane model helpers (Stage 1B: N-lane data model; lane A active by default)
# --------------------------------------------------------------------------
_LANE_SINGLETON_FIELDS = (
    "current_candidate", "pending_postmortem", "evolve_task_id",
    "postmortem_task_id", "postmortem_retry_after", "last_failed_candidate",
    "worker_wakeup_requested", "worker_wakeup_requested_utc",
)


def _lanes_cfg():
    cfg = C.CFG.get("lanes") if isinstance(C.CFG, dict) else None
    if not isinstance(cfg, dict):
        cfg = {}
    enabled = cfg.get("enabled")
    if not isinstance(enabled, list) or not enabled:
        enabled = ["A"]
    return {"enabled": [str(x) for x in enabled],
            "max_active": int(cfg.get("max_active", 2)),
            "registry_dir": str(cfg.get("registry_dir") or "autoresearch-lifecycle/shared_research_registry")}


def _new_lane(lane_id, enabled=False):
    return {
        "lane_id": lane_id, "enabled": bool(enabled), "state": "IDLE",
        "current_candidate": None, "pending_postmortem": None, "evolve_task_id": None,
        "postmortem_task_id": None, "postmortem_retry_after": None,
        "last_failed_candidate": None, "worker_wakeup_requested": False,
        "worker_wakeup_requested_utc": None, "error": None,
        "active_experiment_ids": [],
    }


def _lane(state, lane_id="A"):
    if not isinstance(state.get("lanes"), dict):
        state["lanes"] = {}
    lanes = state["lanes"]
    ln = lanes.get(lane_id)
    enabled_default = lane_id in _lanes_cfg()["enabled"]
    if not isinstance(ln, dict):
        ln = _new_lane(lane_id, enabled=enabled_default)
        lanes[lane_id] = ln
    else:
        base = _new_lane(lane_id, enabled=bool(ln.get("enabled", enabled_default)))
        for k, v in base.items():
            ln.setdefault(k, v)
    return ln


def _peek_lane(state, lane_id="A"):
    """Read-only lane lookup that never materializes state['lanes'] entries."""
    lanes = (state or {}).get("lanes")
    ln = lanes.get(lane_id) if isinstance(lanes, dict) else None
    return ln if isinstance(ln, dict) else {}


def _lane_ids(state, include_disabled=False):
    if not isinstance(state.get("lanes"), dict):
        state["lanes"] = {}
    lanes = state["lanes"]
    enabled = set(_lanes_cfg()["enabled"])
    ids = sorted(lanes.keys())
    if include_disabled:
        return ids
    return [i for i in ids if (lanes.get(i) or {}).get("enabled", i in enabled)]


def _lane_of_candidate(state, cand_or_id):
    c = cand_or_id if isinstance(cand_or_id, dict) else ((state.get("candidates") or {}).get(cand_or_id) or {})
    return c.get("lane_id") or "A"


def _lane_state_from_candidate(cand):
    st = (cand or {}).get("status")
    return {
        "new": "IMPLEMENTING", "agent_running": "IMPLEMENTING", "agent_waiting": "IMPLEMENTING",
        "agent_retry": "IMPLEMENTING", "agent_paused": "IMPLEMENTING",
        "stage10_running": "10EP", "stage10_verify_retry": "10EP", "stage10_sync_pending": "10EP",
        "stage10_infra_retry": "10EP", "stage10_paused": "10EP",
        "stage10_failed": "POSTMORTEM", "stage30_running": "30EP", "stage30_failed": "POSTMORTEM",
        "stage200_running": "200EP", "stage200_failed": "POSTMORTEM", "accepted": "IDLE",
        "paused_policy_update": "IDLE",
    }.get(st, "IDLE")


def _set_lane_state(state, lane_id, new_state):
    ln = _lane(state, lane_id)
    if new_state and ln.get("state") != new_state:
        ln["state"] = new_state
    return ln


def _lane_error_set(state, lane_id, cand_id, stage, category, message, evidence_ref=None):
    ln = _lane(state, lane_id)
    ln["error"] = {
        "candidate_id": cand_id, "stage": stage, "category": str(category or "ERROR")[:80],
        "message": str(message or "")[:800], "timestamp": utc(),
        "evidence_ref": evidence_ref,
    }
    return ln["error"]


def _lane_error_clear(state, lane_id):
    ln = _lane(state, lane_id)
    if ln.get("error") is not None:
        ln["error"] = None


def _sync_legacy_lane_view(state):
    """Derive the legacy top-level singleton fields from lane A (non-materializing)."""
    if not isinstance(state.get("lanes"), dict) or "A" not in (state.get("lanes") or {}):
        # Never materialize an empty lane A over a pre-lane legacy state, which would
        # clobber top-level singleton fields on save before _migrate_lanes runs.
        return state
    a = _lane(state, "A")
    for k in _LANE_SINGLETON_FIELDS:
        state[k] = a.get(k)
    return state


def _migrate_lanes(state):
    """Idempotent migration: move legacy singleton fields into state['lanes']['A']."""
    if not isinstance(state.get("lanes"), dict) or "A" not in (state.get("lanes") or {}):
        a = _new_lane("A", enabled=True)
        for k in _LANE_SINGLETON_FIELDS:
            if k in state:
                a[k] = state.get(k)
        cid = a.get("current_candidate")
        cand = (state.get("candidates") or {}).get(cid) if cid else None
        a["state"] = _lane_state_from_candidate(cand) if cand else "IDLE"
        lanes = {"A": a}
        for lid in _lanes_cfg()["enabled"]:
            if lid not in lanes:
                lanes[lid] = _new_lane(lid, enabled=True)
        if "B" not in lanes:
            lanes["B"] = _new_lane("B", enabled=("B" in _lanes_cfg()["enabled"]))
        state["lanes"] = lanes
    else:
        lanes = state["lanes"]
        for lid in list(lanes.keys()):
            _lane(state, lid)
        if "B" not in lanes:
            lanes["B"] = _new_lane("B", enabled=("B" in _lanes_cfg()["enabled"]))
        a0 = _lane(state, "A")
        for _k in ("current_candidate", "pending_postmortem", "evolve_task_id", "last_failed_candidate"):
            if not a0.get(_k) and state.get(_k):
                a0[_k] = state.get(_k)
    for _cid, _c in (state.get("candidates") or {}).items():
        if isinstance(_c, dict) and not _c.get("lane_id"):
            _c["lane_id"] = "A"
    for _lid in list((state.get("lanes") or {}).keys()):
        _ln = _lane(state, _lid)
        if not _ln.get("last_failed_candidate") and _ln.get("pending_postmortem"):
            _pmc = (state.get("candidates") or {}).get(_ln["pending_postmortem"])
            if isinstance(_pmc, dict) and str(_pmc.get("status") or "").endswith("_failed"):
                _ln["last_failed_candidate"] = _ln["pending_postmortem"]
    _sync_legacy_lane_view(state)
    state.setdefault("controller_error", None)
    state.setdefault("experiments", {})
    _sync_legacy_lane_view(state)
    return state


def _read_text_safe(path):
    try:
        p = pathlib.Path(path) if path else None
        if p and p.is_file():
            return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    return None

# Multi-mechanism research portfolio.  Each candidate gets a primary
# direction assigned by least-used rotation (see choose_next_direction), so
# the autonomous search cannot degenerate into repeatedly re-parameterising
# one mechanism family.  Hypotheses are grounded in the evidence ledger
# (research/h6_autoresearch/evidence_ledger.json, RESEARCH_DIRECTIONS.md).
RESEARCH_DIRECTIONS = [
    {
        "id": "A",
        "key": "a_map_continuity",
        "name": "Boundary-local A-map dynamics / optimizer-state continuity across task boundaries",
        "hypothesis": (
            "Long-horizon drift is driven by the per-boundary reset of the A-map adapter optimizer/"
            "scheduler state: each task fits a local affine transport from a reset point and the "
            "composition of these locally optimal maps accumulates mismatch along the task sequence. "
            "Carrying A-map optimizer momentum/schedule state across boundaries, or re-parameterising "
            "the boundary-local update so its sequence composition is contraction-aware, should reduce "
            "the accumulated mismatch without suppressing current-task fitting."),
        "evidence": (
            "R358 forensics: A steps/boundary 255 (P0) vs 120 (P3); boundaries 9 vs 19; A steps total "
            "~2295/2280; transport ops 450 vs 950; APG routed batches 2040 vs 3360."),
        "code_paths": "src/approach/bicyc_lebt.py (A-map optimizer/scheduler, _adapt_routed), src/approach/h6_affine_support.py, src/approach/h6_invariant_ops.py",
        "falsifier": (
            "No measurable change in A optimizer-step continuity / update norms / old-Gaussian mean "
            "displacement vs baseline, or A_last/A_inc degrade while F_last improves on 10ep 2-seed."),
    },
    {
        "id": "C",
        "key": "transport_composition",
        "name": "Composition-aware Gaussian transport and moment-closure accumulation",
        "hypothesis": (
            "Repeated Gaussian transport with moment closure accumulates a systematic bias in old-class "
            "sufficient statistics: every closure projects a non-Gaussian intermediate back to a "
            "Gaussian and the closure residuals compound across boundaries. Making the closure "
            "composition-aware (e.g. correcting mean/covariance shrinkage by the accumulated transport "
            "Jacobian, or closing with an explicit residual accumulator) should reduce old-class "
            "decision drift without weakening current-task plasticity."),
        "evidence": (
            "QMC-GC R344 30ep seed means: P3 F gap -0.373, P0 A_last +0.233; R368 foundation still "
            "fails P3 F_last at 10ep (-0.23); transport ops grow 450 -> 950 from P0 to P3 (R358)."),
        "code_paths": "src/approach/pgq_state.py (qmc_gaussian_closure), src/approach/bicyc_lebt.py, src/approach/h6_invariant_ops.py",
        "falsifier": (
            "Lower closure residual with unchanged or worse old-class routing accuracy / terminal "
            "coverage: residual improves but A_last/F_last do not."),
    },
    {
        "id": "D",
        "key": "lebt_basis_geometry",
        "name": "Discriminative LEBT routing-basis dynamics (C003 class-centre basis stability/rank/rotation)",
        "hypothesis": (
            "Old-vs-new class separability in the C003 discriminative basis degrades over tasks because "
            "the old class-centre basis rotates and loses rank as new class centres are appended. "
            "Constraining its update to preserve the span and conditioning of historical class centres "
            "(rank-stabilised / rotation-damped basis updates or Gram-increment orthogonalisation) "
            "should keep routing geometry aligned without protocol-specific scheduling."),
        "evidence": (
            "C003 class-centre basis (R368) gives 10ep seed0 A_last 18.86/8.84 on P0/P3 (deltas "
            "+1.33/+1.42) but P3 F_last still -0.23; basis rank/eigenvalue drift across boundaries "
            "is not yet controlled."),
        "code_paths": "src/approach/lebt_controller.py (C003 basis, efm_grad), src/approach/bicyc_lebt.py, src/approach/bicyc_lebt_apg.py",
        "falsifier": (
            "Basis rank/eigenvalue spectrum unchanged or worse old-class routing accuracy; gains only "
            "on the newest tasks with terminal coverage loss."),
    },
    {
        "id": "E",
        "key": "apg_long_horizon",
        "name": "APG long-horizon readout exposure and interaction with the A-map",
        "hypothesis": (
            "Native APG readout refreshes interact with old-class Gaussian support: as routed batches "
            "grow with protocol length, APG recalibration progressively overrides old-class directions "
            "protected by transport. Measuring the real routed-batch/refresh schedule per protocol and "
            "making the APG refresh state-aware (protecting directions with well-determined historical "
            "support) should stabilise old-task readout without disabling native APG."),
        "evidence": (
            "R358: APG routed batches 2040 (P0) vs 3360 (P3) at 30ep; R374 arms not differentiated at "
            "30ep; R371 SGCP 200ep A_last dropped -1.247/-0.220."),
        "code_paths": "src/approach/bicyc_lebt_apg.py, src/approach/bicyc_lebt.py, src/approach/pgq_state.py",
        "falsifier": (
            "APG refresh counters unchanged per stride, or performance changes disappear when APG is "
            "frozen (ON/OFF ablation)."),
    },
    {
        "id": "F",
        "key": "open_direction",
        "name": "New source-grounded mechanisms beyond the fixed directions",
        "hypothesis": (
            "Read the failure ledger and current code; propose a new mathematical mechanism that is "
            "not a re-parameterisation of affine anchors nor an already-falsified loss. State how it "
            "differs from prior attempts and which code paths it changes."),
        "evidence": "Cumulative ledger in autoresearch-lifecycle/LEDGER.md and research/h6_autoresearch/candidate_cards/.",
        "code_paths": "Any H6-internal path within src/approach and fsccl74/run_h6_reset.py.",
        "falsifier": "As specified in the candidate card.",
    },
    {
        "id": "B",
        "key": "affine_support_anchor",
        "name": "Support-extrapolation-aware affine A-map anchor on Gaussian sufficient statistics (already explored in C001-C004)",
        "hypothesis": (
            "Extending the paired-data ridge-affine anchor on old class means to a covariance-aware "
            "affine transport should reduce old-support extrapolation error if it does not suppress "
            "new-task fitting. This family has been explored by C001-C004; revisit only with a "
            "materially new mathematical idea or as a controlled ablation."),
        "evidence": (
            "C001 trial #5 ridge-affine anchor 10ep seed0 1.0803 but 30ep failed (P0 A_last -0.233, "
            "cov 4/10); C002/C003 variants failed or were superseded; 2-seed baseline 0.798412."),
        "code_paths": "src/approach/h6_affine_support.py, src/approach/bicyc_lebt.py",
        "falsifier": "Anchor activates but 30ep deltas do not stay positive or coverage falls below 70%.",
    },
]

DIRECTION_BY_KEY = {d["key"]: d for d in RESEARCH_DIRECTIONS}


def choose_next_direction(state):
    """Least-used rotation over the mechanism portfolio (ties follow list order)."""
    counts = {}
    for c in (state.get("candidates") or {}).values():
        key = c.get("assigned_direction_clue") or c.get("direction")
        if key:
            counts[key] = counts.get(key, 0) + 1
    best = None
    best_count = None
    for d in RESEARCH_DIRECTIONS:
        n = counts.get(d["key"], 0)
        if best is None or n < best_count:
            best = d
            best_count = n
    return best or RESEARCH_DIRECTIONS[0]


def direction_block(d):
    return (
        "Optional starting research clue from Controller's least-used rotation (NON-BINDING, advisory only): "
        "[%s] %s. Reference hypothesis to review/challenge/reject: %s "
        "Reference historical evidence: %s "
        "Reference code paths to inspect if relevant: %s "
        "Reference falsifier: %s "
        "You, the Research Agent, decide the scientific direction independently from evidence: you may follow, "
        "revise, combine, or pivot to any H6-internal mechanism (explain any pivot rationale in analysis_summary). "
        "Document the candidate card at research/h6_autoresearch/candidate_cards/<cid>-iterNN-<slug>.md."
        % (d["id"], d["name"], d["hypothesis"], d["evidence"], d["code_paths"], d["falsifier"])
    )


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = "[%s] %s" % (utc(), msg)
    print(line, flush=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(LOGS / "controller.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_state():
    """Load state.json; on corruption recover from state.json.bak or fail closed."""
    if not STATE_PATH.is_file():
        return None
    primary_err = None
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception as exc:
        primary_err = exc
    bak = STATE_PATH.with_name("state.json.bak")
    if bak.is_file():
        try:
            return json.loads(bak.read_text(encoding="utf-8"))
        except Exception as b_exc:
            raise RuntimeError("state.json and backup both unreadable: %r / %r" % (
                primary_err, b_exc))
    raise RuntimeError("state.json unreadable and no backup exists: %r" % (primary_err,))


_LAST_SAVED_CS = None
_STOP_EVENT = threading.Event()
_STOP_REASON = None


def save_state(state):
    global _LAST_SAVED_CS
    state["updated_at"] = utc()
    state["state_version"] = int(state.get("state_version", 0)) + 1
    try:
        if LIVE is not None:
            last_seq = int(LIVE._last_seq())
            state["last_applied_event_seq"] = last_seq
            state["last_successful_event_seq"] = max(int(state.get("last_successful_event_seq") or 0), last_seq)
            live_cs = (getattr(LIVE, "_current", {}) or {}).get("controller_status")
            if live_cs:
                state["controller_state"] = live_cs
    except Exception:
        pass
    state["last_heartbeat"] = (state.get("controller") or {}).get("last_heartbeat")
    _sync_legacy_lane_view(state)
    C.write_json_atomic(STATE_PATH, state)
    try:
        C.write_json_atomic(STATE_PATH.with_name("state.json.bak"), state)
    except Exception as exc:
        log("state backup write warning: %r" % (exc,))
    _LAST_SAVED_CS = state.get("controller_state")
    write_ledger(state)


def log_event(state, event, **fields):
    """Append a structured lifecycle event (Stage 3 study identity trail)."""
    ctl = state.get("controller") or {}
    try:
        _lanes_d = state.get("lanes")
        _la = _lanes_d.get("A") if isinstance(_lanes_d, dict) else None
        _def_cid = ((_la.get("current_candidate") if isinstance(_la, dict) else None)
                    or state.get("current_candidate"))
    except Exception:
        _def_cid = state.get("current_candidate")
    rec = {
        "ts": utc(), "event": event,
        "controller_run_id": ctl.get("run_id"),
        "controller_pid": ctl.get("pid"),
        "candidate_id": _def_cid,
    }
    rec.update(fields)
    try:
        LIFECYCLE.mkdir(parents=True, exist_ok=True)
        with open(EVENTS, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def write_heartbeat(state):
    """Local heartbeat; never claims liveness for a dead controller PID.

    Includes per-lane state and main-loop progress so a heartbeat cannot be
    mistaken for main-loop progress when the loop is blocked.
    """
    ctl = state.setdefault("controller", {})
    pid = ctl.get("pid")
    alive = bool(pid and C.pid_alive(pid))
    now = utc()
    if alive:
        ctl["last_heartbeat"] = now
    lanes_view = {}
    try:
        for lid in _lane_ids(state, include_disabled=True):
            ln = _lane(state, lid)
            lanes_view[lid] = {
                "enabled": bool(ln.get("enabled")),
                "state": ln.get("state"),
                "current_candidate": ln.get("current_candidate"),
                "pending_postmortem": ln.get("pending_postmortem"),
                "error": (ln.get("error") or {}).get("message") if isinstance(ln.get("error"), dict) else ln.get("error"),
            }
    except Exception:
        lanes_view = {}
    exp_view = {}
    try:
        for _eid, _rec in (state.get("experiments") or {}).items():
            if not isinstance(_rec, dict):
                continue
            if _rec.get("state") in ("GATE_EVALUATED", "RESULT_INVALID", "CANCELLED",
                                     "QUARANTINED", "TIMEOUT"):
                continue
            exp_view[_eid] = {"lane_id": _rec.get("lane_id"), "candidate_id": _rec.get("candidate_id"),
                              "stage": _rec.get("stage"), "state": _rec.get("state"),
                              "pid": _rec.get("pid"), "started_utc": _rec.get("started_utc"),
                              "deadline_epoch": _rec.get("deadline_epoch")}
    except Exception:
        exp_view = {}
    try:
        C.write_json_atomic(HEARTBEAT, {
            "controller_run_id": ctl.get("run_id"), "pid": pid,
            "started_utc": ctl.get("started_utc"), "last_heartbeat": ctl.get("last_heartbeat"),
            "heartbeat_utc": now if alive else ctl.get("last_heartbeat"),
            "process_alive": alive,
            "status": state.get("status"),
            "controller_state": state.get("controller_state"),
            "current_candidate": (lanes_view.get("A") or {}).get("current_candidate") if lanes_view else state.get("current_candidate"),
            "lanes": lanes_view,
            "experiments": exp_view,
            "main_loop_iteration": state.get("main_loop_iteration"),
            "main_loop_last_iter_utc": state.get("main_loop_last_iter_utc"),
            "stale_after_seconds": int((C.CFG.get("live_policy") or {}).get("heartbeat_stale_seconds", 900)),
        })
    except Exception:
        pass


def _load_baseline_vector(state):
    """Read the 2-seed baseline verify artifact to seed the foundation vector."""
    for sha in (state.get("foundation_sha"), (state.get("best_checkpoint") or {}).get("sha")):
        if not sha:
            continue
        p = LIFECYCLE / "verify" / sha[:12] / "result.json"
        if not p.is_file():
            continue
        try:
            res = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        vec = R.vector_from_result(res)
        if len(vec) == 6:
            return vec, sha, res
    return {}, None, None


def migrate_state(state):
    """One-off migrations: schema 2 (reliability repair v2), schema 3 (state machine v4),
    and the active gate-policy migration (v2 -> v3_strict formal strict gate, 2026-12-23)."""
    if state.get("schema_version", 1) < 2:
        state["schema_version"] = 2
        state.setdefault("gate_policy_version", "v2")
        for cid, c in (state.get("candidates") or {}).items():
            c.setdefault("gate_policy", "legacy_v1")
        state.setdefault("pareto_archive", [])
        vec, base_sha, base_res = _load_baseline_vector(state)
        fc = state.get("foundation_checkpoint")
        if not fc:
            fc = {"candidate_id": "foundation", "sha": state.get("foundation_sha"),
                  "kind": "foundation", "vector": vec,
                  "note": "clean H6 frozen foundation (source base of the clean H6-AR arm)"}
            state["foundation_checkpoint"] = fc
        if not vec and fc.get("vector"):
            vec = fc["vector"]
            base_sha = fc.get("sha")
        if vec:
            state["pareto_archive"], _ = R.update_pareto_archive(state["pareto_archive"], {
                "candidate_id": "foundation", "sha": base_sha or fc.get("sha"),
                "source": "baseline_verify", "gate_policy": "v2", "vector": vec,
                "created_utc": utc()})
        dp = state.get("development_parent")
        if not dp:
            bp = state.get("best_checkpoint") or {}
            state["development_parent"] = {
                "sha": bp.get("sha"), "candidate_id": bp.get("candidate_id", "foundation"),
                "vector": vec, "kind": bp.get("kind", "foundation")}
    state.setdefault("pareto_archive", [])
    state.setdefault("development_parent", {
        "sha": (state.get("best_checkpoint") or {}).get("sha"),
        "candidate_id": (state.get("best_checkpoint") or {}).get("candidate_id", "foundation")})
    if state.get("schema_version", 1) < 3:
        state["schema_version"] = 3
        state.setdefault("controller_state", "IDLE")
        state.setdefault("evidence_archive", {})
        state.setdefault("policy_version", "v3_stage_dependent")
    target_policy = str(C.CFG.get("gate_policy_version") or "v2")
    if target_policy in R.V4_POLICIES:
        # v4 dual-channel promotion (2026-12-29): in-flight candidates migrate
        # to v4_dual_channel; historical verdicts keep their original policy tag.
        terminal = ("stage10_failed", "stage30_failed", "stage200_failed", "superseded", "accepted")
        for cid, c in (state.get("candidates") or {}).items():
            if c.get("gate_policy") in ("v2", "v3_strict") and c.get("status") not in terminal:
                c["gate_policy"] = target_policy
        state["gate_policy_version"] = target_policy
    elif target_policy == "v3_strict":
        # Formal strict gate (2026-12-23): candidates still in flight (no final
        # stage verdict yet) are migrated to v3_strict; historical failed /
        # accepted candidates keep their original policy tag for the audit trail.
        terminal = ("stage10_failed", "stage30_failed", "stage200_failed", "superseded", "accepted")
        for cid, c in (state.get("candidates") or {}).items():
            if c.get("gate_policy") == "v2" and c.get("status") not in terminal:
                c["gate_policy"] = "v3_strict"
        state["gate_policy_version"] = target_policy
    _migrate_lanes(state)
    return state


def detect_live_controller(state):
    """Duplicate-controller guard.

    A live PID is authoritative: a stale heartbeat is reported as a diagnostic
    reason but MUST NOT be treated as permission to start a second controller
    (that was the historical duplicate-controller hazard).  Takeover is only
    allowed when the recorded controller PID is demonstrably dead.
    """
    ctl = state.get("controller") or {}
    pid = ctl.get("pid") or state.get("pid")
    if not pid or not C.pid_alive(pid):
        return False, "pid_dead"
    hb = None
    if HEARTBEAT.is_file():
        try:
            hb = json.loads(HEARTBEAT.read_text(encoding="utf-8"))
        except Exception:
            hb = None
    if hb and hb.get("controller_run_id") == ctl.get("run_id"):
        try:
            import calendar
            age = time.time() - calendar.timegm(time.strptime(hb["last_heartbeat"], "%Y-%m-%dT%H:%M:%SZ"))
            if age < 180:
                return True, "fresh_heartbeat"
            return True, "pid_alive_stale_heartbeat"
        except Exception:
            pass
    return True, "pid_alive_no_fresh_heartbeat"


def start_controller_identity(state):
    state["controller"] = {
        "run_id": uuid.uuid4().hex, "pid": os.getpid(),
        "started_utc": utc(), "last_heartbeat": utc(),
        "host": socket.gethostname(),
    }
    state["pid"] = os.getpid()
    write_heartbeat(state)


def reconcile_startup(state):
    """Startup reconciliation for the Executor-native loop (lane aware)."""
    head = C.git_head()
    branch = C.git_branch()
    obs = {"head": head, "branch": branch, "lanes": {}}
    for lid in _lane_ids(state, include_disabled=True):
        ln = _lane(state, lid)
        cid = ln.get("current_candidate")
        lobs = {"current_candidate": cid, "pending_postmortem": ln.get("pending_postmortem"),
                "evolve_task_id": ln.get("evolve_task_id")}
        if not ln.get("enabled"):
            lobs["reconcile"] = "lane_disabled"
            obs["lanes"][lid] = lobs
            continue
        if cid and cid in (state.get("candidates") or {}):
            cand = state["candidates"][cid]
            lobs.update({"candidate_status": cand.get("status"),
                         "expected_branch": cand.get("branch"),
                         "branch_matches": branch == cand.get("branch")})
            st = cand.get("status")
            if st == "agent_running":
                lobs["reconcile"] = "agent_interrupted_retry_same_candidate"
                cand["status"] = "new"
                cand["agent_feedback"] = ((cand.get("agent_feedback") or "") +
                                          "\n[Controller] previous agent invocation was interrupted by controller restart; working tree reset, retry same candidate.").strip()
                cand["updated_at"] = utc()
                log_event(state, "agent_invocation_interrupted", candidate_id=cid,
                          event_result="RETRY_SAME_CANDIDATE")
            elif st == "agent_retry":
                lobs["reconcile"] = "agent_retry_preserved"
            elif st == "stage10_running":
                _eid = cand.get("active_experiment_id")
                _rec = (state.get("experiments") or {}).get(_eid) if _eid else None
                if isinstance(_rec, dict) and _rec.get("state") not in (
                        "GATE_EVALUATED", "RESULT_INVALID", "CANCELLED", "QUARANTINED", "TIMEOUT"):
                    lobs["reconcile"] = "experiment_handle_reconcile"
                else:
                    lobs["reconcile"] = "verification_interrupted_retry_same_candidate"
                    cand["status"] = "stage10_verify_retry"
                    cand["retry_after_epoch"] = time.time()
                    cand["updated_at"] = utc()
                    log_event(state, "verification_interrupted", candidate_id=cid,
                              event_result="RETRY_SAME_CANDIDATE")
            elif st == "agent_paused":
                lobs["reconcile"] = "agent_paused_blocked"
                if not str(state.get("status") or "").startswith("PAUSED"):
                    state["status"] = "PAUSED_AGENT_BLOCKED"
            elif st == "stage10_sync_pending":
                lobs["reconcile"] = "evidence_sync_pending_resume"
            else:
                lobs["reconcile"] = "no_stage10_action"
        elif cid:
            lobs["reconcile"] = "candidate_missing_from_map"
        obs["lanes"][lid] = lobs
    try:
        _reconcile_experiment_handles(state)
    except Exception as exc:  # noqa: BLE001
        log("experiment handle reconcile warning: %r" % (exc,))
    try:
        rec_cells = _live().recover_interrupted_cells(state)
        if rec_cells:
            obs["recovered_cells"] = rec_cells
            log_event(state, "cells_recovered", event_result="RETRYING",
                      candidate_id=_lane(state, "A").get("current_candidate"), cells=rec_cells)
    except Exception as exc:  # noqa: BLE001
        log("cell recovery warning: %r" % (exc,))
    log_event(state, "startup_reconciliation", observation=obs, result="consistent")
    save_state(state)
    return obs


def choose_parent(state):
    """Select the development parent from the Pareto archive (never one scalar)."""
    arch = []
    for e in (state.get("pareto_archive") or []):
        if e.get("source") != "trial" or e.get("gate_policy") not in ("v2", "v3_strict") + R.V4_POLICIES:
            continue
        c = (state.get("candidates") or {}).get(e.get("candidate_id")) or {}
        if c.get("status") in ("stage30_failed", "stage200_failed", "superseded"):
            continue
        arch.append(e)
    f = state.get("foundation_checkpoint") or {}
    if arch:
        sel = R.select_parent(arch, f, C.CFG)
        if sel and sel.get("source") == "trial" and sel.get("sha"):
            return sel
    dp = state.get("development_parent") or {}
    return {"sha": dp.get("sha") or state["best_checkpoint"]["sha"],
            "candidate_id": dp.get("candidate_id", "foundation"),
            "vector": dp.get("vector") or {}}


def consider_checkpoint(state, cand, sha, res, vec):
    """Record a trial vector in the Pareto archive and possibly advance parent."""
    policy = cand.get("gate_policy") or str(C.CFG.get("gate_policy_version") or "v2")
    cov = {}
    for proto in ("P0", "P3"):
        po = (res.get("protocols") or {}).get(proto) or {}
        k = int(C.CFG["protocols"][proto]["num_tasks"])
        cov[proto] = {"count": po.get("terminal_coverage_count"),
                      "fraction": (float(po.get("terminal_coverage_count", 0)) / k) if k else 0.0}
    entry = {"candidate_id": cand["id"], "sha": sha, "source": "trial",
             "gate_policy": policy, "vector": vec, "coverage": cov,
             "search_score": res.get("search_score"), "created_utc": utc()}
    arch, changed = R.update_pareto_archive(state.get("pareto_archive") or [], entry)
    state["pareto_archive"] = arch
    pol = C.CFG["checkpoint_policy"]
    tol = float(pol["max_protocol_regression_pp"])
    min_pos = int(pol["min_positive_metrics_for_parent"])
    eligible = (policy in ("v2", "v3_strict") + R.V4_POLICIES and vec and min(vec.values()) >= -tol
                and R.positive_count(vec) >= min_pos)
    advanced = False
    if eligible:
        dp = state.get("development_parent") or {}
        cur = dp.get("vector") or {}
        better = (not cur) or R.dominates(vec, cur) or (
            all(vec[k] >= cur.get(k, -1e9) - tol for k in vec) and sum(vec.values()) > sum(cur.values()) + 1e-9)
        if better:
            state["development_parent"] = {
                "sha": sha, "candidate_id": cand["id"], "vector": vec,
                "updated_at": utc(), "source": "trial"}
            state["best_checkpoint"] = {
                "sha": sha, "search_score": res.get("search_score"),
                "candidate_id": cand["id"], "kind": "candidate", "vector": vec,
                "updated_at": utc()}
            advanced = True
            log_event(state, "checkpoint_updated", candidate_id=cand["id"], code_sha=sha,
                      result="development_parent", vector=vec)
    if not advanced:
        log_event(state, "checkpoint_not_promoted", candidate_id=cand["id"], code_sha=sha,
                  result="not_eligible_or_not_better" if eligible else "protocol_regression_or_insufficient_signal",
                  vector=vec)
    return entry


def refresh_cfg():
    """Use the controller code checkout's stage_config as the single truth.

    The research working tree changes branch between candidates; reading the
    thresholds from HERE (the checkout that runs the controller) prevents a
    stale or legacy candidate-tree config from being used for v2 gate math.
    """
    try:
        cfg = json.loads((HERE / "stage_config.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        log("config refresh warning: %r" % (exc,))
        return
    C.CFG.clear()
    C.CFG.update(cfg)
    ok_pol, pol_errs = R.validate_seed_policy(C.CFG)
    if not ok_pol:
        raise RuntimeError("stage seed policy config invalid: %s" % "; ".join(pol_errs))


def _heartbeat_loop(state):
    """Local heartbeat write + live heartbeat refresh; publishes live
    status when dirty (event) or on the configured heartbeat interval."""
    while True:
        try:
            interval = float((C.CFG.get("live_policy") or {}).get("heartbeat_write_seconds", 30))
        except Exception:
            interval = 30.0
        time.sleep(max(5.0, interval))
        try:
            ctl = state.get("controller") or {}
            alive = bool(ctl.get("pid") and C.pid_alive(ctl.get("pid")))
            write_heartbeat(state)
            if alive:
                live = _live()
                if ACTIVE_STATE is not None:
                    live.attach_state(ACTIVE_STATE)
                live.heartbeat(
                    controller_status=state.get("controller_state")
                    or live._current.get("controller_status"),
                    process_alive=True)
                # Publish through the single-flight worker; network I/O must
                # never run on the heartbeat thread (it would stall heartbeats).
                _PUBLISH_WAKE.set()
        except Exception:
            pass


def _sleep_interruptible(seconds):
    """Sleep in small slices; return False early if brain HOLD/STOP requested.

    Also returns immediately when time.sleep is a no-op (unit tests patch it),
    so interruptible backoff never busy-waits.
    """
    deadline = time.time() + float(seconds)
    while True:
        rem = deadline - time.time()
        if rem <= 0:
            return True
        try:
            req = SM.read_brain_control(LIFECYCLE, C.CFG)
            if req.get("hold_requested") or req.get("stop_requested"):
                return False
        except Exception:
            pass
        t0 = time.time()
        time.sleep(min(1.0, rem))
        if time.time() - t0 < 0.0005:
            return True


def write_ledger(state):
    a_lane = _peek_lane(state, "A")
    lanes_summary = ", ".join(
        "%s=%s/%s" % (lid, _peek_lane(state, lid).get("state"), _peek_lane(state, lid).get("current_candidate"))
        for lid in _lane_ids(state, include_disabled=True))
    lines = [
        "# H6 Continuous Autoresearch — Candidate Ledger",
        "",
        "Updated: %s" % state["updated_at"],
        "",
        "Research status: **%s**   Current candidate (lane A): **%s**   Best checkpoint: `%s` (%.4f)" % (
            state["status"], a_lane.get("current_candidate"), state["best_checkpoint"]["sha"][:12],
            state["best_checkpoint"].get("search_score", 0.0)),
        "",
        "Lanes: %s" % (lanes_summary or "-"),
        "",
        "| Candidate | Lane | Parent | Hypothesis | 10ep | 30ep | 200ep | Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for cid in sorted(state["candidates"]):
        c = state["candidates"][cid]
        s10 = c.get("stage10_summary") or {}
        s30 = c.get("stage30_summary") or {}
        s200 = c.get("stage200_summary") or {}
        def fmt(s):
            if not s:
                return "-"
            return "%s (score %.3f)" % ("PASS" if s.get("gate_pass") else "FAIL", s.get("search_score", s.get("score", 0.0)))
        lines.append("| %s | %s | `%s` | %s | %s | %s | %s | %s |" % (
            cid, c.get("lane_id", "A"), c["parent_sha"][:12], (c.get("hypothesis") or "")[:60].replace("|", "/"),
            fmt(s10), fmt(s30), fmt(s200), c["status"]))
    lines += ["", "Failure modes / useful knowledge are recorded in `autoresearch-lifecycle/reports/`."]
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Stage 10ep: Executor-native research agent + deterministic verification
# --------------------------------------------------------------------------
GOAL_TEMPLATE = (
    "You are the research worker of the H6 CONTINUOUS AUTORESEARCH project, working on candidate {cid} "
    "(10ep screening stage). Parent checkpoint: {parent}. Working branch: {branch}. "
    "FIRST read AGENTS.md, tools/autoresearch/WORKER_GUIDE.md, research/h6_autoresearch/RESEARCH_DIRECTIONS.md, "
    "autoresearch-lifecycle/LEDGER.md and the latest reports and candidate cards under "
    "research/h6_autoresearch/candidate_cards/ and autoresearch-lifecycle/reports/. "
    "{failure_note}"
    "{direction_block} "
    "Portfolio rule: the project is a multi-mechanism search. Do not confine iterations to the affine-anchor "
    "family; the suggested direction is a non-binding initial clue only - you decide direction from evidence and state any pivot rationale. "
    "Objective: design, implement and measure H6-internal algorithmic changes behind the stable "
    "--h6-variant H6-AR entry (start from the clean foundation QMC-GC + C003 + native APG ON) that move "
    "toward simultaneous A_last/A_inc improvement and F_last reduction on P0 and P3. "
    "Each iteration: one coherent falsifiable hypothesis; you may include several coordinated edits whose "
    "mathematical roles complement each other; keep changes in the approved scope; then call finish exactly "
    "once with a precise description. The verify command runs a real 10ep screening on the GPU server with "
    "seed 0 ONLY: P0/P3 x seed 0 = 2 training cells (about 25 minutes in total) and guard checks "
    "identity/activation/tests; do NOT launch training yourself. HARD STAGE-DEPENDENT SEED POLICY: "
    "10ep and 30ep use seed 0 only; 200ep uses seeds 0 and 1; seed 1 is prohibited at 10ep/30ep; "
    "seed 2/3 are prohibited everywhere. "
    "Strict gate policy v4_dual_channel (effective 2026-12-29): identity/canonical/seed integrity is mandatory. "
    "BASELINE IDENTITY RESOLVED (closed, not open for discussion): B0-H6WEIGHT is the official BiCyc B0 after hyperparameter search and is the better-performing version of Official-B0; it is the sole official acceptance comparator, and no separate Official-B0 identity gap or comparison exists. "
    "10ep and 30ep have TWO channels: Channel A formal performance (all six P0/P3 signed deltas > 0 AND terminal task coverage >= 80% on P0/P3) OR Channel B tail exploration (last-30% tasks: P0 last 3, P3 last 6; 10ep TailD>0 and TailCoverage>=2/3 on both protocols; 30ep additionally A_last>0 and A_inc>0 on both protocols, TailI>0, d_F_last>=-1.5pp calibrated non-inferiority, no catastrophic degradation). Channel B is a research-budget promotion, NOT formal performance acceptance. "
    "200ep final acceptance is Channel A ONLY (all six two-seed (0,1) mean signed deltas strictly > 0 AND EACH seed's terminal coverage >=80% on P0 and P3; no Tail exemption); failed 200ep is classified as FINAL_ACCEPTED/RESEARCH_ASSET_RETENTION/RESEARCH_ASSET_ACQUISITION/REJECTED with TailD/TailI/TailR/TailCoverage reported. "
    "10ep and 30ep are judged on seed 0 only; 200ep is judged on the two-seed (0,1) mean with EACH seed individually required to reach >= 80% terminal coverage on P0 and P3. "
    "Single-seed results are screening evidence and must never be described as cross-seed robustness. "
    "Mechanism evidence is required: add an HTML comment block in your candidate card "
    "<!-- H6_MECHANISM_EVIDENCE {{\"hypothesis\":\"...\",\"activation_counts\":[\"pgq\",\"lebt\",\"apg\"],"
    "\"effect_counters\":{{\"<counter_in_diag>\":1}},\"falsifier\":\"...\"}} --> so guard can distinguish "
    "module activation from an actual non-zero mechanism contribution. "
    "When that happens the outer controller stops this run and continues the candidate lifecycle. "
    "Never modify tools/, src/official_metrics.py, datasets, B0, or autoresearch-results; never use replay, "
    "task IDs/positions, protocol-specific settings, or modify evaluation. Do not ask questions; after "
    "finish or block, exit immediately."
)


def direction_for(state, cand):
    key = cand.get("direction")
    if key and key in DIRECTION_BY_KEY:
        return DIRECTION_BY_KEY[key]
    if key:
        # Worker-chosen custom/pivot label: never mislabel as affine-anchor family B.
        label = str(cand.get("worker_chosen_direction") or key)
        return {"id": "W", "key": label, "name": label, "hypothesis": "", "evidence": "",
                "code_paths": "", "falsifier": ""}
    # Only legacy candidates with NO recorded direction default to affine anchor.
    return DIRECTION_BY_KEY["affine_support_anchor"]


def initial_hypothesis(state, direction=None):
    d = direction or choose_next_direction(state)
    return "[direction %s] %s" % (d["id"], d["name"])


def ensure_trial_ref(sha):
    """Persistent git ref so an evaluated trial commit survives branch resets/reverts."""
    if not sha:
        return
    try:
        C.git("update-ref", "refs/ar/trials/%s" % sha[:12], sha)
    except Exception as exc:  # noqa: BLE001
        log("trial ref warning %s: %r" % (sha[:12], exc))


# Paths whose exact bytes determine scientific evaluation semantics and must
# stay byte-identical between a candidate commit and the running Controller.
# `stage_config.json` and ops scripts (remote_runner/stage_validate/evidence_sync)
# are intentionally excluded: their blob hashes are already bound inside each
# candidate's commit-addressed experiment_identity, while seed policy is
# separately enforced by `stage_variant_seeds` below.  This lets orchestration
# and runner upgrades (e.g. per-GPU parallel locks) land mid-flight without
# retroactively failing an in-flight candidate's prepromotion guard.
_CRITICAL_PIN_PATHS = frozenset({
    "fsccl74/run_b0_official.py",
    "src/official_metrics.py",
    "src/datasets/dataset_config.py",
    "tools/autoresearch/h6_common.py",
    "tools/autoresearch/h6_rules.py",
    "tools/autoresearch/h6_verify.py",
    "tools/autoresearch/h6_guard.py",
    "tools/autoresearch/reference/b0_10ep.json",
    "tools/autoresearch/reference/b0_30ep.json",
    "tools/autoresearch/reference/b0_200ep.json",
})


def ensure_controller_pin_consistency():
    """Fail-closed on critical pin drift; auto-heal non-critical drift at startup.

    Prevents the C087/C088 bug class where an infra edit to a pinned
    orchestration file (lifecycle.py / remote_runner.py) silently left stale
    pins that rejected every later candidate at landing time.
    """
    # _harness_snapshot() keys are relative to tools/autoresearch while pins and
    # pin_consistency are repo-relative; convert before checking (see 2026-12-28
    # "harness snapshot missing identity_pins.json" INFRA BLOCKED incident).
    snap = PC.add_tools_prefix(_harness_snapshot())
    ok, bad = PC.check_snapshot_pins(snap)
    if ok:
        return True, []
    crit = PC.check_critical_mismatches(bad, _CRITICAL_PIN_PATHS)
    if crit:
        raise RuntimeError("critical identity pin drift in controller harness: %s" % crit)
    healed, changed = PC.repair_snapshot(
        snap, _CRITICAL_PIN_PATHS,
        "controller startup auto-heal: refreshed non-critical harness pins")
    (HERE / "identity_pins.json").write_bytes(healed[PC.PINS_REL])
    log("AUTO_HEAL controller identity pins at startup: %s" % changed)
    return True, changed


def prepromotion_guard(cand, sha, res):
    """Lightweight identity/correctness guard required before promoting to 30ep.

    Runs even when the inner loop discarded the trial on search_score and the
    skill guard therefore did not run.  Never cheap?  Pure local git checks.
    Returns (ok, checks list).
    """
    import re as _re
    checks = []

    def add(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
        return bool(ok)

    ok = True
    add_ok = add("artifact_ok", res.get("ok") and res.get("head") == sha,
                 "head=%s sha=%s" % (res.get("head"), sha))
    ok = ok and add_ok
    cfg = C.CFG
    req_seeds = R.seed_policy_for_stage("10ep", cfg)
    add_ok = add("stage_variant_seeds",
                 res.get("stage") == "10ep" and res.get("variant") == cfg.get("candidate_variant")
                 and [int(x) for x in (res.get("seeds") or [])] == req_seeds,
                 "stage=%s variant=%s seeds=%s required=%s" % (
                     res.get("stage"), res.get("variant"), res.get("seeds"), req_seeds))
    ok = ok and add_ok
    add_ok = add("protocols", sorted((res.get("protocols") or {}).keys()) == ["P0", "P3"],
                 sorted((res.get("protocols") or {}).keys()))
    ok = ok and add_ok
    try:
        man = C.source_manifest_commit(sha)
        match = man["manifest_sha256"] == res.get("manifest_sha256")
        add_ok = add("manifest_matches_commit", match,
                     "commit=%s res=%s" % (str(man["manifest_sha256"])[:16], str(res.get("manifest_sha256"))[:16]))
    except Exception as exc:  # noqa: BLE001
        add_ok = add("manifest_matches_commit", False, repr(exc))
    ok = ok and add_ok
    names = []
    scope_base = cand.get("scope_base_sha") or (sha + "^")
    ignore_paths = set(cand.get("harness_managed_files") or [])
    try:
        names = [x.strip() for x in C.git("diff", "--name-only", scope_base, sha).splitlines()
                 if x.strip() and x.strip() not in ignore_paths]
    except Exception as exc:  # noqa: BLE001
        ok = ok and add("commit_diff_readable", False, repr(exc))
    try:
        ok_pins, bad_pins = check_identity_pins_tree(commit=sha, root=ROOT)
        ok = ok and add("identity_pins", ok_pins,
                        "modified: %s" % bad_pins[:5] if bad_pins else "protected files unchanged")
        # Candidate commit must carry the Controller's critical scientific/evaluator
        # pins (never a weakened pin set) and the same pin-key set; its own tree
        # must satisfy its own pins (identity_pins above).  Pure orchestration
        # pins may advance with a Controller upgrade without blocking in-flight
        # candidates whose experiment identity is unchanged.
        p_committed = C.git("show", "%s:tools/autoresearch/identity_pins.json" % sha, cwd=ROOT, check=False)
        ctrl_pins_p = HERE / "identity_pins.json"
        p_ctrl = ctrl_pins_p.read_text(encoding="utf-8") if ctrl_pins_p.is_file() else ""
        pins_same = False
        pin_detail = "candidate pins differ from controller"
        try:
            cm = json.loads(p_committed) if p_committed else {}
            ct = json.loads(p_ctrl) if p_ctrl else {}
            cf = cm.get("files") or {}
            tf = ct.get("files") or {}
            crit_bad = [k for k in sorted(_CRITICAL_PIN_PATHS) if cf.get(k) != tf.get(k)]
            key_diff = sorted(set(cf) ^ set(tf))
            mig = cfg.get("pin_migration_policy") or {}
            migration_ok = bool(
                mig and ok_pins and not key_diff
                and str(cand.get("gate_policy")) == str(mig.get("from_gate_policy"))
                and str(C.CFG.get("gate_policy_version")) == str(mig.get("to_gate_policy"))
                and crit_bad
                and set(crit_bad).issubset(set(mig.get("critical_pins_allowed_to_advance") or [])))
            pins_same = bool(cf and tf and not key_diff and (not crit_bad or migration_ok))
            pin_detail = ("critical pins match controller" if pins_same and not crit_bad
                          else "v4 gate-policy migration exception; critical pins advanced: %s" % crit_bad
                          if migration_ok
                          else "critical_pin_mismatch=%s key_set_diff=%s" % (crit_bad[:4], key_diff[:4]))
        except Exception as exc:  # noqa: BLE001
            pin_detail = "pins parse error: %r" % exc
        ok = ok and add("identity_pins_controller_match", pins_same, pin_detail)
    except Exception as exc:  # noqa: BLE001
        ok = ok and add("identity_pins", False, repr(exc))
    if names:
        mutable = list(cfg.get("mutable_scope") or [])
        outside = [n for n in names if not any(n == p or n.startswith(p.rstrip("/") + "/") or n.startswith(p) for p in mutable)]
        ok = ok and add("scope_paths", not outside, "changed=%d outside=%s" % (len(names), outside[:5]))
        src_changes = [n for n in names if n.startswith("src/approach/")]
        ok = ok and add("algorithm_change_present", bool(src_changes), "src_changes=%s" % src_changes[:5])
        try:
            import h6_guard as G
            diff = C.git("diff", "--unified=0", scope_base, sha, "--", "src/approach", "fsccl74")
            hits = []
            cur_file = ""
            for line in diff.splitlines():
                if line.startswith("+++ b/"):
                    cur_file = line[6:].strip(); continue
                if not line.startswith("+") or line.startswith("+++"):
                    continue
                added = line[1:]; stripped = added.lstrip()
                if not stripped or stripped.startswith("#"):
                    continue
                for pat_name, rx in G.FORBIDDEN_PATTERNS:
                    if rx.search(added):
                        hits.append({"file": cur_file, "pattern": pat_name, "line": added[:160]})
            ok = ok and add("forbidden_scan", not hits, json.dumps(hits[:3]))
        except Exception as exc:  # noqa: BLE001
            ok = ok and add("forbidden_scan", False, repr(exc))
    else:
        ok = ok and add("scope_paths", False, "empty commit diff")

    # Mechanism evidence block if present on the commit's candidate card.
    try:
        import h6_guard as G
        cards = [n for n in names if n.startswith("research/h6_autoresearch/candidate_cards/") and n.endswith(".md")]
        spec = None
        for rel in cards:
            text = C.git("show", "%s:%s" % (sha, rel))
            m = _re.search(r"<!--\s*H6_MECHANISM_EVIDENCE\s*(\{.*?\})\s*-->", text, _re.S)
            if m:
                try:
                    spec = json.loads(m.group(1))
                except Exception as exc:  # noqa: BLE001
                    spec = {"__parse_error__": str(exc)}
                break
        cells = []
        for proto in ("P0", "P3"):
            po = (res.get("protocols") or {}).get(proto) or {}
            for ps in po.get("per_seed") or []:
                cells.append({"label": "%s s%s" % (proto, ps.get("seed")),
                              "diag_counts": ps.get("diag_counts") or {}})
        if spec is not None and "__parse_error__" in spec:
            ok = ok and add("mechanism_evidence", False, "malformed block: %s" % spec["__parse_error__"])
        else:
            spec_norm, spec_err = _normalize_mechanism_spec(spec)
            if spec_err:
                ok = ok and add("mechanism_evidence", False, spec_err)
            else:
                mok, mdet = R.evaluate_mechanism_evidence(spec_norm, cells)
                if spec_norm is None:
                    add("mechanism_evidence", True, "no block declared; generic activation checked")
                else:
                    avail = sorted({k for c in cells for k in (c.get("diag_counts") or {})})
                    mdet = [("%s (available counters: %s)" % (d, ",".join(avail[:24])) if "=0" in d else d)
                            for d in mdet]
                    ok = ok and add("mechanism_evidence", mok, "; ".join(mdet))
    except Exception as exc:  # noqa: BLE001
        ok = ok and add("mechanism_evidence", False, repr(exc))
    try:
        p = ROOT / "autoresearch-lifecycle" / "verify" / sha[:12] / "prepromotion_guard.json"
        C.write_json_atomic(p, {"sha": sha, "candidate_id": cand.get("id"), "ok": ok, "checks": checks,
                                "created_utc": utc()})
    except Exception:
        pass
    return ok, checks


def sync_stage_evidence(state, cand, stage, res=None, failure=None,
                        report_path=None, meta_extra=None):
    """Export + push + remote-verify the stage evidence bundle (never advances silently)."""
    meta = {
        "parent_sha": cand.get("parent_sha"),
        "source_artifact": (str(LIFECYCLE / "verify" / (cand.get("candidate_sha") or "")[:12] / "result.json")
                            if stage == "10ep" else
                            str(LIFECYCLE / "validation" / cand["id"] / stage / "result.json")),
        "label": "historical" if cand.get("gate_policy") == "legacy_v1" else "stage_bundle",
    }
    if meta_extra:
        meta.update(meta_extra)

    def _progress(status_name, info):
        info = info or {}
        live_evidence(status_name, cand, stage, commit=info.get("commit"), error=info.get("error"))

    rec = E.sync_stage_bundle(cand["id"], stage, result=res if res is not None else None,
                              cand=cand, failure=failure, report_path=report_path, meta=meta,
                              on_progress=_progress)
    state.setdefault("evidence_archive", {}).setdefault(cand["id"], {})[stage] = rec
    log_event(state, "evidence_sync", candidate_id=cand["id"], stage=stage,
              event_result=rec.get("status"), remote_commit=rec.get("remote_commit"),
              remote_verified=rec.get("remote_verified"), error=rec.get("error"))
    save_state(state)
    live_evidence("ARCHIVED" if rec.get("ok") else "SYNC_PENDING", cand, stage,
                  commit=rec.get("remote_commit"), error=rec.get("error"))
    try:
        report_text = _read_text_safe(report_path)
        if report_text is None and rec.get("ok"):
            report_text = (
                "# %s %s evidence\n\n- status: %s\n- branch: %s\n- commit: `%s`\n"
                "- bundle root: `%s`\n- files: %s\n- remote_verified: %s\n- gate_verdict: %s\n"
                % (cand["id"], stage, rec.get("status"), rec.get("branch"),
                   rec.get("remote_commit") or rec.get("commit"), rec.get("bundle_root"),
                   rec.get("file_count"), rec.get("remote_verified"),
                   (meta_extra or {}).get("notes", {}).get("gate_verdict")))
        _live().record_experiment(cand, stage, evidence=rec, report_text=report_text)
        _live().refresh_candidate(cand, stage=stage,
                                  error=None if rec.get("ok") else rec.get("error"))
        live_card(cand)
    except Exception as exc:  # noqa: BLE001
        log("live experiment index warning: %r" % (exc,))
    if rec.get("ok"):
        log("evidence synced %s %s -> %s@%s verified=%s" % (
            cand["id"], stage, rec.get("branch"), str(rec.get("remote_commit"))[:12],
            rec.get("remote_verified")))
    else:
        log("evidence sync %s %s status=%s error=%s" % (
            cand["id"], stage, rec.get("status"), rec.get("error")))
    return rec


def sync_stage_evidence_blocking(state, cand, stage, res=None, failure=None, report_path=None, meta_extra=None):
    """Sync evidence; under a GitHub outage continue once the local bundle is committed.

    Remote verification is deferred to the background outbox retry when the
    bundle has been validated and locally committed.  Only genuine local bundle
    failures (no local commit produced) keep retrying here.
    """
    attempt = 0
    while True:
        rec = sync_stage_evidence(state, cand, stage, res=res, failure=failure,
                                  report_path=report_path, meta_extra=meta_extra)
        if rec.get("ok"):
            return rec
        if _evidence_local_ready(rec) and _github_continue_enabled() and _evidence_local_commit_check(rec):
            return _mark_evidence_deferred(state, cand, stage, rec)
        attempt += 1
        cand["stage_status"] = "SYNC_PENDING"
        cand["evidence_sync_pending"] = {"stage": stage, "attempt": attempt, "error": rec.get("error")}
        save_state(state)
        write_heartbeat(state)
        log("evidence sync pending for %s %s (attempt %d): %s" % (
            cand["id"], stage, attempt, rec.get("error")))
        time.sleep(_evidence_retry_sleep())


def evaluation_policy(cand, stage):
    """Resolve the gate policy used to judge a stage artifact.

    legacy_v1 candidates keep the pre-repair strict gate; all other candidates
    use their own gate_policy tag (in-flight candidates migrated to v3_strict).
    """
    if cand.get("gate_policy") == "legacy_v1":
        return "legacy_v1"
    return str(cand.get("gate_policy") or C.CFG.get("gate_policy_version") or "v3_strict")


def _expected_experiment_identity(sha, stage, variant, seeds):
    import h6_verify as V
    man = C.source_manifest_commit(sha)
    return V.experiment_identity(man, stage, variant, seeds, commit=sha), man


def stage10_gate_artifact(sha, verify_identity=True):
    p = ROOT / "autoresearch-lifecycle" / "verify" / sha[:12] / "result.json"
    if not p.is_file():
        return None
    try:
        res = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not res.get("ok") or res.get("head") != sha or res.get("stage") != "10ep":
        return None
    if res.get("variant") != C.CFG["candidate_variant"]:
        return None
    if verify_identity:
        try:
            seeds = [int(x) for x in (res.get("seeds") or C.CFG["stages"]["10ep"]["seeds"])]
            ident, man = _expected_experiment_identity(sha, "10ep", res["variant"], seeds)
            if res.get("manifest_sha256") != man.get("manifest_sha256"):
                return None
            if not res.get("experiment_identity_hash") or res.get("experiment_identity_hash") != ident.get("identity_hash"):
                return None
        except Exception:
            return None
    return res



# --------------------------------------------------------------------------
# Executor-native research loop (ENM-1): agent reasoning + deterministic Controller
# --------------------------------------------------------------------------
class CandidateInvalid(RuntimeError):
    """Agent output / working tree edit failed Controller-side validation."""


def harness_commit():
    """Commit SHA of the controller's own code checkout (tools/autoresearch source)."""
    try:
        return C.git("rev-parse", "HEAD", cwd=str(HERE)).strip()
    except Exception:
        return C.git_head()


def _harness_files():
    rels = []
    for p in sorted(HERE.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(HERE).as_posix()
        if "__pycache__" in p.parts or rel.endswith((".pyc", ".pyo")):
            continue
        rels.append(rel)
    return rels


def _harness_snapshot():
    """Capture authoritative harness bytes BEFORE checking out an older parent.

    `prepare_candidate_branch` switches `HERE` to the candidate branch, whose
    scientific parent may predate the current controller.  Reading the snapshot
    taken before checkout guarantees the authoritative harness is overlaid
    rather than silently copying the old branch's files onto itself.
    """
    return {rel: (HERE / rel).read_bytes() for rel in _harness_files()}


def sync_harness_into_branch(state, cand, snapshot=None):
    """Overlay authoritative harness files onto the candidate branch tree.

    Candidate branches are created from a scientific parent checkpoint, which
    may predate the current controller (state machine, seed policy, verify
    guard).  The harness sync is committed as its own baseline commit so the
    Agent's code commit diff stays limited to candidate-scope files while every
    experiment always runs with the current authoritative harness.
    """
    snap = snapshot if snapshot is not None else _harness_snapshot()
    # Fail-closed guard against the C087/C088 class of harness bug: an infra
    # edit to a pinned orchestration file without refreshing identity_pins.json
    # would otherwise emit a candidate base whose own pins reject EVERY
    # candidate at landing time (DUAL_BUNDLE_REJECTED).  Auto-heal non-critical
    # drift in the authoritative snapshot and on disk; block on critical drift.
    snap_repo, pin_changes = PC.repair_snapshot(
        PC.add_tools_prefix(snap), _CRITICAL_PIN_PATHS,
        "controller auto-heal: refreshed non-critical harness pins before candidate base sync")
    snap = PC.strip_tools_prefix(snap_repo)
    if pin_changes:
        log("AUTO_HEAL non-critical identity pins before harness sync: %s" % pin_changes)
        try:
            (HERE / "identity_pins.json").write_bytes(snap["identity_pins.json"])
        except Exception as exc:  # noqa: BLE001
            log("auto-heal pins write warning: %r" % (exc,))
    changed = []
    for rel, data in sorted(snap.items()):
        dst = ROOT / "tools" / "autoresearch" / rel
        if not dst.is_file() or dst.read_bytes() != data:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
            changed.append("tools/autoresearch/" + rel)
    if not changed:
        # Branch already carries the authoritative harness (e.g. candidate
        # parent == current controller commit).  Still record the baseline SHA
        # so worktree_base_ref / scope_base / pins are always well-defined.
        cand["harness_sync_commit"] = C.git_head()
        cand["harness_managed_files"] = sorted(set((cand.get("harness_managed_files") or [])
                                                   + ["tools/autoresearch/" + rel for rel in snap]))
        return None
    C.git("add", "--", "tools/autoresearch")
    if not C.git("diff", "--cached", "--name-only", "--", "tools/autoresearch").strip():
        cand["harness_sync_commit"] = C.git_head()
        cand["harness_managed_files"] = sorted(set((cand.get("harness_managed_files") or [])
                                                   + ["tools/autoresearch/" + rel for rel in snap]))
        return None
    msg = "chore(harness): sync Executor-native autoresearch tools %s" % harness_commit()[:12]
    C.git("commit", "-q", "-m", msg)
    sha = C.git_head()
    cand["harness_sync_commit"] = sha
    cand["harness_managed_files"] = sorted(set((cand.get("harness_managed_files") or []) + changed))
    log_event(state, "harness_synced_to_candidate", candidate_id=cand.get("id"),
              code_sha=sha, event_result="synced", controller_harness_sha=harness_commit(),
              files=changed[:12], n_files=len(changed))
    return sha


def prepare_candidate_branch(state, cand):
    """Clean worktree + checkout/create candidate branch at its scientific parent."""
    if C.git("status", "--porcelain").strip():
        log("cleaning leftover dirty working tree before candidate %s" % cand.get("id"))
        C.git("reset", "--hard", "HEAD", check=False)
        C.git("clean", "-fd", check=False)
    branch = cand["branch"]
    chk = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/" + branch], cwd=str(ROOT),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
    if chk.returncode == 0:
        C.git("checkout", "-q", branch)
        if cand.get("resume_existing"):
            log("adopting existing branch %s at %s" % (branch, C.git_head()[:12]))
            return
        if not cand.get("candidate_sha"):
            tip = C.git_head()
            if tip != cand["parent_sha"]:
                log("existing branch %s at %s is not a recorded candidate commit; resetting to parent %s" % (
                    branch, tip[:12], cand["parent_sha"][:12]))
                C.git("reset", "--hard", cand["parent_sha"])
        log("checked out existing %s at %s" % (branch, C.git_head()[:12]))
        return
    C.git("checkout", "-q", "-b", branch, cand["parent_sha"])
    log("created %s at %s" % (branch, cand["parent_sha"][:12]))


def _sha256_normalized(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def check_identity_pins_tree(commit=None, root=None):
    base = pathlib.Path(root) if root is not None else ROOT
    pins_p = base / "tools" / "autoresearch" / "identity_pins.json"
    if not pins_p.is_file():
        return False, ["identity_pins.json missing"]
    try:
        pins = json.loads(pins_p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return False, ["identity_pins.json unreadable: %r" % (exc,)]
    if commit:
        proc_p = subprocess.run(["git", "show", "%s:tools/autoresearch/identity_pins.json" % commit],
                                cwd=str(base), stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                creationflags=NO_WINDOW)
        if proc_p.returncode != 0:
            return False, ["identity_pins.json missing at commit %s" % str(commit)[:12]]
        try:
            pins = json.loads(proc_p.stdout.decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            return False, ["identity_pins.json invalid at commit: %r" % (exc,)]
    bad = []
    for rel, expected in sorted((pins.get("files") or {}).items()):
        if commit:
            proc = subprocess.run(["git", "show", "%s:%s" % (commit, rel)], cwd=str(base),
                                  stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  creationflags=NO_WINDOW)
            if proc.returncode != 0:
                bad.append(rel)
                continue
            data = proc.stdout
        else:
            fp = base / rel
            data = fp.read_bytes() if fp.is_file() else b""
        if _sha256_normalized(data) != expected:
            bad.append(rel)
    return (not bad), bad


def _normalize_mechanism_spec(spec):
    """Normalize a candidate-card H6_MECHANISM_EVIDENCE block before guard use.

    Returns (normalized_spec, error).  Never raises on malformed user JSON.
    Canonical form:
      activation_counts: [str]   (diag_counts keys that must be > 0)
      effect_counters:   {str: number}  (counter -> minimum value)
    Legacy Worker cards sometimes emit ``effect_counters`` as a list of
    counter names; coerce that form to ``{name: 1e-9}`` (strictly positive,
    so both ratio statistics and integer counters are accepted while inert
    zero counters still fail) instead of letting ``dict.items()`` crash the
    post-training guard.  Custom counters emitted inside ``h6_*`` telemetry
    JSONL are aggregated into ``diag_counts`` by remote_runner.diag_counts,
    so they are valid here too.
    """
    if spec is None:
        return None, None
    if not isinstance(spec, dict):
        return None, "H6_MECHANISM_EVIDENCE must be an object"
    if "__parse_error__" in spec:
        return None, "malformed block: %s" % spec["__parse_error__"]
    if not str(spec.get("hypothesis", "")).strip():
        return None, "H6_MECHANISM_EVIDENCE missing hypothesis"
    if not str(spec.get("falsifier", "")).strip():
        return None, "H6_MECHANISM_EVIDENCE missing falsifier"
    ac = spec.get("activation_counts") or []
    ec = spec.get("effect_counters") or {}
    if isinstance(ac, str):
        ac = [ac]
    elif isinstance(ac, dict):
        ac = list(ac.keys())
    elif not isinstance(ac, (list, tuple)):
        return None, "H6_MECHANISM_EVIDENCE activation_counts must be a list of counter names"
    if not all(isinstance(x, str) and x.strip() for x in ac):
        return None, "H6_MECHANISM_EVIDENCE activation_counts entries must be strings"
    ac = [x.strip() for x in ac]
    if isinstance(ec, dict):
        eff = {}
        for k, v in ec.items():
            if not isinstance(k, str) or not k.strip():
                return None, "H6_MECHANISM_EVIDENCE effect_counters keys must be strings"
            try:
                fv = float(v)
            except (TypeError, ValueError):
                return None, "H6_MECHANISM_EVIDENCE effect_counters[%r] must be a number" % (k,)
            if fv != fv or fv in (float("inf"), float("-inf")):
                return None, "H6_MECHANISM_EVIDENCE effect_counters[%r] must be finite" % (k,)
            eff[k.strip()] = fv
    elif isinstance(ec, (list, tuple)):
        if not all(isinstance(x, str) and x.strip() for x in ec):
            return None, "H6_MECHANISM_EVIDENCE effect_counters list entries must be counter names"
        eff = {x.strip(): 1e-9 for x in ec}
    elif isinstance(ec, str):
        eff = {ec.strip(): 1e-9}
    else:
        return None, "H6_MECHANISM_EVIDENCE effect_counters must be an object {name: min_value} or a list of names"
    if not ac and not eff:
        return None, "H6_MECHANISM_EVIDENCE needs activation_counts or effect_counters"
    return {"hypothesis": str(spec["hypothesis"]).strip(),
            "falsifier": str(spec["falsifier"]).strip(),
            "activation_counts": ac, "effect_counters": eff}, None


def _parse_card_spec(text):
    import re as _re
    m = _re.search(r"<!--\s*H6_MECHANISM_EVIDENCE\s*(\{.*?\})\s*-->", text or "", _re.S)
    if not m:
        return None, "candidate card missing <!-- H6_MECHANISM_EVIDENCE {...} --> block"
    try:
        spec = json.loads(m.group(1))
    except Exception as exc:  # noqa: BLE001
        return None, "candidate card H6_MECHANISM_EVIDENCE invalid JSON: %r" % (exc,)
    return _normalize_mechanism_spec(spec)


def _diff_added_lines(diff_text):
    out = []
    cur = ""
    for line in (diff_text or "").splitlines():
        if line.startswith("+++ b/"):
            cur = line[6:].strip()
            continue
        if line.startswith("+") and not line.startswith("+++"):
            out.append((cur, line[1:]))
    return out


def validate_candidate_diff(cand, names, diff_text, read_text, out=None, ignore_paths=None, worktree=None):
    """Controller validation of candidate working-tree/commit changes.

    Returns (ok, errors, info).  Never trusts Agent self-report.
    """
    cid = cand.get("id")
    errs = []
    names = [n.strip().replace("\\", "/") for n in names if str(n).strip()]
    ignore = set(ignore_paths or [])
    eff = [n for n in names if n not in ignore]
    if not eff:
        errs.append("no candidate code changes found")
    mutable = list(C.CFG.get("mutable_scope") or [])

    def inside(n):
        return any(n == p or n.startswith(p.rstrip("/") + "/") or n.startswith(p) for p in mutable)

    outside = [n for n in eff if not inside(n)]
    if outside:
        errs.append("out-of-scope changed paths: %s" % outside[:8])
    src_changes = [n for n in eff if n.startswith("src/approach/")]
    if not src_changes:
        errs.append("no src/approach/ algorithm change")
    # candidate card with mechanism evidence block
    card_rel = None
    spec = None
    cards = [n for n in eff if n.startswith("research/h6_autoresearch/candidate_cards/")
             and n.endswith(".md") and pathlib.PurePosixPath(n).name.startswith(str(cid))]
    if not cards:
        errs.append("no candidate card research/h6_autoresearch/candidate_cards/%s*.md changed" % cid)
    else:
        card_rel = cards[-1]
        try:
            spec, cerr = _parse_card_spec(read_text(card_rel))
            if cerr:
                errs.append(cerr)
        except Exception as exc:  # noqa: BLE001
            errs.append("cannot read candidate card %s: %r" % (card_rel, exc))
    # forbidden pattern scan on added lines
    try:
        import h6_guard as G
        hits = []
        for rel, added in _diff_added_lines(diff_text):
            stripped = added.lstrip()
            if not stripped or stripped.startswith("#"):
                continue
            for pname, rx in G.FORBIDDEN_PATTERNS:
                if rx.search(added):
                    hits.append({"file": rel, "pattern": pname, "line": added[:160]})
        if hits:
            errs.append("forbidden pattern in added lines: %s" % json.dumps(hits[:3]))
    except Exception as exc:  # noqa: BLE001
        errs.append("forbidden scan failed: %r" % (exc,))
    # protected identity pins must be unchanged (current worktree = candidate commit tree)
    ok_pins, bad_pins = check_identity_pins_tree(commit=None, root=worktree)
    if not ok_pins:
        errs.append("protected identity files modified: %s" % bad_pins[:6])
    # Agent-declared changed_files must match the actual diff exactly
    if out is not None:
        reported = sorted({str(x).strip().replace("\\", "/") for x in (out.get("changed_files") or []) if str(x).strip()})
        actual = sorted(set(names) - ignore)
        if reported != actual:
            errs.append("changed_files mismatch: reported=%s actual=%s" % (reported[:8], actual[:8]))
    info = {"names": eff, "src_changes": src_changes, "card": card_rel,
            "mechanism_evidence": spec}
    return (not errs), errs, info


def _remove_worktree(path, repo=None):
    try:
        C.git("worktree", "remove", "--force", str(path), cwd=repo or ROOT, check=False)
    except Exception:
        pass


def _git_local_rc(args, wt):
    proc = subprocess.run(["git"] + [str(a) for a in args], cwd=str(wt),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, creationflags=NO_WINDOW, timeout=300)
    return proc.returncode, proc.stdout.decode("utf-8", "replace")


def _in_mutable_scope(rel, mutable):
    return any(rel == p or rel.startswith(p.rstrip("/") + "/") or rel.startswith(p) for p in mutable)


def _revert_path_to_base(wt, diff_ref, rel):
    """Restore one path to ``diff_ref`` (or remove it if new since base), via git only."""
    rc, _ = _git_local_rc(["cat-file", "-e", "%s:%s" % (diff_ref, rel)], wt)
    if rc == 0:
        _git_local_rc(["checkout", diff_ref, "--", rel], wt)
        # Untracked copies under same path if any were staged: reset index too.
        _git_local_rc(["reset", "-q", diff_ref, "--", rel], wt)
    else:
        _git_local_rc(["rm", "-f", "--ignore-unmatch", "-q", "--", rel], wt)
        _git_local_rc(["clean", "-fd", "-q", "--", rel], wt)


def _protected_paths_set(wt):
    prot = {"src/official_metrics.py", "src/datasets/dataset_config.py"}
    try:
        pins_p = pathlib.Path(wt) / "tools" / "autoresearch" / "identity_pins.json"
        if pins_p.is_file():
            prot |= set((json.loads(pins_p.read_text(encoding="utf-8")).get("files") or {}).keys())
    except Exception:
        pass
    return prot


def _synthesize_mechanism_spec(cand, out):
    out = out or {}
    m_ev = out.get("mechanism_evidence") if isinstance(out.get("mechanism_evidence"), dict) else {}
    hyp = (str(out.get("scientific_hypothesis") or cand.get("hypothesis") or "").strip()
           or str(out.get("mechanism_design") or "mechanism activation").strip()[:400])
    fc = out.get("falsification_conditions")
    if isinstance(fc, list) and fc:
        fals = "; ".join(str(x).strip() for x in fc if str(x).strip())
    elif isinstance(fc, str) and fc.strip():
        fals = fc.strip()
    else:
        fals = ("Falsified by any nonpositive P0/P3 signed delta, terminal coverage below "
                "8/10 (P0) or 16/20 (P3) at 10ep, or non-degenerate diagnostic inactivity.")
    spec = {"hypothesis": hyp[:1200], "falsifier": fals[:1200]}
    # Only emit counter requirements when explicitly provided; generic module
    # activation counters (lebt/apg) are always emitted by the H6 harness.
    ac = m_ev.get("activation_counts") or out.get("activation_counts")
    ec = m_ev.get("effect_counters") or out.get("effect_counters")
    if isinstance(ac, str):
        ac = [ac]
    if isinstance(ec, (list, tuple)):
        # Canonicalise legacy list-of-names form into {name: 1e-9} (strictly
        # positive) before writing the card so the post-training guard never
        # sees a list here.
        ec = {str(x).strip(): 1e-9 for x in ec if isinstance(x, str) and x.strip()}
    if isinstance(ac, list) and ac:
        spec["activation_counts"] = ac
        spec["effect_counters"] = ec if isinstance(ec, dict) else {}
    elif isinstance(ec, dict) and ec:
        spec["effect_counters"] = ec
    else:
        spec["activation_counts"] = ["lebt", "apg"]
    return spec


def _auto_repair_card(wt, cand, out, names):
    """Ensure a valid candidate card + H6_MECHANISM_EVIDENCE block exists in wt."""
    cid = str(cand["id"])
    cards = [n for n in names if n.startswith("research/h6_autoresearch/candidate_cards/")
             and n.endswith(".md") and pathlib.PurePosixPath(n).name.startswith(cid)]
    spec = _synthesize_mechanism_spec(cand, out)
    block = "<!-- H6_MECHANISM_EVIDENCE %s -->" % json.dumps(spec, ensure_ascii=False)
    changed_rel = None
    if cards:
        rel = cards[-1]
        fp = wt / rel
        text = fp.read_text(encoding="utf-8", errors="replace") if fp.is_file() else ""
        _s, cerr = _parse_card_spec(text)
        if cerr:
            import re as _re
            cleaned = _re.sub(r"<!--\s*H6_MECHANISM_EVIDENCE\s*.*?-->", "", text, flags=_re.S).strip()
            new_text = (cleaned + "\n\n" if cleaned else "# %s candidate card\n\n" % cid) + block + "\n"
            fp.write_text(new_text, encoding="utf-8")
            C.git("add", "--", rel, cwd=wt)
            changed_rel = rel
    else:
        rel = "research/h6_autoresearch/candidate_cards/%s.md" % cid
        fp = wt / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        body = (
            "# %s: %s\n\n%s\n\n"
            "## Mechanism design\n%s\n\n"
            "## Verification plan\n%s\n\n%s\n"
        ) % (
            cid,
            str(out.get("scientific_hypothesis") or cand.get("hypothesis") or "").strip()[:160],
            str(out.get("scientific_hypothesis") or "").strip(),
            str(out.get("mechanism_design") or "").strip(),
            str(out.get("verification_plan") or "").strip(),
            block,
        )
        fp.write_text(body, encoding="utf-8")
        C.git("add", "--", rel, cwd=wt)
        changed_rel = rel
    return changed_rel


def commit_candidate_changes(state, cand, out, worktree=None, worktree_base_sha=None,
                             root_checkout=True, remove_worktree=True, allow_root_fallback=True,
                             publish_ref=True):
    """Stage, sanitize, validate and commit Agent edits; returns (candidate_sha, info).

    Anti-waste policy: mechanical mistakes by the Worker (pre-committing work,
    stray temp/log files, touching protected harness files, imprecise
    changed_files self-report, missing/broken candidate card block) are repaired
    or scoped automatically instead of rejecting a completed Worker run.
    Only genuine scientific-integrity failures (no src/approach code change,
    forbidden data-leak patterns in algorithm code) still raise CandidateInvalid.
    """
    cid = cand["id"]
    wt = pathlib.Path(worktree) if worktree and pathlib.Path(worktree).is_dir() else ROOT
    isolated = (wt.resolve() != ROOT.resolve())
    # Workers may leave edits uncommitted or commit them themselves; diff the
    # staged index against the pre-agent base (harness sync / scientific parent).
    base = str(worktree_base_sha or cand.get("harness_sync_commit") or cand.get("parent_sha") or "")
    base_ok = bool(base) and bool(C.git("rev-parse", "--verify", base, cwd=wt, check=False).strip())
    diff_ref = base if base_ok else "HEAD"
    C.git("add", "-A", cwd=wt)
    raw_names = [x.strip() for x in C.git("diff", "--cached", "--name-only", diff_ref, cwd=wt).splitlines() if x.strip()]
    if isolated and allow_root_fallback and not any(r.replace("\\", "/").startswith("src/approach/") for r in raw_names):
        # Compatibility safety net: Worker had an isolated worktree but edited
        # the main checkout instead.  If main ROOT holds real src/approach edits
        # vs base, adopt them from ROOT rather than rejecting a finished run.
        try:
            root_dirty = C.git("status", "--porcelain", cwd=ROOT).splitlines()
            root_src_dirty = [ln for ln in root_dirty
                              if len(ln) > 3 and ln[3:].strip().strip('"').replace("\\", "/").startswith("src/approach/")]
        except Exception:
            root_src_dirty = []
        if root_src_dirty:
            C.git("reset", "--hard", cwd=wt, check=False)
            _git_local_rc(["clean", "-fd", "-q"], wt)
            log("isolated worktree empty but main ROOT has candidate src edits; adopting main ROOT edits for %s" % cid)
            wt = ROOT
            isolated = False
            base = str(cand.get("harness_sync_commit") or cand.get("parent_sha") or diff_ref)
            diff_ref = base if base else "HEAD"
            C.git("add", "-A", cwd=wt)
            raw_names = [x.strip() for x in C.git("diff", "--cached", "--name-only", diff_ref, cwd=wt).splitlines() if x.strip()]
    mutable = list(C.CFG.get("mutable_scope") or [])
    protected = _protected_paths_set(wt)
    reverted = []
    for rel in raw_names:
        rel_n = rel.replace("\\", "/")
        is_prot = (rel_n in protected or rel_n.startswith("tools/")
                   or rel_n.startswith("autoresearch-lifecycle/")
                   or rel_n.startswith("autoresearch-results/"))
        if is_prot or not _in_mutable_scope(rel_n, mutable):
            _revert_path_to_base(wt, diff_ref, rel_n)
            reverted.append(rel_n)
    # Drop stray untracked files inside scope too if they are pure cache/temp noise.
    if reverted:
        cand["auto_reverted_out_of_scope"] = reverted
        log("auto-sanitized candidate %s paths (kept candidate scope, reverted %s): %s" % (
            cid, len(reverted), reverted[:6]))
        C.git("add", "-A", cwd=wt)

    card_rel_fixed = _auto_repair_card(wt, cand, out, raw_names)
    C.git("add", "-A", cwd=wt)
    names = [x.strip() for x in C.git("diff", "--cached", "--name-only", diff_ref, cwd=wt).splitlines() if x.strip()]
    diff_text = C.git("diff", "--cached", "--unified=0", diff_ref, "--", "src/approach", "fsccl74", cwd=wt)

    def read_text(rel):
        return (wt / rel).read_text(encoding="utf-8", errors="replace")

    # out=None: never reject on self-reported changed_files mismatch; Controller
    # uses the verified git diff (info["names"]) as the source of truth.
    ok, errs, info = validate_candidate_diff(cand, names, diff_text, read_text, out=None, worktree=wt)
    if not ok:
        try:
            patch = C.git("diff", "--cached", "--unified=3", diff_ref, cwd=wt)
            d = LIFECYCLE / "agents" / cid
            d.mkdir(parents=True, exist_ok=True)
            (d / ("rejected_attempt%02d.patch" % int(cand.get("agent_attempts", 0)))).write_text(
                patch[:400000], encoding="utf-8")
            (d / ("rejected_attempt%02d.errors.json" % int(cand.get("agent_attempts", 0)))).write_text(
                json.dumps(errs, indent=1), encoding="utf-8")
        except Exception:
            pass
        C.git("reset", "--hard", diff_ref, cwd=wt, check=False)
        C.git("clean", "-fd", cwd=wt, check=False)
        if isolated and remove_worktree:
            _remove_worktree(wt)
        raise CandidateInvalid("; ".join(errs[:10]))
    C.git("reset", "--soft", diff_ref, cwd=wt)
    hyp = (out.get("scientific_hypothesis") or cand.get("hypothesis") or "").strip().replace("\n", " ")[:90]
    msg = "autoresearch: %s %s — %s" % (cid, cand.get("direction") or "research", hyp)
    C.git("commit", "-q", "-m", msg, cwd=wt)
    sha = C.git("rev-parse", "HEAD", cwd=wt).strip()
    ensure_trial_ref(sha)
    if isolated:
        # Single-candidate flow fast-forwards ROOT; dual sibling commits pass
        # root_checkout=False so neither sibling overwrites the other's checkout.
        if root_checkout:
            C.git("reset", "--hard", sha, cwd=ROOT)
        if remove_worktree:
            _remove_worktree(wt)
    info["worktree"] = str(wt)
    # Reproducibility: publish the candidate commit as a real remote branch
    # (best effort; evidence source snapshots remain the authoritative source
    # archive if the network is unavailable).
    if publish_ref:
        try:
            branch = cand.get("branch") or ("ar/%s-10ep" % cid)
            ref_rec = E.publish_branch_ref(sha, branch)
            cand["candidate_ref_sync"] = ref_rec
            if ref_rec.get("ok"):
                log_event(state, "candidate_ref_pushed", candidate_id=cid, code_sha=sha,
                          event_result="SYNCED", branch=branch)
            else:
                log_event(state, "candidate_ref_sync_pending", candidate_id=cid, code_sha=sha,
                          event_result=ref_rec.get("status"), branch=branch,
                          error=ref_rec.get("error"))
        except Exception as exc:  # noqa: BLE001
            cand["candidate_ref_sync"] = {"ok": False, "status": "SYNC_PENDING", "error": repr(exc)[:300]}
            log("candidate ref publish warning: %r" % (exc,))
    return sha, info


def _sync_memory_to_github(state):
    cfg = C.CFG.get("research_memory") or {}
    if not cfg.get("sync_enabled", True):
        return {"ok": False, "status": "DISABLED"}
    try:
        RM.refresh_history(LIFECYCLE, state)
        rec = RM.sync_memory_branch(LIFECYCLE, ROOT, branch=cfg.get("branch"),
                                    require_remote_readback=bool(cfg.get("require_remote_readback", True)))
        ms = state.setdefault("memory_sync", {})
        ms.update({"status": rec.get("status"), "commit": rec.get("commit"),
                   "updated_utc": utc(), "error": rec.get("error")})
        live_event("RESEARCH_MEMORY_SYNCED" if rec.get("ok") else "RESEARCH_MEMORY_SYNC_PENDING",
                   outcome=rec.get("status"), evidence_commit=rec.get("commit"), error=rec.get("error"),
                   details={"branch": rec.get("branch"), "file_count": rec.get("file_count")})
        save_state(state)
        return rec
    except Exception as exc:  # noqa: BLE001
        log("research memory sync warning: %r" % (exc,))
        return {"ok": False, "status": "SYNC_PENDING", "error": repr(exc)}


def _memory_sync_fingerprint(state):
    """Deterministic digest of state fields mirrored into research memory docs."""
    cands = state.get("candidates") or {}
    parts = []
    for cid in sorted(cands):
        c = cands[cid] or {}
        parts.append({
            "id": cid,
            "parent_candidate": c.get("parent_candidate"),
            "parent_sha": c.get("parent_sha"),
            "direction": c.get("direction"),
            "status": c.get("status"),
            "candidate_sha": c.get("candidate_sha"),
            "stage10_summary": c.get("stage10_summary"),
            "stage30_summary": c.get("stage30_summary"),
            "stage200_summary": c.get("stage200_summary"),
            "postmortem_done": c.get("postmortem_done"),
            "postmortem_completed_utc": c.get("postmortem_completed_utc"),
            "failure_reason": c.get("failure_reason"),
        })
    ev = state.get("evidence_archive") or {}
    ev_parts = {cid: {stg: (v or {}).get("remote_commit") for stg, v in (m or {}).items()}
                for cid, m in ev.items()}
    blob = json.dumps({
        "candidates": parts,
        "evidence_archive": ev_parts,
        "last_failed_candidate": state.get("last_failed_candidate"),
        "lanes": {lid: {"last_failed_candidate": _lane(state, lid).get("last_failed_candidate"),
                        "current_candidate": _lane(state, lid).get("current_candidate"),
                        "pending_postmortem": _lane(state, lid).get("pending_postmortem"),
                        "state": _lane(state, lid).get("state")}
                  for lid in _lane_ids(state, include_disabled=True)},
        "next_index": state.get("next_index"),
    }, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _maybe_sync_memory_outcome(state):
    """Keep research memory / autoresearch-memory fresh independent of postmortem landing.

    Under fused_evolve, apply_postmortem_output (and therefore _sync_memory_to_github)
    only runs after the fused evolve task lands, which blocks on the successor's
    implementation.  Candidate outcomes (10ep gate verdict, implemented SHA, evidence
    commit) must be reflected in CANDIDATE_HISTORY.md and on GitHub as soon as they are
    decided, not hours later.  Idempotent: sync_memory_branch is a no-op when content
    is unchanged, and SYNC_PENDING is retried with a bounded gap.
    """
    try:
        fp = _memory_sync_fingerprint(state)
        ms = state.get("memory_sync") or {}
        if fp == ms.get("fingerprint") and ms.get("status") == "SYNCED":
            return
        now = time.time()
        if now - float(ms.get("last_attempt_epoch") or 0) < 15.0:
            return
        if ms.get("status") == "SYNC_PENDING" and now < float(ms.get("next_attempt_epoch") or 0):
            return
        rec = _sync_memory_to_github(state)
        ms2 = state.setdefault("memory_sync", {})
        ms2["fingerprint"] = fp if rec.get("ok") else ms.get("fingerprint")
        ms2["last_attempt_epoch"] = now
        if rec.get("ok"):
            ms2["last_synced_utc"] = utc()
            ms2["attempts"] = 0
            ms2["next_attempt_epoch"] = 0
            ms2["last_error"] = None
        else:
            att = int(ms2.get("attempts") or 0) + 1
            ms2["attempts"] = att
            delay = min(_deferred_sync_max_backoff_seconds(), 15.0 * (2 ** min(att - 1, 6)))
            ms2["next_attempt_epoch"] = now + delay
            ms2["last_error"] = str(rec.get("error") or rec.get("status"))[:300]
        save_state(state)
        if not rec.get("ok"):
            log("memory outcome sync pending: %s" % str(rec.get("error") or rec.get("status"))[:200])
    except Exception as exc:  # noqa: BLE001
        log("memory outcome sync warning: %r" % (exc,))


def _pending_deferred_evidence(state):
    """Evidence records with a complete local commit whose remote push is pending."""
    out = []
    for cid, stages in sorted((state.get("evidence_archive") or {}).items()):
        if not isinstance(stages, dict):
            continue
        for stage, rec in sorted(stages.items()):
            if isinstance(rec, dict) and _evidence_local_ready(rec):
                out.append((cid, stage, rec))
    return out


def _retry_deferred_evidence_sync(state):
    """Push deferred evidence commits to GitHub when reachable; never blocks research.

    One fast-forward push of the local evidence branch tip covers all pending
    bundles; each pending record is byte-verified against the fetched remote
    tree before it flips to SYNCED/remote_verified.  Exponential backoff bounds
    network attempts during a GitHub outage.
    """
    pending = _pending_deferred_evidence(state)
    ds = state.setdefault("deferred_sync", {})
    ds["pending_count"] = len(pending)
    if not pending:
        if ds.get("attempts") or ds.get("next_attempt_epoch"):
            ds["attempts"] = 0
            ds["next_attempt_epoch"] = 0
            ds["last_error"] = None
        return False
    now = time.time()
    if now < float(ds.get("next_attempt_epoch") or 0):
        return False
    ds["last_attempt_epoch"] = now
    default_branch = str((C.CFG.get("evidence_policy") or {}).get("branch") or "autoresearch-evidence")
    eligible = [(i, rec) for i, (_cid, _stage, rec) in enumerate(pending)
                if (rec.get("branch") or default_branch) == default_branch]
    try:
        res = E.push_branch_tip_and_verify_bundles(
            default_branch, [rec for _i, rec in eligible], repo=ROOT)
    except Exception as exc:  # noqa: BLE001
        res = {"ok": False, "status": "SYNC_PENDING", "verified": [], "unverified": [],
               "error": repr(exc)[:400]}
    if res.get("ok"):
        verified_pos = set(res.get("verified") or [])
        now_utc = utc()
        n_ok = 0
        for pos, (i, rec) in enumerate(eligible):
            if pos not in verified_pos:
                continue
            cid, stage, _ = pending[i]
            rec2 = dict(rec)
            rec2.update({
                "ok": True, "status": "SYNCED", "remote_verified": True,
                "remote_commit": rec.get("commit"), "error": None,
                "updated_utc": now_utc, "remote_verified_utc": now_utc,
                "deferred_remote_sync_resolved_utc": now_utc,
            })
            state.setdefault("evidence_archive", {}).setdefault(cid, {})[stage] = rec2
            cand = (state.get("candidates") or {}).get(cid)
            if isinstance(cand, dict):
                ed = cand.get("evidence_deferred_remote_sync")
                if isinstance(ed, dict) and ed.get("stage") == stage:
                    cand.pop("evidence_deferred_remote_sync", None)
                    cand["evidence_deferred_resolved_utc"] = now_utc
            log_event(state, "evidence_sync", candidate_id=cid, stage=stage,
                      event_result="SYNCED", remote_commit=rec.get("commit"),
                      remote_verified=True, error=None)
            live_event("EVIDENCE_REMOTE_VERIFIED", candidate_id=cid, stage=stage,
                       evidence_commit=rec.get("commit"), outcome="REMOTE_VERIFIED",
                       details={"deferred": True, "branch": default_branch,
                                "remote_tip": res.get("remote_tip")})
            try:
                live_evidence("ARCHIVED", {"id": cid}, stage, commit=rec.get("commit"), force=True)
            except Exception:  # noqa: BLE001
                pass
            n_ok += 1
        unverified = res.get("unverified") or []
        if n_ok:
            log("deferred evidence sync verified %d bundle(s) -> %s@%s" % (
                n_ok, default_branch, str(res.get("remote_tip"))[:12]))
        ds["attempts"] = 0
        ds["pending_count"] = len(pending) - n_ok
        ds["last_error"] = (str(unverified[0].get("error"))[:300] if unverified else None)
        ds["last_success_utc"] = now_utc
        ds["next_attempt_epoch"] = (now + _deferred_sync_retry_seconds()) if unverified else 0
        if unverified:
            log("deferred evidence sync partial: %d verified, %d unverified (%s)" % (
                n_ok, len(unverified), ds["last_error"]))
        save_state(state)
        return bool(n_ok)
    attempts = int(ds.get("attempts") or 0) + 1
    ds["attempts"] = attempts
    delay = min(_deferred_sync_max_backoff_seconds(),
                _deferred_sync_retry_seconds() * (2 ** min(attempts - 1, 6)))
    ds["next_attempt_epoch"] = now + delay
    ds["last_error"] = str(res.get("error") or res.get("status") or "sync failed")[:400]
    save_state(state)
    log("deferred evidence sync pending (%d bundle(s), attempt %d, next in %ds): %s" % (
        len(pending), attempts, int(delay), ds["last_error"][:220]))
    return False


def _git_blob_text(sha, rel):
    """Read a file blob at a commit without retry sleeps (best effort, fast fail)."""
    if not sha or not rel:
        return None
    try:
        p = subprocess.run(["git", "-C", str(ROOT), "show", "%s:%s" % (sha, rel)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           timeout=15, creationflags=NO_WINDOW)
        if p.returncode != 0 or not p.stdout:
            return None
        return p.stdout.decode("utf-8", "replace")
    except Exception:
        return None


def _sha256_text(txt):
    return hashlib.sha256(txt.encode("utf-8")).hexdigest() if isinstance(txt, str) else None


def _lane_registry_snapshot(state, lane_id, version):
    ln = _lane(state, lane_id)
    cands = state.get("candidates") or {}
    cid = ln.get("current_candidate")
    cur = None
    if cid and isinstance(cands.get(cid), dict):
        c = cands[cid]
        spec_rel = "research/h6_autoresearch/research_specs/%s_research_spec.md" % cid
        card_rel = None
        for rel in (c.get("changed_files") or []):
            if isinstance(rel, str) and rel.startswith("research/h6_autoresearch/candidate_cards/") and rel.endswith(".md"):
                card_rel = rel
                break
        spec_txt = _git_blob_text(c.get("candidate_sha"), spec_rel)
        card_txt = _git_blob_text(c.get("candidate_sha"), card_rel) if card_rel else None
        ev = {}
        for stg, rec in (((state.get("evidence_archive") or {}).get(cid) or {}).items()):
            if isinstance(rec, dict):
                ev[stg] = {"remote_commit": rec.get("remote_commit"),
                           "remote_verified": rec.get("remote_verified")}
        kc = c.get("knowledge_contribution") or {}
        cur = {
            "candidate_id": cid,
            "candidate_sha": c.get("candidate_sha"),
            "parent_candidate": c.get("parent_candidate"),
            "direction": c.get("direction"),
            "research_question": c.get("hypothesis"),
            "failure_model": c.get("failure_model") or c.get("failure_context"),
            "core_math_mechanism": c.get("mechanism_design"),
            "mathematical_derivation": c.get("mathematical_derivation"),
            "key_modules": [x for x in (c.get("changed_files") or [])
                            if isinstance(x, str) and x.startswith("src/approach/")],
            "stage": c.get("stage_status"),
            "stage_status": c.get("status"),
            "research_spec_sha256": _sha256_text(spec_txt),
            "candidate_card_sha256": _sha256_text(card_txt),
            "falsified_directions": list(c.get("falsification_conditions") or []) + list(kc.get("do_not_repeat") or []),
            "evidence_refs": ev,
        }
    failed = []
    for _cid in sorted(cands):
        c = cands[_cid]
        if not isinstance(c, dict) or _lane_of_candidate(state, c) != lane_id:
            continue
        if str(c.get("status") or "").endswith("_failed"):
            failed.append({"candidate_id": _cid, "direction": c.get("direction"),
                           "failure_model": c.get("failure_context"),
                           "verdict": c.get("stage_status")})
    failed = failed[-3:]
    kc = (cands.get(cid) or {}).get("knowledge_contribution") if cid and isinstance(cands.get(cid), dict) else {}
    return {
        "lane_id": lane_id, "snapshot_version": version, "generated_utc": utc(),
        "enabled": bool(ln.get("enabled")), "state": ln.get("state"),
        "current_candidate": cur,
        "recent_failed_candidates": failed,
        "open_directions": [],
        "do_not_repeat": list((kc or {}).get("do_not_repeat") or []),
    }


def write_shared_research_registry(state):
    """Controller-only, versioned, immutable cross-lane read-only research registry.

    Workers read a fixed snapshot version (path + sha in their task _ctx);
    they never read another lane's worktree/evidence/live files.
    """
    cfg = _lanes_cfg()
    base = LIFECYCLE / "shared_research_registry"
    try:
        rel = cfg.get("registry_dir") or ""
        if rel and rel.startswith("autoresearch-lifecycle/"):
            base = ROOT / rel
    except Exception:
        pass
    base.mkdir(parents=True, exist_ok=True)
    ver_path = base / "registry_version.json"
    prev = None
    try:
        if ver_path.is_file():
            prev = json.loads(ver_path.read_text(encoding="utf-8"))
    except Exception:
        prev = None
    lanes = _lane_ids(state, include_disabled=True)
    content = {}
    for lid in lanes:
        snap = _lane_registry_snapshot(state, lid, 0)
        snap.pop("snapshot_version", None)
        snap.pop("generated_utc", None)
        content[lid] = snap
    fp_blob = json.dumps(content, sort_keys=True, ensure_ascii=False, default=str)
    fp = hashlib.sha256(fp_blob.encode("utf-8")).hexdigest()
    if isinstance(prev, dict) and prev.get("content_fingerprint") == fp:
        return {"version": prev.get("version"), "path": str(ver_path),
                "registry_dir": str(base), "sha256": prev.get("content_fingerprint"),
                "lane_snapshots": prev.get("lane_snapshots") or {}, "unchanged": True}
    version = int((prev or {}).get("version") or 0) + 1
    lane_snapshots = {}
    shas = {}
    for lid in lanes:
        snap = _lane_registry_snapshot(state, lid, version)
        data = (json.dumps(snap, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        fname = "lane_%s_%s.json" % (lid, version)
        p = base / fname
        if not p.exists():
            p.write_bytes(data)
        lane_snapshots[lid] = fname
        shas[fname] = hashlib.sha256(data).hexdigest()
    meta = {"schema_version": 1, "version": version, "generated_utc": utc(),
            "lanes": lanes, "lane_snapshots": lane_snapshots,
            "content_fingerprint": fp, "sha256": shas}
    C.write_json_atomic(ver_path, meta)
    return {"version": version, "path": str(ver_path), "registry_dir": str(base),
            "sha256": fp, "lane_snapshots": lane_snapshots, "unchanged": False}


def prepare_task_refs(task, state, lane_id="A"):
    """Replace duplicated inline memory/history with immutable snapshot refs.

    Keeps all small task-specific fields (gates, stage_summary, evidence,
    failure_context, parent_sha, direction) inline.  Workers read memory and
    the protocol from these version-pinned local paths after claiming.
    """
    extra = {"candidate_history.json": json.dumps(_compact_candidates_for_agent(state),
                                               ensure_ascii=False, indent=1)}
    try:
        ms = RM.write_memory_snapshot(LIFECYCLE, extra_files=extra, state=state)
    except Exception as exc:
        log("memory snapshot write warning (keeping inline memory fallback): %r" % exc)
        ms = None
    pm = None
    try:
        pm = RM.ensure_protocol_mirror(LIFECYCLE)
    except Exception as exc:
        log("protocol mirror warning: %r" % exc)
    if ms:
        for sub in (task.get("candidate"), task.get("postmortem")):
            if isinstance(sub, dict):
                sub.pop("memory", None)
        cd = task.get("candidate")
        if isinstance(cd, dict):
            cd.pop("history", None)
            cd["history_ref"] = ms["candidate_history_path"]
        task["memory_snapshot_id"] = ms["snapshot_id"]
        task["memory_snapshot_dir"] = ms["snapshot_dir"]
        task["memory_hashes"] = ms["memory_hashes"]
        task["memory_manifest_path"] = ms.get("manifest_path")
        cd = task.get("candidate") or {}
        bfile = RM.direction_brief_filename(cd.get("direction_id") or cd.get("direction") or "")
        task["direction_brief_path"] = str(pathlib.Path(ms["snapshot_dir"]) / "directions" / bfile)
        task["long_horizon_brief_path"] = str(pathlib.Path(ms["snapshot_dir"]) / "directions" / "LONG_HORIZON_BRIEF.md")
        live_kp = RM.memory_dir(LIFECYCLE) / "RESEARCH_KNOWLEDGE.md"
        task["research_frontier"] = RM.extract_frontier_block(
            live_kp.read_text(encoding="utf-8", errors="replace") if live_kp.is_file() else "")
        task["frontier_sha256"] = ms.get("frontier_sha256")
        task["mechanism_fingerprints_path"] = ms.get("mechanism_fingerprints_path")
        task["memory_live_path"] = str(live_kp)
        task["memory_freshness"] = {
            "snapshot_id": ms["snapshot_id"],
            "frontier_sha256": ms.get("frontier_sha256"),
            "frontier_updated_utc": ms.get("frontier_updated_utc"),
            "live_memory_path": str(live_kp),
            "stale": False,
            "note": "snapshot written at task prepare; claim-time freshness verdict is recorded on claim",
        }
    try:
        task["in_progress_research_intents"] = _in_progress_research_intents(
            state, exclude_task_id=task.get("task_id"))
    except Exception as exc:  # noqa: BLE001
        log("in-progress intents attach warning: %r" % exc)
    if pm:
        task["protocol_version"] = pm.get("version")
        task["protocol_sha256"] = pm.get("sha256")
        task["protocol_path"] = pm.get("mirror_path") or str(LIFECYCLE / "protocol" / "executor_protocol.md")
    task["worktree_isolation"] = bool((C.CFG.get("infra_policy") or {}).get("worker_worktree_isolation", True))
    try:
        reg = write_shared_research_registry(state)
        task["peer_registry"] = reg
        task["lanes_enabled"] = _lanes_cfg()["enabled"]
    except Exception as exc:
        log("shared research registry warning: %r" % exc)
    ln = _lane(state, lane_id)
    ln["worker_wakeup_requested"] = True
    ln["worker_wakeup_requested_utc"] = utc()
    return task


def _refresh_pending_contexts(state):
    """Refresh pending tasks' memory/frontier/intent refs atomically (pending only).

    Called periodically by the Controller main loop so a task created long before
    its claim still carries a fresh frontier snapshot.  Never touches claimed
    tasks, generation counters or claim/lease fields.
    """
    extra = {"candidate_history.json": json.dumps(
        _compact_candidates_for_agent(state), ensure_ascii=False, indent=1)}
    ms = RM.write_memory_snapshot(LIFECYCLE, extra_files=extra, state=state)
    live_kp = RM.memory_dir(LIFECYCLE) / "RESEARCH_KNOWLEDGE.md"
    frontier_md = RM.extract_frontier_block(
        live_kp.read_text(encoding="utf-8", errors="replace") if live_kp.is_file() else "")
    patch = {
        "memory_snapshot_id": ms["snapshot_id"],
        "memory_snapshot_dir": ms["snapshot_dir"],
        "memory_hashes": ms["memory_hashes"],
        "memory_manifest_path": ms.get("manifest_path"),
        "frontier_sha256": ms.get("frontier_sha256"),
        "mechanism_fingerprints_path": ms.get("mechanism_fingerprints_path"),
        "research_frontier": frontier_md,
        "in_progress_research_intents": _in_progress_research_intents(state),
        "memory_live_path": str(live_kp),
        "memory_freshness": {
            "snapshot_id": ms["snapshot_id"],
            "frontier_sha256": ms.get("frontier_sha256"),
            "frontier_updated_utc": ms.get("frontier_updated_utc"),
            "live_memory_path": str(live_kp),
            "stale": False,
            "note": "Controller-refreshed; claim-time freshness verdict recorded on claim",
        },
    }
    return SA.refresh_pending_task_context(LIFECYCLE, context_builder=lambda _rec: patch)


def build_candidate_task(state, cand):
    direction = direction_for(state, cand)
    lane_id = _lane_of_candidate(state, cand)
    RM.ensure_memory(LIFECYCLE, state)
    memory = RM.load_memory(LIFECYCLE)
    state_summary = {
        "controller_status": state.get("controller_state"),
        "current_candidate": _lane(state, lane_id).get("current_candidate"),
        "lane_id": lane_id,
        "policy_version": state.get("policy_version"),
        "gate_policy_version": state.get("gate_policy_version"),
        "seed_policy": {st: R.seed_policy_for_stage(st, C.CFG) for st in ("10ep", "30ep", "200ep")},
        "best_checkpoint": state.get("best_checkpoint"),
        "development_parent": state.get("development_parent"),
        "foundation_checkpoint": state.get("foundation_checkpoint"),
        "pareto_archive": (state.get("pareto_archive") or [])[-6:],
    }
    feedback = cand.get("agent_feedback") or ""
    failure_context = (cand.get("failure_context") or "").strip()
    if feedback:
        failure_context = (failure_context + " | PREVIOUS ATTEMPT REJECTED BY CONTROLLER: " + str(feedback)[:1500]).strip()
    return {
        "kind": "candidate",
        "lane_id": lane_id,
        "candidate_id": cand["id"],
        "parent_sha": cand["parent_sha"],
        "parent_candidate": cand.get("parent_candidate"),
        "direction_id": direction["id"],
        "direction_name": direction["name"],
        "suggested_direction_clue": {
            "direction_id": direction["id"],
            "direction_key": direction.get("key"),
            "direction_name": direction["name"],
            "binding": False,
            "note": "Controller least-used rotation hint only. Worker independently chooses direction, hypothesis and mechanism and may pivot to any H6-internal mechanism with evidence-backed rationale."
        },
        "research_decision_authority": "worker",
        "controller_governance_scope": "identity/hash validation, experiment scheduling, Gate, canonical metrics, evidence and deterministic archive/index only",
        "branch": cand.get("branch"),
        "worktree": str(ROOT),
        "failure_context": failure_context or None,
        "gates": _gate_summary_for_agent(),
        "state_summary": state_summary,
        "memory": memory,
        "history": _compact_candidates_for_agent(state),
    }


def _gate_summary_for_agent():
    out = {}
    for st in ("10ep", "30ep", "200ep"):
        g = C.CFG["gates"][st]
        out[st] = {
            "epochs": C.CFG["stages"][st]["epochs"],
            "seeds": list(C.CFG["stages"][st]["seeds"]),
            "protocols": list(C.CFG["stages"][st]["protocols"]),
            "rule": C.CFG["stages"][st]["rule"],
            "require_all_metrics_positive": g.get("require_all_metrics_positive"),
            "coverage_required": g.get("coverage_required") or C.CFG.get("coverage_required"),
            "coverage_scope": g.get("coverage_scope"),
        }
    return out


def _compact_candidates_for_agent(state, limit=10):
    out = []
    for cid in sorted((state.get("candidates") or {}))[-limit:]:
        c = state["candidates"][cid] or {}
        row = {"candidate_id": cid, "status": c.get("status"), "direction": c.get("direction"),
               "parent_sha": str(c.get("parent_sha") or "")[:12],
               "candidate_sha": str(c.get("candidate_sha") or "")[:12],
               "hypothesis": (c.get("hypothesis") or "")[:300],
               "failure_reason": (c.get("failure_reason") or c.get("failure_context") or "")[:500]}
        for k in ("stage10_summary", "stage30_summary", "stage200_summary"):
            s = c.get(k)
            if isinstance(s, dict):
                row[k] = {kk: s.get(kk) for kk in ("gate_pass", "gate_verdict", "score",
                                                    "search_score", "delta", "deltas",
                                                    "coverage", "vector") if kk in s}
        out.append(row)
    return out


def _in_progress_research_intents(state, exclude_task_id=None):
    """Compact read-only intents of other in-progress / unlanded research.

    Only scientific question, core hypothesis, intervened mechanism and status:
    no full logs, no other worker's worktree/evidence.  Gives concurrent
    Workers awareness of parallel intent without exposing mutable artifacts.
    """
    out = []
    try:
        for p in sorted(SA.tasks_dir(LIFECYCLE).glob("*.json")):
            if p.name.endswith(".output.json"):
                continue
            rec = SA.read_task(LIFECYCLE, p.stem)
            if not isinstance(rec, dict) or rec.get("status") not in ("pending", "claimed"):
                continue
            tid = rec.get("task_id")
            if tid and tid == exclude_task_id:
                continue
            td = rec.get("task") or {}
            c = td.get("candidate") or {}
            fp = c.get("mechanism_fingerprint") or {}
            out.append({
                "task_id": tid,
                "status": rec.get("status"),
                "candidate_ids": (td.get("variant_candidates")
                                  or ([c.get("candidate_id")] if c.get("candidate_id") else [])),
                "scientific_question": (td.get("scientific_question") or c.get("scientific_question") or "")[:160],
                "core_hypothesis": (fp.get("core_hypothesis") or c.get("scientific_hypothesis") or c.get("hypothesis") or "")[:160],
                "intervened_mechanism": (fp.get("intervened_mechanism") or c.get("mechanism_design") or "")[:160],
                "stage_summary": (td.get("stage_summary") or "")[:120],
            })
    except Exception as exc:  # noqa: BLE001
        log("in-progress intents warning: %r" % exc)
    try:
        seen = set()
        for row in out:
            for cid in row.get("candidate_ids") or []:
                seen.add(cid)
        for cid in sorted((state or {}).get("candidates") or {}):
            c = (state.get("candidates") or {}).get(cid) or {}
            if c.get("status") not in RM._ACTIVE_STATUSES or cid in seen:
                continue
            fp = c.get("mechanism_fingerprint") or {}
            out.append({
                "candidate_ids": [cid], "status": c.get("status"),
                "scientific_question": "",
                "core_hypothesis": (fp.get("core_hypothesis") or c.get("scientific_hypothesis") or c.get("hypothesis") or "")[:160],
                "intervened_mechanism": (fp.get("intervened_mechanism") or c.get("mechanism_design") or "")[:160],
                "stage_summary": "",
            })
    except Exception:
        pass
    return out[:8]


def _agent_mode():
    """Execution backend for research agents: 'session' (in-app) or 'cli'."""
    return str((C.CFG.get("native_agent") or {}).get("agent_mode") or "cli").strip().lower()


def _agent_backoff(attempt):
    cfg = C.CFG.get("agent_policy") or {}
    vals = cfg.get("backoff_seconds") or (C.CFG.get("infra_policy") or {}).get("backoff_seconds") or [60, 300, 600, 900]
    return int(vals[min(max(int(attempt) - 1, 0), len(vals) - 1)])


def _agent_max_attempts():
    return int((C.CFG.get("agent_policy") or {}).get("max_attempts_before_pause", 12))


def _pause_native_agent(state, cand, kind, message, event="AGENT_BLOCKED"):
    state["status"] = "PAUSED_AGENT_BLOCKED"
    state["pause_reason"] = "native Executor agent unavailable (%s): %s" % (kind, str(message)[:500])
    if isinstance(cand, dict):
        cand["status"] = "agent_paused"
        cand["failure_reason"] = "agent_unavailable: %s: %s" % (kind, str(message)[:400])
        cand["updated_at"] = utc()
    save_state(state)
    log_event(state, "native_agent_blocked", candidate_id=(cand or {}).get("id"),
              event_result=kind, error=str(message)[:800], reason=state["pause_reason"])
    live_event(event, candidate_id=(cand or {}).get("id"), stage="10ep", outcome=kind,
               error=str(message)[:800], details={"pause_reason": state["pause_reason"]})
    live_transition(state, "PAUSED", detail={"reason": "agent_blocked", "kind": kind})
    live_sync_candidate(cand, "10ep", error=state["pause_reason"])
    live_card(cand)
    log("NATIVE AGENT BLOCKED, controller paused: %s" % state["pause_reason"])


def adopt_existing_candidate(state, cand):
    """Adopt unfinished pre-native candidate work on an existing branch (C006).

    Preserves the scientific work, overlays the current harness, validates the
    cumulative candidate diff against the recorded scientific parent, and
    enters 10ep verification (no new Agent design call is made for work that
    already exists)."""
    cid = cand["id"]
    prepare_candidate_branch(state, cand)
    hsync = sync_harness_into_branch(state, cand)
    sha = C.git_head()
    scope_base = cand.get("scope_base_sha") or cand["parent_sha"]
    names = [x.strip() for x in C.git("diff", "--name-only", scope_base, sha).splitlines() if x.strip()]
    diff_text = C.git("diff", "--unified=0", scope_base, sha, "--", "src/approach", "fsccl74")

    def read_text(rel):
        return C.git("show", "%s:%s" % (sha, rel))

    ok, errs, info = validate_candidate_diff(
        cand, names, diff_text, read_text, out=None,
        ignore_paths=cand.get("harness_managed_files") if hsync else None)
    if not ok:
        raise CandidateInvalid("adopted existing candidate invalid: " + "; ".join(errs[:8]))
    ensure_trial_ref(sha)
    cand["candidate_sha"] = sha
    cand["scope_base_sha"] = scope_base
    cand["adopted_existing_work"] = True
    cand["candidate_card"] = info.get("card")
    cand["mechanism_evidence"] = info.get("mechanism_evidence")
    cand["agent_result"] = {
        "status": "ADOPTED_EXISTING_WORK", "candidate_commit": sha,
        "harness_sync_commit": hsync, "source_branch_commit": cand.get("resume_existing_sha"),
        "changed_files": info.get("names"), "adopted_utc": utc(),
        "note": "pre-existing unfinished candidate commit preserved; harness synced; no new agent design call",
    }
    cand["status"] = "stage10_running"
    cand["stage_status"] = "10ep_screening"
    cand["updated_at"] = utc()
    RM.ensure_memory(LIFECYCLE, state)
    save_state(state)
    write_candidate_report(cand)
    log_event(state, "existing_candidate_adopted", candidate_id=cid, code_sha=sha,
              event_result="ADOPTED_EXISTING", scope_base=scope_base,
              harness_sync_commit=hsync, files=info.get("names"))
    live_event("AGENT_SKIPPED_RESUME_EXISTING", candidate_id=cid, stage="10ep",
               code_sha=sha, outcome="ADOPTED_EXISTING",
               details={"scope_base": scope_base, "harness_sync_commit": hsync,
                        "changed_files": info.get("names"),
                        "reason": "unfinished pre-native work preserved (C006 migration)"})
    live_event("CANDIDATE_CODE_COMMITTED", candidate_id=cid, stage="10ep", code_sha=sha,
               outcome="ADOPTED_EXISTING",
               details={"changed_files": info.get("names"), "candidate_card": info.get("card")})
    live_sync_candidate(cand, "10ep")
    live_card(cand)
    log("adopted existing candidate %s at %s (harness=%s)" % (cid, sha[:12], str(hsync)[:12]))


def apply_agent_output(state, cand, out, rec, attempt, meta=None):
    """Validate + commit an Agent output and enter 10ep verification.

    Shared by CLI and session-backed backends.  Only the Controller assigns
    the candidate SHA; Agent self-reported commits are never trusted.
    """
    meta = meta or {}
    if isinstance(out, dict) and (isinstance(out.get("variants"), list)
                                  or int(meta.get("algorithm_count") or 1) >= 2):
        _cid = cand.get("agent_task_id") or meta.get("task_id")
        _trec = SA.read_task(LIFECYCLE, _cid) if _cid else None
        _task = (_trec or {}).get("task") or {"kind": "candidate", "algorithm_count": 2}
        if "algorithm_count" not in _task:
            _task = dict(_task, algorithm_count=int(meta.get("algorithm_count") or 2))
        _apply_dual_variant_bundle(state, None, cand, out, _task, attempt,
                                   rec=rec, meta=meta, task_rec=_trec)
        return
    cid = cand["id"]
    cand["agent_session_id"] = rec.get("session_id") or meta.get("session_id") or cand.get("agent_session_id")
    cand["agent_last_record"] = {
        "run_dir": rec.get("attempt_dir"), "session_id": cand.get("agent_session_id"),
        "agent_binary": rec.get("agent_binary"), "agent_version": rec.get("agent_version"),
        "elapsed_sec": rec.get("elapsed_sec"), "result_meta": rec.get("result_meta"),
        "attempt": attempt,
    }
    live_event("AGENT_OUTPUT_RECEIVED", candidate_id=cid, stage="10ep", outcome="structured_output",
               details={"attempt": attempt, "session_id": cand.get("agent_session_id"),
                        "elapsed_sec": rec.get("elapsed_sec")})
    try:
        _wt = (meta or {}).get("worktree") or rec.get("worktree")
        sha, info = commit_candidate_changes(state, cand, out, worktree=_wt,
                                               worktree_base_sha=meta.get("worktree_base_sha"))
    except CandidateInvalid as exc:
        cand["agent_feedback"] = str(exc)[:2500]
        cand["last_agent_error"] = {"kind": "CONTROLLER_VALIDATION_REJECTED",
                                    "message": str(exc)[:1200], "attempt": attempt, "utc": utc()}
        log_event(state, "agent_output_rejected", candidate_id=cid, event_result="INVALID",
                  attempt=attempt, error=str(exc)[:700])
        live_event("AGENT_OUTPUT_REJECTED", candidate_id=cid, stage="10ep",
                   outcome="INVALID", error=str(exc)[:700],
                   details={"attempt": attempt, "feedback": str(exc)[:400]})
        if attempt >= _agent_max_attempts():
            _pause_native_agent(state, cand, "AGENT_RETRY_EXHAUSTED",
                                "agent output invalid %d attempts; last=%s" % (attempt, exc))
            return
        delay = _agent_backoff(attempt)
        cand["status"] = "agent_retry"
        cand["retry_after_epoch"] = time.time() + delay
        cand["updated_at"] = utc()
        save_state(state)
        live_sync_candidate(cand, "10ep", error="agent output rejected: %s" % str(exc)[:300])
        live_card(cand)
        log("agent output rejected attempt=%d (%s); retry same candidate in %ss" % (
            attempt, str(exc)[:200], delay))
        return
    # Controller owns identity and candidate metadata
    cand["candidate_sha"] = sha
    cand["candidate_commit"] = sha
    cand["candidate_card"] = info.get("card")
    cand["mechanism_evidence"] = info.get("mechanism_evidence")
    cand["changed_files"] = info.get("names")
    cand["scientific_hypothesis"] = out.get("scientific_hypothesis")
    cand["mathematical_derivation"] = out.get("mathematical_derivation")
    cand["mechanism_design"] = out.get("mechanism_design")
    cand["predicted_effects"] = out.get("predicted_effects")
    cand["falsification_conditions"] = out.get("falsification_conditions")
    cand["implementation_summary"] = out.get("implementation_summary")
    cand["verification_plan"] = out.get("verification_plan")
    cand["research_notes"] = out.get("research_notes")
    cand["hypothesis"] = out.get("scientific_hypothesis") or cand.get("hypothesis")
    # Worker-led direction ownership: preserve Controller rotation clue separately,
    # record Worker's actual chosen direction in `direction` for history/postmortems.
    assigned_clue = cand.get("assigned_direction_clue") or cand.get("direction")
    cand["assigned_direction_clue"] = assigned_clue
    chosen = str(out.get("chosen_direction") or out.get("direction_label") or "").strip()
    if chosen:
        cand["worker_chosen_direction"] = chosen[:80]
        cand["direction"] = cand["worker_chosen_direction"]
        cand["direction_source"] = "worker_chosen"
    elif out.get("followed_assigned_clue") is False:
        cand["worker_chosen_direction"] = "worker_pivot"
        cand["direction"] = "worker_pivot"
        cand["direction_source"] = "worker_pivot_unlabeled"
    else:
        cand["direction"] = assigned_clue
        cand["direction_source"] = "worker_followed_clue"
    cand["followed_assigned_clue"] = out.get("followed_assigned_clue")
    cand["knowledge_contribution"] = out.get("knowledge_contribution")
    cand["agent_result"] = {
        "status": out.get("status"), "candidate_commit": sha,
        "changed_files": info.get("names"), "candidate_card": info.get("card"),
        "harness_sync_commit": cand.get("harness_sync_commit"),
        "agent_binary": rec.get("agent_binary"), "agent_version": rec.get("agent_version"),
        "session_id": cand.get("agent_session_id"), "attempt": attempt,
        "completed_utc": utc(),
    }
    cand["status"] = "stage10_running"
    cand["stage_status"] = "10ep_screening"
    cand["updated_at"] = utc()
    try:
        RM.append_initial_knowledge_from_candidate(LIFECYCLE, cand, out, sha=sha)
    except Exception as exc:  # noqa: BLE001
        log("initial knowledge append warning: %r" % (exc,))
    save_state(state)
    write_candidate_report(cand)
    log_event(state, "candidate_code_committed", candidate_id=cid, code_sha=sha,
              event_result="committed", attempt=attempt,
              changed_files=info.get("names"), agent_binary=rec.get("agent_binary"))
    live_event("CANDIDATE_CODE_COMMITTED", candidate_id=cid, stage="10ep", code_sha=sha,
               outcome="IMPLEMENTATION_READY",
               details={"changed_files": info.get("names"),
                        "candidate_card": info.get("card"),
                        "harness_sync_commit": cand.get("harness_sync_commit"),
                        "agent_binary": rec.get("agent_binary"),
                        "agent_version": rec.get("agent_version"),
                        "session_id": cand.get("agent_session_id")})
    live_sync_candidate(cand, "10ep")
    live_card(cand)
    log("candidate %s implemented by native agent at %s (%d files)" % (cid, sha[:12], len(info.get("names") or [])))


def poll_agent_waiting(state, cand):
    """Poll the in-app session Agent task queue and apply a submitted output."""
    cid = cand["id"]
    task_id = cand.get("agent_task_id")
    if not task_id:
        cand["status"] = "new"
        save_state(state)
        return
    trec0 = SA.read_task(LIFECYCLE, task_id)
    if isinstance(trec0, dict):
        tkind0 = str(trec0.get("kind") or (trec0.get("task") or {}).get("kind") or "candidate")
        if tkind0 == "evolve":
            # Safety net: an evolve task must ALWAYS be consumed by maybe_run_evolve
            # (fused postmortem + successor/dual landing), never apply_agent_output.
            ln0 = _lane(state, _lane_of_candidate(state, cand))
            ln0["evolve_task_id"] = task_id
            t_pm = (trec0.get("task") or {}).get("failed_candidate_id")
            if t_pm and not ln0.get("pending_postmortem"):
                ln0["pending_postmortem"] = t_pm
            cand["evolve_pending_postmortem"] = t_pm or ln0.get("pending_postmortem")
            save_state(state)
            maybe_run_evolve(state, lane_id=ln0["lane_id"])
            return
        if (_dual_enabled() and trec0.get("status") == "pending"
                and _dual_algorithm_count(trec0) < 2):
            # Unclaimed legacy single-candidate pending task: supersede cleanly and
            # re-dispatch a proper dual-candidate task via run_agent_candidate.
            if SA.supersede_task(LIFECYCLE, task_id, reason="single_contract_superseded_by_dual_policy"):
                cand.setdefault("superseded_task_ids", []).append(task_id)
                cand.pop("agent_task_id", None)
                cand["agent_attempts"] = max(0, int(cand.get("agent_attempts", 1)) - 1)
                cand["status"] = "new"
                cand["updated_at"] = utc()
                save_state(state)
                log_event(state, "agent_task_superseded_for_dual", candidate_id=cid,
                          event_result="SUPERSEDED", details={"task_id": task_id})
                return
    sub = SA.read_output(LIFECYCLE, task_id)
    if sub is None:
        status = SA.task_status(LIFECYCLE, task_id)
        if status in ("pending", "claimed"):
            if status == "claimed" and _lane(state, _lane_of_candidate(state, cand)).get("worker_wakeup_requested"):
                _lane(state, _lane_of_candidate(state, cand))["worker_wakeup_requested"] = False
                save_state(state)
            _emit_wait_once("agent:" + task_id, "AGENT_TASK_WAITING",
                            candidate_id=cid, stage="10ep", outcome="WAITING",
                            details={"task_id": task_id, "queue_status": status,
                                     "backend": "in_app_session_agent"})
            live_sync_candidate(cand, "10ep")
            # No fixed 30 s sleep: the lifecycle loop's idle poll (2-3 s)
            # paces this check so a just-submitted output is consumed fast.
            return
        # task missing/done without output: queue corruption -> retry same candidate
        cand["status"] = "agent_retry"
        cand["retry_after_epoch"] = time.time() + _agent_backoff(int(cand.get("agent_attempts", 1)))
        cand["agent_feedback"] = "session task %s ended with status %r and no output" % (task_id, status)
        cand["updated_at"] = utc()
        save_state(state)
        live_event("AGENT_TASK_INVALID", candidate_id=cid, stage="10ep", outcome="INVALID",
                   error=cand["agent_feedback"][:500], details={"task_id": task_id})
        live_sync_candidate(cand, "10ep", error=cand["agent_feedback"][:300])
        return
    out = sub.get("output") or {}
    attempt = int(cand.get("agent_attempts", 1))
    rec = {
        "attempt_dir": str(SA.tasks_dir(LIFECYCLE) / task_id),
        "session_id": sub.get("claimed_by"), "agent_binary": None,
        "agent_version": None, "elapsed_sec": None,
        "result_meta": {"task_id": task_id,
                        "adapter_kind": "in_app_session",
                        "agent_invocation_id": task_id,
                        "claim_token": sub.get("claim_token"),
                        "generation": sub.get("generation"),
                        "submitted_utc": sub.get("submitted_utc")},
    }
    cand["agent_session_id"] = sub.get("claimed_by") or cand.get("agent_session_id")
    live_event("AGENT_OUTPUT_RECEIVED", candidate_id=cid, stage="10ep", outcome="structured_output",
               details={"task_id": task_id, "attempt": attempt, "backend": "in_app_session_agent"})
    apply_agent_output(state, cand, out, rec, attempt, meta=sub)


def run_agent_candidate(state, cand):
    """Invoke the Executor-native Agent to design + implement one candidate."""
    cid = cand["id"]
    if _manual_hold_blocks_auto(state):
        _emit_wait_once("manual_hold:candidate:%s" % cid, "MANUAL_RESEARCH_HOLD",
                        candidate_id=cid, stage="10ep", outcome="WAITING",
                        details={"reason": "manual_research_hold_auto"})
        return
    if cand.get("resume_existing") and not cand.get("candidate_sha"):
        return adopt_existing_candidate(state, cand)
    try:
        snap = _harness_snapshot()
        prepare_candidate_branch(state, cand)
        sync_harness_into_branch(state, cand, snapshot=snap)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("prepare candidate branch failed: %r" % (exc,))
    attempt = int(cand.get("agent_attempts", 0)) + 1
    cand["agent_attempts"] = attempt
    cand.pop("evolve_pending_postmortem", None)
    cand["status"] = "agent_running"
    cand["stage_status"] = "agent_research"
    cand["updated_at"] = utc()
    save_state(state)
    live_transition(state, "IMPLEMENTING_CANDIDATE", detail={"agent_attempt": attempt})
    task = build_candidate_task(state, cand)
    if _agent_mode() == "session":
        # No CLI discovery in session mode: the in-app Agent is the backend.
        lane_id = _lane_of_candidate(state, cand)
        _sib_cd = _prepare_dual_sibling_for_task(state, cand, lane_id) if _dual_enabled() else None
        if _sib_cd is not None:
            _attach_dual_task_fields(task, cand, _sib_cd, "candidate")
            _sib_cd["agent_attempts"] = attempt
            task["agent_feedback"] = cand.get("agent_feedback")
        _manual_req = _manual_request_for_task(
            state, [cand["id"]] + ([_sib_cd["id"]] if _sib_cd is not None else []))
        if _manual_req is not None:
            _attach_manual_to_task(task, _manual_req)
        prepare_task_refs(task, state, lane_id=lane_id)
        _ttl = (int((C.CFG.get("dual_algorithm") or {}).get("claim_ttl_seconds", 14400))
                if _sib_cd is not None else SA.DEFAULT_CLAIM_TTL)
        sa_rec = SA.write_task(LIFECYCLE, task, kind="candidate", candidate_id=cid, attempt=attempt,
                               ttl=_ttl, lane_id=lane_id)
        if _sib_cd is not None:
            _sib_cd["agent_task_id"] = sa_rec["task_id"]
        cand["status"] = "agent_waiting"
        cand["agent_task_id"] = sa_rec["task_id"]
        cand["stage_status"] = "agent_task_queued"
        cand["updated_at"] = utc()
        save_state(state)
        if _manual_req is not None:
            _mark_manual_dispatched(state, _manual_req, sa_rec["task_id"],
                                    task.get("variant_candidates") or [cid])
        live_event("AGENT_STARTED", candidate_id=cid, stage="10ep", outcome="RUNNING",
                   details={"attempt": attempt, "adapter_kind": "in_app_session",
                            "agent_binary": None, "agent_version": None,
                            "agent_invocation_id": sa_rec["task_id"],
                            "worktree": str(ROOT), "parent_sha": cand.get("parent_sha")})
        live_event("AGENT_TASK_QUEUED", candidate_id=cid, stage="10ep", outcome="WAITING",
                   details={"task_id": sa_rec["task_id"], "attempt": attempt,
                            "adapter_kind": "in_app_session",
                            "agent_invocation_id": sa_rec["task_id"],
                            "worktree": str(ROOT), "parent_sha": cand.get("parent_sha")})
        live_sync_candidate(cand, "10ep")
        live_card(cand)
        log("candidate %s research task queued for in-app agent: %s" % (cid, sa_rec["task_id"]))
        return
    adapter_info = NA.discover_agent_command(C.CFG)
    live_event("AGENT_STARTED", candidate_id=cid, stage="10ep", outcome="RUNNING",
               details={"attempt": attempt, "adapter_kind": adapter_info.get("kind"),
                        "agent_binary": adapter_info.get("binary"),
                        "agent_version": adapter_info.get("version"),
                        "worktree": str(ROOT), "parent_sha": cand.get("parent_sha")})
    log("invoking CLI-native agent for %s attempt=%d (kind=%s binary=%s)" % (
        cid, attempt, adapter_info.get("kind"), adapter_info.get("binary")))
    adapter = NA.NativeAgent(ROOT, LIFECYCLE, cfg=C.CFG)
    try:
        out, meta, rec = adapter.invoke_candidate(
            task, attempt=attempt, session_id=cand.get("agent_session_id"),
            resume=bool(cand.get("agent_session_id")))
    except NA.NativeAgentError as exc:
        # Agent may have partially edited the working tree before failing or
        # emitting invalid output; never let those edits leak into the retry.
        C.git("reset", "--hard", "HEAD", check=False)
        C.git("clean", "-fd", check=False)
        err_record = exc.record or {}
        cand["last_agent_error"] = {"kind": exc.kind, "message": str(exc.message)[:1000],
                                    "attempt": attempt, "utc": utc(),
                                    "run_dir": err_record.get("attempt_dir")}
        cand["agent_attempts_failed"] = int(cand.get("agent_attempts_failed", 0)) + 1
        if exc.kind == NA.AGENT_OUTPUT_INVALID:
            cand["agent_feedback"] = str(exc.message)[:2500]
        log_event(state, "agent_invocation_failed", candidate_id=cid, event_result=exc.kind,
                  attempt=attempt, error=str(exc.message)[:600])
        live_event("AGENT_FAILED", candidate_id=cid, stage="10ep", outcome=exc.kind,
                   error=str(exc.message)[:600],
                   details={"attempt": attempt, "run_dir": err_record.get("attempt_dir")})
        if exc.kind == NA.AGENT_OUTPUT_INVALID:
            live_event("AGENT_OUTPUT_REJECTED", candidate_id=cid, stage="10ep",
                       outcome="INVALID", error=str(exc.message)[:700],
                       details={"attempt": attempt, "feedback": str(exc.message)[:400]})
        blocking = set((C.CFG.get("agent_policy") or {}).get("blocking_kinds") or [])
        if exc.kind in blocking:
            _pause_native_agent(state, cand, exc.kind, exc.message)
            return
        if attempt >= _agent_max_attempts():
            _pause_native_agent(state, cand, "AGENT_RETRY_EXHAUSTED",
                                "agent failed %d attempts; last=%s: %s" % (attempt, exc.kind, exc.message))
            return
        delay = _agent_backoff(attempt)
        cand["status"] = "agent_retry"
        cand["retry_after_epoch"] = time.time() + delay
        cand["updated_at"] = utc()
        save_state(state)
        live_sync_candidate(cand, "10ep", error="agent %s: %s" % (exc.kind, str(exc.message)[:300]))
        live_card(cand)
        log("agent failure %s attempt=%d; retry same candidate in %ss" % (exc.kind, attempt, delay))
        return
    apply_agent_output(state, cand, out, rec, attempt, meta=meta)


def _supervisor():
    """Lazy process-wide ExperimentSupervisor (background thread + queue only)."""
    global _SUPERVISOR
    if _SUPERVISOR is None:
        _SUPERVISOR = ES.ExperimentSupervisor(LIFECYCLE, ROOT, cfg=C.CFG, log_fn=log)
    return _SUPERVISOR


def _resource_scheduler():
    """Resource gateway (Stage 1: NullGpuScheduler; GPU UUID leases in Stage 3)."""
    return ES.NullGpuScheduler()


def _experiment_command(cand, stage, policy_hint=None, root_dir=None):
    tools_dir = (pathlib.Path(root_dir) / "tools" / "autoresearch") if root_dir else HERE
    if stage == "10ep":
        return [PY, str(tools_dir / "h6_verify.py"), "--stage", "10ep"]
    return [PY, str(tools_dir / "stage_validate.py"), "--candidate", cand["candidate_sha"],
            "--candidate-id", cand["id"], "--stage", stage,
            "--gate-policy", policy_hint or str(C.CFG.get("gate_policy_version") or "v3_strict")]


def _experiment_identity_fields(cand, stage):
    try:
        seeds = [int(x) for x in R.seed_policy_for_stage(stage, C.CFG)]
        ident, man = _expected_experiment_identity(cand["candidate_sha"], stage,
                                                    C.CFG.get("candidate_variant"), seeds)
    except Exception:
        ident, man, seeds = {}, {}, []
    fh = (ident or {}).get("file_hashes") or {}
    return {
        "code_sha": cand.get("candidate_sha"),
        "config_sha256": fh.get("stage_config"),
        "dataset_identity": fh.get("dataset_config"),
        "baseline_identity": fh.get("b0_reference"),
        "experiment_identity_hash": (ident or {}).get("identity_hash"),
        "protocols": ["P0", "P3"], "seeds": seeds,
        "epochs": int(((C.CFG.get("stages") or {}).get(stage) or {}).get("epochs") or 0),
    }


def _deactivate_experiment(state, cand, exp_rec, terminal_state=None):
    eid = (exp_rec or {}).get("experiment_id")
    if terminal_state:
        exp_rec["state"] = terminal_state
    if isinstance(cand, dict) and eid and cand.get("active_experiment_id") == eid:
        cand.pop("active_experiment_id", None)
        cand.pop("_assigned_gpu_index", None)
        cand.pop("waiting_resource_reason", None)
    lid = (exp_rec or {}).get("lane_id") or (_lane_of_candidate(state, cand) if cand else "A")
    try:
        ln = _lane(state, lid)
        ln["active_experiment_ids"] = [x for x in (ln.get("active_experiment_ids") or []) if x != eid]
    except Exception:
        pass


_EXP_TERMINAL_STATES = ("GATE_EVALUATED", "RESULT_INVALID", "CANCELLED",
                         "QUARANTINED", "TIMEOUT", "INFRA_RETRYING")


def _validation_result_identity_ok(cand, stage, res_obj):
    """Independent validation of a 30ep/200ep result artifact identity.

    Checks ok flag, candidate SHA, stage, manifest SHA and experiment identity
    hash against the current harness; never trusts an attached process exit.
    """
    if not isinstance(res_obj, dict) or not res_obj.get("ok"):
        return False
    sha = cand.get("candidate_sha")
    if res_obj.get("candidate_sha") != sha or res_obj.get("stage") != stage:
        return False
    try:
        seeds = [int(x) for x in (res_obj.get("seeds") or C.CFG["stages"][stage]["seeds"])]
        ident, man = _expected_experiment_identity(sha, stage, res_obj.get("variant"), seeds)
        if res_obj.get("manifest_sha256") != man.get("manifest_sha256"):
            return False
        if not res_obj.get("experiment_identity_hash"):
            return False
        if res_obj.get("experiment_identity_hash") != ident.get("identity_hash"):
            return False
        return True
    except Exception:
        return False


def _attached_exit_rc(cand, stage):
    """Derive rc for an attached/reconciled process whose exit code is unknown.

    rc == 0 ONLY when a complete result artifact exists and independently
    passes candidate/stage/manifest/experiment-identity validation.  Missing or
    invalid artifacts return -1 so handlers classify infra retry / invalid
    result; rc=None is never treated as success.
    """
    if stage == "10ep":
        try:
            res = stage10_gate_artifact(cand.get("candidate_sha"), verify_identity=True)
        except Exception:
            res = None
        if isinstance(res, dict) and res.get("ok"):
            return 0, "verified_10ep_artifact"
        return -1, "missing_or_invalid_10ep_artifact"
    if stage in ("30ep", "200ep"):
        res = _validation_result_artifact(cand, stage)
        if _validation_result_identity_ok(cand, stage, res):
            return 0, "verified_validation_artifact"
        return -1, "missing_or_invalid_validation_artifact"
    return -1, "unknown_stage"


def _quarantine_experiment(state, rec, reason):
    """Fail-closed quarantine: keep resource/active records, never auto-retry."""
    eid = rec.get("experiment_id")
    cid = rec.get("candidate_id")
    rec["state"] = "QUARANTINED"
    rec["quarantine_reason"] = reason
    rec["quarantined_utc"] = utc()
    rec["completion_handled"] = True
    cand = (state.get("candidates") or {}).get(cid)
    if isinstance(cand, dict):
        cand["status"] = "experiment_quarantined"
        cand["failure_reason"] = "experiment %s quarantined: %s" % (eid, reason)
        try:
            _lane_error_set(state, _lane_of_candidate(state, cand), cid,
                            rec.get("stage") or "10ep", "QUARANTINED",
                            cand["failure_reason"], evidence_ref=None)
        except Exception:
            pass
    try:
        log_event(state, "experiment_quarantined", candidate_id=cid, stage=rec.get("stage"),
                  experiment_id=eid, reason=reason, pid=rec.get("pid"))
    except Exception:
        pass
    # Deliberately keep cand["active_experiment_id"] and lane["active_experiment_ids"]
    # so resource occupancy / evidence is retained until manual adjudication.
    save_state(state)


def _load_experiment_facts():
    out = {}
    d = LIFECYCLE / "experiments"
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.handle.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        eid = rec.get("experiment_id") or p.name[:-len(".handle.json")]
        rec["experiment_id"] = eid
        out[eid] = rec
    return out


def _fact_intent_fields(fact):
    keys = ("experiment_id", "run_id", "lane_id", "candidate_id", "candidate_sha",
            "stage", "attempt", "protocols", "seeds", "epochs", "pid", "pgid",
            "process_start_epoch", "started_utc", "started_epoch", "deadline_epoch",
            "log_path", "result_path", "created_epoch", "code_sha", "config_sha256",
            "dataset_identity", "baseline_identity", "experiment_identity_hash",
            "resource_state", "lease_id", "resource_detail", "cmd", "containment")
    return {k: fact.get(k) for k in keys if k in fact}


def _gpu_capacity_gate(state, cand, stage):
    """Minimal Host Executor GPU idle/memory/disk check before experiment launch.

    When policy enabled and no capacity: candidate keeps its stage_*_running
    status (NOT failed) and gets retry_after_epoch for queued retry.
    Returns (allowed_bool, evaluation_dict_or_None).
    """
    pol = GC.merged_policy(C.CFG)
    if not pol.get("enabled"):
        return True, None
    ra = float(cand.get("retry_after_epoch") or 0)
    if ra > time.time():
        return False, {"allow_launch": False, "reason": "backoff_wait"}
    ev = GC.evaluate_capacity(state, policy=pol, disk_path=str(ROOT),
                              run_cmd=_GPU_PROBE_RUN_CMD)
    if not ev.get("allow_launch"):
        cand["waiting_resource_reason"] = ev.get("reason")
        cand["retry_after_epoch"] = time.time() + float(pol.get("retry_poll_seconds", 20))
        cand["updated_at"] = utc()
        log("%s queued for resource (%s); retry in %ss" % (
            cand.get("id"), ev.get("reason"), pol.get("retry_poll_seconds", 20)))
        save_state(state)
        return False, ev
    cand.pop("waiting_resource_reason", None)
    cand.pop("retry_after_epoch", None)
    return True, ev


def _ensure_candidate_harness_current(state, cand):
    """Rebuild a stale in-flight candidate tip with the authoritative harness.

    Upgrading critical harness pins (v3_strict -> v4_dual_channel) changes
    experiment_identity_hash; candidates whose scientific commit predates the
    upgrade would otherwise fail identity checks on every retry forever.  This
    creates a clean harness-sync commit on a dedicated branch (scientific diff
    unchanged) and updates cand["candidate_sha"] so the experiment worktree is
    clean, carries the active harness, and is re-audited under the new rules.
    Idempotent: retries reuse an existing valid harness branch instead of
    failing on "branch already exists".
    """
    import shutil as _shutil
    snap = _harness_snapshot()
    old_sha = str(cand.get("candidate_sha") or "")
    if not old_sha:
        return False
    def _tree_harness_ok(commit):
        for rel, data in sorted(snap.items()):
            blob = subprocess.run(["git", "cat-file", "blob", "%s:tools/autoresearch/%s" % (commit, rel)],
                                  cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if blob.returncode != 0 or blob.stdout != data:
                return False
        return True
    if _tree_harness_ok(old_sha):
        return False
    cid = cand["id"]
    branch = "harness/%s-%s" % (cid, old_sha[:8])
    existing = subprocess.run(["git", "rev-parse", "--verify", branch],
                              cwd=str(ROOT), capture_output=True, text=True)
    if existing.returncode == 0:
        tip = (existing.stdout or "").strip()
        sci_diff = subprocess.run(["git", "diff", "--name-only", old_sha, tip],
                                  cwd=str(ROOT), capture_output=True, text=True)
        paths = [x.strip() for x in (sci_diff.stdout or "").splitlines() if x.strip()]
        if _tree_harness_ok(tip) and all(x.startswith("tools/autoresearch/") for x in paths):
            cand["harness_rebased_from"] = cand.get("harness_rebased_from") or old_sha
            cand["candidate_sha"] = tip
            cand["branch"] = branch
            cand["harness_managed_files"] = sorted(set((cand.get("harness_managed_files") or [])
                                                       + ["tools/autoresearch/" + rel for rel in snap]))
            cand["updated_at"] = utc()
            save_state(state)
            log_event(state, "candidate_harness_rebased", candidate_id=cid, code_sha=tip,
                      event_result="REUSED_BRANCH", details={"from_sha": old_sha, "branch": branch})
            return True
        subprocess.run(["git", "branch", "-f", branch, old_sha], cwd=str(ROOT), check=True)
    rebase_wt = LIFECYCLE / "harness_rebase_wt" / cid
    rebase_wt.parent.mkdir(parents=True, exist_ok=True)
    _remove_worktree(rebase_wt)
    if rebase_wt.exists():
        _shutil.rmtree(str(rebase_wt), ignore_errors=True)
    p = subprocess.run(["git", "worktree", "add", "-B", branch, str(rebase_wt), old_sha],
                       cwd=str(ROOT), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
    if p.returncode != 0:
        raise RuntimeError("candidate harness rebase worktree failed: %s" % (
            (p.stderr or b"").decode("utf-8", "replace")[-300:]))
    try:
        for rel, data in sorted(snap.items()):
            dst = rebase_wt / "tools" / "autoresearch" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        subprocess.run(["git", "add", "--", "tools/autoresearch"], cwd=str(rebase_wt), check=True)
        st = subprocess.run(["git", "status", "--porcelain"], cwd=str(rebase_wt),
                            capture_output=True, text=True, check=True)
        if (st.stdout or "").strip():
            subprocess.run(["git", "-c", "user.name=autoresearch", "-c", "user.email=autoresearch@local",
                            "commit", "-q", "-m",
                            "chore(harness): sync authoritative harness for %s re-audit" % cid],
                           cwd=str(rebase_wt), check=True)
        new_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(rebase_wt),
                                 capture_output=True, text=True, check=True).stdout.strip()
    finally:
        _remove_worktree(rebase_wt)
    cand["harness_rebased_from"] = old_sha
    cand["candidate_sha"] = new_sha
    cand["branch"] = branch
    cand["harness_managed_files"] = sorted(set((cand.get("harness_managed_files") or [])
                                               + ["tools/autoresearch/" + rel for rel in snap]))
    cand["updated_at"] = utc()
    save_state(state)
    log_event(state, "candidate_harness_rebased", candidate_id=cid, code_sha=new_sha,
              event_result="REBASED", details={"from_sha": old_sha, "branch": branch,
                                               "controller_harness_sha": harness_commit()})
    log("rebuilt stale candidate %s harness at %s (from %s)" % (cid, new_sha[:12], old_sha[:12]))
    return True


def _start_experiment(state, cand, stage, policy_hint=None, attempt=1, gpu_info=None,
                      use_isolated_worktree=False):
    """Create a persistent Experiment Handle (launch intent) and start asynchronously.

    The intent record is committed to disk BEFORE spawning the subprocess, and
    the spawned process fact (pid + creation time) is committed right after.
    A crash between spawn and the second commit is recoverable from the
    supervisor fact file under ``experiments/<id>.handle.json``.
    """
    cid = cand["id"]
    _ensure_candidate_harness_current(state, cand)
    sha = cand["candidate_sha"]
    lane_id = _lane_of_candidate(state, cand)
    exp_id = "EXP-%s-%s-%d-%s" % (cid, stage, int(attempt), uuid.uuid4().hex[:8])
    log_path = REPORTS / (("verify_10ep_%s.log" % cid) if stage == "10ep"
                          else ("validation_%s_%s.log" % (cid, stage)))
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if stage == "10ep":
        result_path = LIFECYCLE / "verify" / sha[:12] / "result.json"
        timeout_s = int(C.CFG["stages"]["10ep"].get("job_timeout_seconds", 3600)) + 1800
    else:
        result_path = LIFECYCLE / "validation" / cid / stage / "result.json"
        timeout_s = max(24 * 3600, int(C.CFG["stages"][stage].get("job_timeout_seconds", 7200)) + 1800)
    now = time.time()
    rec = {
        "experiment_id": exp_id,
        "run_id": (state.get("controller") or {}).get("run_id"),
        "lane_id": lane_id, "candidate_id": cid, "candidate_sha": sha,
        "stage": stage, "attempt": int(attempt),
        "pid": None, "pgid": None, "process_start_epoch": None,
        "started_utc": utc(), "deadline_epoch": now + float(timeout_s),
        "log_path": str(log_path), "result_path": str(result_path),
        "state": "CREATED", "resource_state": "CREATED", "lease_id": None,
        "created_epoch": now,
    }
    rec.update(_experiment_identity_fields(cand, stage))
    iso_exp = bool(use_isolated_worktree or cand.get("sibling_group_id"))
    exp_wt = None
    if iso_exp:
        preset = cand.get("experiment_worktree")
        exp_wt = pathlib.Path(preset) if preset else (LIFECYCLE / "exp_worktrees" / str(cand["id"]))
    if exp_wt is not None:
        rec["exp_worktree"] = str(exp_wt)
    state.setdefault("experiments", {})[exp_id] = rec
    cand["active_experiment_id"] = exp_id
    ln = _lane(state, lane_id)
    ln["active_experiment_ids"] = sorted(set((ln.get("active_experiment_ids") or []) + [exp_id]))
    save_state(state)  # durable launch intent BEFORE any spawn
    try:
        grant = _resource_scheduler().request(lane_id=lane_id, candidate_id=cid, stage=stage,
                                              experiment_id=exp_id)
        rec["resource_state"] = grant.get("state") or "RESOURCE_GRANTED"
        rec["lease_id"] = grant.get("lease_id")
        rec["resource_detail"] = grant.get("detail")
    except Exception as exc:
        rec["resource_state"] = "RESOURCE_DENIED"
        rec["resource_error"] = repr(exc)[:300]
        rec["state"] = "PROCESS_LOST"
        save_state(state)
        return rec
    rec["state"] = "RESOURCE_GRANTED"
    save_state(state)
    spec_env = {}
    spec_cwd = str(ROOT)
    spec_cmd = _experiment_command(cand, stage, policy_hint)
    if iso_exp:
        import shutil as _shutil
        cand["experiment_worktree"] = str(exp_wt)
        reuse = False
        def _worktree_harness_ok(path):
            snap = _harness_snapshot()
            for rel, data in snap.items():
                dst = path / "tools" / "autoresearch" / rel
                if not dst.is_file() or dst.read_bytes() != data:
                    return False
            return True
        def _overlay_harness(path):
            changed = []
            for rel, data in sorted(_harness_snapshot().items()):
                dst = path / "tools" / "autoresearch" / rel
                if not dst.is_file() or dst.read_bytes() != data:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_bytes(data)
                    changed.append(rel)
            return changed
        if exp_wt.is_dir():
            h_proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(exp_wt),
                                    capture_output=True, text=True, timeout=30)
            if h_proc.returncode == 0 and (h_proc.stdout or "").strip() == str(cand["candidate_sha"]):
                st_proc = subprocess.run(["git", "status", "--porcelain"], cwd=str(exp_wt),
                                         capture_output=True, text=True, timeout=30)
                if st_proc.returncode == 0 and not (st_proc.stdout or "").strip():
                    reuse = _worktree_harness_ok(exp_wt)
                elif st_proc.returncode == 0:
                    # Heal non-clean residue in our dedicated experiment worktree in place
                    # (much faster than worktree removal + re-add on Windows).
                    subprocess.run(["git", "reset", "--hard", str(cand["candidate_sha"])],
                                   cwd=str(exp_wt), capture_output=True, timeout=60)
                    subprocess.run(["git", "clean", "-fd"], cwd=str(exp_wt),
                                   capture_output=True, timeout=60)
                    st2 = subprocess.run(["git", "status", "--porcelain"], cwd=str(exp_wt),
                                         capture_output=True, text=True, timeout=30)
                    reuse = bool(st2.returncode == 0 and not (st2.stdout or "").strip()
                                 and _worktree_harness_ok(exp_wt))
        if not reuse:
            exp_wt.parent.mkdir(parents=True, exist_ok=True)
            _remove_worktree(exp_wt)
            if exp_wt.exists():
                _shutil.rmtree(str(exp_wt), ignore_errors=True)
            wt_proc = subprocess.run(
                ["git", "worktree", "add", "--detach", str(exp_wt), str(cand["candidate_sha"])],
                cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=180, creationflags=NO_WINDOW)
            if wt_proc.returncode != 0 or not exp_wt.is_dir():
                rec["state"] = "PROCESS_LOST"
                rec["spawn_error"] = "isolated experiment worktree failed: %s" % (
                    (wt_proc.stderr or b"").decode("utf-8", "replace")[-300:])
                save_state(state)
                return rec
            overlaid = _overlay_harness(exp_wt)
            rec["exp_worktree_harness_overlaid"] = overlaid[:20]
            log("rebuilt isolated experiment worktree %s with authoritative harness (%d files overlaid)" % (
                exp_wt, len(overlaid)))
        rec["exp_worktree_reused"] = reuse
        rec["exp_worktree_harness_sha"] = harness_commit()
        spec_cwd = str(exp_wt)
        spec_cmd = _experiment_command(cand, stage, policy_hint, root_dir=str(exp_wt))
        spec_env["H6_AR_ROOT"] = str(exp_wt)
    if gpu_info and gpu_info.get("gpu"):
        g = gpu_info["gpu"]
        rec["assigned_gpu_index"] = g.get("index")
        rec["assigned_gpu_uuid"] = g.get("uuid")
        spec_env["CUDA_VISIBLE_DEVICES"] = str(g.get("index"))
    save_state(state)
    spec = {"experiment_id": exp_id, "cmd": spec_cmd,
            "cwd": spec_cwd, "log_path": str(log_path), "intent": dict(rec)}
    if spec_env:
        spec["env"] = spec_env
    try:
        handle = _supervisor().start(spec)
        rec["pid"] = handle.get("pid")
        rec["pgid"] = handle.get("pgid")
        rec["process_start_epoch"] = handle.get("process_start_epoch")
        rec["containment"] = handle.get("containment")
        rec["started_utc"] = handle.get("started_utc") or rec["started_utc"]
        rec["started_epoch"] = handle.get("started_epoch")
        rec["state"] = "PROCESS_STARTED"
    except Exception as exc:
        if isinstance(exc, (ES.FactWriteError, ES.ContainmentError)):
            if isinstance(exc, ES.FactWriteError):
                rec["fact_write_error"] = str(exc)[:400]
            else:
                rec["containment_error"] = str(exc)[:400]
            rec["error_phase"] = getattr(exc, "phase", None)
            if getattr(exc, "containment", None):
                rec["containment"] = exc.containment
            if getattr(exc, "pid", None):
                rec["pid"] = exc.pid
                rec["pgid"] = exc.pid
                rec["process_start_epoch"] = getattr(exc, "process_start_epoch", None)
                rec["started_utc"] = utc()
            if getattr(exc, "pid", None) and not getattr(exc, "confirmed_dead", False):
                rec["spawn_error"] = repr(exc)[:400]
                reason = ("fact_write_failed_process_unconfirmed"
                          if isinstance(exc, ES.FactWriteError)
                          else "containment_failed_process_unconfirmed")
                _quarantine_experiment(state, rec, reason)
                log("experiment %s failed with unconfirmed process pid=%s; quarantined" % (
                    exp_id, rec.get("pid")))
                return rec
            rec["state"] = "PROCESS_LOST"
            rec["spawn_error"] = repr(exc)[:400]
            log("experiment spawn/fact/containment failed %s: %r" % (exp_id, exc))
        else:
            rec["state"] = "PROCESS_LOST"
            rec["spawn_error"] = repr(exc)[:400]
            log("experiment spawn failed %s: %r" % (exp_id, exc))
    save_state(state)
    log_event(state, "experiment_started", candidate_id=cid, code_sha=sha, stage=stage,
              experiment_id=exp_id, pid=rec.get("pid"), attempt=attempt, lane_id=lane_id,
              deadline_epoch=rec.get("deadline_epoch"),
              process_start_epoch=rec.get("process_start_epoch"))
    return rec


def _candidate_active_experiment(state, cand, stage=None):
    """Scan ALL non-terminal handles for this candidate (not just pointer field)."""
    cid = (cand or {}).get("id")
    if not cid:
        return None
    for rec in (state.get("experiments") or {}).values():
        if not isinstance(rec, dict):
            continue
        if rec.get("candidate_id") != cid:
            continue
        if stage is not None and rec.get("stage") != stage:
            continue
        if rec.get("state") not in _EXP_TERMINAL_STATES and not rec.get("completion_handled"):
            return rec
    return None


def _launch_stage10_experiment(state, cand):
    """Non-blocking 10ep launch (replaces the old blocking proc.wait path)."""
    _already = _candidate_active_experiment(state, cand)
    if _already is not None:
        return _already
    cid = cand["id"]
    sha = cand["candidate_sha"]
    ok_cap, cap_ev = _gpu_capacity_gate(state, cand, "10ep")
    if not ok_cap:
        return None
    policy = evaluation_policy(cand, "10ep")
    attempt = int(cand.get("verify_attempts", 0)) + 1
    cand["verify_attempts"] = attempt
    cand["status"] = "stage10_running"
    cand["updated_at"] = utc()
    lane_id = _lane_of_candidate(state, cand)
    _set_lane_state(state, lane_id, "10EP")
    _lane_error_clear(state, lane_id)
    log("10ep verification attempt %d for %s at %s (async launch)" % (attempt, cid, sha[:12]))
    try:
        _live().start_stage_cells(cand, "10ep", reason="10ep_verification_launch")
        live_sync_candidate(cand, "10ep")
    except Exception as exc:  # noqa: BLE001
        log("live start 10ep cells warning: %r" % (exc,))
    rec = _start_experiment(state, cand, "10ep", policy_hint=policy, attempt=attempt,
                            gpu_info=cap_ev)
    live_transition(state, "RUNNING_10EP", detail={"verify_attempt": attempt})
    live_event("STAGE_STARTED", candidate_id=cid, stage="10ep", code_sha=sha, outcome="RUNNING",
               details={"seeds": R.seed_policy_for_stage("10ep", C.CFG),
                        "protocols": ["P0", "P3"],
                        "cells": [list(x) for x in SM.cells_for_stage("10ep", C.CFG)],
                        "execution": "executor-native-controller",
                        "experiment_id": rec.get("experiment_id"), "pid": rec.get("pid"),
                        "lane_id": lane_id})
    save_state(state)
    if rec.get("state") == "PROCESS_LOST":
        _finish_stage10_experiment(state, cand, rec, -1, timed_out=False)
        save_state(state)
    return rec


def _fail_candidate_runtime(state, cand, exp_rec, stage, log_text=""):
    """Fail a candidate immediately on a deterministic candidate-code crash.

    A Python exception raised from candidate training code (e.g. LinAlgError in
    src/approach/) cannot be fixed by retrying the same commit with the same
    harness/seeds.  Treat it as a candidate failure (terminal, postmortem-ready)
    rather than INFRA_RETRYING so the sibling group / lane advances and never
    burns retry budget or GPU time on a broken candidate.
    """
    cid = cand["id"]
    sha = cand.get("candidate_sha")
    snippet = str(log_text or "")[-500:].replace("\n", " ").strip()
    reason = "%s candidate runtime error (deterministic training crash): %s" % (stage, snippet[:300])
    cand["status"] = {"10ep": "stage10_failed", "30ep": "stage30_failed",
                      "200ep": "stage200_failed"}.get(stage, "stage10_failed")
    cand["stage_status"] = R.CANDIDATE_RUNTIME_ERROR
    cand["failure_reason"] = reason
    cand["failure_context"] = "%s failed %s: %s" % (cid, stage, reason)
    cand["updated_at"] = utc()
    cand["postmortem_stage"] = stage
    cand["postmortem_verdict"] = R.CANDIDATE_RUNTIME_ERROR
    cand.pop("retry_after_epoch", None)
    cand.pop("pending_evidence_stage", None)
    key = {"10ep": "stage10_summary", "30ep": "stage30_summary",
           "200ep": "stage200_summary"}.get(stage)
    if key:
        cand[key] = {"gate_verdict": R.CANDIDATE_RUNTIME_ERROR, "gate_pass": False,
                     "gate_reasons": [reason[:300]],
                     "candidate_runtime_error": True, "evidence_scope": "none_crashed"}
    lane_id = _lane_of_candidate(state, cand)
    ln = _lane(state, lane_id)
    ln["last_failed_candidate"] = cid
    ln["current_candidate"] = None
    ln["pending_postmortem"] = cid
    _set_lane_state(state, lane_id, "POSTMORTEM")
    _lane_error_set(state, lane_id, cid, stage, R.CANDIDATE_RUNTIME_ERROR, reason)
    if isinstance(exp_rec, dict):
        exp_rec["state"] = "RESULT_INVALID"
    log_event(state, "candidate_runtime_failed", candidate_id=cid, code_sha=sha,
              stage=stage, event_result=R.CANDIDATE_RUNTIME_ERROR, detail=reason[:300])
    try:
        _live().fail_stage_cells(cand, stage, "FAILED_RESULT_VALIDATION",
                                 error=reason[:300], then_retrying=False)
        live_event("CANDIDATE_ARCHIVED", candidate_id=cid, stage=stage, code_sha=sha,
                   outcome=R.CANDIDATE_RUNTIME_ERROR,
                   details={"failure_reason": reason[:300], "postmortem_pending": True})
        live_transition(state, "CREATING_NEXT_CANDIDATE")
        live_sync_candidate(cand, stage, error=reason[:300])
        live_card(cand)
    except Exception as exc:  # noqa: BLE001
        log("live runtime-failure event warning: %r" % (exc,))
    save_state(state)
    write_candidate_report(cand)
    log("candidate %s failed %s (%s; no retry)" % (cid, stage, R.CANDIDATE_RUNTIME_ERROR))


def _finish_stage10_experiment(state, cand, exp_rec, rc, timed_out=False):
    """Main-thread completion handler for a finished 10ep experiment."""
    cid = cand["id"]
    sha = cand["candidate_sha"]
    policy = evaluation_policy(cand, "10ep")
    attempt = int(cand.get("verify_attempts", 1))
    log_path = pathlib.Path(exp_rec.get("log_path") or (REPORTS / ("verify_10ep_%s.log" % cid)))
    res = stage10_gate_artifact(sha)
    if rc != 0 or res is None:
        log_text = ""
        try:
            log_text = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        except Exception:
            pass
        raw_res = None
        raw_p = LIFECYCLE / "verify" / sha[:12] / "result.json"
        if raw_p.is_file():
            try:
                raw_res = json.loads(raw_p.read_text(encoding="utf-8"))
            except Exception:
                raw_res = None
        if timed_out:
            fc = R.INFRA_RETRYING
        elif raw_res and raw_res.get("ok") and raw_res.get("head") != sha:
            fc = R.IDENTITY_INVALID
        else:
            fc = R.classify_measurement_failure(rc, raw_res, log_text)
        if fc == R.CANDIDATE_RUNTIME_ERROR:
            _fail_candidate_runtime(state, cand, exp_rec, "10ep", log_text)
            return
        cell_fail = ("FAILED_RESULT_VALIDATION"
                     if fc in (R.IDENTITY_INVALID, R.RESULT_INVALID, R.GUARD_FAILED)
                     else "FAILED_INFRA")
        cand["stage_status"] = fc
        cand["infra_retry_count"] = cand.get("infra_retry_count", 0) + 1
        cand["updated_at"] = utc()
        log_event(state, "validation_failure_classified", candidate_id=cid, code_sha=sha,
                  stage="10ep", event_result=fc, attempt=attempt,
                  detail=str(log_text)[-300:])
        live_event("VALIDATION_FAILURE_CLASSIFIED", candidate_id=cid, stage="10ep", code_sha=sha,
                   outcome=fc, error="rc=%s timed_out=%s" % (rc, timed_out),
                   details={"attempt": attempt, "log": str(log_path)})
        try:
            if (cand.get("cells") or {}).get("10ep"):
                _live().fail_stage_cells(cand, "10ep", cell_fail,
                                         error="%s: verify rc=%s" % (fc, rc), then_retrying=True)
            live_sync_candidate(cand, "10ep", error="%s verification failure %s; retry same candidate" % ("10ep", fc))
            live_card(cand)
        except Exception as exc:  # noqa: BLE001
            log("live 10ep failure cells warning: %r" % (exc,))
        delay = _agent_backoff(attempt)
        cand["status"] = "stage10_verify_retry" if attempt < _agent_max_attempts() else "stage10_paused"
        cand["retry_after_epoch"] = time.time() + delay
        if cand["status"] == "stage10_paused" and cand.get("sibling_group_id"):
            # One sibling exhausting verification retries must NOT pause/exit the whole
            # controller and kill its sibling's running experiments.  Treat it as a
            # group-level candidate failure (explicit reason) so the sibling group
            # completes and postmortems/evolves normally.
            cand["status"] = "stage10_failed"
            cand["failure_reason"] = "10ep verification retries exhausted (%d attempts): %s" % (attempt, fc)
            cand["failure_context"] = "%s failed 10ep verification after %d attempts: %s" % (cid, attempt, fc)
            cand["postmortem_stage"] = "10ep"
            cand["postmortem_verdict"] = fc
        elif cand["status"] == "stage10_paused":
            state["status"] = "PAUSED_INFRA_RETRY_EXHAUSTED"
            state["pause_reason"] = "10ep verification retries exhausted for %s (%s)" % (cid, fc)
        save_state(state)
        write_candidate_report(cand)
        log("10ep verification %s rc=%s classified %s; retry in %ss" % (cid, rc, fc, delay))
        return
    # valid artifact: check integrity via canonical gate
    gi = R.evaluate_gate("10ep", res, C.CFG, policy=policy)
    if gi.get("verdict") not in (R.STAGE_PASSED, R.ALGORITHM_GATE_FAILED):
        fc = gi.get("verdict") or R.RESULT_INVALID
        cand["stage_status"] = fc
        cand["infra_retry_count"] = cand.get("infra_retry_count", 0) + 1
        cand["updated_at"] = utc()
        log_event(state, "validation_artifact_invalid", candidate_id=cid, code_sha=sha,
                  stage="10ep", event_result=fc, reasons=gi.get("reasons"))
        live_event("VALIDATION_ARTIFACT_INVALID", candidate_id=cid, stage="10ep", code_sha=sha,
                   outcome=fc, error="; ".join(str(x) for x in (gi.get("reasons") or []))[:500],
                   details={"attempt": attempt, "classification": "RESULT_VALIDATION_FAILURE"})
        try:
            _live().fail_stage_cells(cand, "10ep", "FAILED_RESULT_VALIDATION",
                                     error="artifact invalid: %s" % fc, then_retrying=True)
            live_sync_candidate(cand, "10ep", error="10ep artifact invalid %s; retry" % fc)
            live_card(cand)
        except Exception as exc:  # noqa: BLE001
            log("live 10ep invalid artifact warning: %r" % (exc,))
        delay = _agent_backoff(attempt)
        cand["status"] = "stage10_verify_retry"
        cand["retry_after_epoch"] = time.time() + delay
        save_state(state)
        return
    # valid complete artifact: FINALIZING -> cells COMPLETED -> STAGE_FINALIZED
    live_transition(state, "FINALIZING_10EP")
    try:
        _live().complete_stage_cells(cand, "10ep", res, trial_sha=sha)
        live_sync_candidate(cand, "10ep")
    except Exception as exc:  # noqa: BLE001
        log("live complete 10ep cells warning: %r" % (exc,))
    vec = gi.get("vector") or {}
    live_event("STAGE_FINALIZED", candidate_id=cid, stage="10ep", code_sha=sha,
               outcome="metrics_computed",
               details={"vector": vec, "seeds": res.get("seeds"),
                        "search_score": res.get("search_score"),
                        "gate_verdict_precheck": gi.get("verdict"),
                        "cells": [list(x) for x in SM.cells_for_stage("10ep", C.CFG)]})
    guard_ok, guard_checks = (False, [])
    if gi.get("verdict") == R.STAGE_PASSED:
        guard_ok, guard_checks = prepromotion_guard(cand, sha, res)
        live_event("PREPROMOTION_GUARD", candidate_id=cid, stage="10ep", code_sha=sha,
                   outcome="PASS" if guard_ok else R.GUARD_FAILED,
                   error=None if guard_ok else "; ".join(str(c.get("name")) for c in guard_checks if not c.get("ok")),
                   details={"checks": ["%s:%s" % (c.get("name"), c.get("ok")) for c in guard_checks]})
        if guard_ok:
            trial = {"iteration": attempt, "trial_commit": sha, "outcome": "keep",
                     "description": "native Executor candidate implemented by structured agent",
                     "search_score": res.get("search_score"), "gate_policy": policy,
                     "gate_verdict": gi.get("verdict"), "gate_reasons": gi.get("reasons"),
                     "gate_pass": True, "vector": vec, "seeds": res.get("seeds"),
                     "prepromotion_guard": "pass"}
            cand.setdefault("trials", []).append(trial)
    else:
        cand.setdefault("trials", []).append({
            "iteration": attempt, "trial_commit": sha, "outcome": "keep_or_complete",
            "description": "native Executor candidate",
            "search_score": res.get("search_score"), "gate_policy": policy,
            "gate_verdict": gi.get("verdict"), "gate_reasons": gi.get("reasons"),
            "gate_pass": False, "vector": vec, "seeds": res.get("seeds")})
    save_state(state)
    _archive_and_complete_stage10(state, cand, res, gi, guard_ok, guard_checks)
    exp_rec["state"] = "GATE_EVALUATED"
    return exp_rec



def run_stage10_verification(state, cand):
    """Compatibility wrapper: non-blocking launch (main loop polls completion)."""
    return _launch_stage10_experiment(state, cand)


def _harvest_experiment_artifacts(state, rec):
    """Copy isolated-worktree experiment result artifacts back to main lifecycle.

    Safe only after the experiment process tree has exited (called by main thread
    on exit/reconcile); keyed by candidate sha/cid so two siblings never collide.
    """
    exp_wt = rec.get("exp_worktree")
    if not exp_wt or not pathlib.Path(exp_wt).is_dir():
        return {"harvested": False, "result_present": False}
    stage = rec.get("stage")
    sha = str(rec.get("candidate_sha") or "")
    cid = str(rec.get("candidate_id") or "")
    if stage == "10ep":
        rel = pathlib.Path("autoresearch-lifecycle") / "verify" / sha[:12]
    else:
        rel = pathlib.Path("autoresearch-lifecycle") / "validation" / cid / str(stage)
    src_dir = pathlib.Path(exp_wt) / rel
    sub_rel = pathlib.Path(*rel.parts[1:])
    dst_dir = LIFECYCLE / sub_rel
    copied = []
    for fname in ("result.json", "report.md", "manifest.json"):
        src = src_dir / fname
        if src.is_file():
            dst_dir.mkdir(parents=True, exist_ok=True)
            dst = dst_dir / fname
            tmp = dst.with_name("%s.harvest.%s.tmp" % (dst.name, uuid.uuid4().hex[:6]))
            try:
                tmp.write_bytes(src.read_bytes())
                os.replace(str(tmp), str(dst))
                copied.append(fname)
            except Exception as exc:
                log("harvest copy warning %s: %r" % (dst, exc))
    rec["artifacts_harvested_from"] = str(exp_wt)
    rec["harvested_files"] = copied
    return {"harvested": bool(copied), "result_present": "result.json" in copied}


def _cleanup_experiment_worktree(rec, remove_now=False):
    """Per-experiment completion records harvest; worktree removal only when safe."""
    exp_wt = rec.get("exp_worktree")
    if not exp_wt:
        return
    rec["exp_result_harvested_utc"] = rec.get("exp_result_harvested_utc") or utc()
    if remove_now and not rec.get("exp_worktree_cleaned_utc"):
        try:
            _remove_worktree(pathlib.Path(exp_wt))
            if not pathlib.Path(exp_wt).is_dir():
                rec["exp_worktree_cleaned_utc"] = utc()
        except Exception as exc:
            log("exp worktree cleanup warning: %r" % (exc,))


def _poll_experiments(state):
    """Drain supervisor completion events + enforce deadlines (main loop only)."""
    sup = _supervisor()
    events = list(sup.poll_events())
    now = time.time()
    exps = state.get("experiments") or {}
    for eid, rec in list(exps.items()):
        if not isinstance(rec, dict):
            continue
        if rec.get("state") in _EXP_TERMINAL_STATES or rec.get("completion_handled"):
            continue
        if rec.get("state") in ("CREATED", "RESOURCE_WAIT", "RESOURCE_GRANTED",
                                "PROCESS_STARTED", "RUNNING"):
            dl = rec.get("deadline_epoch")
            if dl and now > float(dl):
                dead = sup.cancel(eid, grace=2.0,
                                  expected_start_epoch=rec.get("process_start_epoch"),
                                  containment=rec.get("containment"))
                rec["cancel_outcome"] = (dead.to_dict() if isinstance(dead, ES.KillResult)
                                         else {"confirmed_dead": bool(dead)})
                if dead:
                    rec["timeout_confirmed_dead"] = True
                    events.append({"event": "exited", "experiment_id": eid, "rc": 124,
                                   "timed_out": True, "finished_epoch": now, "pid_gone": True})
                else:
                    rec["timeout_confirmed_dead"] = False
                    _quarantine_experiment(state, rec, "timeout_cancel_unconfirmed")
    for ev in events:
        eid = ev.get("experiment_id")
        rec = (state.get("experiments") or {}).get(eid)
        if not isinstance(rec, dict):
            continue
        if rec.get("state") in _EXP_TERMINAL_STATES or rec.get("completion_handled"):
            continue
        rec["finished_utc"] = utc()
        if ev.get("containment_unknown"):
            _quarantine_experiment(state, rec, "containment_state_unverifiable")
            continue
        if ev.get("cancelled") or rec.get("state") == "CANCELLED":
            rec["state"] = "CANCELLED"
            rec["completion_handled"] = True
            _deactivate_experiment(state, None, rec, terminal_state="CANCELLED")
            continue
        cid = rec.get("candidate_id")
        cand = (state.get("candidates") or {}).get(cid)
        stage = rec.get("stage")
        if not isinstance(cand, dict):
            rec["state"] = "RESULT_INVALID"
            rec["completion_handled"] = True
            continue
        # Harvest isolated-worktree artifacts BEFORE deriving exit status from result
        # files: attached/reconciled exits have rc=None and verify harvested result.json.
        _harvest_experiment_artifacts(state, rec)
        rc = ev.get("rc")
        if rc is None:
            if ev.get("attached"):
                rc, ver = _attached_exit_rc(cand, stage)
                rec["rc_source"] = "attached_result_identity_verification"
                rec["attached_exit_verification"] = ver
                if ev.get("pid_reused"):
                    rec["pid_reused_detected"] = True
            else:
                rc = -1
                rec["rc_source"] = "missing_rc_fail_closed"
        rec["rc"] = rc
        rec["state"] = "PROCESS_EXITED"
        rec["completion_handled"] = True
        try:
            if stage == "10ep":
                _finish_stage10_experiment(state, cand, rec, rc,
                                           timed_out=bool(ev.get("timed_out")))
                if rec.get("state") not in ("GATE_EVALUATED", "INFRA_RETRYING", "TIMEOUT"):
                    after = cand.get("status")
                    rec["state"] = ("GATE_EVALUATED"
                                    if after in ("stage30_running", "stage10_failed",
                                                 "stage10_sync_pending", "accepted")
                                    else "RESULT_INVALID")
            elif stage in ("30ep", "200ep"):
                _finish_validation_experiment(state, cand, stage, rec, rc,
                                              timed_out=bool(ev.get("timed_out")))
            else:
                rec["state"] = "QUARANTINED"
        except Exception as exc:  # noqa: BLE001
            log("experiment completion handling error %s: %r" % (eid, exc))
            rec["state"] = "RESULT_INVALID"
            cand["infra_retry_count"] = int(cand.get("infra_retry_count") or 0) + 1
            _bd = _agent_backoff(max(1, int(cand.get("verify_attempts") or 1)))
            cand["retry_after_epoch"] = time.time() + _bd
            if stage == "10ep":
                cand["status"] = "stage10_verify_retry"
            elif stage in ("30ep", "200ep"):
                cand["status"] = "stage30_running" if stage == "30ep" else "stage200_running"
            save_state(state)
        _deactivate_experiment(state, cand, rec, terminal_state=rec.get("state"))
        if rec.get("state") != "QUARANTINED":
            _cleanup_experiment_worktree(rec)
        try:
            _resource_scheduler().release(experiment_id=eid, reason="experiment_finished")
        except Exception:
            pass
        save_state(state)


def _reconcile_experiment_handles(state):
    """Startup recovery for persisted Experiment Handles + spawn fact files.

    Covers the spawn->state-commit crash window via durable launch intent
    (Handle written before spawn) and supervisor fact files
    (experiments/<id>.handle.json).  Fail-closed: an alive process whose
    identity cannot be verified is QUARANTINED, never attached/killed/restarted.
    """
    sup = _supervisor()
    facts = _load_experiment_facts()
    exps = state.setdefault("experiments", {})
    # Adopt orphan facts: process spawned but its Handle never reached state.json.
    for eid, fact in facts.items():
        if eid in exps and isinstance(exps.get(eid), dict):
            continue
        cid = fact.get("candidate_id")
        cand = (state.get("candidates") or {}).get(cid)
        if not isinstance(cand, dict):
            exps[eid] = {"experiment_id": eid, "candidate_id": cid, "stage": fact.get("stage"),
                         "state": "QUARANTINED",
                         "quarantine_reason": "orphan_fact_unknown_candidate",
                         "quarantined_utc": utc(), "pid": fact.get("pid"),
                         "process_start_epoch": fact.get("process_start_epoch"),
                         "created_epoch": fact.get("created_epoch")}
            log_event(state, "experiment_quarantined", candidate_id=cid, stage=fact.get("stage"),
                      experiment_id=eid, reason="orphan_fact_unknown_candidate")
            continue
        rec = _fact_intent_fields(fact)
        rec["experiment_id"] = eid
        if not rec.get("lane_id"):
            rec["lane_id"] = _lane_of_candidate(state, cand)
        if fact.get("state") == "SPAWNING" and not fact.get("pid"):
            rec["state"] = "CREATED"
            rec["pid"] = None
        else:
            rec["state"] = "PROCESS_STARTED"
        exps[eid] = rec
        if not cand.get("active_experiment_id"):
            cand["active_experiment_id"] = eid
        try:
            ln = _lane(state, rec["lane_id"])
            ln["active_experiment_ids"] = sorted(set((ln.get("active_experiment_ids") or []) + [eid]))
        except Exception:
            pass
        log_event(state, "experiment_orphan_adopted", candidate_id=cid, stage=rec.get("stage"),
                  experiment_id=eid, pid=rec.get("pid"))
    for eid, rec in list(exps.items()):
        if not isinstance(rec, dict):
            continue
        if rec.get("state") in _EXP_TERMINAL_STATES or rec.get("completion_handled"):
            continue
        cid = rec.get("candidate_id")
        cand = (state.get("candidates") or {}).get(cid)
        if not isinstance(cand, dict):
            rec["state"] = "QUARANTINED"
            rec["quarantine_reason"] = "candidate_missing"
            rec["quarantined_utc"] = utc()
            rec["completion_handled"] = True
            log_event(state, "experiment_quarantined", candidate_id=cid, stage=rec.get("stage"),
                      experiment_id=eid, reason="candidate_missing")
            continue
        stage = rec.get("stage")
        if stage not in ("10ep", "30ep", "200ep"):
            _quarantine_experiment(state, rec, "unknown_stage")
            continue
        fact = facts.get(eid) or {}
        pid = rec.get("pid")
        start_epoch = rec.get("process_start_epoch")
        if not pid and fact.get("pid"):
            pid = fact.get("pid")
            rec["pid"] = pid
            rec["pgid"] = rec.get("pgid") or fact.get("pgid") or pid
            rec["process_start_epoch"] = fact.get("process_start_epoch")
            rec["started_utc"] = rec.get("started_utc") or fact.get("started_utc")
            rec["started_epoch"] = rec.get("started_epoch") or fact.get("started_epoch")
            rec["state"] = "PROCESS_STARTED"
            start_epoch = rec.get("process_start_epoch")
        if not rec.get("containment") and fact.get("containment"):
            rec["containment"] = fact.get("containment")
            log_event(state, "experiment_adopted_from_fact", candidate_id=cid, stage=stage,
                      experiment_id=eid, pid=pid)
        rc = None
        if not pid and not rec.get("containment"):
            if rec.get("state") == "PROCESS_LOST":
                rc = -1
                rec["state"] = "PROCESS_EXITED"
                rec["rc"] = -1
                rec["rc_source"] = "spawn_failed_before_process"
            else:
                reason = "missing_pid_and_fact"
                if fact.get("state") == "SPAWNING":
                    reason = "spawn_state_unknown_fact_spawning"
                elif fact:
                    reason = "missing_pid_with_fact"
                _quarantine_experiment(state, rec, reason)
                continue
        dec = sup.reconcile_process_state(rec)
        if dec["action"] == "quarantine":
            _quarantine_experiment(state, rec, dec["reason"])
            continue
        if dec["action"] == "attach":
            att = sup.attach(rec)
            if att.get("ok"):
                rec["state"] = "RUNNING"
                rec["reattached_utc"] = utc()
                rec["containment"] = att.get("containment") or rec.get("containment")
                log_event(state, "experiment_reattached", candidate_id=cid, stage=stage,
                          code_sha=rec.get("candidate_sha"), experiment_id=eid, pid=pid,
                          process_start_epoch=rec.get("process_start_epoch"),
                          reason=dec.get("reason"))
            else:
                _quarantine_experiment(state, rec, "attach_failed:%s" % att.get("reason"))
            continue
        if dec.get("reason") == "pid_reused":
            rec["pid_reused_detected"] = True
            log_event(state, "experiment_pid_reused", candidate_id=cid, stage=stage,
                      experiment_id=eid, pid=pid,
                      process_start_epoch=rec.get("process_start_epoch"))
        _harvest_experiment_artifacts(state, rec)
        rc, ver = _attached_exit_rc(cand, stage)
        rec["state"] = "PROCESS_EXITED"
        rec["rc"] = rc
        rec["rc_source"] = "reconcile_result_identity_verification"
        rec["attached_exit_verification"] = ver
        if rc is None:
            rc = -1
        try:
            if stage == "10ep":
                _finish_stage10_experiment(state, cand, rec, rc, timed_out=False)
                if rec.get("state") not in ("GATE_EVALUATED", "INFRA_RETRYING", "TIMEOUT"):
                    rec["state"] = "RESULT_INVALID"
            elif stage in ("30ep", "200ep"):
                _finish_validation_experiment(state, cand, stage, rec, rc, timed_out=False)
            else:
                rec["state"] = "QUARANTINED"
        except Exception as exc:  # noqa: BLE001
            log("experiment reconcile handling error %s: %r" % (eid, exc))
            rec["state"] = "RESULT_INVALID"
        rec["completion_handled"] = True
        _deactivate_experiment(state, cand, rec, terminal_state=rec.get("state"))
        if rec.get("state") != "QUARANTINED":
            _cleanup_experiment_worktree(rec)
        log_event(state, "experiment_reconciled", candidate_id=cid, stage=stage,
                  experiment_id=eid, rc=rec.get("rc"),
                  attached_exit_verification=rec.get("attached_exit_verification"))
    save_state(state)


def _canonical_sha256(obj):
    import hashlib as _hl
    return _hl.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class EvidenceBindingError(RuntimeError):
    """Gate input does not match remotely-verified immutable evidence bytes."""


def _git_blob_bytes(repo, commit, path):
    proc = subprocess.run(["git", "show", "%s:%s" % (commit, path)], cwd=str(repo),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, creationflags=NO_WINDOW, timeout=120)
    if proc.returncode != 0:
        return None
    return proc.stdout


def _verified_evidence_gate(stage, policy, ev, cand, res_local, gi_local):
    """Evaluate Gate on the exact bytes archived in verified Evidence commit.

    Returns (res_verified, gi_verified, extra_decision_meta).  Raises
    EvidenceBindingError if remote commit bytes / manifest hash / local result
    disagree.  When running under unit-test mocks where neither commit blobs
    nor per-file hashes exist, falls back to local bundle artifact hash.
    """
    cid = cand.get("id")
    commit = ev.get("remote_commit") or ev.get("commit")
    broot = (ev.get("bundle_root") or "").rstrip("/") + "/"
    file_hashes = ev.get("files") or {}
    res_bytes = None
    manifest_bytes = None
    source_desc = None
    # 1. Authoritative: read blob from the remotely-verified commit.
    if commit:
        res_bytes = _git_blob_bytes(ROOT, commit, broot + "result.json")
        manifest_bytes = _git_blob_bytes(ROOT, commit, broot + "manifest.json")
        if res_bytes is not None:
            source_desc = "git_commit:%s" % commit
    # 2. Fallback (test mocks / local-only): local bundle verified by file manifest sha.
    if res_bytes is None:
        local_p = LIFECYCLE / "evidence" / cid / stage / "result.json"
        if local_p.is_file():
            res_bytes = local_p.read_bytes()
            source_desc = "local_evidence_bundle"
    if res_bytes is None:
        if not file_hashes and isinstance(res_local, dict):
            # Pure unit-test mock sync record (no files manifest, no commit blob):
            # evaluate Gate on supplied result and still bind all decision hashes.
            gi_v = R.evaluate_gate(stage, res_local, C.CFG, policy=policy)
            return res_local, gi_v, {
                "gate_input_source": "in_memory_sync_record", "evidence_commit_sha": commit,
                "evidence_remote_verified": bool(ev.get("remote_verified")),
                "evidence_sync_deferred": bool(ev.get("sync_deferred")),
                "evidence_local_commit_verified": bool(ev.get("local_commit_verified")),
                "evidence_result_sha256": hashlib.sha256(
                    json.dumps(res_local, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest(),
            }
        raise EvidenceBindingError("verified evidence result bytes unavailable for %s %s" % (cid, stage))
    res_v_sha = hashlib.sha256(res_bytes).hexdigest()
    expected_sha = file_hashes.get("result.json")
    if expected_sha and expected_sha != res_v_sha:
        raise EvidenceBindingError(
            "evidence result sha256 %s != verified file manifest %s (post-sync modification)" % (
                res_v_sha[:16], str(expected_sha)[:16]))
    if manifest_bytes is not None:
        try:
            m_obj = json.loads(manifest_bytes.decode("utf-8"))
            art_sha = ((m_obj.get("artifacts") or {}).get("result_sha256"))
            if art_sha and art_sha != res_v_sha:
                raise EvidenceBindingError("evidence manifest.json result_sha256 mismatch with result.json bytes")
        except EvidenceBindingError:
            raise
        except Exception as exc:
            raise EvidenceBindingError("unreadable evidence manifest.json: %r" % exc)
    try:
        res_verified = json.loads(res_bytes.decode("utf-8"))
    except Exception as exc:
        raise EvidenceBindingError("evidence result.json invalid JSON: %r" % exc)
    if _canonical_sha256(res_verified) != _canonical_sha256(res_local):
        raise EvidenceBindingError("evidence archived result differs from local Gate input result")
    gi_v = R.evaluate_gate(stage, res_verified, C.CFG, policy=policy)
    if (gi_v.get("verdict") != gi_local.get("verdict")
            or _canonical_sha256(gi_v.get("vector") or {}) != _canonical_sha256(gi_local.get("vector") or {})):
        raise EvidenceBindingError("re-evaluated Gate on verified evidence differs from pre-archive Gate")
    extra = {
        "gate_input_source": source_desc,
        "evidence_commit_sha": commit,
        "evidence_remote_verified": bool(ev.get("remote_verified")),
        "evidence_sync_deferred": bool(ev.get("sync_deferred")),
        "evidence_local_commit_verified": bool(ev.get("local_commit_verified")),
        "evidence_result_sha256": res_v_sha,
        "evidence_manifest_sha256": (hashlib.sha256(manifest_bytes).hexdigest() if manifest_bytes else None),
    }
    return res_verified, gi_v, extra


def _decision_binding_meta(res, gi, stage, policy, ev=None, extra=None):
    """Cryptographic binding of a Gate decision to immutable result identity."""
    protocols = res.get("protocols") or {}
    matrices = {}
    metrics = {}
    for proto in ("P0", "P3"):
        per = (protocols.get(proto) or {}).get("per_seed") or []
        matrices[proto] = [{"seed": ps.get("seed"), "matrix": ps.get("matrix"),
                            "b0_matrix": ps.get("b0_matrix")} for ps in per]
        metrics[proto] = [{"seed": ps.get("seed"),
                           "candidate_metrics": ps.get("candidate_metrics"),
                           "signed_deltas": ps.get("signed_deltas"),
                           "terminal_coverage_count": ps.get("terminal_coverage_count")}
                          for ps in per]
    gate_cfg = {
        "stage": stage, "policy": policy,
        "gate": (C.CFG.get("gates") or {}).get(stage),
        "coverage_required": C.CFG.get("coverage_required"),
        "protocols": C.CFG.get("protocols"),
        "seed_policy": R.seed_policy_for_stage(stage, C.CFG),
        "gate_policy_version": C.CFG.get("gate_policy_version"),
    }
    rules_p = HERE / "h6_rules.py"
    spec = R.gate_policy_spec(stage, C.CFG, policy)
    gate_cfg["gate_policy_spec_sha256"] = spec.get("spec_sha256")
    policy_hash = _canonical_sha256(gate_cfg)
    impl_sha = (C.sha256_text_normalized(rules_p) if rules_p.is_file() else None)
    vec_sha = _canonical_sha256(gi.get("vector") or {})
    res_sha = _canonical_sha256(res)
    ev_commit = ((ev or {}).get("remote_commit") or (ev or {}).get("commit"))
    gd_preimage = {
        "evidence_commit": ev_commit,
        "result_sha256": res_sha,
        "gate_policy_hash": policy_hash,
        "gate_implementation_sha256": impl_sha,
        "decision_vector_sha256": vec_sha,
    }
    out = {
        "experiment_identity_hash": res.get("experiment_identity_hash"),
        "raw_matrix_sha256": _canonical_sha256(matrices),
        "metrics_sha256": _canonical_sha256(metrics),
        "result_sha256": res_sha,
        "gate_policy_hash": policy_hash,
        "gate_policy_spec": spec,
        "gate_policy_spec_sha256": spec.get("spec_sha256"),
        "gate_implementation_sha256": impl_sha,
        "decision_vector_sha256": vec_sha,
        "evidence_commit_sha": ev_commit,
        "gate_decision_preimage": gd_preimage,
        "gate_decision_hash": _canonical_sha256(gd_preimage),
    }
    if extra:
        out.update(extra)
    return out


def _archive_and_complete_stage10(state, cand, res, gi, guard_ok, guard_checks, pre_ev=None):
    cid = cand["id"]
    sha = cand["candidate_sha"]
    stage = "10ep"
    policy = evaluation_policy(cand, "10ep")
    live_transition(state, "ARCHIVING_10EP")
    report_p = LIFECYCLE / "verify" / sha[:12] / "report.md"
    if pre_ev is not None and _evidence_usable(pre_ev):
        ev = pre_ev
    else:
        ev = sync_stage_evidence(state, cand, stage, res=res,
                                 report_path=str(report_p) if report_p.is_file() else None,
                                 meta_extra={"label": "stage_passed" if gi.get("verdict") == R.STAGE_PASSED else "stage_failed",
                                             "notes": {"gate_verdict": gi.get("verdict"),
                                                       "gate_reasons": gi.get("reasons")}})
    if not ev.get("ok"):
        if _evidence_local_ready(ev) and _github_continue_enabled() and _evidence_local_commit_check(ev):
            ev = _mark_evidence_deferred(state, cand, stage, ev)
        else:
            cand["status"] = "stage10_sync_pending"
            cand["stage_status"] = "SYNC_PENDING"
            cand["pending_evidence_stage"] = "10ep"
            cand["updated_at"] = utc()
            save_state(state)
            write_candidate_report(cand)
            try:
                live_sync_candidate(cand, stage, error=ev.get("error"))
                live_card(cand)
            except Exception:
                pass
            log("candidate %s 10ep evidence SYNC_PENDING; promotion blocked until remote verified" % cid)
            return
    if ev.get("ok"):
        try:
            live_evidence("ARCHIVED", cand, stage, commit=ev.get("remote_commit") or ev.get("commit"), force=True)
        except Exception as exc:  # noqa: BLE001
            log("live evidence archived warning: %r" % (exc,))
    try:
        res, gi, bind_extra = _verified_evidence_gate(stage, policy, ev, cand, res, gi)
    except EvidenceBindingError as exc:
        cand["status"] = "stage10_sync_pending"
        cand["stage_status"] = "EVIDENCE_BINDING_RETRY"
        cand["pending_evidence_stage"] = "10ep"
        cand["updated_at"] = utc()
        save_state(state)
        log("10ep Gate-Evidence binding failed for %s; retry before decision: %s" % (cid, exc))
        log_event(state, "gate_evidence_binding_mismatch", candidate_id=cid, stage=stage, error=str(exc)[:400])
        return
    summary = summarize_validation(res)
    summary.update({
        "gate_verdict": gi.get("verdict"), "gate_reasons": gi.get("reasons") or [],
        "gate_policy": policy, "vector": gi.get("vector") or {},
        "seeds": res.get("seeds"), "evidence_scope": res.get("evidence_scope"),
        "gate_rule": res.get("gate_rule"),
        "artifact": str(LIFECYCLE / "verify" / sha[:12] / "result.json"),
        "evidence_commit": ev.get("remote_commit") or ev.get("commit"),
    })
    summary.update(_v4_gate_fields(gi, "10ep"))
    passed = gi.get("verdict") == R.STAGE_PASSED and bool(guard_ok)
    if passed:
        consider_checkpoint(state, cand, sha, res, gi.get("vector") or {})
        cand["stage10_summary"] = summary
        try:
            _live().archive_stage_cells(cand, stage)
            dec = _live().record_decision(
                cand, stage, gi,
                summary={"delta": summary.get("delta"), "coverage": summary.get("coverage"),
                         "seeds": res.get("seeds")},
                evidence=ev,
                meta={"prepromotion_guard": "pass", "trial_sha": sha,
                      **_decision_binding_meta(res, gi, stage, policy, ev=ev, extra=bind_extra)})
        except Exception as exc:  # noqa: BLE001
            log("live 10ep decision warning: %r" % (exc,))
            dec = {}
        if not dec or not dec.get("decision_id"):
            cand["status"] = "stage10_sync_pending"
            cand["stage_status"] = "DECISION_PERSIST_RETRY"
            cand["pending_evidence_stage"] = "10ep"
            cand["updated_at"] = utc()
            save_state(state)
            log("candidate %s passed 10ep but decision was NOT persisted; promotion BLOCKED until recorded" % cid)
            return
        cand["status"] = "stage30_running"
        cand["stage_status"] = "30ep_confirmation"
        cand["updated_at"] = utc()
        _set_lane_state(state, _lane_of_candidate(state, cand), "30EP")
        _lane_error_clear(state, _lane_of_candidate(state, cand))
        save_state(state)
        write_candidate_report(cand)
        log_event(state, "candidate_promoted", candidate_id=cid, code_sha=sha, stage=stage,
                  event_result="STAGE_PASSED", vector=gi.get("vector", {}),
                  evidence_commit=ev.get("remote_commit") or ev.get("commit"))
        live_transition(state, "RUNNING_30EP")
        live_event("CANDIDATE_PROMOTED", candidate_id=cid, stage=stage, code_sha=sha,
                   evidence_commit=ev.get("remote_commit") or ev.get("commit"), outcome=R.STAGE_PASSED,
                   details={"next_stage": "30ep", "next_seeds": R.seed_policy_for_stage("30ep", C.CFG),
                            "vector": gi.get("vector", {}),
                            "decision_id": (dec or {}).get("decision_id")})
        live_sync_candidate(cand, "30ep")
        live_card(cand)
        log("candidate %s passed native 10ep screening -> stage30" % cid)
        return
    # failure: either real algorithm gate failure or compliance guard failure
    verdict_used = R.GUARD_FAILED if gi.get("verdict") == R.STAGE_PASSED else gi.get("verdict")
    reasons = ([c.get("name") for c in guard_checks if not c.get("ok")] if verdict_used == R.GUARD_FAILED
               else list(gi.get("reasons") or []))
    fail_gi = {"verdict": verdict_used, "reasons": reasons,
               "vector": gi.get("vector") or {},
               "metrics_positive": gi.get("metrics_positive")}
    summary["gate_verdict"] = verdict_used
    summary["gate_pass"] = False
    summary["gate_reasons"] = reasons
    if verdict_used == R.GUARD_FAILED:
        summary["guard_checks"] = guard_checks
    cand["stage10_summary"] = summary
    try:
        _live().archive_stage_cells(cand, stage)
        _live().record_decision(cand, stage, fail_gi,
                                summary={"delta": summary.get("delta"),
                                         "coverage": summary.get("coverage"),
                                         "seeds": res.get("seeds")},
                                evidence=ev,
                                meta={"guard_failed": verdict_used == R.GUARD_FAILED,
                                      "note": "candidate archived after verified evidence",
                                      **_decision_binding_meta(res, fail_gi, stage, policy, ev=ev, extra=bind_extra)})
    except Exception as exc:  # noqa: BLE001
        log("live 10ep failure decision warning: %r" % (exc,))
    cand["status"] = "stage10_failed"
    cand["stage_status"] = verdict_used
    cand["failure_reason"] = (
        "10ep compliance guard failed: %s" % ", ".join(str(x) for x in reasons)
        if verdict_used == R.GUARD_FAILED else
        "10ep screening gate failed: %s" % "; ".join(str(x) for x in reasons[:5]))
    cand["failure_context"] = "%s failed 10ep: %s" % (cid, cand["failure_reason"])
    cand["updated_at"] = utc()
    _ln = _lane(state, _lane_of_candidate(state, cand))
    _ln["last_failed_candidate"] = cid
    _ln["current_candidate"] = None
    _ln["pending_postmortem"] = cid
    _set_lane_state(state, _lane_of_candidate(state, cand), "POSTMORTEM")
    _lane_error_set(state, _lane_of_candidate(state, cand), cid, stage, verdict_used,
                    cand["failure_reason"], evidence_ref=ev.get("remote_commit") or ev.get("commit"))
    cand["postmortem_stage"] = "10ep"
    cand["postmortem_verdict"] = verdict_used
    save_state(state)
    write_candidate_report(cand)
    log_event(state, "candidate_algorithm_failed", candidate_id=cid, code_sha=sha, stage=stage,
              event_result=verdict_used, reasons=reasons[:8])
    live_transition(state, "CREATING_NEXT_CANDIDATE")
    live_event("CANDIDATE_ARCHIVED", candidate_id=cid, stage=stage, code_sha=sha,
               evidence_commit=ev.get("remote_commit") or ev.get("commit"), outcome=verdict_used,
               details={"failure_reason": cand["failure_reason"], "reasons": reasons[:8],
                        "postmortem_pending": True,
                        "evidence_sync_deferred": bool(ev.get("sync_deferred"))})
    live_sync_candidate(cand, stage, error=cand["failure_reason"])
    live_card(cand)
    log("candidate %s failed 10ep (%s)" % (cid, verdict_used))


def resume_stage10_sync_pending(state, cand):
    """Retry evidence sync for a completed 10ep result, then finish ordering."""
    cid = cand["id"]
    sha = cand["candidate_sha"]
    res = stage10_gate_artifact(sha) if sha else None
    if res is None:
        cand["status"] = "stage10_running"
        cand["stage_status"] = "10ep_screening"
        save_state(state)
        return
    policy = evaluation_policy(cand, "10ep")
    gi = R.evaluate_gate("10ep", res, C.CFG, policy=policy)
    if gi.get("verdict") not in (R.STAGE_PASSED, R.ALGORITHM_GATE_FAILED):
        cand["status"] = "stage10_running"
        save_state(state)
        return
    guard_ok, guard_checks = (True, [])
    if gi.get("verdict") == R.STAGE_PASSED:
        guard_ok, guard_checks = prepromotion_guard(cand, sha, res)
    report_p = LIFECYCLE / "verify" / sha[:12] / "report.md"
    prev = (((state.get("evidence_archive") or {}).get(cid) or {}).get("10ep"))
    if (isinstance(prev, dict) and _evidence_local_ready(prev)
            and _github_continue_enabled() and _evidence_local_commit_check(prev)):
        # Reuse the already locally-committed bundle instead of minting a new
        # evidence commit on every retry; push that exact commit if GitHub is
        # reachable, otherwise continue on the local immutable evidence bytes.
        try:
            ev = E.retry_stage_bundle_sync(prev, repo=ROOT)
        except Exception as exc:  # noqa: BLE001
            ev = dict(prev)
            ev.update({"ok": False, "status": "SYNC_PENDING", "error": str(exc)[:400]})
        if not ev.get("ok"):
            ev["sync_deferred"] = True
            ev["local_commit_verified"] = True
            ev.setdefault("deferred_since_utc", prev.get("deferred_since_utc") or utc())
        state.setdefault("evidence_archive", {}).setdefault(cid, {})["10ep"] = ev
    else:
        ev = sync_stage_evidence(state, cand, "10ep", res=res,
                                 report_path=str(report_p) if report_p.is_file() else None,
                                 meta_extra={"label": "stage_passed" if gi.get("verdict") == R.STAGE_PASSED else "stage_failed",
                                             "notes": {"gate_verdict": gi.get("verdict"),
                                                       "gate_reasons": gi.get("reasons")}})
    if not ev.get("ok"):
        if _evidence_local_ready(ev) and _github_continue_enabled() and _evidence_local_commit_check(ev):
            pass  # _archive_and_complete_stage10 marks deferred and continues on local evidence
        else:
            save_state(state)
            log("candidate %s 10ep evidence SYNC_PENDING; retry later" % cid)
            if cand.get("sibling_group_id"):
                cand["retry_after_epoch"] = time.time() + _evidence_retry_sleep()
                save_state(state)
            else:
                time.sleep(_evidence_retry_sleep())
            return
    cand.pop("pending_evidence_stage", None)
    cand.pop("retry_after_epoch", None)
    _archive_and_complete_stage10(state, cand, res, gi, guard_ok, guard_checks, pre_ev=ev)


# --------------------------------------------------------------------------
# Persistent research memory postmortem (Agent extracts lessons after failure)
# --------------------------------------------------------------------------
def build_postmortem_task(state, cand):
    stage = cand.get("postmortem_stage") or "200ep"
    verdict = cand.get("postmortem_verdict") or cand.get("stage_status") or R.ALGORITHM_GATE_FAILED
    key = {"10ep": "stage10_summary", "30ep": "stage30_summary", "200ep": "stage200_summary"}.get(stage)
    summary = cand.get(key) or {}
    ev = (((state.get("evidence_archive") or {}).get(cand["id"]) or {}).get(stage) or {})
    memory = RM.load_memory(LIFECYCLE)
    return {
        "kind": "postmortem",
        "lane_id": _lane_of_candidate(state, cand),
        "candidate_id": cand["id"],
        "stage": stage,
        "verdict": verdict,
        "candidate_sha": cand.get("candidate_sha"),
        "parent_sha": cand.get("parent_sha"),
        "direction": cand.get("direction"),
        "hypothesis": cand.get("hypothesis"),
        "failure_context": cand.get("failure_context") or cand.get("failure_reason"),
        "sibling_failure_summary": cand.get("sibling_failure_summary"),
        "failure_observation_source": "controller_gate_metrics_only (not a scientific Failure Model explanation; derive Failure Model yourself)",
        "research_decision_authority": "worker",
        "stage_summary": summary,
        "evidence": {
            "branch": ev.get("branch"), "bundle_root": ev.get("bundle_root"),
            "commit": ev.get("remote_commit") or ev.get("commit"),
            "remote_verified": ev.get("remote_verified"),
            "file_count": ev.get("file_count"),
            "files": ev.get("files") or {},
        },
        "memory": memory,
    }


def apply_postmortem_output(state, cand, out, task, attempt, rec=None):
    """Append validated Agent postmortem knowledge and publish memory."""
    stage = task["stage"]
    cid = cand["id"]
    rec = rec or {}
    cand["postmortem_session_id"] = rec.get("session_id")
    cand["postmortem"] = out
    cand["postmortem_done"] = True
    cand["postmortem_completed_utc"] = utc()
    cand["knowledge_gained"] = {
        "lessons": out.get("lessons"), "validated_facts": out.get("validated_facts"),
        "falsified_hypotheses": out.get("falsified_hypotheses"),
        "unresolved_questions": out.get("unresolved_questions"),
        "recommended_next_directions": out.get("recommended_next_directions"),
        "do_not_repeat": out.get("do_not_repeat"),
    }
    try:
        app = RM.append_knowledge_increment(LIFECYCLE, cand, stage, task["verdict"], out,
                                            sha=cand.get("candidate_sha"))
        RM.append_initial_knowledge_from_candidate(LIFECYCLE, cand, {"knowledge_contribution": {
            "validated_facts": out.get("validated_facts"),
            "new_hypotheses": out.get("recommended_next_directions"),
            "unresolved_questions": out.get("unresolved_questions"),
            "do_not_repeat": out.get("do_not_repeat")}}, sha=cand.get("candidate_sha"))
        RM.refresh_history(LIFECYCLE, state)
    except Exception as exc:  # noqa: BLE001
        log("knowledge append warning: %r" % (exc,))
        app = {"appended": False, "error": repr(exc)}
    lane_id = _lane_of_candidate(state, cand)
    ln = _lane(state, lane_id)
    ln["pending_postmortem"] = None
    ln["postmortem_retry_after"] = None
    if not ln.get("current_candidate"):
        _set_lane_state(state, lane_id, "NEXT_CANDIDATE")
    save_state(state)
    mem = _sync_memory_to_github(state)
    write_candidate_report(cand)
    log_event(state, "postmortem_recorded", candidate_id=cid, stage=stage,
              event_result="KNOWLEDGE_APPENDED", attempt=attempt,
              knowledge_appended=bool(app.get("appended")),
              memory_sync=mem.get("status"))
    live_event("POSTMORTEM_RECORDED", candidate_id=cid, stage=stage,
               outcome="KNOWLEDGE_APPENDED",
               details={"attempt": attempt, "knowledge_appended": bool(app.get("appended")),
                        "lessons": out.get("lessons") or [],
                        "memory_sync": mem.get("status"),
                        "memory_commit": mem.get("commit")})
    live_sync_candidate(cand, stage)
    live_card(cand)
    log("postmortem recorded for %s; knowledge appended=%s memory_sync=%s" % (
        cid, app.get("appended"), mem.get("status")))
    return True


def maybe_run_postmortem(state, lane_id="A"):
    """Run the Agent postmortem for the last failed candidate; returns True if done."""
    ln = _lane(state, lane_id)
    cid = ln.get("pending_postmortem")
    if not cid:
        return True
    cand = (state.get("candidates") or {}).get(cid)
    if not isinstance(cand, dict):
        ln["pending_postmortem"] = None
        save_state(state)
        return True
    if cand.get("postmortem_done"):
        ln["pending_postmortem"] = None
        save_state(state)
        return True
    pm_task_id = ln.get("postmortem_task_id")
    if pm_task_id:
        sub = SA.read_output(LIFECYCLE, pm_task_id)
        if sub is None:
            _emit_wait_once("postmortem:" + pm_task_id, "POSTMORTEM_TASK_WAITING",
                            candidate_id=cid, stage=cand.get("postmortem_stage"),
                            outcome="WAITING", details={"task_id": pm_task_id,
                                                        "queue_status": SA.task_status(LIFECYCLE, pm_task_id),
                                                        "lane_id": lane_id})
            return False
        ln["postmortem_task_id"] = None
        pm_attempt = int(cand.get("postmortem_attempts", 1))
        apply_postmortem_output(state, cand, sub.get("output") or {}, build_postmortem_task(state, cand), pm_attempt)
        return True
    ra = float(ln.get("postmortem_retry_after") or 0)
    if ra > time.time():
        if not _sleep_interruptible(min(10.0, ra - time.time())):
            return False
        return False
    RM.ensure_memory(LIFECYCLE, state)
    attempt = int(cand.get("postmortem_attempts", 0)) + 1
    cand["postmortem_attempts"] = attempt
    save_state(state)
    task = build_postmortem_task(state, cand)
    stage = task["stage"]
    live_event("POSTMORTEM_STARTED", candidate_id=cid, stage=stage, outcome="RUNNING",
               details={"attempt": attempt, "verdict": task["verdict"], "lane_id": lane_id})
    log("running native agent postmortem for %s (%s %s) attempt=%d" % (cid, stage, task["verdict"], attempt))
    if _agent_mode() == "session":
        prepare_task_refs(task, state, lane_id=lane_id)
        sa_rec = SA.write_task(LIFECYCLE, task, kind="postmortem", candidate_id=cid, attempt=attempt, lane_id=lane_id)
        ln["postmortem_task_id"] = sa_rec["task_id"]
        cand["postmortem_status"] = "waiting"
        save_state(state)
        live_event("POSTMORTEM_TASK_QUEUED", candidate_id=cid, stage=stage, outcome="WAITING",
                   details={"task_id": sa_rec["task_id"], "attempt": attempt,
                            "adapter_kind": "in_app_session",
                            "agent_invocation_id": sa_rec["task_id"], "lane_id": lane_id})
        return False
    adapter = NA.NativeAgent(ROOT, LIFECYCLE, cfg=C.CFG)
    try:
        out, meta, rec = adapter.invoke_postmortem(
            task, attempt=attempt, session_id=cand.get("postmortem_session_id"),
            resume=bool(cand.get("postmortem_session_id")))
    except NA.NativeAgentError as exc:
        cand["last_postmortem_error"] = {"kind": exc.kind, "message": str(exc.message)[:800],
                                         "attempt": attempt, "utc": utc()}
        log_event(state, "postmortem_failed", candidate_id=cid, stage=stage,
                  event_result=exc.kind, attempt=attempt, error=str(exc.message)[:500])
        live_event("POSTMORTEM_FAILED", candidate_id=cid, stage=stage, outcome=exc.kind,
                   error=str(exc.message)[:500], details={"attempt": attempt})
        blocking = set((C.CFG.get("agent_policy") or {}).get("blocking_kinds") or [])
        if exc.kind in blocking or attempt >= _agent_max_attempts():
            _pause_native_agent(state, cand, exc.kind if exc.kind in blocking else "POSTMORTEM_RETRY_EXHAUSTED",
                                exc.message, event="POSTMORTEM_BLOCKED")
            return False
        delay = _agent_backoff(attempt)
        ln["postmortem_retry_after"] = time.time() + delay
        save_state(state)
        log("postmortem failed (%s) attempt=%d; retry in %ss" % (exc.kind, attempt, delay))
        return False
    apply_postmortem_output(state, cand, out, task, attempt)
    return True


# --------------------------------------------------------------------------
# Fused evolve task: postmortem landing + next-candidate design in ONE task
# --------------------------------------------------------------------------
# The single scheduled `H6 Autoresearch — in-app Agent task worker` automation
# claims one `evolve` task and submits ONE structured output containing both
# halves.  Failure analysis and successor implementation are never dispatched
# as two separate queue tasks or two separate scheduled automations.
_EVOLVE_POSTMORTEM_KEYS = (
    "analysis_summary", "validated_facts", "falsified_hypotheses",
    "active_but_ineffective_mechanisms", "short_vs_long_horizon",
    "protocol_differences", "lessons", "unresolved_questions",
    "recommended_next_directions", "do_not_repeat",
)
_EVOLVE_CANDIDATE_KEYS = (
    "candidate_id", "status", "scientific_hypothesis", "mathematical_derivation",
    "mechanism_design", "predicted_effects", "falsification_conditions",
    "implementation_summary", "changed_files", "verification_plan",
    "knowledge_contribution", "research_notes",
)


def _fused_evolve_enabled():
    return _agent_mode() == "session" and bool((C.CFG.get("native_agent") or {}).get("fused_evolve", False))


def _dual_enabled():
    return bool((C.CFG.get("dual_algorithm") or {}).get("enabled", False))


def _dual_algorithm_count(task_or_rec):
    try:
        t = task_or_rec or {}
        if isinstance(t.get("task"), dict) and "algorithm_count" in t["task"]:
            return int(t.get("algorithm_count") or t["task"].get("algorithm_count") or 1)
        return int(t.get("algorithm_count") or 1)
    except Exception:
        return 1


def _new_sibling_candidate_record(state, anchor_cand, lane_id):
    """Pre-allocate a second candidate ID sharing the anchor's parent (sibling)."""
    import copy as _copy
    cid = "C%03d" % int(state["next_index"])
    state["next_index"] = int(state["next_index"]) + 1
    sib = {
        "id": cid, "lane_id": lane_id,
        "parent_sha": anchor_cand["parent_sha"],
        "parent_candidate": anchor_cand.get("parent_candidate"),
        "gate_policy": anchor_cand.get("gate_policy"),
        "direction": anchor_cand.get("direction"),
        "assigned_direction_clue": anchor_cand.get("assigned_direction_clue"),
        "hypothesis": anchor_cand.get("hypothesis"),
        "status": "agent_waiting", "stage_status": "agent_task_queued",
        "branch": "ar/%s-10ep" % cid,
        "controller_run_id": (state.get("controller") or {}).get("run_id"),
        "trials_seen": [], "trials": [], "launch_attempts": 0, "infra_retry_count": 0,
        "failure_context": anchor_cand.get("failure_context") or "",
        "lineage": _copy.deepcopy(anchor_cand.get("lineage") or {}),
    }
    anchor_cand["sibling_candidate_id"] = cid
    anchor_cand["sibling_role"] = "A"
    sib["sibling_candidate_id"] = anchor_cand["id"]
    sib["sibling_role"] = "B"
    state.setdefault("candidates", {})[cid] = sib
    return sib


def _prepare_dual_sibling_for_task(state, anchor_cand, lane_id):
    sid = anchor_cand.get("sibling_candidate_id")
    sib = (state.get("candidates") or {}).get(sid) if sid else None
    if sib is None or sib.get("candidate_sha"):
        sib = _new_sibling_candidate_record(state, anchor_cand, lane_id)
    sib["status"] = "agent_waiting"
    sib["stage_status"] = "agent_task_queued"
    sib["parent_sha"] = anchor_cand["parent_sha"]
    sib["parent_candidate"] = anchor_cand.get("parent_candidate")
    sib["branch"] = "ar/%s-10ep" % sib["id"]
    anchor_cand["sibling_candidate_id"] = sib["id"]
    anchor_cand["sibling_role"] = "A"
    sib["sibling_candidate_id"] = anchor_cand["id"]
    sib["sibling_role"] = "B"
    return sib


def _attach_dual_task_fields(task, anchor_cand, sib_cand, kind):
    task["algorithm_count"] = 2
    task["variant_candidates"] = [anchor_cand["id"], sib_cand["id"]]
    task["worktree_isolation"] = True
    base_ref = anchor_cand.get("harness_sync_commit") or anchor_cand.get("parent_sha")
    task["worktree_base_ref"] = base_ref
    task["variant_worktree_contract"] = {
        "source": "claim result JSON fields variant_worktrees and variant_candidates (also mirrored into task.variant_worktrees after claim)",
        "variant_worktrees_indices": [0, 1],
        "mapping": {
            "0": {"variant_key": "A", "candidate_id": anchor_cand["id"], "worktree_index": 0},
            "1": {"variant_key": "B", "candidate_id": sib_cand["id"], "worktree_index": 1},
        },
        "base_sha_field": "worktree_base_sha (both worktrees are created detached at the exact same commit worktree_base_ref=%s)" % base_ref,
        "lease_model": "Both variants share ONE task_id, ONE claim_token and ONE generation; never claim twice. Renew the single lease periodically (every ~20 min via session_agent renew).",
        "isolation_rule": "Candidate A edits ONLY variant_worktrees[0]; Candidate B edits ONLY variant_worktrees[1]. Main repository checkout is never edited by Worker.",
    }
    task["variant_candidates_meta"] = [
        {"variant_index": 0, "variant_key": "A", "candidate_id": anchor_cand["id"],
         "branch": anchor_cand.get("branch")},
        {"variant_index": 1, "variant_key": "B", "candidate_id": sib_cand["id"],
         "branch": sib_cand.get("branch")},
    ]
    task["output_schema"] = {
        "mode": "dual_variant_bundle",
        "algorithm_count": 2,
        "rule": ("Return ONE JSON object for ONE submit (never submit twice): "
                 + ("shared postmortem fields at top level + " if kind == "evolve" else "")
                 + "\"variants\": [variantA_out, variantB_out]. Each variant object has all "
                 "candidate fields and its pre-assigned candidate_id from variant_candidates. "
                 "Variant A code edits ONLY variant_worktrees[0] (from claim result), variant B "
                 "edits ONLY variant_worktrees[1]; two candidate cards (one per worktree). "
                 "Run preflight with --variant-index 0 and --variant-index 1 (or one aggregate "
                 "preflight without --variant-index), then ONE bundle submit."),
        "postmortem_fields": list(_EVOLVE_POSTMORTEM_KEYS) if kind == "evolve" else [],
        "candidate_fields": list(_EVOLVE_CANDIDATE_KEYS),
        "variant_candidates": [anchor_cand["id"], sib_cand["id"]],
        "isolation_contract": {
            "two_worktrees_from_claim_field": "variant_worktrees",
            "variant_0_worktree": "variant_worktrees[0]",
            "variant_1_worktree": "variant_worktrees[1]",
            "both_at_same_base_commit": True,
            "base_commit_from_claim_field": "worktree_base_sha",
        },
        "per_variant_contract": [
            {
                "variant_index": 0, "variant_key": "A", "candidate_id": anchor_cand["id"],
                "worktree": "variant_worktrees[0] from claim result",
                "required_code_change": "Modify or add algorithm files under src/approach/ inside variant_worktrees[0] (diff vs worktree_base_sha must include src/approach/).",
                "candidate_card": "Write research/h6_autoresearch/candidate_cards/%s-impl.md inside variant_worktrees[0] containing a valid <!-- H6_MECHANISM_EVIDENCE {\"hypothesis\": ..., \"falsifier\": ..., \"activation_counts\": [...]} --> block." % anchor_cand["id"],
                "research_files_dir": "research/h6_autoresearch/variants/%s/ (research_spec.md, research_pseudocode.md, research_evidence.md, scientific_fields.json)" % anchor_cand["id"],
            },
            {
                "variant_index": 1, "variant_key": "B", "candidate_id": sib_cand["id"],
                "worktree": "variant_worktrees[1] from claim result",
                "required_code_change": "Modify or add algorithm files under src/approach/ inside variant_worktrees[1] (independent mechanism; distinct from variant A; diff vs worktree_base_sha must include src/approach/).",
                "candidate_card": "Write research/h6_autoresearch/candidate_cards/%s-impl.md inside variant_worktrees[1] containing a valid <!-- H6_MECHANISM_EVIDENCE {\"hypothesis\": ..., \"falsifier\": ..., \"activation_counts\": [...]} --> block." % sib_cand["id"],
                "research_files_dir": "research/h6_autoresearch/variants/%s/ (research_spec.md, research_pseudocode.md, research_evidence.md, scientific_fields.json)" % sib_cand["id"],
            },
        ],
        "bundle_shape": (
            ("Top-level shared postmortem fields (postmortem_fields list) + " if kind == "evolve" else "")
            + "variants: [variantA_out, variantB_out]. Each variants[i] is an object with candidate_id='%s'/'%s' "
              "(matching variant_candidates[i]), status='IMPLEMENTATION_READY', all 12 candidate_fields, and "
              "knowledge_contribution dict with list values validated_facts/new_hypotheses/unresolved_questions/do_not_repeat. "
              "The two scientific_hypothesis strings must be different."
        ) % (anchor_cand["id"], sib_cand["id"]),
        "submit_calls": 1,
        "task_done_transitions": 1,
        "preflight_variant_indices": [0, 1],
        "preflight_usage": "session_agent.py preflight --task-id <task_id> --claim-token <token> --generation <gen> [--variant-index 0|1] --output <bundle_json_path>",
        "submit_usage": "session_agent.py submit --task-id <task_id> --claim-token <token> --generation <gen> --output <bundle_json_path> (call ONCE only)",
        "lease_renewal_usage": "session_agent.py renew --task-id <task_id> --claim-token <token> --generation <gen> --extend 3600 (repeat every ~20 minutes during long work)",
        "output_file_location_rule": "Write _out JSON bundle OUTSIDE all git worktrees (e.g. a temp file outside repo root) so no worktree contains stray _out files.",
    }


def _populate_committed_variant(state, cand, out_v, sha, info, rec, attempt):
    """Fill candidate metadata after its own worktree commit succeeded (no re-commit)."""
    cid = cand["id"]
    cand["candidate_sha"] = sha
    cand["candidate_commit"] = sha
    cand["candidate_card"] = info.get("card")
    cand["mechanism_evidence"] = info.get("mechanism_evidence")
    cand["changed_files"] = info.get("names")
    for k in ("scientific_hypothesis", "mathematical_derivation", "mechanism_design",
              "predicted_effects", "falsification_conditions", "implementation_summary",
              "verification_plan", "research_notes", "knowledge_contribution"):
        cand[k] = out_v.get(k)
    cand["hypothesis"] = out_v.get("scientific_hypothesis") or cand.get("hypothesis")
    assigned_clue = cand.get("assigned_direction_clue") or cand.get("direction")
    cand["assigned_direction_clue"] = assigned_clue
    chosen = str(out_v.get("chosen_direction") or out_v.get("direction_label") or "").strip()
    if chosen:
        cand["worker_chosen_direction"] = chosen[:80]
        cand["direction"] = cand["worker_chosen_direction"]
        cand["direction_source"] = "worker_chosen"
    else:
        cand["direction"] = assigned_clue
        cand["direction_source"] = "worker_followed_clue"
    cand["followed_assigned_clue"] = out_v.get("followed_assigned_clue")
    cand["status"] = "stage10_running"
    cand["stage_status"] = "10ep_screening"
    cand["updated_at"] = utc()
    cand.pop("evolve_pending_postmortem", None)
    cand["agent_result"] = {
        "status": out_v.get("status"), "candidate_commit": sha,
        "changed_files": info.get("names"), "candidate_card": info.get("card"),
        "harness_sync_commit": cand.get("harness_sync_commit"),
        "agent_binary": rec.get("agent_binary"), "agent_version": rec.get("agent_version"),
        "session_id": cand.get("agent_session_id"), "attempt": attempt,
        "completed_utc": utc(),
    }
    try:
        RM.append_initial_knowledge_from_candidate(LIFECYCLE, cand, out_v, sha=sha)
    except Exception as exc:
        log("dual initial knowledge append warning: %r" % (exc,))
    save_state(state)
    write_candidate_report(cand)
    log_event(state, "candidate_code_committed", candidate_id=cid, code_sha=sha,
              event_result="committed", attempt=attempt,
              changed_files=info.get("names"))


def _dual_bundle_fail_retry(state, next_cand, sib_cand, msg, attempt, kind):
    """Reject a dual bundle atomically before branch refs are published; fence retry."""
    ln = _lane(state, _lane_of_candidate(state, next_cand))
    _lt = ln.get("evolve_task_id")
    if _lt and (not next_cand.get("agent_task_id") or _lt == next_cand.get("agent_task_id")):
        # The done task's output was just consumed and rejected; never re-consume it.
        ln["evolve_task_id"] = None
    log_event(state, "dual_bundle_rejected", candidate_id=next_cand["id"],
              event_result="INVALID", error=str(msg)[:600], attempt=attempt)
    try:
        live_event("AGENT_OUTPUT_REJECTED", candidate_id=next_cand["id"], stage="10ep",
                   outcome="INVALID", error=str(msg)[:700], details={"attempt": attempt, "dual": True})
    except Exception:
        pass
    if sib_cand is not None and not sib_cand.get("candidate_sha"):
        # Reuse the SAME pre-allocated sibling candidate on retry (no candidate-ID burn,
        # stable variant_candidates across retries) while clearing any partial fields.
        sib_cand["status"] = "agent_waiting"
        sib_cand["stage_status"] = "agent_task_queued"
        sib_cand["agent_task_id"] = None
        sib_cand["postmortem_task_id"] = None
        sib_cand["updated_at"] = utc()
        next_cand["sibling_candidate_id"] = sib_cand["id"]
        sib_cand["sibling_candidate_id"] = next_cand["id"]
    next_cand["agent_feedback"] = "dual bundle rejected: %s" % str(msg)[:2500]
    next_cand["last_agent_error"] = {"kind": "DUAL_BUNDLE_REJECTED", "message": str(msg)[:1200],
                                    "attempt": attempt, "utc": utc()}
    if attempt >= _agent_max_attempts():
        _pause_native_agent(state, next_cand, "AGENT_RETRY_EXHAUSTED",
                            "dual bundle failed %d attempts: %s" % (attempt, str(msg)[:400]))
        return False
    delay = _agent_backoff(attempt)
    next_cand["status"] = "agent_retry"
    next_cand["retry_after_epoch"] = time.time() + delay
    next_cand["updated_at"] = utc()
    save_state(state)
    return False


def _apply_dual_variant_bundle(state, failed_cand, next_cand, out, task, attempt,
                               rec=None, meta=None, task_rec=None):
    """Validate a 2-variant bundle and land two sibling candidates (same parent)."""
    rec = rec or {}
    meta = meta or {}
    task_rec = task_rec or {}
    task = task or {}
    kind = str(task.get("kind") or task_rec.get("kind") or "evolve")
    vcids = list(task.get("variant_candidates") or task_rec.get("variant_candidates")
                 or [next_cand["id"], next_cand.get("sibling_candidate_id")])
    vc0 = str(vcids[0] or next_cand["id"])
    vc1 = str(vcids[1] or next_cand.get("sibling_candidate_id") or "")
    sib_cand = (state.get("candidates") or {}).get(vc1) if vc1 else None
    if sib_cand is None:
        new_sib = _new_sibling_candidate_record(state, next_cand, _lane_of_candidate(state, next_cand))
        if vc1 and vc1 != new_sib["id"]:
            state["candidates"].pop(new_sib["id"], None)
            new_sib["id"] = vc1
            new_sib["branch"] = "ar/%s-10ep" % vc1
            state["candidates"][vc1] = new_sib
        sib_cand = new_sib
        sib_cand["parent_sha"] = next_cand["parent_sha"]
        sib_cand["sibling_candidate_id"] = next_cand["id"]
        sib_cand["sibling_role"] = "B"
        next_cand["sibling_candidate_id"] = sib_cand["id"]
        next_cand["sibling_role"] = "A"
    vcids = [vc0, vc1]
    pseudo_rec = {"kind": kind, "candidate_id": next_cand["id"], "task": dict(task)}
    pseudo_rec["task"]["algorithm_count"] = 2
    pseudo_rec["task"]["variant_candidates"] = vcids
    norm_out, _notes = SA.normalize_task_output(pseudo_rec, out)
    ok_b, errs_b = SA._validate_for_task(pseudo_rec, norm_out)
    if not ok_b:
        return _dual_bundle_fail_retry(state, next_cand, sib_cand, "; ".join(errs_b[:5]), attempt, kind)
    v0_out, v1_out = norm_out["variants"][0], norm_out["variants"][1]
    vws = (task.get("variant_worktrees") or meta.get("variant_worktrees")
           or task_rec.get("variant_worktrees") or [])
    if not isinstance(vws, list) or len(vws) < 2 or not vws[0] or not vws[1]:
        return _dual_bundle_fail_retry(state, next_cand, sib_cand,
                                       "dual bundle requires two variant_worktrees from claim", attempt, kind)
    wt0, wt1 = pathlib.Path(vws[0]), pathlib.Path(vws[1])
    if not wt0.is_dir() or not wt1.is_dir() or wt0.resolve() == wt1.resolve():
        return _dual_bundle_fail_retry(state, next_cand, sib_cand,
                                       "variant worktrees missing or identical", attempt, kind)
    base_sha = (meta.get("worktree_base_sha") or task_rec.get("worktree_base_sha")
                or next_cand.get("harness_sync_commit") or next_cand.get("parent_sha"))
    c0 = state["candidates"].get(vcids[0]) or next_cand
    c1 = sib_cand
    c0["branch"] = c0.get("branch") or ("ar/%s-10ep" % vcids[0])
    c1["branch"] = c1.get("branch") or ("ar/%s-10ep" % vcids[1])
    # Persist Worker-supplied mechanism fingerprints (when present) so the
    # cross-window CURRENT_RESEARCH_FRONTIER and snapshot fingerprints reflect
    # the actual causal hypothesis / intervened mechanism of each variant.
    for _c, _vo in ((c0, v0_out), (c1, v1_out)):
        _fp = _vo.get("mechanism_fingerprint")
        if isinstance(_fp, dict) and _fp:
            _c["mechanism_fingerprint"] = RM.extract_candidate_fingerprint(
                {"mechanism_fingerprint": _fp})
    try:
        sha0, info0 = commit_candidate_changes(state, c0, v0_out, worktree=str(wt0),
                                               worktree_base_sha=base_sha, root_checkout=False,
                                               remove_worktree=False, allow_root_fallback=False,
                                               publish_ref=False)
        sha1, info1 = commit_candidate_changes(state, c1, v1_out, worktree=str(wt1),
                                               worktree_base_sha=base_sha, root_checkout=False,
                                               remove_worktree=False, allow_root_fallback=False,
                                               publish_ref=False)
    except CandidateInvalid as exc:
        for _w in (wt0, wt1):
            _spawn_async_worktree_cleanup(str(_w))
        return _dual_bundle_fail_retry(state, next_cand, c1, str(exc), attempt, kind)
    except Exception as exc:
        for _w in (wt0, wt1):
            _spawn_async_worktree_cleanup(str(_w))
        return _dual_bundle_fail_retry(state, next_cand, c1, "commit error: %r" % (exc,), attempt, kind)
    # Atomic local branch pointer updates via update-ref.  If c0's branch is currently
    # checked out in ROOT, detach ROOT to clean base_sha first so moving the branch ref
    # never leaves ROOT's worktree/index dirty relative to a moved symbolic HEAD.
    _sym = C.git("symbolic-ref", "-q", "HEAD", cwd=ROOT, check=False).strip()
    if _sym == ("refs/heads/" + c0["branch"]):
        C.git("checkout", "--detach", base_sha, cwd=ROOT, check=False)
    C.git("update-ref", "refs/heads/" + c0["branch"], sha0, cwd=ROOT, check=False)
    C.git("update-ref", "refs/heads/" + c1["branch"], sha1, cwd=ROOT, check=False)
    ref0 = C.git("rev-parse", "refs/heads/" + c0["branch"], cwd=ROOT, check=False).strip()
    ref1 = C.git("rev-parse", "refs/heads/" + c1["branch"], cwd=ROOT, check=False).strip()
    if ref0 != sha0 or ref1 != sha1:
        for _w in (wt0, wt1):
            _spawn_async_worktree_cleanup(str(_w))
        return _dual_bundle_fail_retry(state, next_cand, c1,
                                       "branch ref verification failed (%s, %s)" % (ref0[:12], ref1[:12]),
                                       attempt, kind)
    # Both sibling commits are valid and locally pinned by branch refs + trial refs;
    # now publish remote branch refs (best effort) and record sync metadata.
    for _c, _sh in ((c0, sha0), (c1, sha1)):
        try:
            _ref_rec = E.publish_branch_ref(_sh, _c["branch"])
            _c["candidate_ref_sync"] = _ref_rec
            log_event(state, "candidate_ref_pushed" if _ref_rec.get("ok") else "candidate_ref_sync_pending",
                      candidate_id=_c["id"], code_sha=_sh,
                      event_result="SYNCED" if _ref_rec.get("ok") else _ref_rec.get("status"),
                      branch=_c["branch"], error=None if _ref_rec.get("ok") else _ref_rec.get("error"))
        except Exception as _exc:  # noqa: BLE001
            _c["candidate_ref_sync"] = {"ok": False, "status": "SYNC_PENDING", "error": repr(_exc)[:300]}
    if kind == "evolve" and failed_cand is not None and isinstance(task.get("postmortem"), dict):
        pm_out = {k: norm_out.get(k) for k in _EVOLVE_POSTMORTEM_KEYS if k in norm_out}
        _pm_task_meta = dict(task["postmortem"])
        _pm_task_meta.setdefault("stage", failed_cand.get("postmortem_stage") or "10ep")
        _pm_task_meta.setdefault("verdict", failed_cand.get("postmortem_verdict")
                                 or failed_cand.get("stage_status") or R.ALGORITHM_GATE_FAILED)
        try:
            apply_postmortem_output(state, failed_cand, pm_out, _pm_task_meta, attempt, rec=rec)
        except Exception as exc:
            # Never lose a validated postmortem or block two already-committed candidates.
            log("dual postmortem apply warning (recording directly): %r" % (exc,))
            failed_cand["postmortem"] = pm_out
            failed_cand["postmortem_done"] = True
            failed_cand["postmortem_completed_utc"] = utc()
            failed_cand["postmortem_record_error"] = repr(exc)[:300]
            log_event(state, "postmortem_fallback_recorded", candidate_id=failed_cand["id"],
                      event_result="RECORDED_DIRECT", error=repr(exc)[:300])
            save_state(state)
    lane_id = _lane_of_candidate(state, c0)
    c0["lane_id"] = lane_id
    c1["lane_id"] = lane_id
    # Experiments reuse the variant worktrees (already at exact sha0/sha1 and clean after
    # commit) to avoid expensive Windows worktree re-creation; cleaned at group end.
    c0["experiment_worktree"] = str(wt0)
    c1["experiment_worktree"] = str(wt1)
    hfiles = ["tools/autoresearch/" + rel for rel in _harness_files()]
    for _c in (c0, c1):
        _c["harness_sync_commit"] = base_sha
        _c["harness_managed_files"] = list(next_cand.get("harness_managed_files") or hfiles)
        _c["scope_base_sha"] = base_sha
    c0["sibling_group_id"] = "SG-" + str((task_rec or {}).get("task_id") or next_cand.get("agent_task_id") or vcids[0])
    c1["sibling_group_id"] = c0["sibling_group_id"]
    _populate_committed_variant(state, c0, v0_out, sha0, info0, rec, attempt)
    _populate_committed_variant(state, c1, v1_out, sha1, info1, rec, attempt)
    ln = _lane(state, lane_id)
    ln["sibling_group"] = {
        "group_id": c0["sibling_group_id"],
        "anchor_task_id": (task_rec or {}).get("task_id") or next_cand.get("agent_task_id"),
        "kind": kind,
        "candidate_ids": [vcids[0], vcids[1]],
        "parent_sha": c0.get("parent_sha"),
        "base_sha": base_sha,
        "phase": "10ep",
        "deferred_failed": [],
        "created_utc": utc(),
    }
    ln["current_candidate"] = vcids[0]
    if failed_cand is None or failed_cand.get("postmortem_done"):
        ln["pending_postmortem"] = None
    save_state(state)
    C.git("worktree", "prune", cwd=ROOT, check=False)
    log_event(state, "dual_siblings_landed", candidate_id=vcids[0], code_sha=sha0,
              event_result="DUAL_LANDED",
              details={"sibling_candidate_id": vcids[1], "sibling_sha": sha1,
                       "group_id": c0["sibling_group_id"], "base_sha": base_sha})
    return True


def _has_active_sibling_group(state):
    for ln in (state.get("lanes") or {}).values():
        if isinstance(ln, dict) and isinstance(ln.get("sibling_group"), dict):
            if ln["sibling_group"].get("phase") != "done":
                return True
    return False


def _sib_10ep_done(c):
    return c.get("stage10_summary") is not None or c.get("status") in (
        "stage10_failed", "stage10_paused", "agent_paused")


_PARALLEL_CAP_CACHE = {}


def _candidate_parallel_capable(cand):
    """True iff the candidate commit's remote_runner uses per-GPU non-blocking locks.

    Legacy commits whose remote_runner holds the server-wide stage flock return
    False and are kept serial (never launched alongside another active handle).
    Cached per candidate_sha so the main loop never shells git repeatedly.
    """
    sha = (cand or {}).get("candidate_sha")
    if not sha:
        return False
    if sha in _PARALLEL_CAP_CACHE.get(str(ROOT), {}):
        return _PARALLEL_CAP_CACHE[str(ROOT)][sha]
    val = False
    try:
        blob = C.git("show", "%s:tools/autoresearch/remote_runner.py" % sha, cwd=ROOT, check=False) or ""
        val = "per_gpu_flock_v1" in blob
    except Exception:
        val = False
    _PARALLEL_CAP_CACHE.setdefault(str(ROOT), {})[sha] = val
    return val


def _parallel_launch_allowed(state, cand, active_recs, max_par):
    """Decide whether candidate `cand` may start a new experiment right now.

    max_par caps concurrent parallel-capable runs.  A legacy-runner candidate
    (or a new candidate while any legacy-runner candidate is active) only starts
    when the group has zero active handles, preventing server flock queueing
    against 90-minute deadlines.
    """
    if len(active_recs) >= max(1, int(max_par)):
        return False
    active_cids = {h.get("candidate_id") for h in active_recs if isinstance(h, dict)}
    active_cands = [(state.get("candidates") or {}).get(cid) or {} for cid in active_cids]
    if not _candidate_parallel_capable(cand):
        return len(active_recs) == 0
    if any(not _candidate_parallel_capable(ac) for ac in active_cands):
        return False
    return True


def _sib_active_handle_recs(state, cands):
    """Active (non-terminal, unhandled) experiment handle dicts for group candidates."""
    ids = set(c.get("id") for c in cands)
    out = []
    for rec in (state.get("experiments") or {}).values():
        if not isinstance(rec, dict) or rec.get("candidate_id") not in ids:
            continue
        if rec.get("state") not in _EXP_TERMINAL_STATES and not rec.get("completion_handled"):
            out.append(rec)
    return out


def _sib_step_needed(c, phase):
    st = c.get("status")
    if st == "stage10_running":
        return "10ep"
    if st in ("stage10_verify_retry", "stage10_infra_retry"):
        return "10ep_retry"
    if st == "stage10_sync_pending":
        return "10ep_sync"
    if phase == "followup":
        if st == "stage30_running":
            return "30ep"
        if st == "stage200_running":
            return "200ep"
    return None


def _sib_active_handles(state, cands, return_dirty=False):
    """Active handles for ALL handles belonging to group candidates (incl. orphans)."""
    out = []
    dirty = False
    cids = {c.get("id") for c in cands}
    for rec in (state.get("experiments") or {}).values():
        if not isinstance(rec, dict):
            continue
        if rec.get("candidate_id") not in cids:
            continue
        if rec.get("state") not in _EXP_TERMINAL_STATES and not rec.get("completion_handled"):
            out.append(rec.get("experiment_id"))
    for c in cands:
        eid = c.get("active_experiment_id")
        live = _candidate_active_experiment(state, c)
        if live is None:
            if eid:
                c.pop("active_experiment_id", None)
                dirty = True
        elif eid != live.get("experiment_id"):
            c["active_experiment_id"] = live.get("experiment_id")
            dirty = True
    if return_dirty:
        return out, dirty
    return out


def _spawn_async_worktree_cleanup(path, cand=None):
    """Fire-and-forget detached git worktree removal (never blocks main loop).

    Windows full worktree deletion can take >20s; run it in a detached helper
    process.  Caller marks state; failures leave the directory for later prune.
    """
    try:
        p = str(path)
        if not p:
            return False
        if not pathlib.Path(p).is_dir():
            if isinstance(cand, dict):
                cand["experiment_worktree_cleaned_utc"] = utc()
            return True
        C.spawn_detached(["git", "worktree", "remove", "--force", p], cwd=ROOT)
        if isinstance(cand, dict):
            cand["experiment_worktree_cleanup_spawned_utc"] = utc()
        return True
    except Exception as exc:
        log("async worktree cleanup spawn warning: %r" % (exc,))
        return False


def _step_sibling_group(state, lane_id):
    """Non-blocking per-lane sibling scheduler with per-candidate single-flight.

    Never launches a second experiment for a candidate that still has any active
    Handle (verified by scanning all handles by candidate_id, not pointer only).
    """
    ln = _lane(state, lane_id)
    g = ln.get("sibling_group") or {}
    ids = list(g.get("candidate_ids") or [])
    cands = [state["candidates"][cid] for cid in ids if cid in state.get("candidates", {})]
    if not cands:
        ln.pop("sibling_group", None)
        ln["current_candidate"] = None
        save_state(state)
        return False
    quarantined = next((c for c in cands if c.get("status") == "experiment_quarantined"), None)
    if quarantined is not None:
        # Fail-closed quarantine requires manual adjudication (same policy as
        # single-candidate _step_lane); never silently drop a quarantined sibling.
        state["status"] = "PAUSED_EXPERIMENT_QUARANTINED"
        state["pause_reason"] = quarantined.get("failure_reason") or "sibling experiment quarantined"
        save_state(state)
        log_event(state, "sibling_group_quarantine_pause", candidate_id=quarantined.get("id"),
                  event_result="QUARANTINED", error=str(state["pause_reason"])[:400])
        return True
    dirty = False
    if ln.get("pending_postmortem"):
        pm_id = ln["pending_postmortem"]
        df = list(g.get("deferred_failed") or [])
        if pm_id not in df:
            df.append(pm_id)
        g["deferred_failed"] = df
        ln["pending_postmortem"] = None
        dirty = True
    if state.get("status") == "ACCEPTED":
        state["status"] = "RUNNING"
        dirty = True
    max_par = max(1, int((C.CFG.get("dual_algorithm") or {}).get("max_parallel_experiments", 2)))
    if g.get("phase", "10ep") == "10ep" and all(_sib_10ep_done(c) for c in cands):
        g["phase"] = "followup"
        dirty = True
    for c in cands:
        if _candidate_active_experiment(state, c) is not None:
            continue
        act = _sib_step_needed(c, g.get("phase", "10ep"))
        if act is None:
            continue
        cur_active = _sib_active_handles(state, cands)
        cur_active_recs = _sib_active_handle_recs(state, cands)
        if act in ("10ep", "30ep", "200ep"):
            if not _parallel_launch_allowed(state, c, cur_active_recs, max_par):
                continue
            if act == "10ep":
                _launch_stage10_experiment(state, c)
            else:
                validate_step(state, c, act)
            dirty = True
        elif act == "10ep_retry":
            ra = float(c.get("retry_after_epoch") or 0)
            if ra > time.time():
                continue
            if not _parallel_launch_allowed(state, c, cur_active_recs, max_par):
                continue
            c.pop("retry_after_epoch", None)
            c["status"] = "stage10_running"
            dirty = True
            _launch_stage10_experiment(state, c)
        elif act == "10ep_sync":
            if float(c.get("retry_after_epoch") or 0) > time.time():
                continue
            resume_stage10_sync_pending(state, c)
            dirty = True
    if ln.get("pending_postmortem"):
        pm_id = ln["pending_postmortem"]
        df = list(g.get("deferred_failed") or [])
        if pm_id not in df:
            df.append(pm_id)
        g["deferred_failed"] = df
        ln["pending_postmortem"] = None
        dirty = True
    active, pop_dirty = _sib_active_handles(state, cands, return_dirty=True)
    dirty = dirty or pop_dirty
    any_runnable = any(_sib_step_needed(c, g.get("phase", "10ep")) is not None for c in cands)
    if not active and not any_runnable:
        summary = []
        for c in cands:
            summary.append({
                "candidate_id": c["id"], "candidate_sha": c.get("candidate_sha"),
                "status": c.get("status"), "stage_status": c.get("stage_status"),
                "parent_sha": c.get("parent_sha"),
                "stage10_gate_verdict": (c.get("stage10_summary") or {}).get("gate_verdict"),
                "stage30_gate_verdict": (c.get("stage30_summary") or {}).get("gate_verdict"),
                "stage200_gate_verdict": (c.get("stage200_summary") or {}).get("gate_verdict"),
            })
        for _c in cands:
            _ewt = _c.get("experiment_worktree")
            if _ewt and not any(h.get("state") not in _EXP_TERMINAL_STATES and h.get("exp_worktree") == _ewt
                                for h in (state.get("experiments") or {}).values() if isinstance(h, dict)):
                _spawn_async_worktree_cleanup(_ewt, _c)
            for _h in (state.get("experiments") or {}).values():
                if isinstance(_h, dict) and _h.get("exp_worktree") == _ewt:
                    _cleanup_experiment_worktree(_h, remove_now=False)
                    _h["exp_worktree_cleanup_deferred_utc"] = utc()
        ln["last_sibling_group"] = dict(g, summary=summary, finished_utc=utc())
        ln.pop("sibling_group", None)
        ln["current_candidate"] = None
        accepted_sib = next((c for c in cands if c.get("status") == "accepted"), None)
        failed_ids = []
        for x in list(g.get("deferred_failed") or []) + [
            c["id"] for c in cands
            if str(c.get("status", "")).endswith("_failed")
            or c.get("status") in ("stage10_paused", "agent_paused")
        ]:
            if x in state["candidates"] and x not in failed_ids:
                failed_ids.append(x)
        if accepted_sib is not None:
            ln["pending_postmortem"] = None
            state["status"] = "ACCEPTED"
        elif failed_ids:
            last_f = ln.get("last_failed_candidate")
            primary = last_f if last_f in failed_ids else failed_ids[0]
            pc = state["candidates"][primary]
            sib_notes = []
            for fid in failed_ids:
                fc = state["candidates"].get(fid) or {}
                sib_notes.append("%s (%s): %s | gate=%s | hyp=%s" % (
                    fid, fc.get("status"), str(fc.get("failure_reason") or "")[:200],
                    str((fc.get("stage10_summary") or fc.get("stage30_summary") or {}).get("gate_verdict")),
                    str(fc.get("scientific_hypothesis") or fc.get("hypothesis") or "")[:200]))
                if fid != primary:
                    fc["postmortem_covered_by"] = primary
            pc["sibling_failure_summary"] = sib_notes
            base_fc = str(pc.get("failure_context") or "")
            if "[Sibling failures in same task]" not in base_fc:
                pc["failure_context"] = (base_fc + "\n[Sibling failures in same task] " + " || ".join(sib_notes))[:6000]
            ln["last_failed_candidate"] = primary
            ln["pending_postmortem"] = primary
            state["status"] = "RUNNING"
        else:
            ln["pending_postmortem"] = None
            state["status"] = "RUNNING"
        save_state(state)
        log_event(state, "sibling_group_completed", candidate_id=ids[0],
                  event_result="SIBLING_GROUP_DONE", details={"summary": summary, "failed_ids": failed_ids})
        return False
    if dirty:
        save_state(state)
    return dirty



def build_evolve_task(state, failed_cand, next_cand, lane_id=None):
    """One task payload fusing the failed candidate's postmortem and the successor brief."""
    lane_id = lane_id or _lane_of_candidate(state, next_cand)
    pm = build_postmortem_task(state, failed_cand)
    cd = build_candidate_task(state, next_cand)
    return {
        "kind": "evolve",
        "lane_id": lane_id,
        "failed_candidate_id": failed_cand["id"],
        "next_candidate_id": next_cand["id"],
        "output_schema": {
            "mode": "single_flat_json_object",
            "rule": "Return ONE JSON object with BOTH the postmortem fields and the candidate fields. "
                    "Both halves are required; a partial output is rejected atomically.",
            "postmortem_fields": list(_EVOLVE_POSTMORTEM_KEYS),
            "candidate_fields": list(_EVOLVE_CANDIDATE_KEYS),
            "candidate_status": "IMPLEMENTATION_READY",
        },
        "postmortem": pm,
        "candidate": cd,
    }


def _evolve_output_complete(out):
    """Both halves must be present before any part is landed."""
    if not isinstance(out, dict):
        return False, "evolve output is not a JSON object"
    has_pm = bool(str(out.get("analysis_summary") or "").strip()) or bool(out.get("lessons"))
    has_cd = (str(out.get("status") or "").strip() == "IMPLEMENTATION_READY"
              and bool(str(out.get("scientific_hypothesis") or "").strip())
              and isinstance(out.get("changed_files"), list))
    if not has_pm:
        return False, "evolve output missing postmortem analysis_summary/lessons"
    if not has_cd:
        return False, "evolve output missing candidate IMPLEMENTATION_READY/scientific_hypothesis/changed_files"
    return True, None


def apply_evolve_output(state, failed_cand, next_cand, out, task, attempt, rec=None, meta=None):
    """Atomically land the postmortem knowledge and apply the successor implementation."""
    if (_dual_algorithm_count(task) >= 2 or (isinstance(out, dict) and isinstance(out.get("variants"), list))):
        _tid = (meta or {}).get("task_id") or next_cand.get("agent_task_id")
        _trec = SA.read_task(LIFECYCLE, _tid) if _tid else None
        return _apply_dual_variant_bundle(state, failed_cand, next_cand, out, task, attempt,
                                          rec=rec, meta=meta, task_rec=_trec)
    try:
        out, _notes = SA.normalize_task_output(
            {"kind": "evolve", "candidate_id": next_cand.get("id"),
             "task": task if isinstance(task, dict) else {}}, out)
    except Exception:
        pass
    ok, err = _evolve_output_complete(out)
    if not ok:
        ln = _lane(state, _lane_of_candidate(state, next_cand))
        _lt = ln.get("evolve_task_id")
        if _lt and (not next_cand.get("agent_task_id") or _lt == next_cand.get("agent_task_id")):
            ln["evolve_task_id"] = None
        next_cand["agent_feedback"] = "fused evolve output rejected: %s" % err
        next_cand["last_agent_error"] = {"kind": "EVOLVE_OUTPUT_INCOMPLETE", "message": err,
                                         "attempt": attempt, "utc": utc()}
        log_event(state, "evolve_output_rejected", candidate_id=next_cand["id"],
                  event_result="INVALID", attempt=attempt, error=err)
        live_event("EVOLVE_OUTPUT_REJECTED", candidate_id=next_cand["id"], stage="10ep",
                   outcome="INVALID", error=err, details={"attempt": attempt, "feedback": err[:400]})
        if attempt >= _agent_max_attempts():
            _pause_native_agent(state, next_cand, "AGENT_RETRY_EXHAUSTED",
                                "fused evolve output invalid %d attempts; last=%s" % (attempt, err))
            return
        delay = _agent_backoff(attempt)
        next_cand["status"] = "agent_retry"
        next_cand["retry_after_epoch"] = time.time() + delay
        next_cand["updated_at"] = utc()
        save_state(state)
        live_sync_candidate(next_cand, "10ep", error="fused evolve output rejected: %s" % err[:300])
        live_card(next_cand)
        log("fused evolve output rejected attempt=%d (%s); retry in %ss" % (attempt, err, delay))
        return
    pm_out = {k: out.get(k) for k in _EVOLVE_POSTMORTEM_KEYS if k in out}
    apply_postmortem_output(state, failed_cand, pm_out, task["postmortem"], attempt, rec=rec)
    next_cand.pop("evolve_pending_postmortem", None)
    save_state(state)
    apply_agent_output(state, next_cand, out, rec or {}, attempt, meta=meta)


# --------------------------------------------------------------------------
# Manual research entry (one-time Worker round with user requirements)
# --------------------------------------------------------------------------
MANUAL_REQUEST_FILENAME = "manual_research_request.json"


def _manual_request_path():
    return LIFECYCLE / MANUAL_REQUEST_FILENAME


def read_manual_request():
    p = _manual_request_path()
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def write_manual_request(req):
    if not isinstance(req, dict):
        return None
    out = dict(req)
    out["updated_utc"] = utc()
    C.write_json_atomic(_manual_request_path(), out)
    return out


def _manual_payload_for_task(req):
    return {
        "request_id": req.get("request_id"),
        "title": req.get("title") or "Manual research request",
        "requirements": req.get("requirements") or "",
        "created_utc": req.get("created_utc"),
        "requested_by": req.get("requested_by") or "user",
        "binding": True,
        "kind": "one_time_manual_worker",
        "verification_anchors": req.get("verification_anchors") or {},
        "enforcement": {
            "strict_order": True,
            "no_auto_substitution": True,
            "manual_id_is_scientific_label": True,
        },
        "note": (
            "User-provided research requirements for this one-time manual Worker round. "
            "You MUST explicitly consider these requirements when proposing the two new algorithm "
            "candidates (within immutable engineering/gate/identity/A-B-independence constraints). "
            "In research_spec.md and research_notes, explain how each requirement shaped your "
            "hypotheses, mechanism choices and falsification tests. If a requirement conflicts with "
            "a hard constraint, state the conflict and satisfy the closest allowed interpretation."
        ) + MA.priority_note(),
    }


def _attach_manual_to_task(task, req):
    if not isinstance(task, dict) or not isinstance(req, dict):
        return task
    payload = _manual_payload_for_task(req)
    task["manual_research"] = payload
    task["user_requirements"] = payload["requirements"]
    return task


def _mark_manual_dispatched(state, req, task_id, candidate_ids):
    now = utc()
    req["status"] = "dispatched"
    req["task_id"] = task_id
    req["candidate_ids"] = list(candidate_ids or [])
    req["dispatched_utc"] = now
    req["last_error"] = None
    write_manual_request(req)
    state["manual_research"] = {
        "active": True,
        "request_id": req.get("request_id"),
        "status": "dispatched",
        "title": req.get("title"),
        "auto_resume": bool(req.get("auto_resume", True)),
        "hold_auto": False,
        "task_id": task_id,
        "candidate_ids": list(candidate_ids or []),
        "requirements_sha256": hashlib.sha256(str(req.get("requirements") or "").encode("utf-8")).hexdigest(),
        "dispatched_utc": now,
    }
    save_state(state)
    log_event(state, "manual_research_dispatched", event_result="DISPATCHED",
              details={"request_id": req.get("request_id"), "task_id": task_id,
                       "candidate_ids": list(candidate_ids or []),
                       "title": req.get("title")})
    live_event("MANUAL_RESEARCH_DISPATCHED", candidate_id=(list(candidate_ids or [None])[0]),
               stage="10ep", outcome="DISPATCHED",
               details={"request_id": req.get("request_id"), "task_id": task_id,
                        "candidate_ids": list(candidate_ids or [])})


def _manual_request_pending(state=None):
    req = read_manual_request()
    if isinstance(req, dict) and req.get("status") == "requested":
        return req
    return None


def _manual_request_for_task(state, candidate_ids):
    """Request eligible to be attached to a task being created now (incl. retries)."""
    req = read_manual_request()
    if not isinstance(req, dict):
        return None
    st = str(req.get("status") or "")
    if st == "requested":
        return req
    if st == "dispatched":
        old_tid = req.get("task_id")
        old = SA.read_task(LIFECYCLE, old_tid) if old_tid else None
        if isinstance(old, dict) and old.get("status") in ("done", "superseded", "cancelled"):
            rc = set(req.get("candidate_ids") or [])
            if rc & set(candidate_ids or []):
                return req
    return None


def _manual_hold_blocks_auto(state):
    mr = state.get("manual_research") if isinstance(state.get("manual_research"), dict) else {}
    if not mr.get("hold_auto"):
        return False
    return _manual_request_pending(state) is None


def _current_worker_task_state(state):
    ln = _lane(state, "A")
    tids = []
    if ln.get("evolve_task_id"):
        tids.append(ln["evolve_task_id"])
    cand = (state.get("candidates") or {}).get(ln.get("current_candidate") or "")
    if isinstance(cand, dict) and cand.get("agent_task_id"):
        tids.append(cand["agent_task_id"])
    for tid in dict.fromkeys(tids):
        rec = SA.read_task(LIFECYCLE, tid)
        if isinstance(rec, dict) and rec.get("status") in ("pending", "claimed"):
            return tid, rec.get("status")
    return None, None


def _try_attach_manual_to_pending(state, req):
    payload = _manual_payload_for_task(req)
    try:
        pending = SA.list_tasks(LIFECYCLE, statuses=("pending",), lane_id="A")
    except Exception:
        pending = []
    for rec in pending:
        if not isinstance(rec, dict):
            continue
        tid = rec.get("task_id")
        td = rec.get("task")
        if not tid or not isinstance(td, dict) or td.get("manual_research"):
            continue
        if SA.attach_manual_research_to_pending(LIFECYCLE, tid, payload):
            cids = list(td.get("variant_candidates")
                        or ([rec.get("candidate_id")] if rec.get("candidate_id") else []))
            return tid, cids
    return None


def _maybe_handle_manual_research(state):
    """Advance the manual-research request lifecycle (called every main-loop tick)."""
    req = read_manual_request()
    if not isinstance(req, dict):
        return
    status = str(req.get("status") or "")
    mr = state.get("manual_research") if isinstance(state.get("manual_research"), dict) else {}
    if status == "completed" and req.get("hold_auto") is False and mr.get("hold_auto"):
        mr["hold_auto"] = False
        state["manual_research"] = mr
        save_state(state)
        log_event(state, "manual_research_auto_resumed", event_result="AUTO_RESUMED",
                  details={"request_id": req.get("request_id")})
        live_event("MANUAL_RESEARCH_AUTO_RESUMED", outcome="RUNNING",
                   details={"request_id": req.get("request_id")})
        return
    if status == "cancelled":
        if mr.get("active"):
            mr["active"] = False
            mr["status"] = "cancelled"
            state["manual_research"] = mr
            save_state(state)
            log_event(state, "manual_research_cancelled", event_result="CANCELLED",
                      details={"request_id": req.get("request_id")})
        return
    if status in ("requested", "dispatched"):
        hit = _try_attach_manual_to_pending(state, req)
        if hit:
            _mark_manual_dispatched(state, req, hit[0], hit[1])
            return
        if status == "requested":
            tid, tst = _current_worker_task_state(state)
            reason = ("waiting_for_worker_slot" if not tid
                      else "existing_auto_task_%s:%s" % (tst, tid))
            if (mr.get("request_id") != req.get("request_id")
                    or mr.get("status") != "waiting_for_slot"
                    or mr.get("wait_reason") != reason):
                state["manual_research"] = {
                    "active": True,
                    "request_id": req.get("request_id"),
                    "status": "waiting_for_slot",
                    "title": req.get("title"),
                    "auto_resume": bool(req.get("auto_resume", True)),
                    "hold_auto": bool(mr.get("hold_auto", False)),
                    "wait_reason": reason,
                    "waiting_since_utc": utc(),
                }
                save_state(state)
                log_event(state, "manual_research_waiting", event_result="WAITING",
                          details={"request_id": req.get("request_id"), "reason": reason})
                live_event("MANUAL_RESEARCH_WAITING", outcome="WAITING",
                           details={"request_id": req.get("request_id"), "reason": reason})
            return
        cids = list(req.get("candidate_ids") or [])
        if cids and all(((state.get("candidates") or {}).get(c) or {}).get("candidate_sha") for c in cids):
            now = utc()
            hold = not bool(req.get("auto_resume", True))
            req["status"] = "completed"
            req["completed_utc"] = now
            req["hold_auto"] = hold
            write_manual_request(req)
            state["manual_research"] = {
                "active": False,
                "request_id": req.get("request_id"),
                "status": "completed",
                "title": req.get("title"),
                "auto_resume": not hold,
                "hold_auto": hold,
                "task_id": req.get("task_id"),
                "candidate_ids": cids,
                "requirements_sha256": hashlib.sha256(str(req.get("requirements") or "").encode("utf-8")).hexdigest(),
                "dispatched_utc": req.get("dispatched_utc"),
                "completed_utc": now,
            }
            save_state(state)
            log_event(state, "manual_research_completed", event_result="COMPLETED",
                      details={"request_id": req.get("request_id"), "task_id": req.get("task_id"),
                               "candidate_ids": cids, "hold_auto": hold,
                               "title": req.get("title")})
            live_event("MANUAL_RESEARCH_COMPLETED", candidate_id=(cids[0] if cids else None),
                       stage="10ep", outcome="COMPLETED",
                       details={"request_id": req.get("request_id"), "candidate_ids": cids,
                                "hold_auto": hold})
            return
        tid = req.get("task_id")
        trec = SA.read_task(LIFECYCLE, tid) if tid else None
        if isinstance(trec, dict) and trec.get("status") in ("superseded", "cancelled"):
            req["status"] = "requested"
            req["task_id"] = None
            req["candidate_ids"] = []
            req["dispatched_utc"] = None
            write_manual_request(req)
            log_event(state, "manual_research_requeued", event_result="REQUEUED",
                      details={"request_id": req.get("request_id"), "old_task_id": tid})


def maybe_run_evolve(state, lane_id="A"):
    """Run the single fused postmortem+successor task for one lane; returns True when landed."""
    ln = _lane(state, lane_id)
    pm = ln.get("pending_postmortem")
    failed_cand = (state.get("candidates") or {}).get(pm) if pm else None
    if failed_cand is None:
        ln["evolve_task_id"] = None
        ln["pending_postmortem"] = None
        save_state(state)
        return True
    next_cand = (state.get("candidates") or {}).get(ln.get("current_candidate"))
    if next_cand is None:
        # Called at the failure boundary BEFORE the successor exists: create it
        # here so postmortem landing and successor design stay in ONE task.
        next_cand = pick_next_from_failure(state, lane_id=lane_id)
    evolve_task_id = ln.get("evolve_task_id")
    if evolve_task_id and _dual_enabled():
        trec_old = SA.read_task(LIFECYCLE, evolve_task_id)
        if (isinstance(trec_old, dict) and trec_old.get("status") == "pending"
                and _dual_algorithm_count(trec_old) < 2):
            # Legacy single-contract pending task must never sit at the head of the
            # queue where dual Workers refuse to claim it.  Atomically supersede it
            # (unclaimed only) and fall through to fresh dual dispatch below.
            if SA.supersede_task(LIFECYCLE, evolve_task_id,
                                 reason="single_contract_superseded_by_dual_policy"):
                ln["evolve_task_id"] = None
                evolve_task_id = None
                next_cand["agent_attempts"] = max(0, int(next_cand.get("agent_attempts", 1)) - 1)
                next_cand["evolve_pending_postmortem"] = failed_cand["id"]
                save_state(state)
                log_event(state, "evolve_task_superseded_for_dual", candidate_id=next_cand["id"],
                          event_result="SUPERSEDED",
                          details={"superseded_task_id": trec_old.get("task_id")})
    if evolve_task_id:
        sub = SA.read_output(LIFECYCLE, evolve_task_id)
        if sub is None:
            task_status_now = SA.task_status(LIFECYCLE, evolve_task_id)
            if task_status_now == "claimed" and ln.get("worker_wakeup_requested"):
                ln["worker_wakeup_requested"] = False
                save_state(state)
            if task_status_now not in ("pending", "claimed"):
                # Superseded externally, missing, or done without output: never wait forever.
                ln["evolve_task_id"] = None
                next_cand["evolve_pending_postmortem"] = failed_cand["id"]
                next_cand["status"] = "agent_retry"
                next_cand["retry_after_epoch"] = time.time() + min(
                    30.0, _agent_backoff(max(1, int(next_cand.get("agent_attempts") or 1))))
                next_cand["agent_feedback"] = "evolve task %s ended with status %r and no output" % (
                    evolve_task_id, task_status_now)
                next_cand["updated_at"] = utc()
                save_state(state)
                log_event(state, "evolve_task_ended_without_output", candidate_id=next_cand["id"],
                          event_result="RETRY_EVOLVE",
                          details={"task_id": evolve_task_id, "queue_status": task_status_now})
                return False
            # A resumed controller starts in IDLE; while a fused evolve task is
            # pending the authoritative controller state is IMPLEMENTING_CANDIDATE.
            live_transition(state, "IMPLEMENTING_CANDIDATE")
            _emit_wait_once("evolve:%s:%s" % (lane_id, evolve_task_id), "EVOLVE_TASK_WAITING",
                            candidate_id=next_cand["id"], stage="10ep",
                            outcome="WAITING", details={"task_id": evolve_task_id,
                                                        "failed_candidate_id": failed_cand["id"],
                                                        "lane_id": lane_id,
                                                        "queue_status": task_status_now})
            return False
        ln["evolve_task_id"] = None
        attempt = int(next_cand.get("agent_attempts", 1))
        next_cand["evolve_pending_postmortem"] = failed_cand["id"]
        save_state(state)
        task = SA.read_task(LIFECYCLE, evolve_task_id) or {}
        rec = {
            "attempt_dir": str(SA.tasks_dir(LIFECYCLE) / evolve_task_id),
            "session_id": sub.get("claimed_by"), "agent_binary": "in-app-agent-session",
            "agent_version": None, "elapsed_sec": None,
            "result_meta": {"task_id": evolve_task_id, "adapter_kind": "in_app_session",
                            "agent_invocation_id": evolve_task_id},
        }
        apply_evolve_output(state, failed_cand, next_cand, sub.get("output") or {},
                            task.get("task") or {}, attempt, rec=rec, meta=sub)
        return bool(next_cand.get("candidate_sha"))
    if _manual_hold_blocks_auto(state):
        _emit_wait_once("manual_hold:evolve:%s" % lane_id, "MANUAL_RESEARCH_HOLD",
                        candidate_id=next_cand.get("id"), stage="10ep", outcome="WAITING",
                        details={"reason": "manual_research_hold_auto", "lane_id": lane_id})
        return False
    # Create the successor and prepare its branch, then dispatch ONE fused task.
    try:
        snap = _harness_snapshot()
        prepare_candidate_branch(state, next_cand)
        sync_harness_into_branch(state, next_cand, snapshot=snap)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("prepare fused evolve branch failed: %r" % (exc,))
    attempt = int(next_cand.get("agent_attempts", 0)) + 1
    next_cand["agent_attempts"] = attempt
    next_cand["status"] = "agent_waiting"
    next_cand["stage_status"] = "agent_task_queued"
    next_cand["updated_at"] = utc()
    task = build_evolve_task(state, failed_cand, next_cand, lane_id=lane_id)
    next_cand["evolve_pending_postmortem"] = failed_cand["id"]
    task["agent_feedback"] = next_cand.get("agent_feedback")
    _sib_ev = _prepare_dual_sibling_for_task(state, next_cand, lane_id) if _dual_enabled() else None
    if _sib_ev is not None:
        _attach_dual_task_fields(task, next_cand, _sib_ev, "evolve")
        _sib_ev["agent_attempts"] = attempt
    _manual_req = _manual_request_for_task(
        state, [next_cand["id"]] + ([_sib_ev["id"]] if _sib_ev is not None else []))
    if _manual_req is not None:
        _attach_manual_to_task(task, _manual_req)
    prepare_task_refs(task, state, lane_id=lane_id)
    _ttl = (int((C.CFG.get("dual_algorithm") or {}).get("claim_ttl_seconds", 14400))
            if _sib_ev is not None else SA.DEFAULT_CLAIM_TTL)
    sa_rec = SA.write_task(LIFECYCLE, task, kind="evolve", candidate_id=next_cand["id"], attempt=attempt,
                           ttl=_ttl, lane_id=lane_id)
    ln["evolve_task_id"] = sa_rec["task_id"]
    next_cand["agent_task_id"] = sa_rec["task_id"]
    next_cand["postmortem_task_id"] = sa_rec["task_id"]
    if _sib_ev is not None:
        _sib_ev["agent_task_id"] = sa_rec["task_id"]
        _sib_ev["postmortem_task_id"] = sa_rec["task_id"]
    _set_lane_state(state, lane_id, "IMPLEMENTING")
    save_state(state)
    if _manual_req is not None:
        _mark_manual_dispatched(state, _manual_req, sa_rec["task_id"],
                                task.get("variant_candidates") or [next_cand["id"]])
    live_event("EVOLVE_TASK_QUEUED", candidate_id=next_cand["id"], stage="10ep", outcome="WAITING",
               details={"task_id": sa_rec["task_id"], "failed_candidate_id": failed_cand["id"],
                        "attempt": attempt, "backend": "in_app_session_agent",
                        "fused": True, "lane_id": lane_id})
    live_sync_candidate(next_cand, "10ep")
    live_card(next_cand)
    log("fused evolve task queued for %s (lane %s, postmortem %s + candidate %s): %s" % (
        next_cand["id"], lane_id, failed_cand["id"], next_cand["id"], sa_rec["task_id"]))
    return False


def pick_next_from_failure(state, lane_id="A"):
    """Create the next candidate in a lane, carrying the failure knowledge."""
    ln = _lane(state, lane_id)
    prev_id = ln.get("last_failed_candidate")
    live_transition(state, "DESIGNING_CANDIDATE")
    prev = state["candidates"].get(prev_id) if prev_id else None
    cand = None
    cid = "C%03d" % state["next_index"]
    prev_failure = ""
    if prev is not None:
        prev_failure = (prev.get("failure_context") or prev.get("failure_reason") or "")
        prev_failure = "Previous candidate %s ended %s. " % (prev_id, prev.get("status")) + prev_failure
    direction = choose_next_direction(state)
    hypothesis = initial_hypothesis(state, direction)
    state["next_index"] += 1
    parent = choose_parent(state)
    cand = {
        "id": cid,
        "lane_id": lane_id,
        "parent_sha": parent["sha"],
        "parent_candidate": parent.get("candidate_id", "foundation"),
        "gate_policy": str(C.CFG.get("gate_policy_version") or "v3_strict"),
        "direction": direction["key"],
        "assigned_direction_clue": direction["key"],
        "hypothesis": hypothesis,
        "status": "new",
        "stage_status": "10ep_screening",
        "branch": "ar/%s-10ep" % cid,
        "controller_run_id": (state.get("controller") or {}).get("run_id"),
        "trials_seen": [],
        "trials": [],
        "launch_attempts": 0,
        "infra_retry_count": 0,
        "failure_context": prev_failure,
        "lineage": {
            "foundation_sha": (state.get("foundation_checkpoint") or {}).get("sha"),
            "parent_sha": parent["sha"],
            "parent_candidate": parent.get("candidate_id"),
            "parent_vector": parent.get("vector") or {},
            "inherited_mechanisms": parent.get("inherited_mechanisms", []),
            "new_mechanism": hypothesis,
        },
        "created_at": utc(),
        "updated_at": utc(),
    }
    state["candidates"][cid] = cand
    ln["current_candidate"] = cid
    _set_lane_state(state, lane_id, "IMPLEMENTING")
    _lane_error_clear(state, lane_id)
    save_state(state)
    log_event(state, "candidate_created", candidate_id=cid, parent_sha=parent["sha"],
              event_result="created", direction=direction["id"],
              gate_policy=str(C.CFG.get("gate_policy_version") or "v3_strict"))
    live_transition(state, "IMPLEMENTING_CANDIDATE")
    live_event("CANDIDATE_CREATED", candidate_id=cid, stage="10ep",
               code_sha=None, outcome="created",
               details={"parent_sha": parent["sha"],
                        "parent_candidate": parent.get("candidate_id", "foundation"),
                        "direction": direction["id"], "direction_key": direction["key"],
                        "branch": cand["branch"], "hypothesis": hypothesis,
                        "lane_id": lane_id,
                        "gate_policy": str(C.CFG.get("gate_policy_version") or "v3_strict"),
                        "seed_policy": R.seed_policy_for_stage("10ep", C.CFG)})
    live_sync_candidate(cand, stage="10ep")
    live_card(cand)
    log("created candidate %s (lane %s, parent=%s, direction=%s/%s) after %s" % (
        cid, lane_id, parent["sha"][:12], direction["id"], direction["key"], prev_id))
    return cand


# --------------------------------------------------------------------------
# Stage 30ep / 200ep validation
# --------------------------------------------------------------------------
def summarize_validation(res):
    out = {"gate_pass": bool(res.get("gate_pass")), "score": 0.0, "delta": {}, "coverage": {},
           "gate_verdict": res.get("gate_verdict"), "vector": R.vector_from_result(res)}
    ds = []
    for p in ("P0", "P3"):
        po = res["protocols"][p]
        md = po["mean_signed_deltas"]
        out["delta"][p] = md
        out["coverage"][p] = "%d/%d" % (po["terminal_coverage_count"],
                                        C.CFG["protocols"][p]["num_tasks"])
        ds.extend(md.values())
    out["score"] = sum(ds) / float(len(ds)) if ds else 0.0
    return out


def _v4_gate_fields(gi, stage):
    """Persist v4 dual-channel / Tail Advantage / research-asset diagnostics."""
    if not gi or not gi.get("tail_advantage"):
        return {}
    return {
        "promotion_channel": gi.get("channel"),
        "strict_reasons": gi.get("strict_reasons"),
        "tail_advantage": gi.get("tail_advantage"),
        "research_asset": gi.get("research_asset"),
        "promotion_priority": gi.get("promotion_priority"),
        "gate_rule": gi.get("gate_rule"),
    }


def write_candidate_report(cand):
    REPORTS.mkdir(parents=True, exist_ok=True)
    lines = ["# Candidate %s — %s" % (cand["id"], cand["status"]), "",
             "- parent: `%s` (%s)" % (cand["parent_sha"], cand.get("parent_candidate")),
             "- branch: `%s`" % cand.get("branch"),
             "- candidate SHA: `%s`" % cand.get("candidate_sha"),
             "- hypothesis: %s" % cand.get("hypothesis"), ""]
    if cand.get("stage10_summary"):
        lines.append("## 10ep\n`%s`" % json.dumps(cand["stage10_summary"], sort_keys=True))
    if cand.get("stage30_summary"):
        lines.append("## 30ep\n`%s`" % json.dumps(cand["stage30_summary"], sort_keys=True))
    if cand.get("stage200_summary"):
        lines.append("## 200ep\n`%s`" % json.dumps(cand["stage200_summary"], sort_keys=True))
    if cand.get("failure_reason"):
        lines.append("## Failure reason\n%s" % cand["failure_reason"])
    trials = cand.get("trials") or []
    if trials:
        lines.append("\n## Inner trials")
        lines.append("| # | sha | outcome | score | gate | description |")
        lines.append("|---|---|---|---|---|---|")
        for t in trials:
            sc = t.get("search_score")
            lines.append("| %s | `%s` | %s | %s | %s | %s |" % (
                t.get("iteration"), str(t.get("trial_commit"))[:12], t.get("outcome"),
                ("%.4f" % sc) if isinstance(sc, (int, float)) else "n/a",
                t.get("gate_pass"), (t.get("description") or "")[:80].replace("|", "/")))
    (REPORTS / ("%s.md" % cand["id"])).write_text("\n".join(lines) + "\n", encoding="utf-8")



def _validation_result_artifact(cand, stage):
    p = LIFECYCLE / "validation" / cand["id"] / stage / "result.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def validate_step(state, cand, stage):
    """Non-blocking 30ep/200ep validation step (launch or wait on backoff)."""
    _already_v = _candidate_active_experiment(state, cand)
    if _already_v is not None:
        return False
    policy = evaluation_policy(cand, stage)
    vstate = cand.setdefault("validation_state", {}).setdefault(
        stage, {"infra_attempts": 0, "attempt": 0})
    eid = cand.get("active_experiment_id")
    if eid:
        rec = (state.get("experiments") or {}).get(eid)
        if isinstance(rec, dict) and rec.get("state") not in (
                "GATE_EVALUATED", "RESULT_INVALID", "CANCELLED", "QUARANTINED",
                "TIMEOUT", "INFRA_RETRYING"):
            return False
        cand.pop("active_experiment_id", None)
    ra = float(cand.get("retry_after_epoch") or 0)
    if ra > time.time():
        return False
    cand.pop("retry_after_epoch", None)
    ok_cap, cap_ev = _gpu_capacity_gate(state, cand, stage)
    if not ok_cap:
        return False
    lane_id = _lane_of_candidate(state, cand)
    _set_lane_state(state, lane_id, "30EP" if stage == "30ep" else "200EP")
    _lane_error_clear(state, lane_id)
    run_state = "RUNNING_30EP" if stage == "30ep" else "RUNNING_200EP"
    live_transition(state, run_state)
    try:
        _live().start_stage_cells(cand, stage, reason="validation_batch_launch")
        live_sync_candidate(cand, stage)
    except Exception as exc:  # noqa: BLE001
        log("live start cells warning: %r" % (exc,))
    vstate["attempt"] = int(vstate.get("attempt", 0)) + 1
    attempt = vstate["attempt"]
    log("starting %s validation for %s at %s (async launch attempt=%d)" % (
        stage, cand["id"], str(cand.get("candidate_sha"))[:12], attempt))
    rec = _start_experiment(state, cand, stage, policy_hint=policy, attempt=attempt,
                            gpu_info=cap_ev)
    live_event("STAGE_STARTED", candidate_id=cand["id"], stage=stage,
               code_sha=cand.get("candidate_sha"), outcome="RUNNING",
               details={"seed_policy": R.seed_policy_for_stage(stage, C.CFG),
                        "epochs": int(C.CFG["stages"][stage]["epochs"]),
                        "cells": [list(x) for x in SM.cells_for_stage(stage, C.CFG)],
                        "experiment_id": rec.get("experiment_id"), "pid": rec.get("pid"),
                        "lane_id": lane_id})
    save_state(state)
    if rec.get("state") == "PROCESS_LOST":
        _finish_validation_experiment(state, cand, stage, rec, -1, timed_out=False)
        save_state(state)
    return True


def _finish_validation_experiment(state, cand, stage, exp_rec, rc, timed_out=False):
    """Main-thread completion handler for a finished 30ep/200ep experiment."""
    cid = cand["id"]
    sha = cand.get("candidate_sha")
    policy = evaluation_policy(cand, stage)
    vstate = cand.setdefault("validation_state", {}).setdefault(
        stage, {"infra_attempts": 0, "attempt": 0})
    log_path = pathlib.Path(exp_rec.get("log_path") or (REPORTS / ("validation_%s_%s.log" % (cid, stage))))
    res_path = LIFECYCLE / "validation" / cid / stage / "result.json"
    res_obj = None
    identity_ok = False
    if rc == 0 and res_path.is_file():
        try:
            res_obj = json.loads(res_path.read_text(encoding="utf-8"))
        except Exception:
            res_obj = None
        if (isinstance(res_obj, dict) and res_obj.get("ok")
                and res_obj.get("candidate_sha") == sha and res_obj.get("stage") == stage):
            identity_ok = _validation_result_identity_ok(cand, stage, res_obj)
            if not identity_ok:
                res_obj["ok"] = False
                res_obj["failure_class"] = R.IDENTITY_INVALID
                res_obj["error"] = "result experiment_identity/manifest mismatch with current harness"
                try:
                    res_path.write_text(json.dumps(res_obj, indent=1), encoding="utf-8")
                except Exception:
                    pass
    if (isinstance(res_obj, dict) and res_obj.get("ok") and res_obj.get("candidate_sha") == sha
            and res_obj.get("stage") == stage and identity_ok):
        out = {"kind": "result", "result": res_obj, "rc": rc}
    else:
        log_text = ""
        try:
            log_text = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        except Exception:
            pass
        if timed_out:
            fc = R.INFRA_RETRYING
        elif isinstance(res_obj, dict) and res_obj.get("ok") and res_obj.get("candidate_sha") != sha:
            fc = R.IDENTITY_INVALID
        else:
            fc = R.classify_measurement_failure(rc, res_obj, log_text)
        if fc == R.CANDIDATE_RUNTIME_ERROR:
            _fail_candidate_runtime(state, cand, exp_rec, stage, log_text)
            return
        if res_path.is_file():
            try:
                os.replace(str(res_path), str(res_path.with_name(
                    "result.invalid.%s.json" % time.strftime("%H%M%S"))))
            except Exception:
                pass
        log("%s validation subprocess rc=%s classified %s" % (stage, rc, fc))
        out = {"kind": "failure", "failure_class": fc, "rc": rc, "log": str(log_path)}

    backoff = list(C.CFG.get("infra_policy", {}).get("backoff_seconds", [60, 300, 600, 900]))
    retire_after = int(C.CFG.get("infra_policy", {}).get("retire_after_attempts", 12))
    if out["kind"] == "failure":
        vstate["infra_attempts"] = int(vstate.get("infra_attempts", 0)) + 1
        infra_attempts = vstate["infra_attempts"]
        fc = out["failure_class"]
        cand["stage_status"] = fc
        cand["infra_retry_count"] = cand.get("infra_retry_count", 0) + 1
        cand["updated_at"] = utc()
        log("%s validation %s attempt=%d failure_class=%s" % (stage, cid, infra_attempts, fc))
        log_event(state, "validation_failure_classified", candidate_id=cid,
                  code_sha=sha, stage=stage, event_result=fc,
                  attempt=infra_attempts, detail=str(out.get("log"))[-200:])
        cell_fail = ("FAILED_RESULT_VALIDATION"
                     if fc in (R.IDENTITY_INVALID, R.RESULT_INVALID, R.GUARD_FAILED)
                     else "FAILED_INFRA")
        try:
            _live().fail_stage_cells(cand, stage, cell_fail,
                                     error="%s: %s" % (fc, str(out.get("log"))[-160:]),
                                     then_retrying=True)
            live_sync_candidate(cand, stage,
                                error="%s validation failure %s attempt=%d; retry same candidate" % (
                                    stage, fc, infra_attempts))
            live_card(cand)
        except Exception as exc:  # noqa: BLE001
            log("live validation failure cells warning: %r" % (exc,))
        delay = backoff[min(infra_attempts - 1, len(backoff) - 1)]
        if infra_attempts >= retire_after:
            log_event(state, "validation_infra_paused", candidate_id=cid, stage=stage,
                      code_sha=sha, event_result="PAUSED_INFRA", attempt=infra_attempts)
            live_event("VALIDATION_INFRA_PAUSED", candidate_id=cid, stage=stage,
                       code_sha=sha, outcome="PAUSED_INFRA",
                       details={"attempts": infra_attempts})
            delay = max(delay, 3600)
        cand["retry_after_epoch"] = time.time() + delay
        cand["status"] = "stage30_running" if stage == "30ep" else "stage200_running"
        exp_rec["state"] = "INFRA_RETRYING"
        save_state(state)
        write_candidate_report(cand)
        return
    res = out["result"]
    gi = R.evaluate_gate(stage, res, C.CFG, policy=policy)
    if gi["verdict"] not in (R.STAGE_PASSED, R.ALGORITHM_GATE_FAILED):
        vstate["infra_attempts"] = int(vstate.get("infra_attempts", 0)) + 1
        infra_attempts = vstate["infra_attempts"]
        cand["stage_status"] = gi["verdict"]
        log_event(state, "validation_artifact_invalid", candidate_id=cid,
                  code_sha=sha, stage=stage,
                  event_result=gi["verdict"], reasons=gi.get("reasons"))
        try:
            _live().fail_stage_cells(cand, stage, "FAILED_RESULT_VALIDATION",
                                     error="artifact invalid: %s" % gi["verdict"],
                                     then_retrying=True)
            live_event("VALIDATION_ARTIFACT_INVALID", candidate_id=cid, stage=stage,
                       code_sha=sha, outcome=gi["verdict"],
                       error="; ".join(str(x) for x in (gi.get("reasons") or []))[:400],
                       details={"attempt": infra_attempts,
                                "classification": "RESULT_VALIDATION_FAILURE",
                                "retry_same_candidate": True})
            live_sync_candidate(cand, stage,
                                error="%s artifact invalid %s; retry" % (stage, gi["verdict"]))
            live_card(cand)
        except Exception as exc:  # noqa: BLE001
            log("live artifact invalid warning: %r" % (exc,))
        cand["retry_after_epoch"] = time.time() + backoff[min(infra_attempts - 1, len(backoff) - 1)]
        cand["status"] = "stage30_running" if stage == "30ep" else "stage200_running"
        exp_rec["state"] = "RESULT_INVALID"
        save_state(state)
        return
    _finalize_validation_success(state, cand, stage, res, gi, policy, exp_rec)
    save_state(state)


def _finalize_validation_success(state, cand, stage, res, gi, policy, exp_rec=None):
    """Gate/evidence/decision finalization for a valid 30ep/200ep artifact."""
    cid = cand["id"]
    sha = cand.get("candidate_sha")
    run_state = "RUNNING_30EP" if stage == "30ep" else "RUNNING_200EP"
    fin_state = "FINALIZING_30EP" if stage == "30ep" else "FINALIZING_200EP"
    arch_state = "ARCHIVING_30EP" if stage == "30ep" else "ARCHIVING_200EP"
    eval_state = "EVALUATING_30EP_GATE" if stage == "30ep" else "EVALUATING_200EP_GATE"
    live_transition(state, fin_state)
    summary = summarize_validation(res)
    summary.update({
        "gate_verdict": gi["verdict"], "gate_reasons": gi.get("reasons"),
        "gate_policy": policy, "vector": gi.get("vector") or {},
        "seeds": res.get("seeds"), "evidence_scope": res.get("evidence_scope"),
        "artifact": str(LIFECYCLE / "validation" / cid / stage / "result.json"),
        "gate_rule": res.get("gate_rule"),
    })
    key = "stage30" if stage == "30ep" else "stage200"
    try:
        _live().complete_stage_cells(cand, stage, res, trial_sha=sha)
        live_sync_candidate(cand, stage)
    except Exception as exc:  # noqa: BLE001
        log("live complete cells warning: %r" % (exc,))
    live_event("STAGE_FINALIZED", candidate_id=cid, stage=stage, code_sha=sha,
               outcome="metrics_computed",
               details={"vector": gi.get("vector") or {}, "seeds": res.get("seeds"),
                        "deltas": summary.get("delta") or {}, "coverage": summary.get("coverage") or {},
                        "gate_verdict_precheck": gi["verdict"],
                        "cells": [list(x) for x in SM.cells_for_stage(stage, C.CFG)]})
    report_p = LIFECYCLE / "validation" / cid / stage / "report.md"
    live_transition(state, arch_state)
    ev = sync_stage_evidence_blocking(
        state, cand, stage, res=res,
        report_path=str(report_p) if report_p.is_file() else None,
        meta_extra={"label": "stage_passed" if gi["verdict"] == R.STAGE_PASSED else "stage_failed",
                    "notes": {"gate_verdict": gi["verdict"], "gate_reasons": gi.get("reasons")}})
    if ev.get("ok"):
        try:
            live_evidence("ARCHIVED", cand, stage,
                          commit=ev.get("remote_commit") or ev.get("commit"), force=True)
        except Exception as exc:  # noqa: BLE001
            log("live evidence archived warning: %r" % (exc,))
    cand.pop("evidence_sync_pending", None)
    live_transition(state, eval_state)
    # Evidence-gate binding retry loop (bounded; no experiment relaunch).
    for _try in range(25):
        try:
            res, gi_after, bind_extra = _verified_evidence_gate(stage, policy, ev, cand, res, gi)
            break
        except EvidenceBindingError as exc:
            log("%s Gate-Evidence binding mismatch for %s; will retry sync/decision without promoting: %s" % (
                stage, cid, exc))
            log_event(state, "gate_evidence_binding_mismatch", candidate_id=cid, stage=stage,
                      error=str(exc)[:400])
            cand["evidence_binding_retries"] = int(cand.get("evidence_binding_retries") or 0) + 1
            save_state(state)
            if cand["evidence_binding_retries"] > 20:
                raise RuntimeError("Gate-Evidence binding repeatedly mismatched for %s %s" % (cid, stage))
            time.sleep(_evidence_retry_sleep())
    else:
        raise RuntimeError("Gate-Evidence binding retry loop exhausted for %s %s" % (cid, stage))
    summary.update({
        "gate_verdict": gi_after["verdict"], "gate_reasons": gi_after.get("reasons"),
        "vector": gi_after.get("vector") or gi.get("vector") or {},
    })
    summary.update(_v4_gate_fields(gi_after, stage))
    cand["stage_status"] = gi_after["verdict"]
    cand["%s_summary" % key] = summary
    cand["updated_at"] = utc()
    log_event(state, "stage_gate_evaluated", candidate_id=cid, code_sha=sha,
              stage=stage, event_result=gi_after["verdict"], vector=gi_after.get("vector"),
              reasons=gi_after.get("reasons"))
    dec = None
    for _try in range(25):
        try:
            try:
                _live().archive_stage_cells(cand, stage)
            except Exception as exc:  # noqa: BLE001
                log("live archive cells warning: %r" % (exc,))
            dec = _live().record_decision(
                cand, stage, gi_after,
                summary={"delta": summary.get("delta"), "coverage": summary.get("coverage"),
                         "seeds": res.get("seeds")},
                evidence=ev,
                meta={"epochs": int(C.CFG["stages"][stage]["epochs"]),
                      "gate_rule": res.get("gate_rule"),
                      **_decision_binding_meta(res, gi_after, stage, policy, ev=ev, extra=bind_extra)})
            live_event("DECISION_PUBLISHED", candidate_id=cid, stage=stage, code_sha=sha,
                       evidence_commit=(dec.get("evidence_sync") or {}).get("commit"),
                       outcome=dec.get("verdict"),
                       details={"decision_id": dec.get("decision_id"),
                                "gate_pass": dec.get("gate_pass")})
        except Exception as exc:  # noqa: BLE001
            log("live decision warning: %r" % (exc,))
            dec = None
        if dec and dec.get("decision_id"):
            break
        log("%s decision for %s was NOT persisted; blocking promotion/finalization and retrying" % (stage, cid))
        cand["decision_persist_retries"] = int(cand.get("decision_persist_retries") or 0) + 1
        save_state(state)
        if cand["decision_persist_retries"] > 20:
            raise RuntimeError("decision persist repeatedly failed for %s %s" % (cid, stage))
        time.sleep(_evidence_retry_sleep())
    if exp_rec is not None:
        exp_rec["state"] = "GATE_EVALUATED"
    if stage == "30ep":
        if gi_after["verdict"] == R.STAGE_PASSED:
            cand["status"] = "stage200_running"
            _set_lane_state(state, _lane_of_candidate(state, cand), "200EP")
            save_state(state)
            write_candidate_report(cand)
            live_transition(state, "RUNNING_200EP")
            live_event("CANDIDATE_PROMOTED", candidate_id=cid, stage="30ep",
                       code_sha=sha,
                       evidence_commit=ev.get("remote_commit") or ev.get("commit"),
                       outcome=R.STAGE_PASSED,
                       details={"next_stage": "200ep",
                                "next_seeds": R.seed_policy_for_stage("200ep", C.CFG),
                                "vector": gi_after.get("vector") or {}})
            live_sync_candidate(cand, "200ep")
            live_card(cand)
            log("candidate %s passed 30ep -> stage200" % cid)
        else:
            cand["status"] = "stage30_failed"
            cand["failure_reason"] = "30ep confirmation gate failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 30ep gate: deltas %s coverage %s reasons=%s" % (
                cid, json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]),
                "; ".join(gi_after["reasons"])[:400])
            _ln = _lane(state, _lane_of_candidate(state, cand))
            _ln["last_failed_candidate"] = cid
            _ln["current_candidate"] = None
            _ln["pending_postmortem"] = cid
            _set_lane_state(state, _lane_of_candidate(state, cand), "POSTMORTEM")
            _lane_error_set(state, _lane_of_candidate(state, cand), cid, "30ep",
                            R.ALGORITHM_GATE_FAILED, cand["failure_reason"],
                            evidence_ref=(ev.get("remote_commit") or ev.get("commit")) if isinstance(ev, dict) else None)
            cand["postmortem_stage"] = "30ep"
            cand["postmortem_verdict"] = R.ALGORITHM_GATE_FAILED
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "candidate_algorithm_failed", candidate_id=cid,
                      code_sha=sha, stage="30ep",
                      event_result=R.ALGORITHM_GATE_FAILED)
            live_transition(state, "CREATING_NEXT_CANDIDATE")
            live_event("CANDIDATE_ARCHIVED", candidate_id=cid, stage="30ep",
                       code_sha=sha,
                       evidence_commit=ev.get("remote_commit") or ev.get("commit"),
                       outcome=R.ALGORITHM_GATE_FAILED,
                       details={"failure_reason": cand["failure_reason"],
                                "deltas": summary["delta"], "coverage": summary["coverage"]})
            live_sync_candidate(cand, "30ep", error=cand["failure_reason"])
            live_card(cand)
            log("candidate %s failed 30ep" % cid)
    else:
        if gi_after["verdict"] == R.STAGE_PASSED:
            cand["status"] = "accepted"
            _set_lane_state(state, _lane_of_candidate(state, cand), "IDLE")
            state["status"] = "ACCEPTED"
            state["accepted"] = {"candidate_id": cid, "sha": sha, "at": utc(),
                                 "vector": gi_after.get("vector")}
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "research_accepted", candidate_id=cid,
                      code_sha=sha, stage="200ep",
                      event_result=R.STAGE_PASSED, vector=gi_after.get("vector"))
            live_transition(state, "SUCCESS")
            live_event("RESEARCH_ACCEPTED", candidate_id=cid, stage="200ep",
                       code_sha=sha,
                       evidence_commit=ev.get("remote_commit") or ev.get("commit"),
                       outcome=R.STAGE_PASSED,
                       details={"accepted": True,
                                "all_six_mean_deltas_positive":
                                    all(float(v) > 0 for v in (gi_after.get("vector") or {}).values())
                                    and len(gi_after.get("vector") or {}) == 6,
                                "vector": gi_after.get("vector") or {},
                                "deltas": summary["delta"], "coverage": summary["coverage"],
                                "decision_id": (dec or {}).get("decision_id")})
            live_sync_candidate(cand, "200ep")
            live_card(cand)
            log("RESEARCH_ACCEPTED: candidate %s sha=%s" % (cid, sha))
        else:
            cand["status"] = "stage200_failed"
            cand["failure_reason"] = "200ep final acceptance failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 200ep gate: deltas %s coverage %s reasons=%s" % (
                cid, json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]),
                "; ".join(gi_after["reasons"])[:400])
            _ln = _lane(state, _lane_of_candidate(state, cand))
            _ln["last_failed_candidate"] = cid
            _ln["current_candidate"] = None
            _ln["pending_postmortem"] = cid
            _set_lane_state(state, _lane_of_candidate(state, cand), "POSTMORTEM")
            _lane_error_set(state, _lane_of_candidate(state, cand), cid, "200ep",
                            R.ALGORITHM_GATE_FAILED, cand["failure_reason"],
                            evidence_ref=(ev.get("remote_commit") or ev.get("commit")) if isinstance(ev, dict) else None)
            cand["postmortem_stage"] = "200ep"
            cand["postmortem_verdict"] = R.ALGORITHM_GATE_FAILED
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "candidate_algorithm_failed", candidate_id=cid,
                      code_sha=sha, stage="200ep",
                      event_result=R.ALGORITHM_GATE_FAILED)
            live_transition(state, "CREATING_NEXT_CANDIDATE")
            live_event("CANDIDATE_ARCHIVED", candidate_id=cid, stage="200ep",
                       code_sha=sha,
                       evidence_commit=ev.get("remote_commit") or ev.get("commit"),
                       outcome=R.ALGORITHM_GATE_FAILED,
                       details={"failure_reason": cand["failure_reason"],
                                "deltas": summary["delta"], "coverage": summary["coverage"]})
            live_sync_candidate(cand, "200ep", error=cand["failure_reason"])
            live_card(cand)
            log("candidate %s failed 200ep -> next candidate" % cid)


def request_graceful_stop(lifecycle_dir, reason="user_requested_stop"):
    """Create a stop-request file; Controller consumes it without deleting history."""
    p = pathlib.Path(lifecycle_dir) / "STOP_CONTROLLER"
    C.write_json_atomic(p, {"reason": str(reason), "requested_utc": utc()})
    return str(p)


def _signal_stop_handler(signum, frame):
    global _STOP_REASON
    _STOP_REASON = "signal_%s" % int(signum)
    _STOP_EVENT.set()


def _consume_stop_file():
    p = LIFECYCLE / "STOP_CONTROLLER"
    if not p.is_file():
        return None
    reason = "stop_file"
    try:
        info = json.loads(p.read_text(encoding="utf-8"))
        reason = str(info.get("reason") or reason)
    except Exception:
        pass
    try:
        os.replace(str(p), str(LIFECYCLE / ("STOP_CONTROLLER.consumed.%s" % time.strftime("%H%M%S"))))
    except Exception:
        pass
    return reason


def run_startup_recovery_audit(state, previous_run_id=None):
    """Ledger + queue + candidate reconciliation at startup (fail closed)."""
    lv = _live()
    audit = {}
    try:
        audit["ledger"] = lv.audit_event_ledger(repair=True, create_baseline=True)
    except Exception as exc:
        audit["ledger"] = {"ok": False, "errors": ["ledger audit raised: %r" % exc]}
    qr = []
    life = LIFECYCLE
    for lid in _lane_ids(state, include_disabled=True):
        ln = _lane(state, lid)
        ev_id = ln.get("evolve_task_id")
        if ev_id and SA.read_task(life, ev_id) is None:
            ln["evolve_task_id"] = None
            qr.append("cleared dangling evolve_task_id %s in lane %s (task JSON missing)" % (ev_id, lid))
        cid = ln.get("current_candidate")
        if cid and cid not in (state.get("candidates") or {}):
            ln["current_candidate"] = None
            qr.append("cleared current_candidate %s in lane %s missing from candidates map" % (cid, lid))
            cid = None
        if cid:
            cand = state["candidates"][cid]
            if cand.get("status") == "agent_waiting":
                tid = cand.get("agent_task_id")
                trec = SA.read_task(life, tid) if tid else None
                if tid and trec is None:
                    cand["status"] = "new"
                    qr.append("reset %s agent_waiting->new because task %s JSON missing" % (cid, tid))
                elif trec is not None and trec.get("status") == "done":
                    qr.append("%s task %s already done; output will be consumed normally" % (cid, tid))
        # Evidence records must reference locally resolvable commit objects (or fetchable remote).
    ev_missing = []
    for _cid, _stg_map in (state.get("evidence_archive") or {}).items():
        for stg, erv in (_stg_map or {}).items():
            rc_commit = (erv or {}).get("remote_commit")
            if (erv or {}).get("ok") and rc_commit:
                proc = subprocess.run(["git", "cat-file", "-e", "%s^{commit}" % rc_commit],
                                      cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                if proc.returncode != 0:
                    ev_missing.append("%s/%s:%s" % (_cid, stg, str(rc_commit)[:12]))
    audit["evidence_commit_missing_local_count"] = len(ev_missing)
    if ev_missing:
        audit["evidence_commit_missing_local_sample"] = ev_missing[:5]
    audit["deferred_evidence_pending_count"] = len(_pending_deferred_evidence(state))
    audit["queue_reconcile"] = qr
    audit["resumed_from_run_id"] = previous_run_id
    audit["checked_utc"] = utc()
    state["recovery_audit"] = audit
    return bool((audit.get("ledger") or {}).get("ok")), audit


def _enter_recovery_required(state, reason, audit=None):
    state["status"] = "RECOVERY_REQUIRED"
    state["pause_reason"] = reason
    if audit is not None:
        state["recovery_audit"] = audit
    try:
        live_transition(state, "PAUSED", force=True, detail={"reason": "recovery_required"})
        live_event("RECOVERY_REQUIRED", outcome="RECOVERY_REQUIRED", error=str(reason)[:600],
                   details={"audit_ok": bool((audit or {}).get("ledger", {}).get("ok", True))})
    except Exception:
        pass
    save_state(state)
    try:
        live_maybe_publish(force=True)
    except Exception:
        pass
    log("RECOVERY_REQUIRED: %s (auto-promotion disabled)" % reason)


def _cancel_active_experiments_for_stop(state):
    """Stop: cancel all active experiments; unconfirmed kill => QUARANTINED."""
    try:
        sup = _supervisor()
        for eid, rec in list((state.get("experiments") or {}).items()):
            if not isinstance(rec, dict):
                continue
            if rec.get("state") in _EXP_TERMINAL_STATES or rec.get("completion_handled"):
                continue
            dead = sup.cancel(eid, grace=2.0,
                              expected_start_epoch=rec.get("process_start_epoch"),
                              containment=rec.get("containment"))
            rec["cancel_outcome"] = (dead.to_dict() if isinstance(dead, ES.KillResult)
                                     else {"confirmed_dead": bool(dead)})
            if dead:
                rec["state"] = "CANCELLED"
                rec["cancel_confirmed_dead"] = True
                rec["cancelled_utc"] = utc()
                rec["completion_handled"] = True
            else:
                rec["cancel_confirmed_dead"] = False
                _quarantine_experiment(state, rec, "stop_cancel_unconfirmed")
        save_state(state)
    except Exception as exc:  # noqa: BLE001
        log("cancel active experiments warning: %r" % (exc,))


def _step_lane(state, lane_id):
    """Advance one lane's candidate state machine by at most one non-blocking step.

    Returns True if the step did bounded wait work (so the main loop skips the
    idle sleep once).
    """
    ln = _lane(state, lane_id)
    if not ln.get("enabled"):
        return False
    if isinstance(ln.get("sibling_group"), dict) and ln["sibling_group"].get("phase") != "done":
        return _step_sibling_group(state, lane_id)
    stepped = False
    cid = ln.get("current_candidate")
    pm = ln.get("pending_postmortem")
    if pm and _fused_evolve_enabled() and ln.get("evolve_task_id"):
        maybe_run_evolve(state, lane_id=lane_id)
        return False
    if not cid and pm:
        cand_pm = (state.get("candidates") or {}).get(pm) or {}
        if not cand_pm.get("postmortem_done"):
            if _fused_evolve_enabled():
                maybe_run_evolve(state, lane_id=lane_id)
            else:
                maybe_run_postmortem(state, lane_id=lane_id)
            return False
        ln["pending_postmortem"] = None
        ln["evolve_task_id"] = None
        save_state(state)
    if not cid:
        cand = pick_next_from_failure(state, lane_id=lane_id)
    else:
        cand = state["candidates"].get(cid)
        if cand is None:
            ln["current_candidate"] = None
            save_state(state)
            return False
    st = cand["status"]
    if st == "new" and pm and _fused_evolve_enabled() and cand.get("evolve_pending_postmortem"):
        maybe_run_evolve(state, lane_id=lane_id)
        return True
    if st == "new":
        run_agent_candidate(state, cand)
    elif st == "agent_running":
        cand["status"] = "new"
        save_state(state)
    elif st == "agent_waiting":
        poll_agent_waiting(state, cand)
    elif st == "agent_retry":
        ra = float(cand.get("retry_after_epoch") or 0)
        if ra > time.time():
            _sleep_interruptible(min(10.0, ra - time.time()))
            stepped = True
        elif pm and _fused_evolve_enabled() and cand.get("evolve_pending_postmortem"):
            # Dual/evolve bundle was rejected before postmortem landed: retry the
            # FUSED evolve task (not a standalone candidate task) so the pending
            # postmortem and two variants land together.
            cand.pop("retry_after_epoch", None)
            save_state(state)
            maybe_run_evolve(state, lane_id=lane_id)
            return True
        else:
            cand.pop("retry_after_epoch", None)
            cand["status"] = "new"
            save_state(state)
    elif st == "stage10_running":
        if float(cand.get("retry_after_epoch") or 0) > time.time():
            return False
        _eid = cand.get("active_experiment_id")
        _rec = (state.get("experiments") or {}).get(_eid) if _eid else None
        if not (isinstance(_rec, dict) and _rec.get("state") not in (
                "GATE_EVALUATED", "RESULT_INVALID", "CANCELLED", "QUARANTINED",
                "TIMEOUT", "INFRA_RETRYING")):
            _launch_stage10_experiment(state, cand)
    elif st == "stage10_verify_retry":
        ra = float(cand.get("retry_after_epoch") or 0)
        if ra > time.time():
            _sleep_interruptible(min(10.0, ra - time.time()))
            stepped = True
        else:
            cand.pop("retry_after_epoch", None)
            cand["status"] = "stage10_running"
            save_state(state)
    elif st == "stage10_paused":
        state["status"] = "PAUSED_INFRA_RETRY_EXHAUSTED"
        state["pause_reason"] = "10ep verification retries exhausted for %s (%s)" % (
            cand["id"], cand.get("stage_status"))
        save_state(state)
    elif st == "stage10_sync_pending":
        resume_stage10_sync_pending(state, cand)
    elif st == "stage10_infra_retry":
        cand["status"] = "stage10_verify_retry"
        save_state(state)
    elif st == "stage30_running":
        validate_step(state, cand, "30ep")
    elif st == "stage200_running":
        validate_step(state, cand, "200ep")
    elif st == "experiment_quarantined":
        state["status"] = "PAUSED_EXPERIMENT_QUARANTINED"
        state["pause_reason"] = cand.get("failure_reason") or "experiment process state unknown (quarantined)"
        save_state(state)
    elif st == "accepted":
        state["status"] = "ACCEPTED"
        live_transition(state, "SUCCESS")
        save_state(state)
    elif st.endswith("_failed"):
        if ln.get("current_candidate"):
            ln["current_candidate"] = None
            save_state(state)
    elif st == "agent_paused":
        state["status"] = "PAUSED_AGENT_BLOCKED"
        state["pause_reason"] = cand.get("failure_reason") or "native agent blocked"
        save_state(state)
    else:
        raise RuntimeError("unknown candidate status %r" % st)
    return stepped


def main():
    global ACTIVE_STATE
    LIFECYCLE.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    state = load_state()
    if state is None:
        foundation = C.git_head()
        state = {
            "schema": 3, "schema_version": 3,
            "gate_policy_version": str(C.CFG.get("gate_policy_version") or "v3_strict"),
            "policy_version": "v3_stage_dependent", "controller_state": "IDLE",
            "created_at": utc(), "updated_at": utc(), "pid": os.getpid(),
            "status": "RUNNING", "foundation_sha": foundation,
            "foundation_checkpoint": {"candidate_id": "foundation", "sha": foundation,
                                      "kind": "foundation", "vector": {}},
            "best_checkpoint": {"sha": foundation, "search_score": -1e9, "candidate_id": "foundation",
                                "kind": "foundation", "updated_at": utc()},
            "development_parent": {"sha": foundation, "candidate_id": "foundation", "vector": {}},
            "pareto_archive": [], "evidence_archive": {},
            "next_index": 1, "current_candidate": None, "candidates": {}, "accepted": None,
            "lanes": {"A": _new_lane("A", enabled=True), "B": _new_lane("B", enabled=False)},
            "controller_error": None, "main_loop_iteration": 0, "experiments": {},
        }
    else:
        state = migrate_state(state)
        live, why = detect_live_controller(state)
        if live:
            print("another lifecycle controller is alive (pid %s run_id %s, %s); exiting" % (
                (state.get("controller") or {}).get("pid"), (state.get("controller") or {}).get("run_id"), why))
            return 0
        if state.get("controller") or state.get("pid"):
            log_event(state, "controller_takeover",
                      previous_pid=state.get("pid"),
                      previous_run_id=(state.get("controller") or {}).get("run_id"),
                      event_result=why)

    status = str(state.get("status") or "")
    try:
        ensure_controller_pin_consistency()
    except RuntimeError as exc:
        log("CONTROLLER PIN INCONSISTENCY (fail-closed): %s" % exc)
        return 3
    if status == "STOPPED_BY_SESSION":
        # Explicit Controller start after a clean session stop = user authorization to resume.
        log("resuming from clean session stop (shutdown_reason=%s); running startup recovery audit" % (
            state.get("shutdown_reason")))
        state["status"] = "RUNNING"
        status = "RUNNING"
    if status != "RUNNING":
        # Paused/stopped/accepted/blocked: publish an offline snapshot without
        # claiming a live controller heartbeat, then exit cleanly.
        try:
            lv = _live()
            lv.attach_state(state)
            lv.sync_from_legacy(state, controller_alive=False)
            lv.write_dashboard(state)
            res = lv.publish(force=True, reason="controller_offline_startup_%s" % status)
            log("controller not started: status=%s (live snapshot published=%s status=%s)" % (
                status, res.get("ok"), res.get("status")))
        except Exception as exc:  # noqa: BLE001
            log("offline snapshot warning: %r" % (exc,))
        return 0

    previous_run_id = (state.get("controller") or {}).get("run_id")
    start_controller_identity(state)
    state["resume_from_run_id"] = previous_run_id if previous_run_id != state["controller"]["run_id"] else state.get("resume_from_run_id")
    state["predecessor_run_id"] = previous_run_id
    state["controller_process_start_time"] = utc()
    state["session_id"] = (os.environ.get("CODEBUDDY_SESSION_ID") or os.environ.get("WORKBUDDY_SESSION_ID") or None)
    state["shutdown_reason"] = None
    state["controller_state"] = "RECOVERING"
    save_state(state)
    ACTIVE_STATE = state
    log("lifecycle controller start pid=%s controller_run_id=%s status=%s" % (
        os.getpid(), state["controller"]["run_id"], state["status"]))
    log_event(state, "controller_started", event_result="RUNNING",
              gate_policy_version=state.get("gate_policy_version"),
              head=C.git_head(), branch=C.git_branch(),
              resume_from_run_id=state.get("resume_from_run_id"))
    for _sig in (getattr(signal, "SIGINT", None), getattr(signal, "SIGTERM", None),
                 getattr(signal, "SIGBREAK", None)):
        if _sig is not None:
            try:
                signal.signal(_sig, _signal_stop_handler)
            except Exception:
                pass
    refresh_cfg()
    try:
        lv = _live()
        lv.attach_state(state)
        lv.sync_from_legacy(state, controller_alive=True)
        lv.bootstrap(state, controller_alive=True)
    except Exception as exc:  # noqa: BLE001
        log("live bootstrap warning: %r" % (exc,))
    threading.Thread(target=_heartbeat_loop, args=(state,), daemon=True).start()
    start_publish_worker()
    try:
        reconcile_startup(state)
    except Exception as exc:  # noqa: BLE001
        log("startup reconciliation warning: %r" % (exc,))
    ok_rec, rec_audit = run_startup_recovery_audit(state, previous_run_id=state.get("resume_from_run_id"))
    if not ok_rec:
        _enter_recovery_required(state, "startup ledger integrity audit failed: %s" % (
            (rec_audit.get("ledger") or {}).get("errors") or [])[:5], audit=rec_audit)
        return 3
    live_transition(state, "IDLE")
    save_state(state)

    last_ledger_audit = time.time()
    last_pending_refresh = time.time()
    loop = 0
    while True:
        loop += 1
        refresh_cfg()
        write_heartbeat(state)
        # ---- Research memory freshness watchdog (decoupled from fused postmortem) ----
        _maybe_sync_memory_outcome(state)
        # ---- Deferred GitHub evidence sync outbox (bounded backoff; never blocks research) ----
        try:
            _retry_deferred_evidence_sync(state)
        except Exception as exc:  # noqa: BLE001
            log("deferred evidence sync warning: %r" % (exc,))
        # ---- Pending task frontier/snapshot freshness (~20s; pending only) ----
        if time.time() - last_pending_refresh >= 20.0:
            last_pending_refresh = time.time()
            try:
                _refresh_pending_contexts(state)
            except Exception as exc:  # noqa: BLE001
                log("pending context refresh warning: %r" % exc)
        # ---- Graceful session stop (SIGINT/SIGTERM or STOP_CONTROLLER file) ----
        stop_reason = _consume_stop_file()
        if _STOP_EVENT.is_set() or stop_reason:
            _cancel_active_experiments_for_stop(state)
            state["status"] = "STOPPED_BY_SESSION"
            state["shutdown_reason"] = _STOP_REASON or stop_reason or "graceful_stop"
            live_transition(state, "STOPPED", force=True, detail={"reason": state["shutdown_reason"]})
            live_event("CONTROLLER_STOPPED", outcome="STOPPED", error=None,
                       details={"reason": state["shutdown_reason"], "clean": True,
                                "candidate": _lane(state, "A").get("current_candidate")})
            save_state(state)
            live_maybe_publish(force=True)
            _PUBLISH_STOP.set()
            log("controller stopped cleanly: reason=%s; state persisted; GPU jobs/leases preserved" % state["shutdown_reason"])
            return 0
        # ---- Periodic ledger integrity check (every 60s; blocks promotion on corruption) ----
        if time.time() - last_ledger_audit >= 60.0:
            last_ledger_audit = time.time()
            try:
                la = _live().audit_event_ledger(repair=False, create_baseline=False)
                if la.get("ok") is False:
                    _enter_recovery_required(state, "runtime ledger integrity audit failed: %s" % (
                        (la.get("errors") or [])[:4]), audit={"ledger": la})
                    return 3
            except Exception as exc:
                log("ledger periodic audit warning: %r" % exc)
        # ---- Brain control interface (simple polled local file) ----
        ctl_req = SM.read_brain_control(LIFECYCLE, C.CFG)
        if ctl_req.get("stop_requested") and state["status"] != "STOPPED_BY_BRAIN":
            _cancel_active_experiments_for_stop(state)
            state["status"] = "STOPPED_BY_BRAIN"
            state["stop_reason"] = "brain stop_requested: %s" % (ctl_req.get("stop_reason") or "")
            live_transition(state, "STOPPED", detail={"reason": "brain_stop"})
            live_event("BRAIN_STOP", outcome="STOPPED",
                       details={"reason": ctl_req.get("stop_reason")})
            save_state(state)
            live_maybe_publish(force=True)
            log("controller stopped by brain_control")
            return 0
        if ctl_req.get("hold_requested") and state["status"] != "PAUSED_BY_BRAIN":
            state["status"] = "PAUSED_BY_BRAIN"
            state["hold_reason"] = ctl_req.get("hold_reason")
            prev = state.get("controller_state") or _live()._current.get("controller_status")
            live_transition(state, "PAUSED", detail={"reason": "brain_hold", "resume_state": prev})
            live_event("BRAIN_HOLD", outcome="PAUSED",
                       details={"reason": ctl_req.get("hold_reason"), "resume_state": prev})
            save_state(state)
            log("controller held by brain_control")
        if state["status"] == "PAUSED_BY_BRAIN":
            try:
                live = _live()
                live.attach_state(state)
                live.heartbeat(controller_status="PAUSED", process_alive=True)
                live.maybe_publish()
            except Exception:
                pass
            if ctl_req.get("hold_requested"):
                time.sleep(5)
                continue
            state["status"] = "RUNNING"
            live_transition(state, "IDLE", detail={"reason": "brain_resume"})
            live_event("BRAIN_RESUME", outcome="RUNNING")
            save_state(state)
            log("controller resumed after brain hold")
            continue
        if (state["status"] in ("BLOCKED",) or (state["status"] == "ACCEPTED" and not _has_active_sibling_group(state))
                or str(state["status"]).startswith("PAUSED")
                or str(state["status"]).startswith("STOPPED")):
            live_maybe_publish(force=True)
            log("controller exits with status %s%s" % (
                state["status"],
                (" (%s)" % state.get("pause_reason")) if state.get("pause_reason") else ""))
            return 0
        had_error = False
        stepped = False
        try:
            state["main_loop_iteration"] = int(state.get("main_loop_iteration") or 0) + 1
            state["main_loop_last_iter_utc"] = utc()
            try:
                _poll_experiments(state)
            except Exception as exc:  # noqa: BLE001
                log("experiment poll warning: %r" % (exc,))
            try:
                _maybe_handle_manual_research(state)
            except Exception as exc:  # noqa: BLE001
                log("manual research handler warning: %r" % (exc,))
            for _lid in _lane_ids(state):
                if _step_lane(state, _lid):
                    stepped = True
        except Exception as exc:  # noqa: BLE001
            had_error = True
            state["consecutive_errors"] = state.get("consecutive_errors", 0) + 1
            log("CONTROLLER EXCEPTION #%d: %s\n%s" % (
                state["consecutive_errors"], exc, traceback.format_exc()[-1500:]))
            try:
                log_event(state, "controller_exception", event_result="error", error=str(exc)[:300])
                save_state(state)
                live_event("CONTROLLER_EXCEPTION", outcome="error", error=str(exc)[:300],
                           details={"consecutive_errors": state["consecutive_errors"]})
                live_transition(state, "ERROR_RECOVERY", error=str(exc)[:300])
            except Exception:
                pass
            if state["consecutive_errors"] >= 12:
                state["status"] = "BLOCKED"
                state["blocked_reason"] = "controller exception loop: %s" % exc
                log("INFRA BLOCKED after repeated exceptions: %s" % exc)
                try:
                    save_state(state)
                    live_event("CONTROLLER_BLOCKED", outcome="BLOCKED",
                               error=state["blocked_reason"])
                    live_transition(state, "PAUSED", detail={"reason": "exception_loop_blocked"})
                except Exception:
                    pass
                try:
                    live_maybe_publish(force=True)
                except Exception:
                    pass
                return 2
        if not had_error:
            state["consecutive_errors"] = 0
            if not stepped:
                time.sleep(_loop_idle_sleep())
        else:
            time.sleep(min(60, 10 * (2 ** min(state["consecutive_errors"] - 1, 3))))
        try:
            live_cs = (getattr(_live(), "_current", {}) or {}).get("controller_status")
            if live_cs and _LAST_SAVED_CS != live_cs:
                save_state(state)
        except Exception:
            pass
        try:
            live_maybe_publish()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
