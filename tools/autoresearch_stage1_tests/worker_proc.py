#!/usr/bin/env python3
"""Persistent cross-process helper for Stage 1 queue transaction tests.

Reads one JSON command per line on stdin, executes it against the
stage1 session_agent module, and writes exactly one JSON reply line.
Used to create real cross-process contention (OS locks, independent files).
"""
import importlib.util
import json
import os
import sys
import time

SA_PATH = os.environ.get("STAGE1_SESSION_AGENT")
if not SA_PATH:
    sys.stderr.write("STAGE1_SESSION_AGENT not set\n")
    raise SystemExit(2)
_spec = importlib.util.spec_from_file_location("sa_stage1_worker", SA_PATH)
sa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sa)
try:
    sa.C.CFG.setdefault("infra_policy", {})["worker_worktree_isolation"] = False
except Exception:
    pass


def reply(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            cmd = json.loads(line)
        except Exception as exc:
            reply({"ok": False, "error": "bad json: %r" % (exc,)})
            continue
        c = cmd.get("cmd")
        life = cmd.get("life")
        try:
            if c == "ping":
                reply({"ok": True, "pid": os.getpid()})
            elif c == "claim":
                rec = sa.claim_task(life, task_id=cmd.get("task_id"), agent_session_id=cmd.get("sid"))
                reply({"ok": bool(rec),
                       "task_id": rec.get("task_id") if rec else None,
                       "generation": rec.get("generation") if rec else None,
                       "claim_token": rec.get("claim_token") if rec else None,
                       "status": rec.get("status") if rec else None})
            elif c == "renew":
                ok = sa.renew_lease(life, cmd["task_id"], cmd.get("claim_token"),
                                    extend_seconds=cmd.get("extend", 3600),
                                    generation=cmd.get("generation"))
                reply({"ok": bool(ok)})
            elif c == "submit":
                ok, errs = sa.submit_output(life, cmd["task_id"], cmd["output"],
                                            claim_token=cmd.get("claim_token"),
                                            generation=cmd.get("generation"))
                reply({"ok": bool(ok), "errors": errs})
            elif c == "reclaim":
                rel = sa.reclaim_stale(life)
                reply({"ok": True, "released": rel})
            elif c == "recover":
                reply({"ok": True, "actions": sa.recover_task_state(life)})
            elif c == "hold_lock":
                with sa._cross_process_lock(sa._lock_path(life), timeout=15, purpose="test_hold"):
                    reply({"ok": True, "ready": True, "pid": os.getpid()})
                    time.sleep(float(cmd.get("seconds", 1.0)))
                reply({"ok": True, "released": True})
            elif c == "hold_lock_crash":
                cm = sa._cross_process_lock(sa._lock_path(life), timeout=15, purpose="test_crash")
                cm.__enter__()
                reply({"ok": True, "ready": True, "pid": os.getpid()})
                os._exit(17)
            else:
                reply({"ok": False, "error": "unknown cmd %r" % (c,)})
        except Exception as exc:
            reply({"ok": False, "error": repr(exc)})


if __name__ == "__main__":
    main()
