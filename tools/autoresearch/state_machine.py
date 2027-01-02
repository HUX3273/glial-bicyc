#!/usr/bin/env python3
"""Explicit Autoresearch state machine + GitHub live observation interface.

Policy v4 (Autoresearch State Machine, GitHub Observability & Synchronization
Timing, 2026-12-22) extends policy v3 (stage-dependent seeds + mandatory
verified evidence sync).  Three independent dimensions are tracked:

  * controller state  (what the controller is doing)
  * experiment cell   (which protocol/seed cell of a stage is running/done)
  * evidence state    (whether the stage evidence is archived/verified)

GitHub layout (branch ``autoresearch-live``, prefix ``research/h6_autoresearch/``)::

    LIVE/CURRENT_STATE.json      current snapshot (controller, candidate, cells, evidence)
    LIVE/HEARTBEAT.json          heartbeat written only by the live controller process
    LIVE/EVENT_LOG.jsonl         append-only event ledger (monotonic seq, uuid)
    LIVE/CURRENT_CANDIDATE.md    one-page current candidate card
    AUTORESEARCH_STATUS.md       human-readable dashboard for Research Brain
    candidate_cards/<CID>.md     per-candidate card (status, hypothesis, cells, gates)
    experiments/<CID>/<stage>/   summary.json + report.md pointing to the immutable
                                 evidence bundle commit on `autoresearch-evidence`
    decisions/candidate_gate_decisions.jsonl   append-only gate decision ledger
    decisions/final_acceptance.json             written only on final 200ep SUCCESS

Immutable experiment evidence (raw matrices, metrics, manifests, reports) lives
on the separate evidence branch (``autoresearch-evidence``) and is never mixed
with the frequently updated live snapshot files.

Design rules implemented here:
  * explicit controller/cell/evidence transition tables; invalid transitions
    raise ``InvalidTransition`` (lifecycle integration wraps them
    defensively so observability can never kill research, but tests assert
    the strict tables).
  * events are appended before the current-state snapshot is written; the
    event log is append-only and seq is monotonic across restarts.
  * the heartbeat is only written by a live process (``process_alive`` must be
    true); readers treat age > stale_seconds (default 900 s) as STALE.
  * publish uses in-memory git trees (no worktree/HEAD mutation), a local
    single-writer lock plus compare-and-swap check on the remote branch head,
    then a remote read-back byte comparison; failures leave local artifacts
    intact and record ``SYNC_PENDING`` for retry.
  * ``brain_control`` defaults to hold_requested=false / stop_requested=false;
    a missing file or field is never interpreted as stop.

The module has no GPU / training dependency; unit tests drive it with synthetic
fixtures and a local bare git repository as the remote.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import sys
import threading
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402
import evidence_sync as E  # noqa: E402

# --------------------------------------------------------------------------
# Vocabularies (authoritative)
# --------------------------------------------------------------------------
CONTROLLER_STATES = [
    "INITIALIZING", "RECOVERING", "IDLE", "DESIGNING_CANDIDATE",
    "IMPLEMENTING_CANDIDATE",
    "RUNNING_10EP", "FINALIZING_10EP", "ARCHIVING_10EP", "EVALUATING_10EP_GATE",
    "RUNNING_30EP", "FINALIZING_30EP", "ARCHIVING_30EP", "EVALUATING_30EP_GATE",
    "RUNNING_200EP", "FINALIZING_200EP", "ARCHIVING_200EP", "EVALUATING_200EP_GATE",
    "CREATING_NEXT_CANDIDATE", "SUCCESS", "PAUSED", "STOPPED", "ERROR_RECOVERY",
]

CELL_STATES = [
    "NOT_STARTED", "QUEUED", "RUNNING", "COMPLETED", "FAILED_INFRA",
    "FAILED_RESULT_VALIDATION", "RETRYING", "ARCHIVED",
]

EVIDENCE_STATES = [
    "NOT_CREATED", "GENERATING", "LOCAL_VALIDATED", "SYNC_PENDING",
    "PUSHED", "REMOTE_VERIFIED", "ARCHIVED",
]

TERMINAL_CONTROLLER_STATES = {"SUCCESS", "STOPPED"}

# Explicit controller transition table.  Same-state transitions are no-ops.
ALLOWED_TRANSITIONS = {
    "INITIALIZING": {"RECOVERING", "IDLE", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "RECOVERING": {"IDLE", "RUNNING_10EP", "RUNNING_30EP", "RUNNING_200EP",
                   "ARCHIVING_10EP", "ARCHIVING_30EP", "ARCHIVING_200EP",
                   "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "IDLE": {"DESIGNING_CANDIDATE", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "DESIGNING_CANDIDATE": {"IMPLEMENTING_CANDIDATE", "IDLE", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "IMPLEMENTING_CANDIDATE": {"RUNNING_10EP", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "RUNNING_10EP": {"FINALIZING_10EP", "ARCHIVING_10EP", "RUNNING_10EP",
                     "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "FINALIZING_10EP": {"ARCHIVING_10EP", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "ARCHIVING_10EP": {"ARCHIVING_10EP", "EVALUATING_10EP_GATE",
                       "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "EVALUATING_10EP_GATE": {"RUNNING_30EP", "CREATING_NEXT_CANDIDATE",
                             "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "RUNNING_30EP": {"FINALIZING_30EP", "ARCHIVING_30EP", "RUNNING_30EP",
                     "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "FINALIZING_30EP": {"ARCHIVING_30EP", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "ARCHIVING_30EP": {"ARCHIVING_30EP", "EVALUATING_30EP_GATE",
                       "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "EVALUATING_30EP_GATE": {"RUNNING_200EP", "CREATING_NEXT_CANDIDATE",
                             "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "RUNNING_200EP": {"FINALIZING_200EP", "ARCHIVING_200EP", "RUNNING_200EP",
                      "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "FINALIZING_200EP": {"ARCHIVING_200EP", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "ARCHIVING_200EP": {"ARCHIVING_200EP", "EVALUATING_200EP_GATE",
                        "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "EVALUATING_200EP_GATE": {"SUCCESS", "CREATING_NEXT_CANDIDATE",
                              "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "CREATING_NEXT_CANDIDATE": {"DESIGNING_CANDIDATE", "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "ERROR_RECOVERY": {"IDLE", "RUNNING_10EP", "RUNNING_30EP", "RUNNING_200EP",
                       "PAUSED", "STOPPED", "ERROR_RECOVERY"},
    "PAUSED": {"IDLE", "DESIGNING_CANDIDATE", "IMPLEMENTING_CANDIDATE",
               "RUNNING_10EP", "RUNNING_30EP", "RUNNING_200EP", "ARCHIVING_10EP",
               "ARCHIVING_30EP", "ARCHIVING_200EP", "STOPPED", "ERROR_RECOVERY"},
    "SUCCESS": set(),
    "STOPPED": set(),
}

CELL_TRANSITIONS = {
    "NOT_STARTED": {"QUEUED", "ARCHIVED", "FAILED_INFRA"},
    "QUEUED": {"RUNNING", "COMPLETED", "FAILED_INFRA", "FAILED_RESULT_VALIDATION",
               "RETRYING", "ARCHIVED"},
    "RUNNING": {"COMPLETED", "FAILED_INFRA", "FAILED_RESULT_VALIDATION", "RETRYING"},
    "COMPLETED": {"ARCHIVED"},
    "FAILED_INFRA": {"RETRYING", "QUEUED", "ARCHIVED"},
    "FAILED_RESULT_VALIDATION": {"RETRYING", "QUEUED", "ARCHIVED"},
    "RETRYING": {"QUEUED", "RUNNING", "ARCHIVED"},
    "ARCHIVED": set(),
}

EVIDENCE_TRANSITIONS = {
    "NOT_CREATED": {"GENERATING", "LOCAL_VALIDATED", "SYNC_PENDING"},
    "GENERATING": {"LOCAL_VALIDATED", "PUSHED", "SYNC_PENDING"},
    "LOCAL_VALIDATED": {"PUSHED", "REMOTE_VERIFIED", "SYNC_PENDING"},
    "PUSHED": {"REMOTE_VERIFIED", "SYNC_PENDING"},
    "REMOTE_VERIFIED": {"ARCHIVED"},
    "SYNC_PENDING": {"GENERATING", "LOCAL_VALIDATED", "PUSHED",
                     "REMOTE_VERIFIED", "ARCHIVED"},
    "ARCHIVED": set(),
}


class InvalidTransition(Exception):
    """Raised when a transition is not in the explicit transition table."""


def stage_of_state(status):
    for st in CONTROLLER_STATES:
        if status == st or status.endswith("_" + st) or status.startswith(st + "_"):
            pass
    for name, stage in (("10EP", "10ep"), ("30EP", "30ep"), ("200EP", "200ep")):
        if status and name in status:
            return stage
    return None


def cells_for_stage(stage, cfg=None):
    """Authoritative (protocol, seed) cells for a stage from stage_config."""
    cfg = cfg if cfg is not None else C.CFG
    seeds = R.seed_policy_for_stage(stage, cfg)
    return [("%s" % proto, int(seed)) for proto in R.PROTOCOLS for seed in seeds]


def cell_id(proto, seed):
    return "%s_s%d" % (proto, int(seed))


def _utc(ts=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts if ts is not None else time.time()))


def _parse_utc(text):
    if not text:
        return None
    try:
        import calendar
        return calendar.timegm(time.strptime(str(text), "%Y-%m-%dT%H:%M:%SZ"))
    except Exception:
        return None


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _read_json(path, default=None):
    try:
        p = pathlib.Path(path)
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def _read_jsonl(path):
    out = []
    try:
        p = pathlib.Path(path)
        if p.is_file():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        pass
    return out


def _atomic_write_bytes(path, data: bytes):
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(str(tmp), str(p))


def _atomic_write_json(path, obj):
    _atomic_write_bytes(path, _json_bytes(obj))


def read_brain_control(lifecycle_dir, cfg=None):
    """Read the local brain control file.  Missing file/field => False, never stop."""
    cfg = cfg if cfg is not None else C.CFG
    lp = cfg.get("live_policy") or {}
    candidates = [pathlib.Path(lifecycle_dir) / "brain_control.json"]
    rel = lp.get("control_file")
    if rel:
        repo = pathlib.Path(lifecycle_dir).parent
        candidates.append(repo / rel)
    data = None
    for p in candidates:
        got = _read_json(p)
        if isinstance(got, dict):
            data = got
            break
    out = {"hold_requested": False, "stop_requested": False,
           "hold_reason": None, "stop_reason": None, "source": None}
    if data is None:
        return out
    out["source"] = str(candidates[0])
    out["hold_requested"] = data.get("hold_requested") is True
    out["stop_requested"] = data.get("stop_requested") is True
    out["hold_reason"] = data.get("hold_reason")
    out["stop_reason"] = data.get("stop_reason")
    out["updated_at"] = data.get("updated_at")
    return out


def heartbeat_freshness(hb, now=None, stale_seconds=900):
    """Classify a heartbeat dict as FRESH / STALE / MISSING."""
    if not isinstance(hb, dict):
        return "MISSING", None
    ts = _parse_utc(hb.get("heartbeat_utc") or hb.get("last_heartbeat") or hb.get("utc"))
    if ts is None:
        return "MISSING", None
    age = float((now if now is not None else time.time()) - ts)
    if age < 0:
        age = 0.0
    if age > float(stale_seconds):
        return "STALE", age
    return "FRESH", age


class LiveState:
    """Local authoritative live snapshot + GitHub publisher (single writer)."""

    def __init__(self, lifecycle_dir, cfg=None, repo=None, remote_url=None,
                 branch=None, root_prefix=None, clock=None, publish_enabled=True):
        self.lifecycle = pathlib.Path(lifecycle_dir)
        self.base = self.lifecycle / "live"
        self.dir_live = self.base / "LIVE"
        self.events_path = self.dir_live / "EVENT_LOG.jsonl"
        self.hb_path = self.dir_live / "HEARTBEAT.json"
        self.current_path = self.dir_live / "CURRENT_STATE.json"
        self.current_cand_md = self.dir_live / "CURRENT_CANDIDATE.md"
        self.dashboard_path = self.base / "AUTORESEARCH_STATUS.md"
        self.decisions_path = self.base / "decisions" / "candidate_gate_decisions.jsonl"
        self.final_acceptance_path = self.base / "decisions" / "final_acceptance.json"
        self.publish_state_path = self.lifecycle / "live_publish_state.json"
        self.control_path = self.lifecycle / "brain_control.json"
        self.repo = pathlib.Path(repo) if repo else pathlib.Path(C.ROOT)
        self.cfg = cfg if cfg is not None else C.CFG
        lp = self.cfg.get("live_policy") or {}
        self.branch = branch or lp.get("branch", "autoresearch-live")
        root = (root_prefix or lp.get("root", "research/h6_autoresearch")).strip("/")
        self.prefix = root + "/"
        self.heartbeat_publish_seconds = int(lp.get("heartbeat_publish_seconds", 300))
        self.heartbeat_stale_seconds = int(lp.get("heartbeat_stale_seconds", 900))
        self.heartbeat_write_seconds = int(lp.get("heartbeat_write_seconds", 30))
        self.require_remote_readback = bool(lp.get("require_remote_readback", True))
        # The live event ledger is rotated into LIVE/EVENT_LOG_ARCHIVE when it
        # grows beyond this size.  Archives are retained locally and published
        # once (static blobs); the active log stays small so every publish does
        # not re-upload the whole history.
        self.max_event_log_bytes = int(lp.get("max_event_log_bytes", 4_000_000))
        self.remote_url = remote_url
        self.clock = clock or time.time
        self.publish_enabled = bool(publish_enabled)
        self._lock = threading.RLock()
        self._publish_lock = threading.Lock()
        self._dirty = False
        self._attached_state = None
        self._seq = None
        self._baseline_path = self.dir_live / "ledger_baseline.json"
        self._baseline = _read_json(self._baseline_path, None)
        self._known_offset = (self.events_path.stat().st_size if self.events_path.is_file() else 0)
        self._ledger_external_write = None
        self._last_fp_check = 0.0
        self._publish_state = _read_json(self.publish_state_path, {}) or {}
        self._current = _read_json(self.current_path, None)
        if not isinstance(self._current, dict):
            self._current = self._default_current()
        self._fill_current_defaults()

    # ------------------------------------------------------------------
    # Defaults / persistence
    # ------------------------------------------------------------------
    def _seed_policy_map(self):
        out = {}
        try:
            for st in ("10ep", "30ep", "200ep"):
                out[st] = [int(x) for x in R.seed_policy_for_stage(st, self.cfg)]
        except Exception:
            sp = (self.cfg.get("stage_seed_policy") or {}).get("seeds_by_stage") or {}
            out = {k: [int(x) for x in v] for k, v in sp.items()}
        return out

    def _default_current(self):
        return {
            "schema_version": 1,
            "controller_run_id": None,
            "controller_status": "INITIALIZING",
            "current_candidate": None,
            "parent_candidate": None,
            "candidate_code_sha": None,
            "current_stage": None,
            "current_protocol": None,
            "current_seed": None,
            "completed_cells": 0,
            "total_cells": 0,
            "current_cell_status": None,
            "cells": {},
            "stage_seed_policy": self._seed_policy_map(),
            "last_stage_gate": None,
            "evidence_sync_status": "NOT_CREATED",
            "last_verified_sync_commit": None,
            "last_verified_evidence_commit": None,
            "last_verified_live_commit": None,
            "live_sync_status": "NOT_PUBLISHED",
            "live_sync_pending": False,
            "live_sync_error": None,
            "snapshot_seq": 0,
            "snapshot_controller_run_id": None,
            "predecessor_run_id": None,
            "snapshot_event_seq": None,
            "last_updated_utc": None,
            "heartbeat_utc": None,
            "current_error": None,
            "controller_error": None,
            "lanes": {},
            "candidate_hypothesis": None,
            "candidate_direction": None,
            "next_planned_transition": None,
            "brain_control": {"hold_requested": False, "stop_requested": False},
            "worker_wakeup_requested": False,
            "note": ("Last remotely-verified snapshot published by the Executor. "
                     "GitHub status proves only the last successful sync; check "
                     "heartbeat_utc + controller_alive and git HEAD of this branch."),
        }

    def _fill_current_defaults(self):
        d = self._default_current()
        for k, v in d.items():
            self._current.setdefault(k, copy.deepcopy(v))
        # keep policy map fresh with config
        if not self._current.get("stage_seed_policy"):
            self._current["stage_seed_policy"] = self._seed_policy_map()

    def _write_current(self):
        _atomic_write_json(self.current_path, self._current)

    def attach_state(self, state):
        self._attached_state = state
        return self

    def _now(self):
        return float(self.clock())

    def _now_iso(self):
        return _utc(self._now())

    # ------------------------------------------------------------------
    # Legacy state projection
    # ------------------------------------------------------------------
    def sync_from_legacy(self, state, controller_alive=None):
        """Project the lifecycle state.json into CURRENT_STATE (+ cells, + lanes)."""
        with self._lock:
            ctl = (state or {}).get("controller") or {}
            self._current["controller_run_id"] = ctl.get("run_id") or (state or {}).get("controller_run_id")
            self._current["stage_seed_policy"] = self._seed_policy_map()
            status = (state or {}).get("status")
            _lanes_state = (state or {}).get("lanes") if isinstance((state or {}).get("lanes"), dict) else {}
            cand_id = ((_lanes_state.get("A") or {}).get("current_candidate")
                       if _lanes_state else (state or {}).get("current_candidate"))
            self._current["current_candidate"] = cand_id
            self._current["lanes"] = self._project_lanes(state)
            self._current["controller_error"] = (state or {}).get("controller_error")
            self._current["brain_control"] = read_brain_control(self.lifecycle, self.cfg)
            if status == "ACCEPTED":
                cstatus = "SUCCESS"
            elif status == "RUNNING":
                cstatus = "RUNNING"
            elif status in ("BLOCKED",):
                cstatus = "ERROR_RECOVERY"
            elif status and (str(status).startswith("PAUSED") or status == "PAUSED"):
                cstatus = "PAUSED"
            elif status and (str(status).startswith("STOPPED") or status == "STOPPED"):
                cstatus = "STOPPED"
            else:
                cstatus = self._current.get("controller_status") or "PAUSED"
            if status in ("RUNNING",):
                # map candidate status to concrete stage state at bootstrap
                cid = cand_id
                c = ((state or {}).get("candidates") or {}).get(cid) if cid else None
                cs = (c or {}).get("status")
                if cs == "stage10_running" or cs == "stage10_launching":
                    cstatus = "RUNNING_10EP"
                elif cs == "stage10_sync_pending":
                    cstatus = "ARCHIVING_10EP"
                elif cs == "stage30_running":
                    cstatus = "RUNNING_30EP"
                elif cs == "stage200_running":
                    cstatus = "RUNNING_200EP"
                elif cs == "accepted":
                    cstatus = "SUCCESS"
                elif cs in ("new",):
                    cstatus = "DESIGNING_CANDIDATE" if not cid else "IMPLEMENTING_CANDIDATE"
                else:
                    cstatus = "IDLE"
            elif cstatus == "PAUSED" and (state or {}).get("pause_reason"):
                self._current["current_error"] = None
            self._current["controller_status"] = cstatus
            self._current["heartbeat_utc"] = None
            if cand_id and isinstance((state or {}).get("candidates"), dict):
                cand = state["candidates"].get(cand_id)
                if isinstance(cand, dict):
                    self._project_candidate(cand)
                    # current candidate's own evidence state for its stage
                    cur_stage = self._current.get("current_stage")
                    cur_ev = ((((state or {}).get("evidence_archive") or {}).get(cand_id) or {})
                              .get(cur_stage)) if cur_stage else None
                    if isinstance(cur_ev, dict):
                        if cur_ev.get("ok") and cur_ev.get("remote_verified"):
                            self._current["evidence_sync_status"] = "ARCHIVED"
                            self._current["last_verified_evidence_commit"] = cur_ev.get("remote_commit")
                            self._current["last_verified_sync_commit"] = cur_ev.get("remote_commit")
                        elif cur_ev.get("status") == "SYNC_PENDING":
                            self._current["evidence_sync_status"] = "SYNC_PENDING"
                    else:
                        self._current["evidence_sync_status"] = "NOT_CREATED"
            else:
                self._current["total_cells"] = 0
                self._current["completed_cells"] = 0
                self._current["cells"] = {}
                self._current["last_stage_gate"] = self._last_gate_from_state(state)
                self._sync_evidence_summary_from_state(state)
            # global latest verified evidence pointer (independent of current candidate)
            latest = None
            for _cid in sorted((state or {}).get("evidence_archive") or {}):
                for _stage, _rec in sorted(((state.get("evidence_archive") or {}).get(_cid) or {}).items()):
                    if isinstance(_rec, dict) and _rec.get("ok") and _rec.get("remote_verified"):
                        when = str(_rec.get("updated_utc") or "")
                        if latest is None or when >= latest[0]:
                            latest = (when, _cid, _stage, _rec)
            if latest:
                self._current["last_verified_evidence_commit"] = latest[3].get("remote_commit")
                self._current["last_verified_sync_commit"] = latest[3].get("remote_commit")
            # most recent gate decision across all candidates (even if the current
            # candidate is paused and has no summaries yet)
            g_all = self._last_gate_from_state(state)
            if g_all:
                # enrich with the recorded decision (evidence commit, canonical verdict/reasons)
                for d in _read_jsonl(self.decisions_path):
                    if (d.get("candidate_id") == g_all.get("candidate")
                            and d.get("stage") == g_all.get("stage")):
                        g_all["evidence_commit"] = (d.get("evidence_sync") or {}).get("commit")
                        g_all["verdict"] = d.get("verdict") or g_all.get("verdict")
                        g_all["gate_pass"] = d.get("gate_pass")
                        g_all["decision_id"] = d.get("decision_id")
                        g_all["reasons"] = (d.get("reasons") or [])[:4]
                self._current["last_stage_gate"] = g_all
            self._current["last_updated_utc"] = self._now_iso()
            a_err = ((self._current.get("lanes") or {}).get("A") or {}).get("error")
            if isinstance(a_err, dict) and a_err.get("message"):
                self._current["current_error"] = a_err.get("message")
            elif self._current.get("controller_error"):
                self._current["current_error"] = self._current.get("controller_error")
            self._write_current()
            return self._current

    def _lane_state_of(self, cand):
        st = (cand or {}).get("status")
        return {
            "new": "IMPLEMENTING", "agent_running": "IMPLEMENTING", "agent_waiting": "IMPLEMENTING",
            "agent_retry": "IMPLEMENTING", "agent_paused": "IMPLEMENTING",
            "stage10_running": "10EP", "stage10_verify_retry": "10EP", "stage10_sync_pending": "10EP",
            "stage10_infra_retry": "10EP", "stage10_paused": "10EP", "stage10_failed": "POSTMORTEM",
            "stage30_running": "30EP", "stage30_failed": "POSTMORTEM",
            "stage200_running": "200EP", "stage200_failed": "POSTMORTEM", "accepted": "IDLE",
            "paused_policy_update": "IDLE",
        }.get(st, "IDLE")

    def _lane_view_for_candidate(self, lane_id, cand, enabled=True, error=None):
        cid = (cand or {}).get("id")
        view = {
            "lane_id": lane_id, "enabled": bool(enabled), "state": self._lane_state_of(cand),
            "current_candidate": cid, "pending_postmortem": None, "evolve_task_id": None,
            "error": error, "current_stage": None, "current_protocol": None, "current_seed": None,
            "current_cell_status": None, "cells": {}, "completed_cells": 0, "total_cells": 0,
            "last_stage_gate": None,
        }
        if isinstance(cand, dict):
            st = cand.get("status")
            stage = None
            if st in ("stage10_launching", "stage10_running", "stage10_sync_pending", "new"):
                stage = "10ep"
            elif st == "stage30_running":
                stage = "30ep"
            elif st == "stage200_running":
                stage = "200ep"
            elif st in ("stage10_failed", "stage30_failed", "stage200_failed", "accepted", "paused_policy_update"):
                for s in ("200ep", "30ep", "10ep"):
                    key = {"10ep": "stage10_summary", "30ep": "stage30_summary", "200ep": "stage200_summary"}[s]
                    if cand.get(key) or (cand.get("cells") or {}).get(s):
                        stage = stage or s
                if cand.get("candidate_sha") and not cand.get("stage10_summary"):
                    stage = stage or "10ep"
            view["current_stage"] = stage
            cells = cand.get("cells") or {}
            view["cells"] = copy.deepcopy(cells)
            active = (cells.get(stage) or {}) if stage else {}
            view["completed_cells"] = sum(1 for c in active.values()
                                          if c.get("state") in ("COMPLETED", "ARCHIVED"))
            view["total_cells"] = len(cells_for_stage(stage, self.cfg)) if stage else 0
            for _name, c in active.items():
                if c.get("state") in ("RUNNING", "QUEUED", "RETRYING"):
                    view["current_protocol"] = c.get("protocol")
                    view["current_seed"] = c.get("seed")
                    view["current_cell_status"] = c.get("state")
                    break
            view["last_stage_gate"] = self._last_gate_from_state({"candidates": {cid: cand}})
        return view

    def _project_lanes(self, state):
        lanes_state = (state or {}).get("lanes") if isinstance((state or {}).get("lanes"), dict) else {}
        cands = (state or {}).get("candidates") or {}
        out = {}
        for lid in sorted(lanes_state):
            ln = lanes_state.get(lid) or {}
            lcid = ln.get("current_candidate")
            lcand = cands.get(lcid) if lcid and isinstance(cands.get(lcid), dict) else None
            lerr = ln.get("error") if isinstance(ln.get("error"), dict) else None
            if lcand is not None:
                view = self._lane_view_for_candidate(lid, lcand, enabled=bool(ln.get("enabled")), error=lerr)
                view["pending_postmortem"] = ln.get("pending_postmortem")
                view["evolve_task_id"] = ln.get("evolve_task_id")
            else:
                view = {
                    "lane_id": lid, "enabled": bool(ln.get("enabled")), "state": ln.get("state") or "IDLE",
                    "current_candidate": None, "pending_postmortem": ln.get("pending_postmortem"),
                    "evolve_task_id": ln.get("evolve_task_id"), "error": lerr,
                    "current_stage": None, "current_protocol": None, "current_seed": None,
                    "current_cell_status": None, "cells": {}, "completed_cells": 0, "total_cells": 0,
                    "last_stage_gate": None,
                }
            out[lid] = view
        return out

    def clear_lane_error(self, lane_id="A", candidate_id=None):
        with self._lock:
            lanes = self._current.setdefault("lanes", {})
            view = lanes.get(lane_id)
            if isinstance(view, dict):
                err = view.get("error")
                if isinstance(err, dict) and (candidate_id is None or err.get("candidate_id") == candidate_id):
                    view["error"] = None
            if lane_id == "A":
                if candidate_id is None or self._current.get("current_candidate") == candidate_id:
                    self._current["current_error"] = None
            self._write_current()
            self._dirty = True
            return self._current

    def _refresh_legacy_error(self):
        lanes = self._current.get("lanes") or {}
        a = lanes.get("A") or {}
        aerr = a.get("error") if isinstance(a.get("error"), dict) else None
        if aerr and aerr.get("message"):
            self._current["current_error"] = aerr.get("message")
        else:
            self._current["current_error"] = self._current.get("controller_error")
        return self._current.get("current_error")

    def _project_candidate(self, cand):
        cid = cand.get("id")
        self._current["current_candidate"] = cid
        self._current["parent_candidate"] = cand.get("parent_candidate")
        self._current["candidate_code_sha"] = cand.get("candidate_sha")
        self._current["candidate_hypothesis"] = cand.get("hypothesis")
        self._current["candidate_direction"] = cand.get("direction")
        status = cand.get("status")
        stage = None
        if status in ("stage10_launching", "stage10_running", "stage10_sync_pending"):
            stage = "10ep"
        elif status in ("new",):
            stage = "10ep"
        elif status == "stage30_running":
            stage = "30ep"
        elif status == "stage200_running":
            stage = "200ep"
        elif status in ("stage10_failed", "stage30_failed", "stage200_failed", "accepted",
                        "paused_policy_update"):
            for s in ("200ep", "30ep", "10ep"):
                if cand.get("%s_summary" % ("stage200" if s == "200ep" else
                                            "stage30" if s == "30ep" else "stage10")) or \
                        (cand.get("cells") or {}).get(s):
                    stage = stage or s
            if cand.get("candidate_sha") and not cand.get("stage10_summary"):
                stage = stage or "10ep"
        if self._current.get("current_stage") is None or stage:
            self._current["current_stage"] = stage
        if status == "paused_policy_update":
            # planned but not started: show 10ep cells as NOT_STARTED, never as run
            stage = "10ep"
            self._current["current_stage"] = stage
            cells_stage = ((cand.get("cells") or {}).get("10ep")) or {}
            if not cells_stage:
                synth = {}
                now_iso = self._now_iso()
                for proto, seed in cells_for_stage("10ep", self.cfg):
                    cid = cell_id(proto, seed)
                    synth[cid] = {"cell_id": cid, "protocol": proto, "seed": int(seed),
                                  "stage": "10ep",
                                  "epochs": int(self.cfg["stages"]["10ep"]["epochs"]),
                                  "state": "NOT_STARTED", "attempt": 0,
                                  "updated_utc": now_iso, "trial_sha": None, "error": None}
                cells_all = dict(self._current.get("cells") or {})
                cells_all["10ep"] = synth
                self._current["cells"] = cells_all
        self._current["total_cells"] = len(cells_for_stage(stage, self.cfg)) if stage else 0
        self._recompute_cells_view()
        self._current["last_stage_gate"] = self._last_gate_from_state({"candidates": {cid: cand}})

    def _recompute_cells_view(self):
        cells = self._current.get("cells") or {}
        stage = self._current.get("current_stage")
        active = (cells.get(stage) or {}) if stage else {}
        completed = sum(1 for c in active.values() if c.get("state") in ("COMPLETED", "ARCHIVED"))
        self._current["completed_cells"] = completed
        running = None
        for name, c in active.items():
            if c.get("state") == "RUNNING":
                running = (name, c)
                break
        if running is None:
            for name, c in active.items():
                if c.get("state") in ("QUEUED", "RETRYING"):
                    running = (name, c)
                    break
        if running is not None:
            self._current["current_protocol"] = running[1].get("protocol")
            self._current["current_seed"] = running[1].get("seed")
            self._current["current_cell_status"] = running[1].get("state")
        elif active:
            last = sorted(active.values(), key=lambda c: str(c.get("updated_utc", "")))[-1]
            if last.get("state") in ("NOT_STARTED",):
                self._current["current_protocol"] = None
                self._current["current_seed"] = None
            else:
                self._current["current_protocol"] = last.get("protocol")
                self._current["current_seed"] = last.get("seed")
            self._current["current_cell_status"] = last.get("state")
        else:
            self._current["current_protocol"] = None
            self._current["current_seed"] = None
            self._current["current_cell_status"] = None if stage else self._current.get("current_cell_status")

    def _last_gate_from_state(self, state):
        candidates = (state or {}).get("candidates") or {}
        best = None
        for cid in sorted(candidates):
            c = candidates[cid] or {}
            for key, stage in (("stage10_summary", "10ep"), ("stage30_summary", "30ep"),
                               ("stage200_summary", "200ep")):
                s = c.get(key)
                if not isinstance(s, dict):
                    continue
                at = c.get("updated_at") or c.get("created_at") or ""
                gate = {"candidate": cid, "stage": stage,
                        "verdict": s.get("gate_verdict") or ("STAGE_PASSED" if s.get("gate_pass") else "ALGORITHM_GATE_FAILED"),
                        "gate_pass": bool(s.get("gate_pass")), "at": at,
                        "gate_policy": s.get("gate_policy"), "vector": s.get("vector") or {},
                        "evidence_commit": ((self._publish_state.get("evidence") or {}).get(cid) or {}).get(stage)}
                key = (str(at), {"10ep": 1, "30ep": 2, "200ep": 3}.get(stage, 0))
                bkey = (str(best.get("at")), {"10ep": 1, "30ep": 2, "200ep": 3}.get(best.get("stage"), 0)) if best else None
                if best is None or key > bkey:
                    best = gate
        return best

    def _sync_evidence_summary_from_state(self, state):
        arch = (state or {}).get("evidence_archive") or {}
        latest = None
        for cid in sorted(arch):
            for stage, rec in sorted((arch[cid] or {}).items()):
                if not isinstance(rec, dict):
                    continue
                if rec.get("ok") and rec.get("remote_verified"):
                    when = str(rec.get("updated_utc") or "")
                    if latest is None or when >= latest[0]:
                        latest = (when, cid, stage, rec)
        if latest:
            _, cid, stage, rec = latest
            self._current["evidence_sync_status"] = "ARCHIVED"
            self._current["last_verified_evidence_commit"] = rec.get("remote_commit")
            self._current["last_verified_sync_commit"] = rec.get("remote_commit")
        elif any((arch.get(cid) or {}) for cid in arch):
            self._current["evidence_sync_status"] = "SYNC_PENDING"

    def refresh_candidate(self, cand, stage=None, error=None, lane_id=None):
        """Update the derived candidate/stage view in CURRENT_STATE (no event).

        Per-lane view + per-lane error isolation: errors carry the owning
        candidate_id/stage/category/message/timestamp; a new candidate on the
        lane clears a stale error from an older candidate.  Top-level legacy
        fields mirror lane A for backward compatibility.
        """
        with self._lock:
            cid = (cand or {}).get("id")
            lid = lane_id or (cand or {}).get("lane_id") or "A"
            lanes = self._current.setdefault("lanes", {})
            prev_view = lanes.get(lid) or {}
            prev_err = prev_view.get("error") if isinstance(prev_view.get("error"), dict) else None
            view = self._lane_view_for_candidate(lid, cand, enabled=bool(prev_view.get("enabled", True)),
                                                 error=prev_err)
            view["pending_postmortem"] = prev_view.get("pending_postmortem")
            view["evolve_task_id"] = prev_view.get("evolve_task_id")
            if stage:
                view["current_stage"] = stage
                cells = cand.get("cells") if isinstance(cand, dict) else None
                if isinstance(cells, dict) and isinstance(cells.get(stage), dict):
                    view["cells"] = copy.deepcopy(cells)
                view["total_cells"] = len(cells_for_stage(stage, self.cfg))
            if error is not None:
                view["error"] = {"candidate_id": cid, "stage": stage or view.get("current_stage"),
                                 "category": "STAGE_ERROR", "message": str(error)[:800],
                                 "timestamp": self._now_iso(), "evidence_ref": None}
            elif prev_err and prev_err.get("candidate_id") != cid:
                view["error"] = None
            lanes[lid] = view
            if lid == "A":
                self._current["current_candidate"] = cid
                if cand:
                    self._current["parent_candidate"] = cand.get("parent_candidate")
                    self._current["candidate_code_sha"] = cand.get("candidate_sha")
                    self._current["candidate_hypothesis"] = cand.get("hypothesis")
                    self._current["candidate_direction"] = cand.get("direction")
                if stage:
                    self._current["current_stage"] = stage
                    cells = cand.get("cells") if isinstance(cand, dict) else None
                    if isinstance(cells, dict) and isinstance(cells.get(stage), dict):
                        self._current["cells"] = copy.deepcopy(cells)
                    self._current["total_cells"] = len(cells_for_stage(stage, self.cfg))
                if error is not None:
                    self._current["current_error"] = str(error)[:800]
                elif prev_err and prev_err.get("candidate_id") != cid:
                    self._current["current_error"] = None
                self._recompute_cells_view()
            self._current["last_updated_utc"] = self._now_iso()
            self._write_current()
            self._dirty = True
            return self._current

    def update_snapshot(self, **fields):
        with self._lock:
            for k, v in fields.items():
                self._current[k] = v
            self._current["last_updated_utc"] = self._now_iso()
            self._write_current()
            self._dirty = True
            return self._current

    # ------------------------------------------------------------------
    # Events (append-only, monotonic seq)
    # ------------------------------------------------------------------
    def _tail_last_seq(self, path, chunk=65536):
        """Read only the tail of one JSONL file; never load a whole event log."""
        last = 0
        try:
            p = pathlib.Path(path)
            if not p.is_file():
                return 0
            with open(p, "rb") as fh:
                fh.seek(0, os.SEEK_END)
                size = fh.tell()
                fh.seek(max(0, size - int(chunk)))
                data = fh.read()
            for raw in reversed(data.splitlines()):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    last = int(json.loads(raw.decode("utf-8", "replace")).get("seq", 0))
                except Exception:
                    last = 0
                break
        except Exception:
            last = 0
        return last

    def _last_seq(self):
        """Monotonic event seq with an in-process cache (O(tail), not O(file))."""
        if self._seq is not None:
            return int(self._seq)
        last = self._tail_last_seq(self.events_path)
        if last == 0:
            arch = self.dir_live / "EVENT_LOG_ARCHIVE"
            try:
                files = sorted(arch.glob("*.jsonl")) if arch.is_dir() else []
                for p in reversed(files):
                    last = self._tail_last_seq(p)
                    if last:
                        break
            except Exception:
                last = 0
        self._seq = int(last)
        return self._seq

    def _maybe_rotate_event_log(self):
        """Archive the active event log when it exceeds max_event_log_bytes.

        Rotation is lossless: the old file is moved (not deleted) under
        LIVE/EVENT_LOG_ARCHIVE/ with its last sequence number in the name, and
        the monotonic seq continues in the new file.  Keeps live publishes
        proportional to recent activity instead of total history.
        """
        try:
            if self.max_event_log_bytes <= 0 or not self.events_path.is_file():
                return None
            if self.events_path.stat().st_size < self.max_event_log_bytes:
                return None
            seq = self._last_seq()
            arch = self.dir_live / "EVENT_LOG_ARCHIVE"
            arch.mkdir(parents=True, exist_ok=True)
            name = "events_%012d_%s.jsonl" % (seq, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
            dest = arch / name
            os.replace(str(self.events_path), str(dest))
            self._known_offset = 0
            # Sidecar metadata keeps archive auditability: sequence range,
            # content hash, controller run and byte size.
            first_seq = None
            try:
                with open(dest, "r", encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.strip():
                            try:
                                first_seq = int(json.loads(line).get("seq"))
                            except Exception:
                                first_seq = None
                            break
            except Exception:
                pass
            try:
                raw = dest.read_bytes()
                meta = {
                    "archive": dest.name, "first_seq": first_seq, "last_seq": seq,
                    "bytes": len(raw), "sha256": _sha256_bytes(raw),
                    "controller_run_id": self._current.get("controller_run_id"),
                    "rotated_utc": self._now_iso(),
                    # Rotate-and-rebaseline: all archived events are <= the new
                    # baseline_seq, so chain enforcement resumes from offset 0 of
                    # the fresh active log.  Marking post_baseline=True here would
                    # force audits to re-check legacy pre-baseline discontinuities
                    # inside a file that also contains pre-baseline history.
                    "post_baseline": False,
                    "baseline_seq": int(seq),
                }
                _atomic_write_json(dest.with_name(dest.name + ".meta.json"), meta)
                base = {
                    "schema_version": 1,
                    "baseline_seq": int(seq),
                    "active_log_offset": 0,
                    "created_utc": self._now_iso(),
                    "controller_run_id": self._current.get("controller_run_id"),
                    "legacy_discontinuity_count_pre_baseline": 0,
                    "note": "Rotation re-baseline: rotated events are preserved verbatim in archive; chain enforced from new active log offset 0.",
                }
                self._baseline = base
                _atomic_write_json(self._baseline_path, base)
                self._seq = int(seq)
                return meta
            except Exception:
                return {"archive": dest.name, "last_seq": seq, "first_seq": first_seq}
        except Exception:
            return None

    def emit(self, event, candidate_id=None, stage=None, protocol=None, seed=None,
             code_sha=None, evidence_commit=None, outcome=None, error=None,
             details=None, cell=None):
        """Append one event to EVENT_LOG.jsonl BEFORE any snapshot update."""
        with self._lock:
            rotated = self._maybe_rotate_event_log()
            if (self._baseline and not rotated and self.events_path.is_file()
                    and int(self._known_offset or 0) > 0):
                cur_size = self.events_path.stat().st_size
                if cur_size != self._known_offset and self._ledger_external_write is None:
                    self._ledger_external_write = (
                        "EVENT_LOG.jsonl size changed outside this LiveState writer: "
                        "expected %d bytes, found %d bytes" % (self._known_offset, cur_size))
            seq = self._last_seq() + 1
            rec = {
                "seq": seq,
                "event_id": uuid.uuid4().hex,
                "utc": self._now_iso(),
                "controller_run_id": self._current.get("controller_run_id"),
                "candidate_id": candidate_id if candidate_id is not None else self._current.get("current_candidate"),
                "stage": stage if stage is not None else self._current.get("current_stage"),
                "event": event,
                "protocol": protocol,
                "seed": seed,
                "cell_id": cell if cell is not None else (cell_id(protocol, seed) if protocol is not None and seed is not None else None),
                "code_sha": code_sha,
                "evidence_commit": evidence_commit,
                "outcome": outcome,
                "error": None if error is None else str(error)[:800],
                "details": details or {},
            }
            self.dir_live.mkdir(parents=True, exist_ok=True)
            with open(self.events_path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
                fh.flush()
            self._seq = seq
            try:
                self._known_offset = self.events_path.stat().st_size
            except Exception:
                self._known_offset = 0
            self._dirty = True
            if rotated:
                rot = dict(rotated) if isinstance(rotated, dict) else {"archive": str(rotated)}
                rot.setdefault("rotated_utc", self._now_iso())
                self._current["last_event_log_rotation"] = rot
            return rec

    # ------------------------------------------------------------------
    # Ledger baseline, crash-tail quarantine and continuity audit (v3)
    # ------------------------------------------------------------------
    def _parse_seq_lines(self, raw, label, allow_partial_last=False):
        seqs = []
        errors = []
        cut = len(raw)
        trailing_partial = 0
        # Split keeping byte offsets for exact truncation of a torn tail.
        lines = raw.split(b"\n")
        pos = 0
        for idx, line_b in enumerate(lines):
            end_pos = pos + len(line_b) + (1 if idx < len(lines) - 1 else 0)
            if not line_b.strip():
                pos = end_pos
                continue
            try:
                obj = json.loads(line_b.decode("utf-8"))
                seqs.append(int(obj.get("seq")))
            except Exception:
                is_last_nonempty = (idx == len(lines) - 1)
                if is_last_nonempty and allow_partial_last:
                    # Torn final line from process crash: quarantine up to last newline.
                    last_nl = raw.rfind(b"\n")
                    cut = last_nl + 1
                    trailing_partial = len(raw) - cut
                    errors.append("%s: torn trailing line quarantined (%d bytes)" % (label, trailing_partial))
                    break
                errors.append("%s: malformed JSON line at byte offset %d (interior/corrupt)" % (label, pos))
            pos = end_pos
        return seqs, errors, cut, trailing_partial

    def ensure_ledger_baseline(self):
        """Establish a post-hardening ledger baseline (idempotent, never rewrites history)."""
        with self._lock:
            # Repair any torn tail left by a crash BEFORE taking byte offset.
            if self.events_path.is_file():
                raw = self.events_path.read_bytes()
                seqs, errs, cut, partial = self._parse_seq_lines(raw, "active", allow_partial_last=True)
                if partial:
                    self._quarantine_bytes(raw[cut:], reason="pre-baseline torn tail")
                    self._rewrite_active_log(raw[:cut])
                    raw = raw[:cut]
                last_seq = (int(seqs[-1]) if seqs else self._tail_last_seq(self.events_path))
            else:
                raw = b""
                last_seq = self._tail_last_seq(self.events_path)
            self._seq = int(last_seq)
            self._known_offset = len(raw)
            if not self._baseline or not self._baseline_path.is_file():
                # Informational audit of legacy pre-baseline continuity (not fatal).
                legacy_seqs, _, _, _ = self._parse_seq_lines(raw, "legacy_prefix")
                disc = sum(1 for i in range(1, len(legacy_seqs)) if legacy_seqs[i] != legacy_seqs[i - 1] + 1)
                self._baseline = {
                    "schema_version": 1,
                    "baseline_seq": int(last_seq),
                    "active_log_offset": int(len(raw)),
                    "created_utc": self._now_iso(),
                    "controller_run_id": self._current.get("controller_run_id"),
                    "legacy_discontinuity_count_pre_baseline": disc,
                    "note": "Only events appended AFTER active_log_offset are chain-enforced; pre-baseline history is preserved verbatim.",
                }
                _atomic_write_json(self._baseline_path, self._baseline)
                self.emit("LEDGER_BASELINE", outcome="ESTABLISHED",
                          details={"baseline_seq": int(last_seq),
                                   "legacy_discontinuities_pre_baseline": disc})
            return self._baseline

    def _quarantine_bytes(self, data, reason="torn tail"):
        qdir = self.lifecycle / "EVENT_LOG_QUARANTINE"
        qdir.mkdir(parents=True, exist_ok=True)
        qf = qdir / ("tail_%s_%s.bin" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), uuid.uuid4().hex[:8]))
        qf.write_bytes(data)
        return str(qf)

    def _rewrite_active_log(self, data):
        tmp = self.events_path.with_name(self.events_path.name + ".repair.tmp")
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp), str(self.events_path))

    def audit_event_ledger(self, repair=False, create_baseline=False):
        """Audit sequence continuity + archive hashes after the ledger baseline.

        Read-only when repair=False and create_baseline=False (watchdog safe).
        Returns dict with ok, contiguous, last_seq, baseline_seq, errors.
        """
        with self._lock:
            errors = []
            base = self._baseline or _read_json(self._baseline_path, None)
            if not base:
                if not create_baseline:
                    return {"ok": True, "baseline_established": False, "contiguous": None,
                            "errors": [], "note": "pre-v3 ledger without baseline; audit not yet armed"}
                base = self.ensure_ledger_baseline()
            else:
                self._baseline = base
            base_seq = int(base.get("baseline_seq") or 0)
            base_off = int(base.get("active_log_offset") or 0)
            segments = []  # (first_seq, last_seq, source)
            # 1) Rotated archives explicitly created post-baseline.
            arch_dir = self.dir_live / "EVENT_LOG_ARCHIVE"
            post_archs = []
            if arch_dir.is_dir():
                for mp in sorted(arch_dir.glob("*.jsonl.meta.json")):
                    meta = _read_json(mp, None) or {}
                    if not meta.get("post_baseline"):
                        continue
                    ap = mp.with_name(mp.name[:-len(".meta.json")])
                    if not ap.is_file():
                        errors.append("missing post-baseline archive file %s" % ap.name)
                        continue
                    raw = ap.read_bytes()
                    if int(meta.get("bytes", -1)) != len(raw) or meta.get("sha256") != _sha256_bytes(raw):
                        errors.append("archive sha256/size mismatch (tampered): %s" % ap.name)
                        continue
                    seqs, lerr, _, part = self._parse_seq_lines(raw, ap.name)
                    if lerr or part:
                        errors.extend(lerr or ["archive has partial tail: %s" % ap.name])
                        continue
                    expected = list(range(int(meta["first_seq"]), int(meta["last_seq"]) + 1))
                    if seqs != expected:
                        errors.append("archive internal seq discontinuity: %s" % ap.name)
                    else:
                        post_archs.append((seqs[0] if seqs else 0, seqs[-1] if seqs else -1, ap.name))
            post_archs.sort(key=lambda x: x[0])
            prev_last = base_seq
            for fs, ls, name in post_archs:
                if fs != prev_last + 1:
                    errors.append("sequence gap/overlap between %d and archive %s first=%d" % (prev_last, name, fs))
                prev_last = ls
            # 2) Active log bytes from baseline offset.
            active_last = prev_last
            active_seqs = []
            torn_found = False
            if self.events_path.is_file():
                raw_full = self.events_path.read_bytes()
                if len(raw_full) < base_off:
                    errors.append("active log size %d smaller than baseline offset %d without post-baseline archive" % (
                        len(raw_full), base_off))
                else:
                    raw_act = raw_full[base_off:]
                    seqs, lerr, cut, partial = self._parse_seq_lines(raw_act, "active_log", allow_partial_last=True)
                    non_tail_errs = [e for e in lerr if "torn trailing" not in e]
                    torn_found = any("torn trailing" in e for e in lerr)
                    errors.extend(non_tail_errs)
                    if partial:
                        if repair:
                            full_cut = base_off + cut
                            self._quarantine_bytes(raw_full[full_cut:], reason="crash torn tail at startup")
                            self._rewrite_active_log(raw_full[:full_cut])
                            raw_full = raw_full[:full_cut]
                            self._known_offset = full_cut
                            self._seq = int(seqs[-1]) if seqs else prev_last
                        else:
                            pass  # report partial tail via errors/metadata without mutating
                    expected_active = list(range(prev_last + 1, prev_last + 1 + len(seqs)))
                    if seqs != expected_active and not non_tail_errs:
                        errors.append("active log post-baseline sequence discontinuity (expected start %d, got %s)" % (
                            prev_last + 1, (seqs[0] if seqs else None)))
                    active_seqs = seqs
                    active_last = int(seqs[-1]) if seqs else prev_last
            if self._ledger_external_write:
                errors.append(str(self._ledger_external_write))
            last_seq = max(prev_last, active_last)
            # Distinguish torn-tail-only (recoverable crash) from real corruption.
            ok = not errors
            if repair:
                self._seq = int(last_seq)
                try:
                    self._known_offset = self.events_path.stat().st_size if self.events_path.is_file() else 0
                except Exception:
                    pass
            return {
                "ok": bool(ok),
                "contiguous": bool(ok),
                "baseline_established": True,
                "baseline_seq": base_seq,
                "last_seq": int(last_seq),
                "last_applied_compatible": last_seq >= base_seq,
                "partial_tail_present": bool(torn_found),
                "torn_tail_repaired": bool(repair and torn_found),
                "segments_post_baseline": len(post_archs) + (1 if active_seqs else 0),
                "errors": errors,
                "checked_utc": self._now_iso(),
                "controller_run_id": self._current.get("controller_run_id"),
            }

    def iter_events_for_run(self, run_id):
        """Stream events belonging to ``run_id`` across archives and active log."""
        files = []
        arch_dir = self.dir_live / "EVENT_LOG_ARCHIVE"
        if arch_dir.is_dir():
            files.extend(sorted(arch_dir.glob("*.jsonl")))
        files.append(self.events_path)
        for fp in files:
            if not fp.is_file():
                continue
            with open(fp, "rb") as fh:
                for raw_line in fh:
                    if not raw_line.strip():
                        continue
                    try:
                        obj = json.loads(raw_line.decode("utf-8"))
                    except Exception:
                        continue
                    if obj.get("controller_run_id") == run_id:
                        yield obj

    def events(self):
        return _read_jsonl(self.events_path)

    # ------------------------------------------------------------------
    # Controller state machine
    # ------------------------------------------------------------------
    def transition(self, new_status, detail=None, force=False, error=None):
        with self._lock:
            cur = self._current.get("controller_status") or "INITIALIZING"
            if new_status not in CONTROLLER_STATES:
                raise ValueError("unknown controller state %r" % (new_status,))
            if new_status == cur:
                return cur
            allowed = ALLOWED_TRANSITIONS.get(cur, set())
            if not force and new_status not in allowed:
                raise InvalidTransition("controller transition %s -> %s not allowed (allowed=%s)" % (
                    cur, new_status, sorted(allowed)))
            # event first, snapshot second
            self.emit("STATE_TRANSITION", stage=self._current.get("current_stage"),
                      outcome=new_status, error=error,
                      details={"from": cur, "to": new_status, **(detail or {})})
            self._current["controller_status"] = new_status
            if error is not None:
                self._current["controller_error"] = str(error)[:800]
            else:
                self._current["controller_error"] = None
            self._refresh_legacy_error()
            self._current["last_updated_utc"] = self._now_iso()
            self._write_current()
            return new_status

    def bootstrap(self, state, controller_alive=None, current_status=None):
        """INITIALIZE: project state, record identity, transition, publish."""
        with self._lock:
            if controller_alive is None:
                pid = ((state or {}).get("controller") or {}).get("pid")
                controller_alive = bool(pid and C.pid_alive(pid))
            self.sync_from_legacy(state, controller_alive=controller_alive)
            ctl = (state or {}).get("controller") or {}
            self._current["controller_run_id"] = ctl.get("run_id")
            st = (state or {}).get("status")
            if st == "RUNNING":
                self._current["controller_status"] = "INITIALIZING"
                self.transition("RECOVERING")
            elif st == "ACCEPTED":
                self._current["controller_status"] = "INITIALIZING"
                self.transition("SUCCESS")
            elif st and (str(st).startswith("STOPPED")):
                self._current["controller_status"] = "INITIALIZING"
                self.transition("STOPPED")
            else:
                self._current["controller_status"] = "INITIALIZING"
                self.transition("PAUSED")
            self.emit("CONTROLLER_STARTED", outcome=self._current.get("controller_status"),
                      details={"legacy_status": st, "pid": ctl.get("pid"),
                               "gate_policy_version": (state or {}).get("gate_policy_version"),
                               "policy_version": (state or {}).get("policy_version"),
                               "seed_policy": self._seed_policy_map()})
            self.heartbeat(controller_status=self._current.get("controller_status"),
                           process_alive=bool(controller_alive))
            self.write_dashboard(state)
            return self._current

    # ------------------------------------------------------------------
    # Heartbeat
    # ------------------------------------------------------------------
    def heartbeat(self, controller_status=None, process_alive=True, extra=None):
        """Write HEARTBEAT.json ONLY if the controller process is actually alive."""
        with self._lock:
            if not process_alive:
                return {"ok": False, "skipped": True,
                        "reason": "controller process not alive; heartbeat not refreshed"}
            now = self._now()
            iso = _utc(now)
            hb = {
                "schema_version": 1,
                "heartbeat_utc": iso,
                "controller_run_id": self._current.get("controller_run_id"),
                "controller_pid": ((self._attached_state or {}).get("controller") or {}).get("pid")
                if self._attached_state else None,
                "controller_status": controller_status or self._current.get("controller_status"),
                "process_alive": True,
                "current_candidate": self._current.get("current_candidate"),
                "stage": self._current.get("current_stage"),
                "completed_cells": self._current.get("completed_cells"),
                "total_cells": self._current.get("total_cells"),
                "current_cell_status": self._current.get("current_cell_status"),
                "last_verified_live_commit": self._publish_state.get("last_verified_commit"),
                "last_verified_evidence_commit": self._current.get("last_verified_evidence_commit"),
                "stale_after_seconds": self.heartbeat_stale_seconds,
                "note": ("Heartbeat is refreshed only by the live controller process; "
                         "GitHub age > stale_after_seconds means state is STALE."),
            }
            if extra:
                hb.update(extra)
            _atomic_write_json(self.hb_path, hb)
            lp = self.lifecycle / "heartbeat.json"
            try:
                legacy = _read_json(lp, {}) or {}
                legacy.update({
                    "controller_run_id": hb["controller_run_id"], "pid": hb["controller_pid"],
                    "last_heartbeat": iso, "status": ((self._attached_state or {}).get("status")),
                    "current_candidate": self._current.get("current_candidate"),
                    "controller_state": hb["controller_status"], "process_alive": True,
                })
                _atomic_write_json(lp, legacy)
            except Exception:
                pass
            return hb

    def heartbeat_info(self, now=None):
        hb = _read_json(self.hb_path, None)
        lab, age = heartbeat_freshness(hb, now=now if now is not None else self._now(),
                                       stale_seconds=self.heartbeat_stale_seconds)
        return {"heartbeat": hb, "freshness": lab, "age_seconds": age,
                "stale_after_seconds": self.heartbeat_stale_seconds}

    # ------------------------------------------------------------------
    # Experiment cells
    # ------------------------------------------------------------------
    def ensure_stage_cells(self, cand, stage, queue=False):
        """Create NOT_STARTED cell records for the stage's required (protocol, seed)."""
        with self._lock:
            if not isinstance(cand, dict):
                return {}
            cells_all = cand.setdefault("cells", {})
            stage_cells = cells_all.setdefault(stage, {})
            for proto, seed in cells_for_stage(stage, self.cfg):
                cid = cell_id(proto, seed)
                if cid not in stage_cells:
                    stage_cells[cid] = {
                        "cell_id": cid, "protocol": proto, "seed": int(seed),
                        "stage": stage, "epochs": int(self.cfg["stages"][stage]["epochs"]),
                        "state": "NOT_STARTED", "attempt": 0, "updated_utc": self._now_iso(),
                        "trial_sha": None, "error": None,
                    }
            self._current["cells"] = copy.deepcopy(cells_all)
            if stage:
                self._current["current_stage"] = stage
                self._current["total_cells"] = len(stage_cells)
                self._recompute_cells_view()
            self._write_current()
            self._dirty = True
            if queue:
                for proto, seed in cells_for_stage(stage, self.cfg):
                    cid = cell_id(proto, seed)
                    if stage_cells[cid].get("state") == "NOT_STARTED":
                        self.set_cell(cand, stage, proto, seed, "QUEUED",
                                      details={"protocol": proto, "seed": int(seed)})
            return stage_cells

    def set_cell(self, cand, stage, proto, seed, new_state, trial_sha=None, error=None,
                 details=None, new_attempt=False, publish_snapshot=True):
        """Apply one cell state transition with event + snapshot update."""
        with self._lock:
            if new_state not in CELL_STATES:
                raise ValueError("unknown cell state %r" % (new_state,))
            if not isinstance(cand, dict):
                return None
            cells_all = cand.setdefault("cells", {})
            stage_cells = cells_all.setdefault(stage, {})
            cid = cell_id(proto, seed)
            rec = stage_cells.get(cid)
            if rec is None or new_attempt:
                prev_attempt = int((rec or {}).get("attempt", 0))
                rec = {
                    "cell_id": cid, "protocol": proto, "seed": int(seed), "stage": stage,
                    "epochs": int(self.cfg["stages"][stage]["epochs"]),
                    "state": "NOT_STARTED", "attempt": (prev_attempt + 1) if new_attempt else 0,
                    "trial_sha": (rec or {}).get("trial_sha"), "updated_utc": self._now_iso(),
                    "error": None,
                }
                stage_cells[cid] = rec
            cur = rec.get("state", "NOT_STARTED")
            if new_state != cur and not new_attempt:
                if new_state not in CELL_TRANSITIONS.get(cur, set()):
                    raise InvalidTransition("cell %s/%s %s -> %s not allowed" % (
                        stage, cid, cur, new_state))
            rec["state"] = new_state
            rec["updated_utc"] = self._now_iso()
            if trial_sha:
                rec["trial_sha"] = trial_sha
            if error is not None:
                rec["error"] = str(error)[:500]
            elif new_state in ("QUEUED", "RUNNING", "COMPLETED", "ARCHIVED"):
                rec["error"] = None
            ev = {
                "QUEUED": "CELL_QUEUED", "RUNNING": "CELL_STARTED",
                "COMPLETED": "CELL_COMPLETED", "FAILED_INFRA": "CELL_FAILED",
                "FAILED_RESULT_VALIDATION": "CELL_FAILED", "RETRYING": "CELL_RETRYING",
                "ARCHIVED": "CELL_ARCHIVED", "NOT_STARTED": "CELL_RESET",
            }.get(new_state, "CELL_UPDATED")
            code_sha = cand.get("candidate_sha") or trial_sha
            d = {"protocol": proto, "seed": int(seed), "cell_state": new_state,
                 "attempt": rec.get("attempt")}
            if details:
                d.update(details)
            self.emit(ev, candidate_id=cand.get("id"), stage=stage, protocol=proto,
                      seed=int(seed), cell=cid, code_sha=code_sha,
                      outcome=new_state, error=error, details=d)
            self._current["cells"] = copy.deepcopy(cells_all)
            self._current["current_stage"] = stage
            self._current["current_candidate"] = cand.get("id")
            self._current["candidate_code_sha"] = cand.get("candidate_sha") or self._current.get("candidate_code_sha")
            self._current["total_cells"] = len(cells_for_stage(stage, self.cfg))
            self._recompute_cells_view()
            if publish_snapshot:
                self._current["last_updated_utc"] = self._now_iso()
                self._write_current()
            self._dirty = True
            return rec

    def queue_stage_cells(self, cand, stage, reason="stage_batch_queued"):
        """Ensure + mark all stage cells QUEUED (new attempt for non-archived)."""
        with self._lock:
            self.ensure_stage_cells(cand, stage, queue=False)
            for proto, seed in cells_for_stage(stage, self.cfg):
                rec = cand["cells"][stage][cell_id(proto, seed)]
                if rec.get("state") == "ARCHIVED":
                    continue
                # new attempt resets per-trial observation (used when a new verification batch starts)
                if rec.get("state") in ("COMPLETED", "FAILED_INFRA", "FAILED_RESULT_VALIDATION", "RETRYING"):
                    self.set_cell(cand, stage, proto, seed, "QUEUED", new_attempt=True,
                                  details={"reason": reason})
                elif rec.get("state") == "NOT_STARTED":
                    self.set_cell(cand, stage, proto, seed, "QUEUED",
                                  details={"reason": reason})
                elif rec.get("state") == "QUEUED":
                    self.emit("CELL_QUEUED", candidate_id=cand.get("id"), stage=stage,
                              protocol=proto, seed=int(seed), cell=cell_id(proto, seed),
                              code_sha=cand.get("candidate_sha"), outcome="QUEUED",
                              details={"reason": reason, "repeat": True})
            return cand["cells"][stage]

    def start_stage_cells(self, cand, stage, reason="batch_launch"):
        """Record cell start BEFORE launching the experiment/validation batch."""
        with self._lock:
            self.ensure_stage_cells(cand, stage, queue=False)
            for proto, seed in cells_for_stage(stage, self.cfg):
                rec = cand["cells"][stage][cell_id(proto, seed)]
                st = rec.get("state")
                if st == "ARCHIVED":
                    continue
                if st in ("COMPLETED", "FAILED_INFRA", "FAILED_RESULT_VALIDATION", "RETRYING",
                          "RUNNING", "NOT_STARTED"):
                    # new attempt starts: fresh record then QUEUED then RUNNING
                    self.set_cell(cand, stage, proto, seed, "QUEUED", new_attempt=True,
                                  details={"reason": reason})
                    self.set_cell(cand, stage, proto, seed, "RUNNING",
                                  details={"reason": reason})
                elif st == "QUEUED":
                    self.set_cell(cand, stage, proto, seed, "RUNNING",
                                  details={"reason": reason})
            return cand["cells"][stage]

    def complete_stage_cells(self, cand, stage, result, trial_sha=None, observed=False):
        """Mark cells present in a validated result artifact COMPLETED."""
        with self._lock:
            self.ensure_stage_cells(cand, stage, queue=False)
            marked = []
            for proto in ("P0", "P3"):
                po = ((result or {}).get("protocols") or {}).get(proto) or {}
                for ps in po.get("per_seed") or []:
                    seed = int(ps.get("seed"))
                    cid = cell_id(proto, seed)
                    if cid not in cand["cells"][stage]:
                        # historical/extra seed (never required by v3 for this stage) -> skip
                        continue
                    rec = cand["cells"][stage][cid]
                    if rec.get("state") in ("QUEUED", "RUNNING", "NOT_STARTED"):
                        self.set_cell(cand, stage, proto, seed, "COMPLETED",
                                      trial_sha=trial_sha or (result or {}).get("head"),
                                      details={"observed": bool(observed),
                                               "terminal_coverage_count": ps.get("terminal_coverage_count"),
                                               "signed_deltas": ps.get("signed_deltas")})
                        marked.append(cid)
            return marked

    def fail_stage_cells(self, cand, stage, failure_state="FAILED_INFRA", error=None,
                         then_retrying=False, trial_sha=None):
        with self._lock:
            self.ensure_stage_cells(cand, stage, queue=False)
            out = []
            for proto, seed in cells_for_stage(stage, self.cfg):
                rec = cand["cells"][stage][cell_id(proto, seed)]
                cur = rec.get("state")
                if cur in ("NOT_STARTED",):
                    continue
                if cur in ("RUNNING", "QUEUED", "COMPLETED", "RETRYING", "FAILED_INFRA",
                           "FAILED_RESULT_VALIDATION"):
                    if cur != failure_state:
                        if failure_state in CELL_TRANSITIONS.get(cur, set()):
                            self.set_cell(cand, stage, proto, seed, failure_state,
                                          trial_sha=trial_sha, error=error)
                    else:
                        self.emit("CELL_FAILED", candidate_id=cand.get("id"), stage=stage,
                                  protocol=proto, seed=int(seed), cell=cell_id(proto, seed),
                                  code_sha=cand.get("candidate_sha"), outcome=failure_state,
                                  error=error, details={"repeat": True})
                    if then_retrying:
                        self.set_cell(cand, stage, proto, seed, "RETRYING",
                                      trial_sha=trial_sha, error=error)
                    out.append(cell_id(proto, seed))
            return out

    def archive_stage_cells(self, cand, stage):
        with self._lock:
            self.ensure_stage_cells(cand, stage, queue=False)
            for proto, seed in cells_for_stage(stage, self.cfg):
                rec = cand["cells"][stage][cell_id(proto, seed)]
                if rec.get("state") in ("COMPLETED", "FAILED_INFRA", "FAILED_RESULT_VALIDATION",
                                        "RETRYING", "QUEUED", "RUNNING"):
                    self.set_cell(cand, stage, proto, seed, "ARCHIVED")
            return cand["cells"][stage]

    def recover_interrupted_cells(self, state):
        """Startup recovery: RUNNING/QUEUED cells of a dead controller become
        FAILED_INFRA -> RETRYING (same candidate, same cell identity)."""
        recovered = []
        with self._lock:
            for cid, cand in sorted(((state or {}).get("candidates") or {}).items()):
                if not isinstance(cand, dict):
                    continue
                for stage, cells in sorted((cand.get("cells") or {}).items()):
                    for name, rec in sorted((cells or {}).items()):
                        if not isinstance(rec, dict):
                            continue
                        if rec.get("state") == "RUNNING":
                            self.set_cell(cand, stage, rec.get("protocol"), rec.get("seed"),
                                          "FAILED_INFRA", error="controller interrupted while cell RUNNING")
                            self.set_cell(cand, stage, rec.get("protocol"), rec.get("seed"),
                                          "RETRYING", error="controller interrupted; retry same cell")
                            recovered.append("%s/%s/%s" % (cid, stage, name))
            self._write_current()
            return recovered

    # ------------------------------------------------------------------
    # Evidence state
    # ------------------------------------------------------------------
    def set_evidence_state(self, new_state, stage, candidate_id=None, commit=None,
                           error=None, force=False, details=None):
        with self._lock:
            if new_state not in EVIDENCE_STATES:
                raise ValueError("unknown evidence state %r" % (new_state,))
            cur = self._current.get("evidence_sync_status") or "NOT_CREATED"
            if new_state != cur and not force:
                if new_state not in EVIDENCE_TRANSITIONS.get(cur, set()):
                    # allow starting a new bundle from a terminal-ish state
                    if new_state in ("GENERATING", "SYNC_PENDING"):
                        pass
                    else:
                        raise InvalidTransition("evidence %s -> %s not allowed" % (cur, new_state))
            self.emit("EVIDENCE_" + new_state,
                      candidate_id=candidate_id, stage=stage, evidence_commit=commit,
                      outcome=new_state, error=error,
                      details={"from": cur, "to": new_state, **(details or {})})
            self._current["evidence_sync_status"] = new_state
            if commit and new_state in ("REMOTE_VERIFIED", "ARCHIVED"):
                self._current["last_verified_evidence_commit"] = commit
                self._current["last_verified_sync_commit"] = commit
            lid = "A"
            for _lid, _lv in (self._current.get("lanes") or {}).items():
                if isinstance(_lv, dict) and candidate_id and _lv.get("current_candidate") == candidate_id:
                    lid = _lid
                    break
            lv = (self._current.setdefault("lanes", {})).get(lid)
            if isinstance(lv, dict):
                if error is not None:
                    lv["error"] = {"candidate_id": candidate_id, "stage": stage, "category": str(new_state),
                                   "message": str(error)[:800], "timestamp": self._now_iso(),
                                   "evidence_ref": commit}
                elif new_state in ("REMOTE_VERIFIED", "ARCHIVED", "GENERATING"):
                    err = lv.get("error")
                    if not isinstance(err, dict) or candidate_id is None or err.get("candidate_id") == candidate_id:
                        lv["error"] = None
            self._refresh_legacy_error()
            self._current["last_updated_utc"] = self._now_iso()
            self._write_current()
            self._dirty = True
            return self._current

    # ------------------------------------------------------------------
    # Gate decisions + experiment summaries + candidate cards
    # ------------------------------------------------------------------
    def has_decision(self, candidate_id, stage):
        for d in _read_jsonl(self.decisions_path):
            if d.get("candidate_id") == candidate_id and d.get("stage") == stage:
                return d
        return None

    def record_decision(self, cand, stage, gi, summary=None, evidence=None,
                        historical=False, meta=None):
        """Append a gate decision (after remote evidence verification).

        When GitHub is unreachable, a complete evidence bundle committed on the
        local evidence branch may back the decision with ``sync_deferred``
        (recorded honestly as ``remote_verified=false``); the same immutable
        commit SHA is pushed and verified later by the deferred outbox retry.
        """
        with self._lock:
            cid = (cand or {}).get("id") or self._current.get("current_candidate")
            existing = self.has_decision(cid, stage)
            if existing:
                return existing
            if not historical:
                ev_chk = evidence or {}
                remote_ok = bool(ev_chk.get("ok") and ev_chk.get("remote_verified"))
                local_deferred = bool(
                    ev_chk.get("sync_deferred") and ev_chk.get("local_commit_verified")
                    and ev_chk.get("commit") and (ev_chk.get("files") or {}))
                if not (remote_ok or local_deferred):
                    raise RuntimeError(
                        "gate decision for %s %s requires remotely verified evidence "
                        "or a locally-committed deferred evidence bundle "
                        "(SYNC_PENDING blocks promotion/acceptance)" % (cid, stage))
            self.emit("GATE_EVALUATED", candidate_id=cid, stage=stage,
                      code_sha=(cand or {}).get("candidate_sha"),
                      evidence_commit=(evidence or {}).get("remote_commit") or (evidence or {}).get("commit"),
                      outcome=gi.get("verdict"),
                      details={"reasons": gi.get("reasons"), "vector": gi.get("vector"),
                               "gate_policy": (cand or {}).get("gate_policy"),
                               "evidence_sync_deferred": bool((evidence or {}).get("sync_deferred"))})
            rows = _read_jsonl(self.decisions_path)
            did = "D%04d" % (len(rows) + 1)
            ev = evidence or {}
            dec = {
                "decision_id": did,
                "utc": self._now_iso(),
                "controller_run_id": self._current.get("controller_run_id"),
                "candidate_id": cid,
                "candidate_sha": (cand or {}).get("candidate_sha"),
                "parent_sha": (cand or {}).get("parent_sha"),
                "stage": stage,
                "gate_policy": (cand or {}).get("gate_policy"),
                "verdict": gi.get("verdict"),
                "gate_pass": gi.get("verdict") == R.STAGE_PASSED,
                "reasons": gi.get("reasons") or [],
                "metrics_positive": gi.get("metrics_positive"),
                "vector": gi.get("vector") or {},
                "deltas": (summary or {}).get("delta") or (summary or {}).get("deltas") or {},
                "coverage": (summary or {}).get("coverage") or {},
                "seeds": (summary or {}).get("seeds"),
                "evidence_sync": {
                    "status": ev.get("status"),
                    "branch": ev.get("branch", "autoresearch-evidence"),
                    "commit": ev.get("remote_commit") or ev.get("commit"),
                    "remote_verified": bool(ev.get("remote_verified")),
                    "sync_deferred": bool(ev.get("sync_deferred")),
                    "local_commit_verified": bool(ev.get("local_commit_verified")),
                    "bundle_root": ev.get("bundle_root"),
                    "file_count": ev.get("file_count"),
                },
                "historical": bool(historical),
            }
            if meta:
                dec.update(meta)
            self.decisions_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.decisions_path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(dec, ensure_ascii=False, sort_keys=True) + "\n")
            self.emit("DECISION_RECORDED", candidate_id=cid, stage=stage,
                      code_sha=dec["candidate_sha"], evidence_commit=dec["evidence_sync"]["commit"],
                      outcome=dec["verdict"], details={"decision_id": did})
            self._current["last_stage_gate"] = {
                "candidate": cid, "stage": stage, "verdict": dec["verdict"],
                "gate_pass": dec["gate_pass"], "at": dec["utc"],
                "gate_policy": dec["gate_policy"], "decision_id": did,
                "vector": dec["vector"], "evidence_commit": dec["evidence_sync"]["commit"],
            }
            evname = "GATE_PASSED" if dec["gate_pass"] else "GATE_FAILED"
            self.emit(evname, candidate_id=cid, stage=stage, code_sha=dec["candidate_sha"],
                      evidence_commit=dec["evidence_sync"]["commit"], outcome=dec["verdict"],
                      details={"decision_id": did, "reasons": dec["reasons"][:8]})
            if stage == "200ep" and dec["gate_pass"]:
                fa = {
                    "schema_version": 1, "accepted": True, "utc": self._now_iso(),
                    "candidate_id": cid, "candidate_sha": dec["candidate_sha"],
                    "controller_run_id": self._current.get("controller_run_id"),
                    "acceptance_rule": self.cfg.get("stages", {}).get("200ep", {}).get("rule"),
                    "stage_seed_policy": self._seed_policy_map(),
                    "all_six_mean_deltas_positive": all(float(v) > 0 for v in (dec["vector"] or {}).values()) and len(dec["vector"] or {}) == 6,
                    "vector": dec["vector"], "deltas": dec["deltas"], "coverage": dec["coverage"],
                    "seeds": dec["seeds"] or [0, 1],
                    "evidence_sync": dec["evidence_sync"],
                    "decision_id": did,
                }
                _atomic_write_json(self.final_acceptance_path, fa)
                self.emit("FINAL_ACCEPTANCE_RECORDED", candidate_id=cid, stage="200ep",
                          code_sha=dec["candidate_sha"],
                          evidence_commit=dec["evidence_sync"]["commit"], outcome="ACCEPTED",
                          details={"all_six": fa["all_six_mean_deltas_positive"]})
            self._current["last_updated_utc"] = self._now_iso()
            self._write_current()
            self._dirty = True
            return dec

    def record_experiment(self, cand, stage, evidence=None, report_text=None, summary_extra=None):
        """Write experiments/<CID>/<stage>/{summary.json,report.md} (index to evidence branch)."""
        with self._lock:
            cid = (cand or {}).get("id") or self._current.get("current_candidate")
            ev = evidence or {}
            summary = {
                "schema_version": 1,
                "candidate_id": cid,
                "stage": stage,
                "candidate_sha": (cand or {}).get("candidate_sha"),
                "parent_sha": (cand or {}).get("parent_sha"),
                "epochs": int(self.cfg["stages"][stage]["epochs"]),
                "required_seeds": [int(x) for x in R.seed_policy_for_stage(stage, self.cfg)],
                "cells": copy.deepcopy((((cand or {}).get("cells") or {}).get(stage)) or {}),
                "evidence_sync": {
                    "status": ev.get("status"), "ok": bool(ev.get("ok")),
                    "branch": ev.get("branch", "autoresearch-evidence"),
                    "commit": ev.get("remote_commit") or ev.get("commit"),
                    "remote_verified": bool(ev.get("remote_verified")),
                    "bundle_root": ev.get("bundle_root"),
                    "file_count": ev.get("file_count"),
                    "files": ev.get("files") or {},
                    "bundle_manifest": "manifest.json",
                    "raw_matrices": "per_seed/<protocol>/seed<seed>/acc_tag_matrix.json",
                    "metrics": "per_seed/<protocol>/seed<seed>/metrics.json",
                    "b0_matrices": "per_seed/<protocol>/seed<seed>/b0_acc_tag_matrix.json",
                },
                "updated_utc": self._now_iso(),
                "note": ("Immutable raw results/matrices/metrics live on branch autoresearch-evidence "
                         "under bundle_root; this directory is only a small index/summary."),
            }
            if summary_extra:
                summary.update(summary_extra)
            d = self.base / "experiments" / str(cid) / stage
            d.mkdir(parents=True, exist_ok=True)
            _atomic_write_json(d / "summary.json", summary)
            if report_text is not None:
                _atomic_write_bytes(d / "report.md", report_text.encode("utf-8"))
            self._dirty = True
            return summary

    def write_candidate_card(self, cand, extra=None):
        """candidate_cards/<CID>.md (human-readable, written to live tree)."""
        with self._lock:
            cid = (cand or {}).get("id") or self._current.get("current_candidate") or "unknown"
            text = render_candidate_card(cand or {}, self._current, extra=extra)
            _atomic_write_bytes(self.base / "candidate_cards" / ("%s.md" % cid), text.encode("utf-8"))
            if cid == self._current.get("current_candidate"):
                self.write_current_candidate(cand or {}, extra=extra)
            self._dirty = True
            return text

    def write_current_candidate(self, cand, extra=None):
        with self._lock:
            text = render_candidate_card(cand or {}, self._current, extra=extra)
            _atomic_write_bytes(self.current_cand_md, text.encode("utf-8"))
            self._dirty = True
            return text

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------
    def write_dashboard(self, state=None, extra=None):
        with self._lock:
            state = state if state is not None else self._attached_state
            text = render_dashboard(self, state=state, extra=extra)
            _atomic_write_bytes(self.dashboard_path, text.encode("utf-8"))
            self._dirty = True
            return text

    # ------------------------------------------------------------------
    # Publish to GitHub live branch (single writer, verified read-back)
    # ------------------------------------------------------------------
    def _remote_url(self):
        if self.remote_url:
            return self.remote_url, ""
        token = E._load_token()
        if not token:
            raise RuntimeError("no GitHub token available for live publish")
        return "https://x-access-token:%s@github.com/%s.git" % (token, E.REPO_SLUG), token

    def _collect_local_files(self):
        files = {}
        if not self.base.is_dir():
            return files
        for p in sorted(self.base.rglob("*")):
            if p.is_file() and p.suffix != ".tmp":
                rel = p.relative_to(self.base).as_posix()
                files[rel] = p.read_bytes()
        return files

    def _fingerprint(self):
        files = self._collect_local_files()
        # HEARTBEAT.json alone (routine heartbeat) does not make the research
        # snapshot dirty; it is refreshed on the 5-minute heartbeat publish.
        core = {k: _sha256_bytes(v) for k, v in files.items()
                if not k.endswith("HEARTBEAT.json")}
        return _sha256_bytes(json.dumps(core, sort_keys=True).encode("utf-8"))

    def _ls_remote_branch(self, url, branch, repo):
        try:
            rc, out, _ = E._git(["ls-remote", url, "refs/heads/" + branch], repo, check=False, timeout=120)
            if rc != 0:
                return None
            line = (out.decode("utf-8", "replace").strip().splitlines() or [""])[0]
            return (line.split()[0] if line else None)
        except Exception:
            return None

    def publish(self, force=False, reason="event"):
        """Commit live snapshot files to the live branch, push, read back verify."""
        if not self.publish_enabled:
            return {"ok": False, "status": "DISABLED", "error": "publish disabled"}
        with self._publish_lock:
            with self._lock:
                # refresh dashboard + heartbeat-time in the snapshot copy
                state = self._attached_state
                if state is not None:
                    self._current["brain_control"] = read_brain_control(self.lifecycle, self.cfg)
                    self._current["worker_wakeup_requested"] = bool(
                (((state or {}).get("lanes") or {}).get("A") or {}).get("worker_wakeup_requested",
                 state.get("worker_wakeup_requested")))
                    self.write_dashboard(state)
                hb = _read_json(self.hb_path, {}) or {}
                self._current["heartbeat_utc"] = hb.get("heartbeat_utc")
                self._current["last_verified_live_commit"] = self._publish_state.get("last_verified_commit")
                if not self._current.get("last_verified_sync_commit"):
                    self._current["last_verified_sync_commit"] = self._current.get("last_verified_evidence_commit")
                # Monotonic live snapshot sequence + source event sequence for
                # remote ordering / stale-snapshot detection.
                next_seq = max(int(self._current.get("snapshot_seq") or 0),
                               int(self._publish_state.get("last_snapshot_seq") or 0),
                               int(self._publish_state.get("last_verified_snapshot_seq") or 0)) + 1
                self._current["snapshot_seq"] = next_seq
                run_id_now = self._current.get("controller_run_id")
                prev_run_pub = self._publish_state.get("last_controller_run_id")
                if prev_run_pub and prev_run_pub != run_id_now:
                    self._current["predecessor_run_id"] = prev_run_pub
                self._current["snapshot_controller_run_id"] = run_id_now
                try:
                    self._current["snapshot_event_seq"] = self._last_seq()
                except Exception:
                    self._current["snapshot_event_seq"] = None
                self._current["last_updated_utc"] = self._now_iso()
                self._write_current()
                local = self._collect_local_files()
                full = {self.prefix + rel: data for rel, data in local.items()}
            if not local:
                return {"ok": False, "status": "SYNC_PENDING", "error": "no live files to publish"}
            token = ""
            try:
                url, token = self._remote_url()
                remote_head = self._ls_remote_branch(url, self.branch, self.repo)
                rc, out, _ = E._git(["rev-parse", "--verify", "refs/heads/" + self.branch],
                                    self.repo, check=False)
                local_head = out.decode().strip() if rc == 0 and out.strip() else None
                expected = self._publish_state.get("last_verified_commit")
                if remote_head and local_head and remote_head != local_head:
                    # remote has commits our local ref doesn't know: if our last
                    # verified commit is the remote head, fast-forward local ref
                    # is impossible (local ahead); remote ahead means another
                    # writer or a lost local ref.
                    if expected == remote_head:
                        # local is ahead of verified remote (pending commit): ok
                        pass
                    elif local_head == expected:
                        # remote moved ahead after our last verified publish: adopt
                        # it as base only when our local ref has no pending commit
                        E._git(["fetch", "--quiet", url, "+refs/heads/%s:refs/heads/%s" % (self.branch, self.branch)],
                               self.repo, timeout=180)
                    else:
                        raise RuntimeError("live branch %s conflict: remote=%s local=%s expected_verified=%s (single-writer violated)" % (
                            self.branch, str(remote_head)[:12], str(local_head)[:12], str(expected)[:12]))
                elif remote_head and not local_head:
                    E._git(["fetch", "--quiet", url, "+refs/heads/%s:refs/heads/%s" % (self.branch, self.branch)],
                           self.repo, timeout=180)
                msg = "autoresearch live snapshot (%s) %s candidate=%s stage=%s" % (
                    _utc(self._now()), reason, self._current.get("current_candidate"),
                    self._current.get("current_stage"))
                commit, old = E._make_commit(self.repo, self.branch, full, msg)
                rec = E._push_and_verify(self.repo, commit, self.branch, full,
                                         remote_url=url, token=token or None,
                                         verify=self.require_remote_readback)
                if not rec.get("ok"):
                    raise RuntimeError(rec.get("error") or "push/verify failed")
                verified_commit = rec.get("remote_commit") or commit
                with self._lock:
                    prev_pending = bool(self._current.get("live_sync_pending"))
                    self._dirty = False
                    self._current["live_sync_status"] = "SYNCED"
                    self._current["live_sync_pending"] = False
                    self._current["live_sync_error"] = None
                    self._current["last_verified_live_commit"] = verified_commit
                    self._current["last_updated_utc"] = self._now_iso()
                    self._write_current()
                    if prev_pending:
                        self.emit("LIVE_SYNC_VERIFIED", outcome="SYNCED", evidence_commit=verified_commit,
                                  details={"branch": self.branch, "reason": reason,
                                           "files": len(full)})
                        self._dirty = False
                    self._publish_state.update({
                        "branch": self.branch, "last_verified_commit": verified_commit,
                        "last_publish_utc": self._now_iso(), "last_publish_epoch": self._now(),
                        "last_fingerprint": self._fingerprint(),
                        "last_file_count": len(full),
                        "last_snapshot_seq": next_seq,
                        "last_verified_snapshot_seq": next_seq,
                        "last_controller_run_id": run_id_now,
                        "predecessor_run_id": self._current.get("predecessor_run_id"),
                        "last_verified_snapshot_event_seq": self._current.get("snapshot_event_seq"),
                        "last_verified_commit": verified_commit,
                        "remote_verified": bool(rec.get("remote_verified")),
                        "last_error": None,
                    })
                    _atomic_write_json(self.publish_state_path, self._publish_state)
                return {"ok": True, "status": "SYNCED", "commit": verified_commit,
                        "remote_verified": bool(rec.get("remote_verified")),
                        "snapshot_seq": next_seq,
                        "branch": self.branch, "files": len(full)}
            except Exception as exc:  # noqa: BLE001
                err = E._redact(str(exc), token)
                try:
                    import traceback as _tb
                    with open(self.lifecycle / "logs" / "live_publish_errors.log", "a", encoding="utf-8") as _fh:
                        _fh.write("[%s] repo=%s branch=%s err=%s\n%s\n" % (
                            self._now_iso(), self.repo, self.branch, err,
                            _tb.format_exc()[-2500:]))
                except Exception:
                    pass
                with self._lock:
                    prev_pending = bool(self._current.get("live_sync_pending"))
                    self._publish_state.update({
                        "branch": self.branch, "last_attempt_utc": self._now_iso(),
                        "last_attempt_epoch": self._now(), "last_error": err[:800],
                    })
                    _atomic_write_json(self.publish_state_path, self._publish_state)
                    self._current["live_sync_status"] = "SYNC_PENDING"
                    self._current["live_sync_pending"] = True
                    self._current["live_sync_error"] = err[:800]
                    self._current["controller_error"] = err[:800]
                    self._refresh_legacy_error()
                    self._write_current()
                    if not prev_pending:
                        self.emit("LIVE_SYNC_PENDING", outcome="SYNC_PENDING", error=err,
                                  details={"branch": self.branch, "reason": reason})
                return {"ok": False, "status": "SYNC_PENDING", "error": err,
                        "branch": self.branch}

    def maybe_publish(self, force=False):
        """Event-driven publish with heartbeat refresh and retry backoff.

        The full-file fingerprint (reads every live file) is only evaluated
        periodically, not on every main-loop tick: local writes always set
        ``_dirty``, so the scan is only a safety net for external edits.
        """
        now = self._now()
        last = float(self._publish_state.get("last_publish_epoch") or 0)
        pending = bool(self._current.get("live_sync_pending"))
        dirty = bool(self._dirty)
        if not dirty and (now - float(self._last_fp_check or 0.0)) >= 30.0:
            self._last_fp_check = now
            dirty = self._fingerprint() != self._publish_state.get("last_fingerprint")
        if force:
            return self.publish(force=True, reason="forced")
        if pending:
            interval = float((self.cfg.get("live_policy") or {}).get("sync_retry_seconds", 30))
            last_attempt = float(self._publish_state.get("last_attempt_epoch") or 0)
            if now - max(last, last_attempt) >= interval:
                return self.publish(reason="retry_sync_pending")
            return {"ok": False, "status": "SYNC_PENDING", "skipped": True}
        if dirty:
            if now - last >= 1.0:
                return self.publish(reason="event")
            return {"ok": False, "status": "DEBOUNCED", "skipped": True}
        if now - last >= self.heartbeat_publish_seconds:
            return self.publish(reason="heartbeat")
        return {"ok": True, "status": "IDLE", "skipped": True}

    # ------------------------------------------------------------------
    # Recovery from remote live branch
    # ------------------------------------------------------------------
    def restore_from_remote(self, url=None):
        """Restore missing local live files from the live branch (read-only fetch).

        Append-only logs (event log / decisions): remote is used only when the
        local file is missing or is a strict prefix of the remote file; local
        unsynchronized events are never discarded.
        """
        stats = {"restored": 0, "kept_local": 0, "merged_logs": 0, "branch": self.branch}
        try:
            url = url or self._remote_url()[0]
            remote_head = self._ls_remote_branch(url, self.branch, self.repo)
            if not remote_head:
                stats["error"] = "remote live branch missing"
                return stats
            tmp_ref = "refs/remotes/live_restore_%s" % uuid.uuid4().hex[:8]
            try:
                E._git(["fetch", "--quiet", url, "+refs/heads/%s:%s" % (self.branch, tmp_ref)],
                       self.repo, timeout=180)
                tree = E._read_tree_files(self.repo, tmp_ref)
                for full_rel, data in tree.items():
                    if not full_rel.startswith(self.prefix):
                        continue
                    rel = full_rel[len(self.prefix):]
                    dest = self.base / rel
                    if rel in ("LIVE/EVENT_LOG.jsonl", "decisions/candidate_gate_decisions.jsonl"):
                        if not dest.is_file():
                            _atomic_write_bytes(dest, data)
                            stats["restored"] += 1
                        else:
                            local = dest.read_bytes()
                            if local == data or data.startswith(local.rstrip(b"\n") + b"\n") or local.startswith(data):
                                if len(data) > len(local) and data.startswith(local.rstrip(b"\n") + b"\n"):
                                    _atomic_write_bytes(dest, data)
                                    stats["merged_logs"] += 1
                                else:
                                    stats["kept_local"] += 1
                            else:
                                # conflict: never discard local unsynced log
                                stats["kept_local"] += 1
                        continue
                    if not dest.is_file() or rel in ("LIVE/CURRENT_STATE.json", "LIVE/HEARTBEAT.json"):
                        if not dest.is_file():
                            _atomic_write_bytes(dest, data)
                            stats["restored"] += 1
                        else:
                            # CURRENT_STATE/HEARTBEAT: local authoritative if newer
                            try:
                                loc = json.loads(dest.read_text(encoding="utf-8"))
                                rem = json.loads(data.decode("utf-8"))
                                if str(rem.get("last_updated_utc") or rem.get("heartbeat_utc") or "") > \
                                        str(loc.get("last_updated_utc") or loc.get("heartbeat_utc") or ""):
                                    _atomic_write_bytes(dest, data)
                                    stats["restored"] += 1
                                else:
                                    stats["kept_local"] += 1
                            except Exception:
                                stats["kept_local"] += 1
                    else:
                        # static per-candidate cards / experiment summaries: local wins if exists
                        stats["kept_local"] += 1
            finally:
                E._git(["update-ref", "-d", tmp_ref], self.repo, check=False)
            with self._lock:
                self._current = _read_json(self.current_path, None) or self._current
                self._fill_current_defaults()
                self._write_current()
            stats["ok"] = True
        except Exception as exc:  # noqa: BLE001
            stats["ok"] = False
            stats["error"] = str(exc)[:400]
        return stats


# --------------------------------------------------------------------------
# Rendering helpers
# --------------------------------------------------------------------------
def _fmt(v, digits=4):
    try:
        return ("%." + str(digits) + "f") % float(v)
    except Exception:
        return "n/a"


def render_candidate_card(cand, current, extra=None):
    cid = cand.get("id", "?")
    lines = [
        "# Candidate %s" % cid, "",
        "- status: `%s`  stage_status: `%s`" % (cand.get("status"), cand.get("stage_status")),
        "- direction: `%s`  gate_policy: `%s`" % (cand.get("direction"), cand.get("gate_policy")),
        "- parent: `%s` (%s)  parent_sha: `%s`" % (
            cand.get("parent_candidate"), cand.get("id"), str(cand.get("parent_sha"))[:12]),
        "- branch: `%s`  candidate_code_sha: `%s`" % (cand.get("branch"), cand.get("candidate_sha")),
        "- hypothesis: %s" % (cand.get("hypothesis") or ""),
        "- created_utc: %s  updated_utc: %s" % (cand.get("created_at"), cand.get("updated_at")),
        "",
    ]
    if extra:
        lines.append("## Notes")
        for k, v in sorted(extra.items()):
            lines.append("- %s: %s" % (k, v))
        lines.append("")
    cells = (cand.get("cells") or {})
    for stage in ("10ep", "30ep", "200ep"):
        sc = cells.get(stage) or {}
        summ = cand.get("stage%s_summary" % ({"10ep": "10", "30ep": "30", "200ep": "200"}[stage]))
        if not sc and not summ:
            continue
        lines.append("## %s cells" % stage)
        lines.append("| cell | protocol | seed | state | attempt | sha |")
        lines.append("|---|---|---|---|---|---|")
        for name in sorted(sc):
            c = sc[name]
            lines.append("| %s | %s | %s | %s | %s | `%s` |" % (
                name, c.get("protocol"), c.get("seed"), c.get("state"), c.get("attempt"),
                str(c.get("trial_sha") or "")[:12]))
        if summ:
            lines.append("")
            lines.append("- gate_verdict: **%s**  pass: %s  score: %s" % (
                summ.get("gate_verdict"), summ.get("gate_pass"), _fmt(summ.get("search_score", summ.get("score")))))
            if summ.get("delta") or summ.get("deltas"):
                lines.append("- deltas: `%s`" % json.dumps(summ.get("delta") or summ.get("deltas"), sort_keys=True))
            if summ.get("coverage"):
                lines.append("- coverage: `%s`" % json.dumps(summ.get("coverage"), sort_keys=True))
            if summ.get("vector"):
                lines.append("- vector: `%s`" % json.dumps(summ.get("vector"), sort_keys=True))
        lines.append("")
    if cand.get("failure_reason"):
        lines.append("## Failure reason")
        lines.append(str(cand.get("failure_reason"))[:1500])
        lines.append("")
    trials = cand.get("trials") or []
    if trials:
        lines.append("## Inner trials (10ep screening)")
        lines.append("| # | trial sha | outcome | search_score | gate verdict | description |")
        lines.append("|---|---|---|---|---|---|")
        for t in trials:
            lines.append("| %s | `%s` | %s | %s | %s | %s |" % (
                t.get("iteration"), str(t.get("trial_commit"))[:12], t.get("outcome"),
                _fmt(t.get("search_score")) if isinstance(t.get("search_score"), (int, float)) else "n/a",
                t.get("gate_verdict"), (t.get("description") or "")[:100].replace("|", "/")))
        lines.append("")
    ev = ((current.get("evidence_sync") or {}) if isinstance(current, dict) else {})
    if ev:
        lines.append("## Evidence")
        lines.append("- %s" % json.dumps(ev, sort_keys=True))
        lines.append("")
    return "\n".join(lines) + "\n"


def render_dashboard(live, state=None, extra=None):
    cur = live._current
    now = live._now()
    hb_info = live.heartbeat_info(now=now)
    hb = hb_info.get("heartbeat") or {}
    lines = [
        "# H6 Continuous Autoresearch — Status Dashboard",
        "",
        "> **Last known synchronized state** (published to branch `%s`). A GitHub panel proves" % live.branch,
        "> only the most recent successful sync; it does not by itself prove the controller is",
        "> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known",
        "> process status (FRESH < %ds, STALE otherwise)." % live.heartbeat_stale_seconds,
        "",
        "Generated (snapshot): %s" % (cur.get("last_updated_utc") or "n/a"),
        "",
        "## Controller",
        "",
        "| field | value |",
        "|---|---|",
        "| controller_run_id | `%s` |" % (cur.get("controller_run_id") or "-"),
        "| controller_status | **%s** |" % cur.get("controller_status"),
        "| heartbeat_utc | %s |" % (cur.get("heartbeat_utc") or hb.get("heartbeat_utc")),
        "| heartbeat freshness | **%s** (age %s s, stale after %s s) |" % (
            hb_info.get("freshness"), "n/a" if hb_info.get("age_seconds") is None else "%d" % hb_info.get("age_seconds"),
            live.heartbeat_stale_seconds),
        "| process_alive (as of heartbeat) | %s |" % hb.get("process_alive"),
        "| live_sync_status | %s |" % cur.get("live_sync_status"),
        "| last_verified_live_commit (previous) | `%s` |" % str(cur.get("last_verified_live_commit"))[:12],
        "| brain hold_requested / stop_requested | %s / %s |" % (
            (cur.get("brain_control") or {}).get("hold_requested"),
            (cur.get("brain_control") or {}).get("stop_requested")),
        "| controller_error | %s |" % (cur.get("controller_error") or "-"),
        "| current_error (lane A mirror) | %s |" % (cur.get("current_error") or "-"),
        "",
        "## Current candidate & experiment",
        "",
        "| field | value |",
        "|---|---|",
        "| current_candidate | **%s** |" % cur.get("current_candidate"),
        "| parent_candidate | %s |" % cur.get("parent_candidate"),
        "| candidate_code_sha | `%s` |" % (cur.get("candidate_code_sha") or "-"),
        "| direction / hypothesis | %s / %s |" % (
            cur.get("candidate_direction"), (cur.get("candidate_hypothesis") or "")[:160]),
        "| current_stage | %s |" % cur.get("current_stage"),
        "| current_protocol / seed | %s / %s |" % (cur.get("current_protocol"), cur.get("current_seed")),
        "| cells completed / total | **%s / %s** |" % (cur.get("completed_cells"), cur.get("total_cells")),
        "| current_cell_status | %s |" % cur.get("current_cell_status"),
        "| stage_seed_policy | `%s` |" % json.dumps(cur.get("stage_seed_policy"), sort_keys=True),
        "| last_stage_gate | `%s` |" % json.dumps(cur.get("last_stage_gate"), sort_keys=True),
        "| evidence_sync_status | **%s** |" % cur.get("evidence_sync_status"),
        "| last_verified_evidence_commit | `%s` |" % str(cur.get("last_verified_evidence_commit"))[:12],
        "",
    ]
    lanes_view = cur.get("lanes") or {}
    if lanes_view:
        lines.append("## Lanes")
        lines.append("")
        lines.append("| lane | enabled | state | current_candidate | stage | error |")
        lines.append("|---|---|---|---|---|---|")
        for lid in sorted(lanes_view):
            lv = lanes_view[lid] or {}
            lerr = lv.get("error") if isinstance(lv.get("error"), dict) else {}
            lines.append("| %s | %s | %s | %s | %s | %s |" % (
                lid, lv.get("enabled"), lv.get("state"), lv.get("current_candidate") or "-",
                lv.get("current_stage") or "-", (lerr.get("message") or "-")[:120]))
        lines.append("")
    cells = (cur.get("cells") or {}).get(cur.get("current_stage") or "") or {}
    if cells:
        lines.append("### Cells (%s)" % cur.get("current_stage"))
        lines.append("")
        lines.append("| cell | protocol | seed | state | attempt | trial_sha | error |")
        lines.append("|---|---|---|---|---|---|---|")
        for name in sorted(cells):
            c = cells[name]
            lines.append("| %s | %s | %s | %s | %s | `%s` | %s |" % (
                name, c.get("protocol"), c.get("seed"), c.get("state"), c.get("attempt"),
                str(c.get("trial_sha") or "")[:12], (c.get("error") or "")[:60]))
        lines.append("")
    if state:
        cands = state.get("candidates") or {}
        if cands:
            lines.append("## Recent candidate outcomes")
            lines.append("")
            lines.append("| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |")
            lines.append("|---|---|---|---|---|---|---|")
            for cid in sorted(cands)[-8:]:
                c = cands[cid] or {}
                def _st(key):
                    s = c.get(key)
                    if not isinstance(s, dict):
                        return "-"
                    return "%s" % (s.get("gate_verdict") or ("PASS" if s.get("gate_pass") else "FAIL"))
                lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                    cid, c.get("direction"), c.get("status"), _st("stage10_summary"),
                    _st("stage30_summary"), _st("stage200_summary"),
                    (c.get("failure_reason") or "")[:90].replace("|", "/")))
            lines.append("")
        ev = state.get("evidence_archive") or {}
        rows = []
        for cid in sorted(ev):
            for stage in sorted(ev[cid] or {}):
                r = ev[cid][stage] or {}
                rows.append((cid, stage, r.get("status"), r.get("remote_verified"),
                             r.get("remote_commit"), r.get("file_count")))
        if rows:
            lines.append("## Evidence archive (immutable, branch `autoresearch-evidence`)")
            lines.append("")
            lines.append("| candidate | stage | status | remote_verified | commit | files |")
            lines.append("|---|---|---|---|---|---|")
            for cid, stage, st, rv, commit, n in rows:
                lines.append("| %s | %s | %s | %s | `%s` | %s |" % (
                    cid, stage, st, rv, str(commit)[:12], n))
            lines.append("")
    decisions = _read_jsonl(live.decisions_path)
    if decisions:
        lines.append("## Recent gate decisions")
        lines.append("")
        lines.append("| id | utc | candidate | stage | verdict | positive | evidence commit |")
        lines.append("|---|---|---|---|---|---|---|")
        for d in decisions[-10:]:
            lines.append("| %s | %s | %s | %s | %s | %s | `%s` |" % (
                d.get("decision_id"), d.get("utc"), d.get("candidate_id"), d.get("stage"),
                d.get("verdict"), d.get("metrics_positive"),
                str((d.get("evidence_sync") or {}).get("commit"))[:12]))
        lines.append("")
    events = live.events()
    if events:
        lines.append("## Latest events (last 12 of %d)" % len(events))
        lines.append("")
        lines.append("| seq | utc | event | candidate | stage | cell | outcome |")
        lines.append("|---|---|---|---|---|---|---|")
        for e in events[-12:]:
            lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                e.get("seq"), e.get("utc"), e.get("event"), e.get("candidate_id"),
                e.get("stage"), e.get("cell_id"), e.get("outcome")))
        lines.append("")
    next_p = cur.get("next_planned_transition")
    lines.append("## Next planned transition / notes")
    lines.append("")
    lines.append("- next planned: %s" % (next_p or "auto (controller loop)"))
    lines.append("- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)")
    lines.append("- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`")
    lines.append("- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`")
    lines.append("- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`")
    if extra:
        lines.append("")
        lines.append("## Extra notes")
        for k, v in sorted(extra.items()):
            lines.append("- %s: %s" % (k, v))
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# CLI: inspect status / publish live snapshot / record control
# --------------------------------------------------------------------------
def _cli_status(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="state_machine.py status")
    ap.add_argument("--root", default=str(C.ROOT))
    ap.add_argument("--lifecycle", default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    lifecycle = pathlib.Path(args.lifecycle) if args.lifecycle else root / "autoresearch-lifecycle"
    live = LiveState(lifecycle, cfg=C.CFG, repo=root)
    if args.json:
        print(json.dumps({"current_state": live._current,
                          "heartbeat": live.heartbeat_info()}, indent=1, sort_keys=True))
    else:
        print(render_dashboard(live, state=_read_json(lifecycle / "state.json", {})))
    return 0


def _cli_control(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="state_machine.py control")
    ap.add_argument("--lifecycle", default=str(pathlib.Path(C.ROOT) / "autoresearch-lifecycle"))
    ap.add_argument("--hold", choices=["true", "false"], default=None)
    ap.add_argument("--stop", choices=["true", "false"], default=None)
    ap.add_argument("--reason", default=None)
    args = ap.parse_args(argv)
    p = pathlib.Path(args.lifecycle) / "brain_control.json"
    cur = _read_json(p, {}) or {}
    cur.setdefault("hold_requested", False)
    cur.setdefault("stop_requested", False)
    if args.hold is not None:
        cur["hold_requested"] = args.hold == "true"
        cur["hold_reason"] = args.reason if cur["hold_requested"] else None
    if args.stop is not None:
        cur["stop_requested"] = args.stop == "true"
        cur["stop_reason"] = args.reason if cur["stop_requested"] else None
    cur["updated_at"] = _utc()
    _atomic_write_json(p, cur)
    print(json.dumps(cur, sort_keys=True))
    return 0


def _bootstrap_historical_decisions(live, state):
    """Rebuild decisions/experiment index from archived state (read-only, no rerun)."""
    cands = (state or {}).get("candidates") or {}
    for cid in sorted(cands):
        c = cands[cid] or {}
        for key, stage in (("stage10_summary", "10ep"), ("stage30_summary", "30ep"),
                           ("stage200_summary", "200ep")):
            s = c.get(key)
            if not isinstance(s, dict):
                continue
            ev = (((state.get("evidence_archive") or {}).get(cid) or {}).get(stage)) or {}
            vec = s.get("vector") or {}
            verdict = s.get("gate_verdict") or ("STAGE_PASSED" if s.get("gate_pass") else "ALGORITHM_GATE_FAILED")
            gi = {"verdict": verdict, "reasons": s.get("gate_reasons") or [],
                  "vector": vec, "metrics_positive": R.positive_count(vec) if len(vec) == 6 else None}
            summary = {"delta": s.get("delta") or s.get("deltas") or {},
                       "coverage": s.get("coverage") or {}, "seeds": s.get("seeds")}
            live.record_decision(c, stage, gi, summary=summary, evidence=ev,
                                 historical=True,
                                 meta={"recovered_from_archived_state": True,
                                       "evidence_present": bool(ev),
                                       "note": ("historical decision reconstructed from archived state.json; "
                                                "no experiment was rerun")})
            if ev:
                report_text = None
                try:
                    rp = None
                    if stage == "10ep" and c.get("candidate_sha"):
                        rp = live.lifecycle / "verify" / str(c["candidate_sha"])[:12] / "report.md"
                    elif stage in ("30ep", "200ep"):
                        rp = live.lifecycle / "validation" / cid / stage / "report.md"
                    if rp is not None and rp.is_file():
                        report_text = rp.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    report_text = None
                live.record_experiment(c, stage, evidence=ev, report_text=report_text)
            live.write_candidate_card(c)
    # current candidate card (e.g. paused C006) + dashboard
    _lanes = (state or {}).get("lanes") if isinstance((state or {}).get("lanes"), dict) else {}
    cur_cid = ((_lanes.get("A") or {}).get("current_candidate") if _lanes else (state or {}).get("current_candidate"))
    if cur_cid and cur_cid in cands:
        live.write_candidate_card(cands[cur_cid])
        live.write_current_candidate(cands[cur_cid])


def _cli_publish(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="state_machine.py publish")
    ap.add_argument("--root", default=str(C.ROOT))
    ap.add_argument("--lifecycle", default=None)
    ap.add_argument("--remote-url", default=None)
    ap.add_argument("--branch", default=None)
    ap.add_argument("--no-verify", action="store_true")
    ap.add_argument("--bootstrap-history", action="store_true",
                    help="rebuild decisions/experiment index/cards from archived state.json")
    ap.add_argument("--note", default=None)
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    lifecycle = pathlib.Path(args.lifecycle) if args.lifecycle else root / "autoresearch-lifecycle"
    state = _read_json(lifecycle / "state.json", {}) or {}
    live = LiveState(lifecycle, cfg=C.CFG, repo=root, remote_url=args.remote_url,
                     branch=args.branch, publish_enabled=True)
    if args.no_verify:
        live.require_remote_readback = False
    live.attach_state(state)
    ctl = state.get("controller") or {}
    alive = bool(ctl.get("pid") and C.pid_alive(ctl.get("pid")))
    live.sync_from_legacy(state, controller_alive=alive)
    if args.bootstrap_history:
        _bootstrap_historical_decisions(live, state)
    live.write_dashboard(state)
    if not alive:
        # external publisher: never write a fresh heartbeat on behalf of a dead controller
        hb = _read_json(live.hb_path, {}) or {}
        if not hb.get("heartbeat_utc"):
            _atomic_write_json(live.hb_path, {
                "schema_version": 1, "heartbeat_utc": None,
                "controller_run_id": ctl.get("run_id"),
                "controller_status": live._current.get("controller_status"),
                "process_alive": False,
                "current_candidate": live._current.get("current_candidate"),
                "stage": live._current.get("current_stage"),
                "completed_cells": live._current.get("completed_cells"),
                "total_cells": live._current.get("total_cells"),
                "stale_after_seconds": live.heartbeat_stale_seconds,
                "note": ("Published by an offline CLI snapshot; the controller was not running, "
                         "so no live heartbeat timestamp is claimed (freshness = STALE/MISSING)."),
            })
    rec = live.publish(force=True, reason="cli_snapshot" + ("_" + args.note if args.note else ""))
    print(json.dumps(rec, indent=1, sort_keys=True))
    return 0 if rec.get("ok") else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: state_machine.py {status|publish|control} [options]")
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "status":
        return _cli_status(rest)
    if cmd == "publish":
        return _cli_publish(rest)
    if cmd == "control":
        return _cli_control(rest)
    print("unknown command %r" % cmd)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
