#!/usr/bin/env python3
"""Outer candidate lifecycle controller for H6 continuous autoresearch.

Seed policy v3 (stage-dependent, effective 2026-12-22; supersedes the uniform
two-seed rule): 10ep = seed 0 only; 30ep = seed 0 only; 200ep = seeds 0 and 1.
Seed 1 is prohibited at 10ep/30ep; seed 2/3 are prohibited everywhere.  See
stage_config.json (stage_seed_policy) as the single source of truth.

Inner loop  : codex-autoresearch (Git experiments, verify/guard, keep/revert)
              on one candidate development branch, 10ep screen on seed 0 only
              over registered protocols P0 and P3 (2 training cells).
Outer loop  : this controller.  For every candidate Cxxx:
                10ep screen (codex-autoresearch background run, seed 0)
                  -> promote when a finished trial satisfies the v2 screening
                     gate on seed0 P0/P3 (integrity + non-catastrophic +
                     positive signal)
                30ep confirmation (P0/P3 x seed 0, 2 cells; single-seed)
                200ep validation (P0/P3 x seeds 0,1, 4 cells; two-seed mean ->
                     2 protocols x 3 metrics = 6 strict acceptance conditions)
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

import json
import os
import pathlib
import subprocess
import sys
import time
import traceback
import threading
import uuid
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

LIFECYCLE = ROOT / "autoresearch-lifecycle"
STATE_PATH = LIFECYCLE / "state.json"
LOGS = LIFECYCLE / "logs"
REPORTS = LIFECYCLE / "reports"
LEDGER = LIFECYCLE / "LEDGER.md"
EVENTS = LIFECYCLE / "events.jsonl"
HEARTBEAT = LIFECYCLE / "heartbeat.json"
SKILL_CLI = pathlib.Path(os.path.expanduser("~")) / ".agents" / "skills" / "codex-autoresearch" / "scripts" / "autoresearch.py"
PY = sys.executable
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
LIVE = None  # explicit state machine + GitHub live observation interface
ACTIVE_STATE = None  # lifecycle state dict currently managed by this process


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


def live_transition(state, status, force=False, error=None, detail=None):
    """Explicit controller-state transition (best effort; never kills research)."""
    try:
        cur = _live().transition(status, force=force, error=error, detail=detail)
        state["controller_state"] = cur
        return cur
    except Exception as exc:  # noqa: BLE001
        log("live transition warning %s: %r" % (status, exc))
        return None


def live_maybe_publish(force=False):
    try:
        if ACTIVE_STATE is not None:
            _live().attach_state(ACTIVE_STATE)
        return _live().maybe_publish(force=force)
    except Exception as exc:  # noqa: BLE001
        log("live publish warning: %r" % (exc,))
        return None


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
        key = c.get("direction")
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
        "Primary research direction for this candidate: [%s] %s. "
        "Starting mathematical hypothesis: %s "
        "Historical evidence: %s "
        "Relevant code paths: %s "
        "Falsification: %s "
        "You may build several coordinated mechanisms around this direction, but every edit must serve "
        "it; do not silently drift back to the affine-anchor family unless you are explicitly assigned "
        "direction B or give a materially new reason. Document the candidate card at "
        "research/h6_autoresearch/candidate_cards/<cid>-iterNN-<slug>.md."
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
    if STATE_PATH.is_file():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return None


def save_state(state):
    state["updated_at"] = utc()
    C.write_json_atomic(STATE_PATH, state)
    write_ledger(state)


def log_event(state, event, **fields):
    """Append a structured lifecycle event (Stage 3 study identity trail)."""
    ctl = state.get("controller") or {}
    rec = {
        "ts": utc(), "event": event,
        "controller_run_id": ctl.get("run_id"),
        "controller_pid": ctl.get("pid"),
        "candidate_id": state.get("current_candidate"),
    }
    rec.update(fields)
    try:
        LIFECYCLE.mkdir(parents=True, exist_ok=True)
        with open(EVENTS, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def write_heartbeat(state):
    """Local heartbeat; never claims liveness for a dead controller PID."""
    ctl = state.setdefault("controller", {})
    pid = ctl.get("pid")
    alive = bool(pid and C.pid_alive(pid))
    now = utc()
    if alive:
        ctl["last_heartbeat"] = now
    try:
        C.write_json_atomic(HEARTBEAT, {
            "controller_run_id": ctl.get("run_id"), "pid": pid,
            "started_utc": ctl.get("started_utc"), "last_heartbeat": ctl.get("last_heartbeat"),
            "heartbeat_utc": now if alive else ctl.get("last_heartbeat"),
            "process_alive": alive,
            "status": state.get("status"),
            "controller_state": state.get("controller_state"),
            "current_candidate": state.get("current_candidate"),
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
    """One-off migrations: schema 2 (reliability repair v2) and schema 3 (state machine v4)."""
    if not (state.get("schema_version", 1) >= 2 and state.get("gate_policy_version") == "v2"):
        state["schema_version"] = 2
        state["gate_policy_version"] = "v2"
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
    return state


def detect_live_controller(state):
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
        except Exception:
            pass
    return False, "pid_alive_but_no_fresh_heartbeat"


def start_controller_identity(state):
    state["controller"] = {
        "run_id": uuid.uuid4().hex, "pid": os.getpid(),
        "started_utc": utc(), "last_heartbeat": utc(),
        "host": socket.gethostname(),
    }
    state["pid"] = os.getpid()
    write_heartbeat(state)


def reconcile_startup(state):
    """Stage 3 startup reconciliation: read state, check HEAD/branch/inner run."""
    head = C.git_head()
    branch = C.git_branch()
    obs = {"head": head, "branch": branch}
    cid = state.get("current_candidate")
    if cid:
        cand = state["candidates"][cid]
        obs.update({"candidate": cid, "candidate_status": cand.get("status"),
                    "expected_branch": cand.get("branch"),
                    "branch_matches": branch == cand.get("branch")})
        st = skill_status() or {}
        obs["inner_status"] = st.get("status")
        obs["inner_run_id"] = st.get("run_id")
        if cand.get("status") in ("stage10_running", "stage10_launching"):
            if st.get("status") == "active" and st.get("run_id") == cand.get("run_id"):
                obs["reconcile"] = "adopt_active_inner"
                if branch != cand.get("branch"):
                    obs["reconcile"] = "conflict_branch_mismatch_for_active_inner"
            elif st.get("status") == "active":
                obs["reconcile"] = "conflict_other_active_run"
            elif not (cand.get("trials") or []):
                obs["reconcile"] = "inner_missing_no_trials_restart_candidate"
                cand["status"] = "new"
                cand["stage_status"] = R.EXPERIMENT_INCOMPLETE
            else:
                obs["reconcile"] = "inner_terminal_pending_poll"
        else:
            obs["reconcile"] = "no_stage10_action"
    try:
        rec_cells = _live().recover_interrupted_cells(state)
        if rec_cells:
            obs["recovered_cells"] = rec_cells
            log_event(state, "cells_recovered", event_result="RETRYING",
                      candidate_id=state.get("current_candidate"), cells=rec_cells)
    except Exception as exc:  # noqa: BLE001
        log("cell recovery warning: %r" % (exc,))
    log_event(state, "startup_reconciliation", observation=obs,
              result="consistent" if "conflict" not in obs.get("reconcile", "") else obs["reconcile"])
    save_state(state)
    return obs


def choose_parent(state):
    """Select the development parent from the Pareto archive (never one scalar)."""
    arch = []
    for e in (state.get("pareto_archive") or []):
        if e.get("source") != "trial" or e.get("gate_policy") != "v2":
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
    policy = cand.get("gate_policy", "v2")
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
    eligible = (policy == "v2" and vec and min(vec.values()) >= -tol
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
    """30 s local heartbeat write + live heartbeat refresh; publishes live
    status when dirty (event) or every 5 minutes (heartbeat refresh)."""
    while True:
        time.sleep(30)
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
                live.maybe_publish()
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
        time.sleep(min(2.0, rem))
        if time.time() - t0 < 0.0005:
            return True


def verify_command():
    return "\"%s\" tools/autoresearch/h6_verify.py --stage 10ep" % PY


def guard_command():
    return "\"%s\" tools/autoresearch/h6_guard.py --stage 10ep" % PY


def run_skill(args, timeout=180):
    cmd = [PY, str(SKILL_CLI)] + list(args) + ["--repo", str(ROOT)]
    proc = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                          creationflags=NO_WINDOW)
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    return proc.returncode, out, err


def skill_status():
    rc, out, err = run_skill(["status"], timeout=120)
    if rc == 0:
        try:
            payload = json.loads(out)
        except Exception:
            return None
        if isinstance(payload, dict) and payload.get("status") == "not_initialized":
            return None
        return payload
    return None


def archive_inner_run():
    rc, out, err = run_skill(["archive"], timeout=300)
    if rc == 0:
        log("inner run archived: %s" % out.strip().replace("\n", " ")[:300])
        return True
    log("archive_inner_run rc=%s out=%s err=%s" % (rc, out.strip()[:300], err.strip()[:300]))
    return False


def start_inner_controller(cand):
    """Spawn the skill controller as a live child of this persistent lifecycle process.

    The skill's own `launch` detaches the controller; in this Windows harness
    that detached process can vanish right after starting a worker.  The
    controller only needs runtime.json to name its PID within 5 s, which we
    write here as the launcher.  Being a non-detached child of the (long-lived)
    lifecycle background task keeps it alive for the whole run.
    """
    log_path = LOGS / "inner_controller_stdout.log"
    logf = open(log_path, "ab")
    flags = NO_WINDOW | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    proc = subprocess.Popen(
        [PY, str(SKILL_CLI), "_controller", "--repo", str(ROOT)],
        cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT,
        creationflags=flags, close_fds=True,
    )
    rt_path = ROOT / "autoresearch-results" / "runtime.json"
    rt = {}
    if rt_path.is_file():
        try:
            rt = json.loads(rt_path.read_text(encoding="utf-8"))
        except Exception:
            rt = {}
    rt.update({
        "run_id": cand.get("run_id"), "controller_pid": proc.pid, "child_pid": None,
        "state": "running", "started_at": rt.get("started_at") or utc(), "updated_at": utc(),
    })
    C.write_json_atomic(rt_path, rt)
    log("spawned inner controller pid=%s for %s" % (proc.pid, cand.get("id")))
    return proc


def ensure_inner_controller(state, cand):
    """Keep the inner codex-autoresearch controller alive for an active run."""
    st = skill_status()
    if not st or st.get("status") != "active":
        return st
    rt = st.get("runtime") or {}
    if rt.get("controller_alive"):
        return st
    if rt.get("child_alive"):
        return st  # a worker is still running; respawn only after it exits
    start_inner_controller(cand)
    time.sleep(3)
    st2 = skill_status() or {}
    if not (st2.get("runtime") or {}).get("controller_alive"):
        raise RuntimeError("inner controller did not stay alive after respawn")
    return st2


def force_kill_worker():
    """Terminate a recorded orphan worker tree and restore a clean tracked tree."""
    st = skill_status() or {}
    rt = st.get("runtime") or {}
    pid = rt.get("child_pid")
    if pid and rt.get("child_alive"):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        time.sleep(3)
    # Drop any uncommitted edits of the killed worker (ignored dirs are kept).
    try:
        if C.git("status", "--porcelain").strip():
            C.git("reset", "--hard", "HEAD", check=False)
            C.git("clean", "-fd", check=False)
    except Exception as exc:  # noqa: BLE001
        log("force_kill_worker cleanup warning: %s" % exc)


def has_unarchived_artifacts():
    res = ROOT / "autoresearch-results"
    if not res.exists():
        return False
    return sorted(x.name for x in res.iterdir() if x.name != "archive")


def read_events():
    p = ROOT / "autoresearch-results" / "events.jsonl"
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def write_ledger(state):
    lines = [
        "# H6 Continuous Autoresearch — Candidate Ledger",
        "",
        "Updated: %s" % state["updated_at"],
        "",
        "Research status: **%s**   Current candidate: **%s**   Best checkpoint: `%s` (%.4f)" % (
            state["status"], state.get("current_candidate"), state["best_checkpoint"]["sha"][:12],
            state["best_checkpoint"].get("search_score", 0.0)),
        "",
        "| Candidate | Parent | Hypothesis | 10ep | 30ep | 200ep | Status |",
        "|---|---|---|---|---|---|---|",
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
        lines.append("| %s | `%s` | %s | %s | %s | %s | %s |" % (
            cid, c["parent_sha"][:12], (c.get("hypothesis") or "")[:60].replace("|", "/"),
            fmt(s10), fmt(s30), fmt(s200), c["status"]))
    lines += ["", "Failure modes / useful knowledge are recorded in `autoresearch-lifecycle/reports/`."]
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Stage 10ep: inner codex-autoresearch run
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
    "family; stay inside your assigned primary direction unless you explicitly justify a pivot from new evidence. "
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
    "Promotion to 30ep uses the v2 staged gate on seed0 evidence (10ep = screening, not strict 6-metric victory): the trial "
    "must pass integrity/canonical/identity checks, must NOT show catastrophic degradation (seed0 mean "
    "delta below -3.0pp A_last / -1.5pp A_inc / -3.0pp F_last or terminal coverage below 40% on either P0 "
    "or P3), and must show positive empirical signal (at least 1 of the 6 protocol-metric seed0 mean "
    "deltas > 0). Minor single-metric negative differences do not eliminate a candidate. 30ep is "
    "confirmation on seed 0 only (no catastrophic degradation, >=4/6 mean deltas > 0, coverage >=50%); "
    "200ep is strict final acceptance on the two-seed (0,1) mean (all six mean deltas strictly > 0). "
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
    # Historical candidates (C001-C004) were all affine/support-anchor work.
    return DIRECTION_BY_KEY["affine_support_anchor"]


def initial_hypothesis(state, direction=None):
    d = direction or choose_next_direction(state)
    return "[direction %s] %s" % (d["id"], d["name"])


def checkout_candidate_branch(cand):
    if C.git("status", "--porcelain").strip():
        raise RuntimeError("working tree is not clean; cannot switch to candidate branch")
    branch = cand["branch"]
    chk = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/" + branch], cwd=str(ROOT),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
    if chk.returncode == 0:
        # Never reset an existing candidate branch: it may already hold trial
        # commits from the repaired skill state.  Check it out as-is.
        C.git("checkout", "-q", branch)
        tip = C.git_head()
        if cand.get("parent_sha") and tip.startswith(cand["parent_sha"][:7]):
            log("checked out existing %s at parent %s" % (branch, tip[:12]))
        else:
            log("checked out existing %s at %s (parent %s)" % (branch, tip[:12], cand["parent_sha"][:12]))
        return
    C.git("checkout", "-q", "-b", branch, cand["parent_sha"])
    log("created %s at %s" % (branch, cand["parent_sha"][:12]))


def launch_stage10(state, cand):
    cid = cand["id"]
    # Adopt an already-active inner run belonging to this candidate.
    st = skill_status()
    if st and st.get("status") == "active":
        if cand.get("run_id") and st.get("run_id") == cand["run_id"]:
            log("adopting active inner run %s" % cand["run_id"])
            cand["status"] = "stage10_running"
            save_state(state)
            live_transition(state, "RUNNING_10EP")
            try:
                _live().ensure_stage_cells(cand, "10ep")
            except Exception as exc:  # noqa: BLE001
                log("live cells warning: %r" % (exc,))
            live_event("STAGE_STARTED", candidate_id=cid, stage="10ep", outcome="RUNNING",
                       details={"adopted_inner_run_id": cand["run_id"],
                                "cells": [list(x) for x in SM.cells_for_stage("10ep", C.CFG)]})
            live_sync_candidate(cand, "10ep")
            return
        raise RuntimeError("another active inner run exists (%s); refusing to overwrite" % st.get("run_id"))
    if st is not None or has_unarchived_artifacts():
        archive_inner_run()

    checkout_candidate_branch(cand)
    failure_note = ""
    prev = cand.get("failure_context")
    if prev:
        failure_note = "Previous candidate failure context: %s. " % prev
    direction = direction_for(state, cand)
    if not cand.get("direction"):
        cand["direction"] = direction["key"]
        if not cand.get("hypothesis", "").startswith("[direction "):
            cand["hypothesis"] = initial_hypothesis(state, direction)
    cand.setdefault("controller_run_id", (state.get("controller") or {}).get("run_id"))
    cand.setdefault("stage_status", "10ep_screening")
    if "lineage" not in cand:
        cand["lineage"] = {"foundation_sha": (state.get("foundation_checkpoint") or {}).get("sha"),
                           "parent_sha": cand.get("parent_sha"), "parent_candidate": cand.get("parent_candidate"),
                           "new_mechanism": cand.get("hypothesis")}
    goal = GOAL_TEMPLATE.format(
        cid=cid, parent=cand["parent_sha"][:12], branch=cand["branch"],
        failure_note=failure_note, direction_block=direction_block(direction))
    args = [
        "launch", "--goal", goal,
        "--scope", "src/approach",
        "--scope", "fsccl74/run_h6_reset.py",
        "--scope", "tests",
        "--scope", "research/h6_autoresearch",
        "--metric-name", "search_score",
        "--direction", "higher",
        "--verify", verify_command(),
        "--metric-key", "search_score",
        "--target", "100",
        "--guard", guard_command(),
        "--timeout-seconds", "5400",
        "--execution-policy", "danger-full-access",
        "--codex-bin", C.CFG["codex_bin"],
    ]
    log("launching codex-autoresearch for %s (baseline verify takes about 35 min)" % cid)
    cand["status"] = "stage10_launching"
    save_state(state)
    live_transition(state, "RUNNING_10EP")
    try:
        _live().queue_stage_cells(cand, "10ep", reason="inner_loop_launch")
    except Exception as exc:  # noqa: BLE001
        log("live queue cells warning: %r" % (exc,))
    live_event("STAGE_STARTED", candidate_id=cid, stage="10ep", outcome="RUNNING",
               details={"inner_loop": "codex-autoresearch",
                        "seeds": R.seed_policy_for_stage("10ep", C.CFG),
                        "protocols": ["P0", "P3"],
                        "cells": [list(x) for x in SM.cells_for_stage("10ep", C.CFG)]})
    live_sync_candidate(cand, "10ep")
    live_card(cand)
    rc, out, err = run_skill(args, timeout=7200)
    if rc != 0:
        cand["launch_attempts"] = cand.get("launch_attempts", 0) + 1
        state["consecutive_launch_failures"] = state.get("consecutive_launch_failures", 0) + 1
        log("launch failed rc=%s (consecutive=%s) out=%s err=%s" % (
            rc, state["consecutive_launch_failures"], out.strip()[-800:], err.strip()[-800:]))
        live_event("CANDIDATE_LAUNCH_FAILED", candidate_id=cid, stage="10ep",
                   outcome="INFRA_RETRYING", error=(err.strip()[-300:] or out.strip()[-300:]),
                   details={"launch_attempts": cand["launch_attempts"],
                            "consecutive_launch_failures": state["consecutive_launch_failures"]})
        try:
            _live().fail_stage_cells(cand, "10ep", "FAILED_INFRA",
                                     error="inner launch failed",
                                     then_retrying=(state["consecutive_launch_failures"] < 3))
        except Exception as exc:  # noqa: BLE001
            log("live fail cells warning: %r" % (exc,))
        live_sync_candidate(cand, "10ep", error="launch failed")
        live_card(cand)
        if state["consecutive_launch_failures"] >= 3:
            # Repeated launch failure is an infrastructure fault, not an
            # algorithm failure: stop the controller cleanly instead of
            # spinning and spawning processes.
            state["status"] = "BLOCKED"
            state["blocked_reason"] = "launch_failed x%d: %s" % (
                state["consecutive_launch_failures"], err.strip()[-400:] or out.strip()[-400:])
            cand["failure_reason"] = state["blocked_reason"]
            log("INFRA BLOCKED: %s" % state["blocked_reason"])
            save_state(state)
            return
        if cand["launch_attempts"] >= 3:
            cand["status"] = "stage10_failed"
            cand["failure_reason"] = "launch_failed: %s" % (err.strip()[-400:] or out.strip()[-400:])
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
        else:
            cand["status"] = "new"
            time.sleep(min(60, 10 * cand["launch_attempts"]))
        save_state(state)
        return
    state["consecutive_launch_failures"] = 0
    try:
        payload = json.loads(out)
    except Exception:
        payload = {}
    cand["run_id"] = payload.get("run_id")
    cand["baseline_metric"] = payload.get("baseline")
    cand["status"] = "stage10_running"
    cand["updated_at"] = utc()
    if (payload.get("baseline") is not None and state["best_checkpoint"].get("kind") == "foundation"
            and state["best_checkpoint"].get("sha") == cand["parent_sha"]):
        state["best_checkpoint"]["search_score"] = float(payload["baseline"])
    save_state(state)
    log("candidate %s run_id=%s baseline=%s status=%s" % (cid, cand["run_id"], cand.get("baseline_metric"), payload.get("status")))
    live_event("INNER_RUN_LAUNCHED", candidate_id=cid, stage="10ep", outcome=payload.get("status"),
               details={"run_id": cand["run_id"], "baseline": cand.get("baseline_metric")})
    live_sync_candidate(cand, "10ep")
    live_card(cand)
    if payload.get("status") == "active":
        try:
            ensure_inner_controller(state, cand)
        except Exception as exc:  # noqa: BLE001
            log("controller supervision warning after launch: %s" % exc)


def ensure_trial_ref(sha):
    """Persistent git ref so an evaluated trial commit survives branch resets/reverts."""
    if not sha:
        return
    try:
        C.git("update-ref", "refs/ar/trials/%s" % sha[:12], sha)
    except Exception as exc:  # noqa: BLE001
        log("trial ref warning %s: %r" % (sha[:12], exc))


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
    try:
        names = [x.strip() for x in C.git("diff", "--name-only", sha + "^", sha).splitlines() if x.strip()]
    except Exception as exc:  # noqa: BLE001
        ok = ok and add("commit_diff_readable", False, repr(exc))
    if names:
        mutable = list(cfg.get("mutable_scope") or [])
        outside = [n for n in names if not any(n == p or n.startswith(p.rstrip("/") + "/") or n.startswith(p) for p in mutable)]
        ok = ok and add("scope_paths", not outside, "changed=%d outside=%s" % (len(names), outside[:5]))
        src_changes = [n for n in names if n.startswith("src/approach/")]
        ok = ok and add("algorithm_change_present", bool(src_changes), "src_changes=%s" % src_changes[:5])
        try:
            import h6_guard as G
            diff = C.git("diff", "--unified=0", sha + "^", sha, "--", "src/approach", "fsccl74")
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
            mok, mdet = R.evaluate_mechanism_evidence(spec, cells)
            if spec is None:
                add("mechanism_evidence", True, "no block declared; generic activation checked")
            else:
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
    """Retry SYNC_PENDING with persisted status/heartbeat until verified."""
    attempt = 0
    while True:
        rec = sync_stage_evidence(state, cand, stage, res=res, failure=failure,
                                  report_path=report_path, meta_extra=meta_extra)
        if rec.get("ok"):
            return rec
        attempt += 1
        cand["stage_status"] = "SYNC_PENDING"
        cand["evidence_sync_pending"] = {"stage": stage, "attempt": attempt, "error": rec.get("error")}
        save_state(state)
        write_heartbeat(state)
        log("evidence sync pending for %s %s (attempt %d): %s" % (
            cand["id"], stage, attempt, rec.get("error")))
        time.sleep(60)


def evaluation_policy(cand, stage):
    """Pre-repair candidates keep the pre-repair strict gate for their lifecycle."""
    if cand.get("gate_policy") == "legacy_v1":
        return "legacy_v1"
    return "v2"


def stage10_gate_artifact(sha):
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
    return res


def stop_and_archive_for_promotion(state, cand, promote):
    """Stop the inner codex-autoresearch run and archive it after a 10ep pass."""
    st = skill_status()
    if st and st.get("status") == "active":
        rt = st.get("runtime") or {}
        if rt.get("controller_alive"):
            log("trial %s passed 10ep gate; requesting stop of inner run" % promote[:12])
            run_skill(["stop"], timeout=120)
            deadline = time.time() + 3 * 3600
            while time.time() < deadline:
                time.sleep(20)
                st = skill_status()
                if st is None:
                    continue
                rt = st.get("runtime") or {}
                if st.get("status") not in ("active",) and not rt.get("controller_alive") and not rt.get("child_alive"):
                    break
            else:
                raise RuntimeError("inner run did not stop within 3h after promotion")
        else:
            log("trial %s passed 10ep gate (controller absent); waiting for worker" % promote[:12])
            deadline = time.time() + 900
            while time.time() < deadline:
                stx = skill_status() or {}
                rtx = stx.get("runtime") or {}
                if not rtx.get("child_alive") or stx.get("status") != "active":
                    break
                time.sleep(5)
            stx = skill_status() or {}
            rtx = stx.get("runtime") or {}
            if rtx.get("child_alive"):
                log("worker still alive after 900s; terminating orphan worker tree")
                force_kill_worker()
            rc_stop, out_stop, err_stop = run_skill(["stop"], timeout=120)
            if rc_stop != 0:
                log("orphan stop failed rc=%s err=%s; cleaning tree and retrying" % (rc_stop, err_stop.strip()[-300:]))
                force_kill_worker()
                rc_stop, out_stop, err_stop = run_skill(["stop"], timeout=120)
                if rc_stop != 0:
                    raise RuntimeError("cannot stop orphaned inner run: %s" % (err_stop.strip()[-300:] or out_stop.strip()[-300:]))
    deadline = time.time() + 600
    while time.time() < deadline:
        st2 = skill_status()
        if st2 is None or (not (st2.get("runtime") or {}).get("controller_alive")
                           and not (st2.get("runtime") or {}).get("child_alive")):
            break
        time.sleep(10)
    archive_inner_run()


def poll_stage10(state, cand):
    events = read_events()
    seen = set(cand.get("trials_seen", []))
    promote = cand.get("promote_sha")
    promote_score = cand.get("promote_score")
    policy = evaluation_policy(cand, "10ep")
    promote_trial_policy = None
    promoted_trial = None
    for ev in events:
        if ev.get("event") != "iteration":
            continue
        sha = ev.get("trial_commit")
        if not sha or sha in seen:
            continue
        seen.add(sha)
        res = stage10_gate_artifact(sha)
        gate_info = None
        vec = {}
        if res is not None:
            gate_info = R.evaluate_gate("10ep", res, C.CFG, policy=policy)
            gate_pass = gate_info["verdict"] == R.STAGE_PASSED
            vec = gate_info["vector"]
        else:
            gate_pass = False
        trial = {
            "iteration": ev.get("iteration"), "trial_commit": sha, "outcome": ev.get("outcome"),
            "description": ev.get("description"), "trial_metric": ev.get("trial_metric"),
            "guard": ev.get("guard"), "head": ev.get("head"),
            "gate_policy": policy,
            "gate_verdict": gate_info["verdict"] if gate_info else R.EXPERIMENT_INCOMPLETE,
            "gate_reasons": gate_info["reasons"] if gate_info else ["no valid verify artifact"],
        }
        if res is not None:
            ensure_trial_ref(sha)
            trial.update({
                "search_score": res["search_score"], "gate_pass": bool(gate_pass),
                "seeds": res.get("seeds"), "vector": vec,
                "deltas": {p: (res.get("protocols", {}).get(p, {}).get("mean_signed_deltas")
                               or res.get("protocols", {}).get(p, {}).get("signed_deltas"))
                           for p in ("P0", "P3")},
                "coverage": {p: res["protocols"][p]["terminal_coverage_count"] for p in ("P0", "P3")},
            })
            live_event("CODE_COMMITTED", candidate_id=cand["id"], stage="10ep", code_sha=sha,
                       outcome=ev.get("outcome"),
                       details={"iteration": ev.get("iteration"),
                                "search_score": res.get("search_score"),
                                "trial_metric": ev.get("trial_metric"),
                                "guard": ev.get("guard"),
                                "description": (ev.get("description") or "")[:400],
                                "seeds": res.get("seeds"),
                                "gate_verdict": trial["gate_verdict"]})
            try:
                _live().queue_stage_cells(cand, "10ep",
                                          reason="trial_observed_iter_%s" % ev.get("iteration"))
                _live().complete_stage_cells(cand, "10ep", res, trial_sha=sha, observed=True)
                live_sync_candidate(cand, "10ep")
            except Exception as exc:  # noqa: BLE001
                log("live trial cells warning: %r" % (exc,))
        else:
            trial.update({"search_score": None, "gate_pass": False})
            live_event("TRIAL_RESULT_MISSING", candidate_id=cand["id"], stage="10ep",
                       code_sha=sha, outcome=R.EXPERIMENT_INCOMPLETE,
                       error="no valid verify artifact for trial commit %s" % sha[:12],
                       details={"iteration": ev.get("iteration"),
                                "gate_verdict": trial["gate_verdict"],
                                "reasons": trial["gate_reasons"]})
            try:
                if (cand.get("cells") or {}).get("10ep"):
                    _live().fail_stage_cells(cand, "10ep", "FAILED_RESULT_VALIDATION",
                                             error="no valid verify artifact", trial_sha=sha)
                    live_sync_candidate(cand, "10ep")
            except Exception as exc:  # noqa: BLE001
                log("live trial failure cells warning: %r" % (exc,))
        cand.setdefault("trials", []).append(trial)
        log("candidate %s trial #%s %s score=%s gate=%s verdict=%s keep=%s" % (
            cand["id"], trial["iteration"], sha[:12], trial["search_score"], trial["gate_pass"],
            trial["gate_verdict"], trial["outcome"]))
        log_event(state, "trial_evaluated", candidate_id=cand["id"], code_sha=sha,
                  stage="10ep", event_result=trial["gate_verdict"],
                  search_score=trial["search_score"], gate_pass=gate_pass,
                  outcome=ev.get("outcome"), vector=vec,
                  reasons=trial["gate_reasons"])

        if res is not None and ev.get("guard") == "pass" and ev.get("outcome") == "keep":
            consider_checkpoint(state, cand, sha, res, vec)
        if gate_pass and not promote:
            p_ok, p_checks = prepromotion_guard(cand, sha, res)
            if p_ok:
                trial["prepromotion_guard"] = "pass"
                promote = sha
                promote_score = trial["search_score"]
                promote_trial_policy = policy
                promoted_trial = trial
                # v2 gate-passing trial enters the Pareto archive even if the
                # inner search discarded it on its scalar search_score.
                consider_checkpoint(state, cand, sha, res, vec)
                log_event(state, "prepromotion_guard", candidate_id=cand["id"], code_sha=sha,
                          stage="10ep", event_result="PASS", checks=p_checks)
                live_event("PREPROMOTION_GUARD", candidate_id=cand["id"], stage="10ep",
                           code_sha=sha, outcome="PASS",
                           details={"checks": ["%s:%s" % (c.get("name"), c.get("ok")) for c in p_checks]})
            else:
                trial["prepromotion_guard"] = "fail"
                trial["promotion_blocked_checks"] = [c for c in p_checks if not c["ok"]]
                log_event(state, "prepromotion_guard", candidate_id=cand["id"], code_sha=sha,
                          stage="10ep", event_result="GUARD_FAILED", checks=p_checks)
                live_event("PREPROMOTION_GUARD", candidate_id=cand["id"], stage="10ep",
                           code_sha=sha, outcome=R.GUARD_FAILED,
                           error="; ".join(str(c.get("name")) for c in p_checks if not c["ok"]),
                           details={"blocked_checks": [c for c in p_checks if not c["ok"]]})
                log("candidate %s trial %s failed lightweight prepromotion guard" % (cand["id"], sha[:12]))
    cand["trials_seen"] = sorted(seen)
    if promote:
        cand["promote_sha"] = promote
        cand["promote_score"] = promote_score
    save_state(state)

    st = skill_status()
    if not promote and st and st.get("status") == "active":
        st = ensure_inner_controller(state, cand)
    if promote:
        res = stage10_gate_artifact(promote) or {}
        cand["candidate_sha"] = promote
        gi_pre = R.evaluate_gate("10ep", res, C.CFG, policy=(promote_trial_policy or policy)) if res else {}
        # Ordering: metrics finalized -> FINALIZING -> stop/archive inner ->
        # ARCHIVING (evidence generate/validate/push/verify) -> EVALUATING gate ->
        # decision recorded -> promotion.
        live_transition(state, "FINALIZING_10EP")
        try:
            _live().ensure_stage_cells(cand, "10ep")
            _live().complete_stage_cells(cand, "10ep", res, trial_sha=promote, observed=True)
            live_sync_candidate(cand, "10ep")
        except Exception as exc:  # noqa: BLE001
            log("live finalize cells warning: %r" % (exc,))
        live_event("STAGE_FINALIZED", candidate_id=cand["id"], stage="10ep", code_sha=promote,
                   outcome="metrics_computed",
                   details={"search_score": res.get("search_score"), "seeds": res.get("seeds"),
                            "vector": gi_pre.get("vector", {}),
                            "gate_verdict_precheck": gi_pre.get("verdict")})
        stop_and_archive_for_promotion(state, cand, promote)
        res = stage10_gate_artifact(promote) or {}
        cand["stage_status"] = R.STAGE_PASSED
        gi = R.evaluate_gate("10ep", res, C.CFG, policy=(promote_trial_policy or policy)) if res else {}
        cand["stage10_summary"] = {
            "gate_pass": True, "gate_verdict": gi.get("verdict", R.STAGE_PASSED),
            "gate_policy": promote_trial_policy or policy,
            "search_score": res.get("search_score"), "seeds": res.get("seeds"),
            "vector": gi.get("vector", {}),
            "deltas": {p: (res.get("protocols", {}).get(p, {}).get("mean_signed_deltas")
                           or res.get("protocols", {}).get(p, {}).get("signed_deltas")) for p in ("P0", "P3")},
            "coverage": {p: res.get("protocols", {}).get(p, {}).get("terminal_coverage_count") for p in ("P0", "P3")},
            "artifact": str(ROOT / "autoresearch-lifecycle" / "verify" / promote[:12] / "result.json"),
        }
        report_p = LIFECYCLE / "verify" / promote[:12] / "report.md"
        live_transition(state, "ARCHIVING_10EP")
        ev = sync_stage_evidence(state, cand, "10ep", res=res if res else None,
                                 report_path=str(report_p) if report_p.is_file() else None)
        if not ev.get("ok"):
            cand["status"] = "stage10_sync_pending"
            cand["stage_status"] = "SYNC_PENDING"
            cand["pending_evidence_stage"] = "10ep"
            cand["updated_at"] = utc()
            save_state(state)
            write_candidate_report(cand)
            live_sync_candidate(cand, "10ep", error=ev.get("error"))
            live_card(cand)
            log("candidate %s 10ep evidence SYNC_PENDING; promotion blocked until remote verified" % cand["id"])
            return
        live_transition(state, "EVALUATING_10EP_GATE")
        try:
            _live().archive_stage_cells(cand, "10ep")
            _live().record_decision(
                cand, "10ep", gi,
                summary={"delta": cand["stage10_summary"]["deltas"],
                         "coverage": cand["stage10_summary"]["coverage"],
                         "seeds": res.get("seeds")},
                evidence=ev,
                meta={"prepromotion_guard": (promoted_trial or {}).get("prepromotion_guard", "pass"),
                      "trial_sha": promote})
        except Exception as exc:  # noqa: BLE001
            log("live 10ep decision warning: %r" % (exc,))
        cand["status"] = "stage30_running"
        cand["stage_status"] = "30ep_confirmation"
        cand["updated_at"] = utc()
        save_state(state)
        write_candidate_report(cand)
        log_event(state, "candidate_promoted", candidate_id=cand["id"], code_sha=promote,
                  stage="10ep", event_result="STAGE_PASSED", vector=gi.get("vector", {}))
        live_transition(state, "RUNNING_30EP")
        live_event("CANDIDATE_PROMOTED", candidate_id=cand["id"], stage="10ep",
                   code_sha=promote, evidence_commit=ev.get("remote_commit"),
                   outcome=R.STAGE_PASSED,
                   details={"next_stage": "30ep", "next_seeds": R.seed_policy_for_stage("30ep", C.CFG),
                            "vector": gi.get("vector", {})})
        live_sync_candidate(cand, "30ep")
        live_card(cand)
        log("candidate %s promoted at %s -> stage30" % (cand["id"], promote[:12]))
        return

    status = st.get("status") if st else None
    if status in ("complete", "stopped", "blocked", "error"):
        rt = (st or {}).get("runtime") or {}
        if rt.get("child_alive"):
            return
        evaluated = [t for t in (cand.get("trials") or []) if t.get("gate_verdict") in (
            R.STAGE_PASSED, R.ALGORITHM_GATE_FAILED)]
        if status in ("error", "blocked") or not evaluated:
            # Infrastructure / incomplete run: never convert into algorithm failure.
            archive_inner_run()
            cand["infra_retry_count"] = cand.get("infra_retry_count", 0) + 1
            cand["stage_status"] = R.INFRA_RETRYING if status in ("error", "blocked") else R.EXPERIMENT_INCOMPLETE
            cand["status"] = "stage10_infra_retry"
            cand["failure_context"] = (
                "%s inner run ended status=%s with %d valid trials; classified %s (attempt %d) — retry same candidate" % (
                    cand["id"], status, len(evaluated), cand["stage_status"], cand["infra_retry_count"]))
            cand["updated_at"] = utc()
            save_state(state)
            log_event(state, "inner_run_incomplete", candidate_id=cand["id"],
                      code_sha=cand.get("promote_sha"), stage="10ep",
                      event_result=cand["stage_status"], inner_status=status,
                      valid_trials=len(evaluated), attempt=cand["infra_retry_count"])
            live_event("INNER_RUN_INCOMPLETE", candidate_id=cand["id"], stage="10ep",
                       outcome=cand["stage_status"], error="inner run status=%s" % status,
                       details={"inner_status": status, "valid_trials": len(evaluated),
                                "attempt": cand["infra_retry_count"],
                                "retry_same_candidate": True})
            try:
                if (cand.get("cells") or {}).get("10ep"):
                    _live().fail_stage_cells(cand, "10ep", "FAILED_INFRA",
                                             error="inner run status=%s" % status,
                                             then_retrying=True)
                live_sync_candidate(cand, "10ep", error="inner run incomplete (infra retry)")
                live_card(cand)
            except Exception as exc:  # noqa: BLE001
                log("live infra-retry cells warning: %r" % (exc,))
            return
        archive_inner_run()
        verdicts = ["%s:%s" % (str(t.get("trial_commit"))[:10], t.get("gate_verdict")) for t in evaluated[-4:]]
        last_res = stage10_gate_artifact(evaluated[-1].get("trial_commit")) if evaluated else None
        if last_res is not None:
            cand["candidate_sha"] = evaluated[-1].get("trial_commit")
        live_transition(state, "ARCHIVING_10EP")
        ev = sync_stage_evidence_blocking(
            state, cand, "10ep", res=last_res,
            report_path=str(LIFECYCLE / "verify" / (cand.get("candidate_sha") or "")[:12] / "report.md"),
            meta_extra={"label": "stage_failed",
                        "notes": {"failure_reason": "10ep screening: no trial passed v2 gate", "verdicts": verdicts}})
        live_transition(state, "EVALUATING_10EP_GATE")
        fail_gi = {"verdict": R.ALGORITHM_GATE_FAILED,
                   "reasons": ["10ep screening: no trial passed v2 gate"] + verdicts,
                   "vector": {}, "metrics_positive": 0}
        try:
            if (cand.get("cells") or {}).get("10ep"):
                _live().fail_stage_cells(cand, "10ep", "FAILED_RESULT_VALIDATION",
                                         error="no trial passed v2 gate")
            _live().record_decision(cand, "10ep", fail_gi,
                                    summary={"delta": {}, "coverage": {}}, evidence=ev,
                                    meta={"trials": verdicts,
                                          "note": "no valid gate-passing trial on this candidate"})
            _live().archive_stage_cells(cand, "10ep")
        except Exception as exc:  # noqa: BLE001
            log("live 10ep failure decision warning: %r" % (exc,))
        cand["status"] = "stage10_failed"
        cand["stage_status"] = R.ALGORITHM_GATE_FAILED
        cand["failure_reason"] = "10ep screening: no trial passed v2 gate (%s)" % ", ".join(verdicts)
        cand["failure_context"] = "%s %s" % (cand["failure_reason"], (evaluated[-1].get("gate_reasons") or ""))
        state["last_failed_candidate"] = cand["id"]
        state["current_candidate"] = None
        cand["updated_at"] = utc()
        save_state(state)
        write_candidate_report(cand)
        log_event(state, "candidate_algorithm_failed", candidate_id=cand["id"], stage="10ep",
                  event_result=R.ALGORITHM_GATE_FAILED, trials=verdicts)
        live_transition(state, "CREATING_NEXT_CANDIDATE")
        live_event("CANDIDATE_ARCHIVED", candidate_id=cand["id"], stage="10ep",
                   outcome=R.ALGORITHM_GATE_FAILED,
                   evidence_commit=ev.get("remote_commit"),
                   details={"failure_reason": cand["failure_reason"], "trials": verdicts})
        live_sync_candidate(cand, "10ep", error=cand["failure_reason"])
        live_card(cand)
        log("candidate %s stage10 algorithm gate failed: %s" % (cand["id"], cand["failure_reason"]))


def pick_next_from_failure(state):
    """Create the next candidate, carrying the failure knowledge."""
    prev_id = state.get("last_failed_candidate")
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
        "parent_sha": parent["sha"],
        "parent_candidate": parent.get("candidate_id", "foundation"),
        "gate_policy": "v2",
        "direction": direction["key"],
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
    state["current_candidate"] = cid
    save_state(state)
    log_event(state, "candidate_created", candidate_id=cid, parent_sha=parent["sha"],
              event_result="created", direction=direction["id"], gate_policy="v2")
    live_transition(state, "IMPLEMENTING_CANDIDATE")
    live_event("CANDIDATE_CREATED", candidate_id=cid, stage="10ep",
               code_sha=None, outcome="created",
               details={"parent_sha": parent["sha"],
                        "parent_candidate": parent.get("candidate_id", "foundation"),
                        "direction": direction["id"], "direction_key": direction["key"],
                        "branch": cand["branch"], "hypothesis": hypothesis,
                        "gate_policy": "v2", "seed_policy": R.seed_policy_for_stage("10ep", C.CFG)})
    live_sync_candidate(cand, stage="10ep")
    live_card(cand)
    log("created candidate %s (parent=%s, direction=%s/%s) after %s" % (
        cid, parent["sha"][:12], direction["id"], direction["key"], prev_id))
    return cand


# --------------------------------------------------------------------------
# Stage 30ep / 200ep validation
# --------------------------------------------------------------------------
def run_validation(state, cand, stage):
    cid = cand["id"]
    sha = cand["candidate_sha"]
    report_dir = REPORTS
    report_dir.mkdir(parents=True, exist_ok=True)
    log_path = report_dir / ("validation_%s_%s.log" % (cid, stage))
    policy_hint = evaluation_policy(cand, stage)
    cmd = [PY, str(HERE / "stage_validate.py"), "--candidate", sha, "--candidate-id", cid,
           "--stage", stage, "--gate-policy", policy_hint]
    if stage == "10ep":
        cmd = [PY, str(HERE / "h6_verify.py"), "--stage", "10ep"]
    log("starting %s validation for %s at %s" % (stage, cid, sha[:12]))
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write("\n=== %s start %s ===\n" % (utc(), " ".join(cmd)))
        lf.flush()
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT,
                                creationflags=NO_WINDOW)
        rc = proc.wait()
    res_path = LIFECYCLE / "validation" / cid / stage / "result.json"
    res_obj = None
    if res_path.is_file():
        try:
            res_obj = json.loads(res_path.read_text(encoding="utf-8"))
        except Exception:
            res_obj = None
    if (res_obj and res_obj.get("ok") and res_obj.get("candidate_sha") == sha
            and res_obj.get("stage") == stage):
        return {"kind": "result", "result": res_obj, "rc": rc}
    log_text = ""
    try:
        log_text = log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
    except Exception:
        pass
    if res_obj and res_obj.get("ok") and res_obj.get("candidate_sha") != sha:
        fc = R.IDENTITY_INVALID
    else:
        fc = R.classify_measurement_failure(rc, res_obj, log_text)
    if res_path.is_file():
        try:
            os.replace(str(res_path), str(res_path.with_name(
                "result.invalid.%s.json" % time.strftime("%H%M%S"))))
        except Exception:
            pass
    log("%s validation subprocess rc=%s classified %s" % (stage, rc, fc))
    return {"kind": "failure", "failure_class": fc, "rc": rc, "log": str(log_path)}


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


def validate_loop(state, cand, stage):
    """Measurement loop with Stage-2 failure classification and explicit
    state-machine ordering.

    Infrastructure / incomplete / identity / result faults retry the SAME
    candidate and experiment identity with backoff; they never become
    ALGORITHM_GATE_FAILED.  Only a valid complete artifact can produce a
    performance verdict.  Ordering for a valid stage end:
      cells start -> measurement -> metrics (FINALIZING) -> cells completed ->
      evidence bundle + local validation + push + remote read-back (ARCHIVING)
      -> gate evaluation -> decision ledger -> promote / accept / next candidate.
    """
    policy = evaluation_policy(cand, stage)
    infra_attempts = 0
    backoff = list(C.CFG.get("infra_policy", {}).get("backoff_seconds", [60, 300, 600, 900]))
    retire_after = int(C.CFG.get("infra_policy", {}).get("retire_after_attempts", 12))
    run_state = "RUNNING_30EP" if stage == "30ep" else "RUNNING_200EP"
    fin_state = "FINALIZING_30EP" if stage == "30ep" else "FINALIZING_200EP"
    arch_state = "ARCHIVING_30EP" if stage == "30ep" else "ARCHIVING_200EP"
    eval_state = "EVALUATING_30EP_GATE" if stage == "30ep" else "EVALUATING_200EP_GATE"
    live_transition(state, run_state)
    live_event("STAGE_STARTED", candidate_id=cand["id"], stage=stage,
               code_sha=cand.get("candidate_sha"), outcome="RUNNING",
               details={"seed_policy": R.seed_policy_for_stage(stage, C.CFG),
                        "epochs": int(C.CFG["stages"][stage]["epochs"]),
                        "cells": [list(x) for x in SM.cells_for_stage(stage, C.CFG)]})
    while True:
        try:
            _live().start_stage_cells(cand, stage, reason="validation_batch_launch")
            live_sync_candidate(cand, stage)
        except Exception as exc:  # noqa: BLE001
            log("live start cells warning: %r" % (exc,))
        try:
            out = run_validation(state, cand, stage)
        except Exception as exc:  # noqa: BLE001
            log("%s validation exception: %r" % (stage, exc))
            out = {"kind": "failure", "failure_class": R.INFRA_RETRYING, "rc": None, "log": repr(exc)}
        if out["kind"] == "failure":
            infra_attempts += 1
            fc = out["failure_class"]
            cand["stage_status"] = fc
            cand["infra_retry_count"] = cand.get("infra_retry_count", 0) + 1
            cand["updated_at"] = utc()
            log("%s validation %s attempt=%d failure_class=%s" % (stage, cand["id"], infra_attempts, fc))
            log_event(state, "validation_failure_classified", candidate_id=cand["id"],
                      code_sha=cand.get("candidate_sha"), stage=stage, event_result=fc,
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
            save_state(state)
            write_candidate_report(cand)
            delay = backoff[min(infra_attempts - 1, len(backoff) - 1)]
            if infra_attempts >= retire_after:
                log_event(state, "validation_infra_paused", candidate_id=cand["id"], stage=stage,
                          code_sha=cand.get("candidate_sha"), event_result="PAUSED_INFRA",
                          attempt=infra_attempts)
                live_event("VALIDATION_INFRA_PAUSED", candidate_id=cand["id"], stage=stage,
                           code_sha=cand.get("candidate_sha"), outcome="PAUSED_INFRA",
                           details={"attempts": infra_attempts})
                delay = max(delay, 3600)
            if not _sleep_interruptible(delay):
                live_event('HOLD_PENDING_DURING_RETRY', candidate_id=cand['id'], stage=stage,
                           outcome='PAUSED_PENDING', details={'reason': 'brain hold/stop requested during infra backoff'})
                return
            continue
        res = out["result"]
        gi = R.evaluate_gate(stage, res, C.CFG, policy=policy)
        if gi["verdict"] not in (R.STAGE_PASSED, R.ALGORITHM_GATE_FAILED):
            infra_attempts += 1
            cand["stage_status"] = gi["verdict"]
            log_event(state, "validation_artifact_invalid", candidate_id=cand["id"],
                      code_sha=cand.get("candidate_sha"), stage=stage,
                      event_result=gi["verdict"], reasons=gi.get("reasons"))
            try:
                _live().fail_stage_cells(cand, stage, "FAILED_RESULT_VALIDATION",
                                         error="artifact invalid: %s" % gi["verdict"],
                                         then_retrying=True)
                live_event("VALIDATION_ARTIFACT_INVALID", candidate_id=cand["id"], stage=stage,
                           code_sha=cand.get("candidate_sha"), outcome=gi["verdict"],
                           error="; ".join(str(x) for x in (gi.get("reasons") or []))[:400],
                           details={"attempt": infra_attempts,
                                    "classification": "RESULT_VALIDATION_FAILURE",
                                    "retry_same_candidate": True})
                live_sync_candidate(cand, stage,
                                    error="%s artifact invalid %s; retry" % (stage, gi["verdict"]))
                live_card(cand)
            except Exception as exc:  # noqa: BLE001
                log("live artifact invalid warning: %r" % (exc,))
            save_state(state)
            if not _sleep_interruptible(backoff[min(infra_attempts - 1, len(backoff) - 1)]):
                live_event('HOLD_PENDING_DURING_RETRY', candidate_id=cand['id'], stage=stage,
                           outcome='PAUSED_PENDING', details={'reason': 'brain hold/stop requested during artifact retry'})
                return
            continue
        break

    # valid complete artifact: finalize metrics + cells before evidence archive
    live_transition(state, fin_state)
    summary = summarize_validation(res)
    summary.update({
        "gate_verdict": gi["verdict"], "gate_reasons": gi.get("reasons"),
        "gate_policy": policy, "vector": gi.get("vector") or {},
        "seeds": res.get("seeds"), "evidence_scope": res.get("evidence_scope"),
        "artifact": str(LIFECYCLE / "validation" / cand["id"] / stage / "result.json"),
        "gate_rule": res.get("gate_rule"),
    })
    key = "stage30" if stage == "30ep" else "stage200"
    try:
        _live().complete_stage_cells(cand, stage, res, trial_sha=cand.get("candidate_sha"))
        live_sync_candidate(cand, stage)
    except Exception as exc:  # noqa: BLE001
        log("live complete cells warning: %r" % (exc,))
    live_event("STAGE_FINALIZED", candidate_id=cand["id"], stage=stage,
               code_sha=cand.get("candidate_sha"), outcome="metrics_computed",
               details={"vector": gi.get("vector") or {}, "seeds": res.get("seeds"),
                        "deltas": summary.get("delta") or {}, "coverage": summary.get("coverage") or {},
                        "gate_verdict_precheck": gi["verdict"],
                        "cells": [list(x) for x in SM.cells_for_stage(stage, C.CFG)]})

    report_p = LIFECYCLE / "validation" / cand["id"] / stage / "report.md"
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

    # gate evaluation + decision after evidence is remotely archived
    live_transition(state, eval_state)
    gi_after = R.evaluate_gate(stage, res, C.CFG, policy=policy)
    summary.update({
        "gate_verdict": gi_after["verdict"], "gate_reasons": gi_after.get("reasons"),
        "vector": gi_after.get("vector") or gi.get("vector") or {},
    })
    cand["stage_status"] = gi_after["verdict"]
    cand["%s_summary" % key] = summary
    cand["updated_at"] = utc()
    log_event(state, "stage_gate_evaluated", candidate_id=cand["id"], code_sha=cand.get("candidate_sha"),
              stage=stage, event_result=gi_after["verdict"], vector=gi_after.get("vector"),
              reasons=gi_after.get("reasons"))
    dec = None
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
                  "gate_rule": res.get("gate_rule")})
        live_event("DECISION_PUBLISHED", candidate_id=cand["id"], stage=stage,
                   code_sha=cand.get("candidate_sha"),
                   evidence_commit=(dec.get("evidence_sync") or {}).get("commit"),
                   outcome=dec.get("verdict"),
                   details={"decision_id": dec.get("decision_id"),
                            "gate_pass": dec.get("gate_pass")})
    except Exception as exc:  # noqa: BLE001
        log("live decision warning: %r" % (exc,))

    if stage == "30ep":
        if gi_after["verdict"] == R.STAGE_PASSED:
            cand["status"] = "stage200_running"
            save_state(state)
            write_candidate_report(cand)
            live_transition(state, "RUNNING_200EP")
            live_event("CANDIDATE_PROMOTED", candidate_id=cand["id"], stage="30ep",
                       code_sha=cand.get("candidate_sha"),
                       evidence_commit=ev.get("remote_commit"),
                       outcome=R.STAGE_PASSED,
                       details={"next_stage": "200ep",
                                "next_seeds": R.seed_policy_for_stage("200ep", C.CFG),
                                "vector": gi_after.get("vector") or {}})
            live_sync_candidate(cand, "200ep")
            live_card(cand)
            log("candidate %s passed 30ep -> stage200" % cand["id"])
        else:
            cand["status"] = "stage30_failed"
            cand["failure_reason"] = "30ep confirmation gate failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 30ep gate: deltas %s coverage %s reasons=%s" % (
                cand["id"], json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]),
                "; ".join(gi_after["reasons"])[:400])
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "candidate_algorithm_failed", candidate_id=cand["id"],
                      code_sha=cand.get("candidate_sha"), stage="30ep",
                      event_result=R.ALGORITHM_GATE_FAILED)
            live_transition(state, "CREATING_NEXT_CANDIDATE")
            live_event("CANDIDATE_ARCHIVED", candidate_id=cand["id"], stage="30ep",
                       code_sha=cand.get("candidate_sha"),
                       evidence_commit=ev.get("remote_commit"),
                       outcome=R.ALGORITHM_GATE_FAILED,
                       details={"failure_reason": cand["failure_reason"],
                                "deltas": summary["delta"], "coverage": summary["coverage"]})
            live_sync_candidate(cand, "30ep", error=cand["failure_reason"])
            live_card(cand)
            log("candidate %s failed 30ep" % cand["id"])
    else:
        if gi_after["verdict"] == R.STAGE_PASSED:
            cand["status"] = "accepted"
            state["status"] = "ACCEPTED"
            state["accepted"] = {"candidate_id": cand["id"], "sha": cand["candidate_sha"], "at": utc(),
                                 "vector": gi_after.get("vector")}
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "research_accepted", candidate_id=cand["id"],
                      code_sha=cand.get("candidate_sha"), stage="200ep",
                      event_result=R.STAGE_PASSED, vector=gi_after.get("vector"))
            live_transition(state, "SUCCESS")
            live_event("RESEARCH_ACCEPTED", candidate_id=cand["id"], stage="200ep",
                       code_sha=cand.get("candidate_sha"),
                       evidence_commit=ev.get("remote_commit"),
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
            log("RESEARCH_ACCEPTED: candidate %s sha=%s" % (cand["id"], cand["candidate_sha"]))
        else:
            cand["status"] = "stage200_failed"
            cand["failure_reason"] = "200ep final acceptance failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 200ep gate: deltas %s coverage %s reasons=%s" % (
                cand["id"], json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]),
                "; ".join(gi_after["reasons"])[:400])
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
            save_state(state)
            write_candidate_report(cand)
            log_event(state, "candidate_algorithm_failed", candidate_id=cand["id"],
                      code_sha=cand.get("candidate_sha"), stage="200ep",
                      event_result=R.ALGORITHM_GATE_FAILED)
            live_transition(state, "CREATING_NEXT_CANDIDATE")
            live_event("CANDIDATE_ARCHIVED", candidate_id=cand["id"], stage="200ep",
                       code_sha=cand.get("candidate_sha"),
                       evidence_commit=ev.get("remote_commit"),
                       outcome=R.ALGORITHM_GATE_FAILED,
                       details={"failure_reason": cand["failure_reason"],
                                "deltas": summary["delta"], "coverage": summary["coverage"]})
            live_sync_candidate(cand, "200ep", error=cand["failure_reason"])
            live_card(cand)
            log("candidate %s failed 200ep -> next candidate" % cand["id"])


def main():
    global ACTIVE_STATE
    LIFECYCLE.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    state = load_state()
    if state is None:
        foundation = C.git_head()
        state = {
            "schema": 3, "schema_version": 3, "gate_policy_version": "v2",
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

    start_controller_identity(state)
    state["controller_state"] = "RECOVERING"
    save_state(state)
    ACTIVE_STATE = state
    log("lifecycle controller start pid=%s controller_run_id=%s status=%s" % (
        os.getpid(), state["controller"]["run_id"], state["status"]))
    log_event(state, "controller_started", event_result="RUNNING",
              gate_policy_version=state.get("gate_policy_version"),
              head=C.git_head(), branch=C.git_branch())
    refresh_cfg()
    try:
        lv = _live()
        lv.attach_state(state)
        lv.sync_from_legacy(state, controller_alive=True)
        lv.bootstrap(state, controller_alive=True)
    except Exception as exc:  # noqa: BLE001
        log("live bootstrap warning: %r" % (exc,))
    threading.Thread(target=_heartbeat_loop, args=(state,), daemon=True).start()
    try:
        reconcile_startup(state)
    except Exception as exc:  # noqa: BLE001
        log("startup reconciliation warning: %r" % (exc,))
    live_transition(state, "IDLE")

    loop = 0
    while True:
        loop += 1
        refresh_cfg()
        write_heartbeat(state)
        # ---- Brain control interface (simple polled local file) ----
        ctl_req = SM.read_brain_control(LIFECYCLE, C.CFG)
        if ctl_req.get("stop_requested") and state["status"] != "STOPPED_BY_BRAIN":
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
        if state["status"] in ("ACCEPTED", "BLOCKED"):
            live_maybe_publish(force=True)
            log("controller exits with status %s" % state["status"])
            return 0
        had_error = False
        stepped = False
        try:
            cid = state.get("current_candidate")
            if not cid:
                cand = pick_next_from_failure(state)
            else:
                cand = state["candidates"][cid]
            st = cand["status"]
            if st == "new":
                launch_stage10(state, cand)
            elif st in ("stage10_launching", "stage10_running"):
                if st == "stage10_launching":
                    cand["status"] = "new"
                    save_state(state)
                else:
                    poll_stage10(state, cand)
            elif st == "stage10_sync_pending":
                sha = cand.get("candidate_sha")
                res_p = stage10_gate_artifact(sha) if sha else None
                rep = LIFECYCLE / "verify" / str(sha)[:12] / "report.md"
                rec = sync_stage_evidence(state, cand, "10ep", res=res_p,
                                          report_path=str(rep) if rep.is_file() else None)
                if rec.get("ok"):
                    live_evidence("ARCHIVED", cand, "10ep",
                                  commit=rec.get("remote_commit") or rec.get("commit"), force=True)
                    live_transition(state, "EVALUATING_10EP_GATE")
                    try:
                        gi_dec = R.evaluate_gate("10ep", res_p, C.CFG,
                                                 policy=evaluation_policy(cand, "10ep")) if res_p else {
                            "verdict": R.STAGE_PASSED, "reasons": [],
                            "vector": (cand.get("stage10_summary") or {}).get("vector") or {}}
                        _live().record_decision(
                            cand, "10ep", gi_dec,
                            summary={"delta": (cand.get("stage10_summary") or {}).get("deltas") or {},
                                     "coverage": (cand.get("stage10_summary") or {}).get("coverage") or {},
                                     "seeds": (res_p or {}).get("seeds")},
                            evidence=rec, meta={"recovered_from_sync_pending": True})
                    except Exception as exc:  # noqa: BLE001
                        log("live 10ep sync-pending decision warning: %r" % (exc,))
                    cand["status"] = "stage30_running"
                    cand["stage_status"] = "30ep_confirmation"
                    cand.pop("pending_evidence_stage", None)
                    cand["updated_at"] = utc()
                    save_state(state)
                    write_candidate_report(cand)
                    log_event(state, "candidate_promoted", candidate_id=cand["id"], code_sha=sha,
                              stage="10ep", event_result="STAGE_PASSED",
                              vector=(cand.get("stage10_summary") or {}).get("vector"))
                    live_transition(state, "RUNNING_30EP")
                    live_event("CANDIDATE_PROMOTED", candidate_id=cand["id"], stage="10ep",
                               code_sha=sha, evidence_commit=rec.get("remote_commit"),
                               outcome=R.STAGE_PASSED,
                               details={"recovered_from_sync_pending": True,
                                        "next_stage": "30ep",
                                        "next_seeds": R.seed_policy_for_stage("30ep", C.CFG)})
                    live_sync_candidate(cand, "30ep")
                    live_card(cand)
                    log("candidate %s evidence verified; promoted at %s -> stage30" % (cand["id"], str(sha)[:12]))
                else:
                    save_state(state)
                    log("candidate %s 10ep evidence SYNC_PENDING; will retry" % cand["id"])
                    time.sleep(60)
            elif st == "stage10_infra_retry":
                attempts = int(cand.get("infra_retry_count", 0) or 0)
                delay = [60, 300, 600, 900][min(max(attempts - 1, 0), 3)]
                if not cand.get("retry_after_epoch"):
                    cand["retry_after_epoch"] = time.time() + delay
                    save_state(state)
                    log("candidate %s stage10 infra retry %d scheduled in %ss (class %s)" % (
                        cand["id"], attempts, delay, cand.get("stage_status")))
                remaining = float(cand["retry_after_epoch"]) - time.time()
                if remaining > 0:
                    time.sleep(min(10.0, remaining))
                    stepped = True
                else:
                    cand.pop("retry_after_epoch", None)
                    cand["status"] = "new"
                    save_state(state)
            elif st == "stage30_running":
                validate_loop(state, cand, "30ep")
            elif st == "stage200_running":
                validate_loop(state, cand, "200ep")
            elif st == "accepted":
                state["status"] = "ACCEPTED"
                live_transition(state, "SUCCESS")
                save_state(state)
            elif st.endswith("_failed"):
                if state.get("current_candidate"):
                    state["current_candidate"] = None
                    save_state(state)
            else:
                raise RuntimeError("unknown candidate status %r" % st)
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
                time.sleep(10)
        else:
            time.sleep(min(60, 10 * (2 ** min(state["consecutive_errors"] - 1, 3))))
        try:
            live_maybe_publish()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
