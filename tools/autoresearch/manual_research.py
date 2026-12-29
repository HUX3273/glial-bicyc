#!/usr/bin/env python3
"""Manual research entry for the H6 autoresearch Controller.

Switch from automatic research to a one-time manual Worker round by writing a
manual research request; the Controller attaches `task.manual_research` to the
next pending Worker task (or to an already-pending unclaimed task) so the Worker
must explicitly consider the user's algorithm ideas/requirements.

Commands:
  start   --requirements-file PATH | --requirements TEXT [--title T] [--hold-auto] [--replace]
  status
  cancel  (only requested, or dispatched with a still-pending task)
  auto    (resume automatic dispatch after --hold-auto)

Example:
  python manual_research.py start --root glial-bicyc --requirements-file my_ideas.md
"""
import argparse
import hashlib
import json
import pathlib
import sys
import time
import uuid

TOOLS = pathlib.Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_common as C  # noqa: E402
import session_agent as SA  # noqa: E402
import manual_anchors as MA  # noqa: E402

REQ_NAME = "manual_research_request.json"
ACTIVE = ("requested", "dispatched")


def _req_path(life):
    return pathlib.Path(life) / REQ_NAME


def _load_req(life):
    p = _req_path(life)
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _save_req(life, req):
    req = dict(req)
    req["updated_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    C.write_json_atomic(_req_path(life), req)
    return req


def _utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def cmd_start(args, life):
    if args.requirements_file:
        fp = pathlib.Path(args.requirements_file)
        if not fp.is_file():
            raise SystemExit("requirements file not found: %s" % fp)
        text = fp.read_text(encoding="utf-8").strip()
    else:
        text = str(args.requirements or "").strip()
    if len(text) < 10:
        raise SystemExit("requirements must be at least 10 characters")
    old = _load_req(life)
    if old and old.get("status") in ACTIVE and not args.replace:
        raise SystemExit("an active manual research request already exists: %s (%s); "
                         "cancel it first or pass --replace" % (old.get("request_id"), old.get("status")))
    rid = "MR-%s-%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), uuid.uuid4().hex[:6])
    anchors = {} if args.no_auto_anchors else MA.extract_anchors(text)
    if args.anchor_branch:
        anchors["source_branch"] = args.anchor_branch.strip()
    if args.anchor_commit:
        anchors["source_commit"] = args.anchor_commit.strip()
    if args.anchor_config:
        anchors["required_config"] = args.anchor_config.strip()
    if args.anchor_module:
        anchors["required_files"] = sorted(set(list(anchors.get("required_files") or []) +
                                               [x.strip() for x in args.anchor_module.split(",") if x.strip()]))
    if args.anchor_test:
        anchors["required_files"] = sorted(set(list(anchors.get("required_files") or []) +
                                               [x.strip() for x in args.anchor_test.split(",") if x.strip()]))
    if args.anchor_telemetry:
        anchors["required_telemetry"] = args.anchor_telemetry.strip()
    req = {
        "schema": 1,
        "request_id": rid,
        "verification_anchors": anchors,
        "status": "requested",
        "created_utc": _utc_now(),
        "updated_utc": _utc_now(),
        "title": args.title or (text.splitlines()[0][:80] if text.splitlines() else "Manual research request"),
        "requirements": text,
        "requirements_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "requested_by": args.requested_by or "user",
        "auto_resume": not bool(args.hold_auto),
        "hold_auto": False,
        "task_id": None,
        "candidate_ids": [],
        "dispatched_utc": None,
        "completed_utc": None,
        "notes": None,
    }
    req = _save_req(life, req)
    archive = pathlib.Path(life) / "manual_research"
    archive.mkdir(parents=True, exist_ok=True)
    (archive / ("%s.md" % rid)).write_text(
        "# %s\n\n- request_id: %s\n- created_utc: %s\n- requested_by: %s\n- auto_resume: %s\n\n%s\n"
        % (req["title"], rid, req["created_utc"], req["requested_by"], req["auto_resume"], text),
        encoding="utf-8")
    print(json.dumps({
        "ok": True, "request_id": rid, "status": "requested",
        "auto_resume": req["auto_resume"],
        "requirements_sha256": req["requirements_sha256"],
        "verification_anchors": anchors,
        "archive": str(archive / ("%s.md" % rid)),
        "next_step": ("Controller attaches task.manual_research to the next Worker task (or an "
                      "already-pending unclaimed task). Launch a one-time Worker with this request_id "
                      "to handle it immediately."),
    }, ensure_ascii=False, indent=1))
    return 0


def cmd_status(args, life):
    req = _load_req(life)
    sp = pathlib.Path(life) / "state.json"
    st = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
    hb_p = pathlib.Path(life) / "heartbeat.json"
    hb = json.loads(hb_p.read_text(encoding="utf-8")) if hb_p.is_file() else {}
    pid = hb.get("pid") or (st.get("controller") or {}).get("pid")
    task = None
    if req and req.get("task_id"):
        task = SA.read_task(str(life), req["task_id"])
    out = {
        "request": req,
        "state_manual_research": st.get("manual_research"),
        "controller": {"pid": pid, "alive": bool(pid and C.pid_alive(int(pid))),
                       "status": st.get("status"), "controller_state": st.get("controller_state")},
        "task": ({"task_id": task.get("task_id"), "status": task.get("status"),
                  "generation": task.get("generation"),
                  "has_manual_research": bool((task.get("task") or {}).get("manual_research"))}
                 if isinstance(task, dict) else None),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


def cmd_cancel(args, life):
    req = _load_req(life)
    if not req:
        raise SystemExit("no manual research request")
    if req.get("status") not in ACTIVE:
        raise SystemExit("request %s already %s" % (req.get("request_id"), req.get("status")))
    tid = req.get("task_id")
    if req.get("status") == "dispatched" and tid:
        rec = SA.read_task(str(life), tid)
        if isinstance(rec, dict) and rec.get("status") == "pending":
            if not SA.supersede_task(str(life), tid, reason="manual research request cancelled"):
                raise SystemExit("failed to supersede pending task %s" % tid)
        elif isinstance(rec, dict) and rec.get("status") == "claimed":
            raise SystemExit("task %s is already claimed by a Worker; cannot cancel safely" % tid)
    req["status"] = "cancelled"
    req["cancelled_utc"] = _utc_now()
    req["notes"] = "cancelled by user"
    _save_req(life, req)
    print(json.dumps({"ok": True, "request_id": req["request_id"], "status": "cancelled"},
                     ensure_ascii=False, indent=1))
    return 0


def cmd_auto(args, life):
    req = _load_req(life)
    if not req:
        raise SystemExit("no manual research request")
    if req.get("status") != "completed":
        raise SystemExit("request %s status=%r (expected completed)" % (req.get("request_id"), req.get("status")))
    req["hold_auto"] = False
    req["auto_resume"] = True
    _save_req(life, req)
    print(json.dumps({"ok": True, "request_id": req["request_id"], "hold_auto": False,
                      "note": "Controller will clear manual hold on its next loop tick"},
                     ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Manual research entry for autoresearch")
    ap.add_argument("command", choices=("start", "status", "cancel", "auto"))
    ap.add_argument("--root", default=str(C.ROOT))
    ap.add_argument("--requirements-file")
    ap.add_argument("--requirements")
    ap.add_argument("--title")
    ap.add_argument("--requested-by")
    ap.add_argument("--hold-auto", action="store_true",
                    help="stay in manual mode after this round (block auto Worker dispatch)")
    ap.add_argument("--replace", action="store_true", help="allow replacing a completed/cancelled request")
    ap.add_argument("--no-auto-anchors", action="store_true",
                    help="disable automatic extraction of verification anchors from requirements")
    ap.add_argument("--anchor-branch", help="explicit candidate branch anchor (e.g. candidate/H6-AR-SCC)")
    ap.add_argument("--anchor-commit", help="explicit source commit SHA anchor")
    ap.add_argument("--anchor-config", help="explicit required config name (e.g. H6-AR-SCC)")
    ap.add_argument("--anchor-module", help="comma-separated required src/approach module paths")
    ap.add_argument("--anchor-test", help="comma-separated required tests/ test paths")
    ap.add_argument("--anchor-telemetry", help="explicit required telemetry event name")
    args = ap.parse_args(argv)
    life = pathlib.Path(args.root) / "autoresearch-lifecycle"
    if not life.is_dir():
        raise SystemExit("lifecycle dir not found: %s" % life)
    return {"start": cmd_start, "status": cmd_status, "cancel": cmd_cancel,
            "auto": cmd_auto}[args.command](args, life)


if __name__ == "__main__":
    sys.exit(main())
