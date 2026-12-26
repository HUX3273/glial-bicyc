#!/usr/bin/env python3
"""Strictly read-only H6 autoresearch watchdog (process + infra + research progress).

Verdicts: HEALTHY | DEGRADED | STALE | RECOVERY_REQUIRED | SESSION_ENDED.
Never starts/stops a Controller, never edits state, never kills GPU jobs,
never touches leases, never changes Gate verdicts.
"""
import ctypes
import datetime
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def pid_alive(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if sys.platform == "win32":
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
                return False
            return int(code.value) == 259
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    try:
        import os
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def parse_epoch(text):
    if not text:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ"):
        try:
            return datetime.datetime.strptime(text, fmt).replace(
                tzinfo=datetime.timezone.utc).timestamp()
        except Exception:
            pass
    return None


def _read_json(p):
    try:
        p = pathlib.Path(p)
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


STAGE_STALL_SECONDS = {
    "agent_waiting": 9000,       # 2.5 h (lease TTL is 2 h)
    "evolve_waiting": 9000,
    "stage10_running": 7200,     # 2 h
    "stage30_running": 18000,    # 5 h
    "stage200_running": 36000,   # 10 h
    "default": 7200,
}


def evaluate_watchdog(lifecycle_dir, now_epoch=None, alive_override=None):
    now = time.time() if now_epoch is None else float(now_epoch)
    life = pathlib.Path(lifecycle_dir)
    issues = []
    hb = _read_json(life / "heartbeat.json")
    st = _read_json(life / "state.json")
    ps = _read_json(life / "live_publish_state.json")
    hb_ts = parse_epoch(hb.get("heartbeat_utc") or hb.get("last_heartbeat")) or parse_epoch(st.get("last_heartbeat"))
    hb_age = (now - hb_ts) if hb_ts else None
    pid = hb.get("pid") or (st.get("controller") or {}).get("pid")
    alive = bool(alive_override) if alive_override is not None else pid_alive(pid)

    # 1. Ledger integrity (read-only audit, no repair/writes).
    ledger = {"ok": True, "note": "no ledger audit"}
    try:
        import state_machine as SM
        ls = SM.LiveState(life, publish_enabled=False)
        ledger = ls.audit_event_ledger(repair=False, create_baseline=False)
    except Exception as exc:
        ledger = {"ok": True, "error": "ledger audit unavailable: %r" % exc}
    if st.get("status") == "RECOVERY_REQUIRED" or ledger.get("ok") is False:
        issues.append("ledger/recovery integrity failure: %s" % (ledger.get("errors") or st.get("pause_reason")))

    # 2. Queue + progress milestones.
    tdir = life / "agents" / "tasks"
    pending, claimed = [], []
    last_claim, last_submit = None, None
    if tdir.is_dir():
        for p in sorted(tdir.glob("*.json")):
            if p.name.endswith(".output.json"):
                continue
            rec = _read_json(p)
            if not rec:
                continue
            ct = rec.get("claimed_utc")
            ce = parse_epoch(ct)
            if ce and (last_claim is None or ce > last_claim[0]):
                last_claim = (ce, ct)
            su = rec.get("completed_utc")
            se = parse_epoch(su)
            if rec.get("status") == "done" and se and (last_submit is None or se > last_submit[0]):
                last_submit = (se, su)
            if rec.get("status") == "pending":
                pending.append(rec.get("task_id"))
            elif rec.get("status") == "claimed":
                expired = bool(rec.get("lease_expires_epoch") and rec["lease_expires_epoch"] < now)
                claimed.append({"task_id": rec.get("task_id"), "claimed_utc": ct,
                                "lease_expired": expired})
                if expired:
                    issues.append("claimed task lease expired awaiting reclaim: %s" % rec.get("task_id"))
    ev_last, ev_ts = None, None
    for _cid, smap in (st.get("evidence_archive") or {}).items():
        for _stg, r in (smap or {}).items():
            ts = parse_epoch((r or {}).get("updated_utc"))
            if (r or {}).get("ok") and ts and (ev_last is None or ts > ev_last):
                ev_last, ev_ts = ts, r.get("updated_utc")
    dec_last, dec_ts = None, None
    dp = life / "live" / "decisions" / "candidate_gate_decisions.jsonl"
    if dp.is_file():
        try:
            lines = [ln for ln in dp.read_text(encoding="utf-8").splitlines() if ln.strip()]
            for ln in lines[-30:][::-1]:
                d = json.loads(ln)
                ts = parse_epoch(d.get("utc"))
                if ts:
                    dec_last, dec_ts = ts, d.get("utc")
                    break
        except Exception:
            pass
    cand_created_last, cand_ts = None, None
    cur_cid = st.get("current_candidate")
    cobj = (st.get("candidates") or {}).get(cur_cid) or {}
    for _cid, c in (st.get("candidates") or {}).items():
        ts = parse_epoch(c.get("created_at"))
        if ts and (cand_created_last is None or ts > cand_created_last):
            cand_created_last, cand_ts = ts, c.get("created_at")
    c_updated_ts = parse_epoch(cobj.get("updated_at")) or 0.0
    c_st = cobj.get("status") or ""
    stall_limit = STAGE_STALL_SECONDS.get(c_st, STAGE_STALL_SECONDS["default"])
    stage_dur = (now - c_updated_ts) if c_updated_ts else None
    gpu_last, gpu_ts = None, None
    # GPU completion from verify dir manifest mtimes / summary timestamps
    vdir = life / "verify"
    if vdir.is_dir():
        for rj in list(vdir.glob("*/result.json"))[-12:]:
            try:
                ro = json.loads(rj.read_text(encoding="utf-8"))
                if ro.get("ok"):
                    ts = parse_epoch(ro.get("measured_utc")) or rj.stat().st_mtime
                    if gpu_last is None or ts > gpu_last:
                        gpu_last, gpu_ts = ts, ro.get("measured_utc")
            except Exception:
                pass

    research_progress = "PROGRESSING"
    if c_st in ("agent_waiting", "evolve_waiting") and state_status_running(st) and stage_dur and stage_dur > stall_limit:
        research_progress = "STALLED"
        issues.append("candidate %s stuck in %s for %.0fs" % (cur_cid, c_st, stage_dur))
    elif c_st in ("stage10_running", "stage30_running", "stage200_running") and stage_dur and stage_dur > stall_limit:
        research_progress = "STALLED"
        issues.append("candidate %s stage %s running for %.0fs without completion" % (cur_cid, c_st, stage_dur))
    infra_failures = int(cobj.get("infra_retry_count") or 0)
    if infra_failures >= 3 or st.get("consecutive_errors", 0) >= 3:
        issues.append("consecutive infrastructure retries/errors high: infra=%d ctrl_err=%s" % (
            infra_failures, st.get("consecutive_errors")))

    out = {
        "checked_utc": datetime.datetime.fromtimestamp(now, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "controller": {"pid": pid, "pid_alive": alive, "heartbeat_utc": hb.get("heartbeat_utc"),
                       "heartbeat_age_sec": hb_age, "controller_state": st.get("controller_state") or hb.get("controller_state"),
                       "controller_run_id": (st.get("controller") or {}).get("run_id"),
                       "shutdown_reason": st.get("shutdown_reason")},
        "state": {k: st.get(k) for k in ("status", "controller_state", "current_candidate", "state_version",
                                         "last_applied_event_seq", "pending_postmortem", "evolve_task_id")},
        "queue": {"pending": pending, "claimed": claimed, "worker_wakeup_requested": st.get("worker_wakeup_requested")},
        "live": {k: ps.get(k) for k in ("last_publish_utc", "last_error", "last_verified_commit",
                                        "remote_verified", "last_snapshot_seq", "last_verified_snapshot_seq")},
        "ledger": {k: ledger.get(k) for k in ("ok", "baseline_established", "contiguous", "partial_tail_present", "errors")},
        "progress": {
            "last_task_claim_utc": last_claim[1] if last_claim else None,
            "last_task_submit_utc": last_submit[1] if last_submit else None,
            "last_gpu_job_complete_utc": gpu_ts,
            "last_evidence_sync_utc": ev_ts,
            "last_gate_decision_utc": dec_ts,
            "last_candidate_created_utc": cand_ts,
            "last_decision_age_sec": (now - dec_last) if dec_last else None,
            "current_candidate_status": c_st,
            "current_stage_duration_sec": stage_dur,
            "consecutive_infra_failures": infra_failures,
            "research_progress": research_progress,
        },
        "issues": issues,
    }
    if ps.get("last_error"):
        out["issues"].append("live publish last_error: %s" % str(ps["last_error"])[:160])
    # Verdict classification
    if st.get("status") == "RECOVERY_REQUIRED" or ledger.get("ok") is False:
        verdict = "RECOVERY_REQUIRED"
    elif not alive:
        if str(st.get("status") or "").startswith("STOPPED") and st.get("shutdown_reason"):
            verdict = "SESSION_ENDED"
        else:
            verdict = "STALE"
    elif hb_age is None or hb_age > 900:
        verdict = "STALE"
    elif hb_age > 180 or issues:
        verdict = "DEGRADED"
    else:
        verdict = "HEALTHY"
    out["verdict"] = verdict
    return out


def state_status_running(st):
    return str(st.get("status") or "RUNNING").startswith("RUN")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--lifecycle", default=str(pathlib.Path(HERE).resolve().parents[2] / "autoresearch-lifecycle"))
    args = ap.parse_args()
    print(json.dumps(evaluate_watchdog(args.lifecycle), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
