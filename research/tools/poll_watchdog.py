"""Agent-side watchdog: poll the server and EXIT as soon as a run completes.

Runs on the machine that hosts the agent, not on the server. Each cycle makes one ssh call
that refreshes the server-side registry and status file, then compares the event count with
a local state file. On a new COMPLETED event it prints the event and the live table and
exits 0, which is what wakes the conversation. On timeout it exits 2 with a heartbeat, so a
long quiet stretch also surfaces instead of hanging forever.

Usage:  python poll_watchdog.py [--interval 60] [--max-wait 2400]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HOST = "hxz@10.108.12.142"
REMOTE = "bash /tmp/poll_once.sh"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".watch_state.json")


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE))
        except Exception:
            pass
    return {"events": 0}


def save_state(s):
    try:
        json.dump(s, open(STATE, "w"))
    except Exception:
        pass


def poll(timeout=120):
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
           "-o", "ConnectTimeout=20", HOST, REMOTE]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "ssh timeout"
    if out.returncode != 0:
        return None, "ssh rc=%d %s" % (out.returncode, (out.stderr or "")[-160:])
    txt = out.stdout
    m = re.search(r"^DONE=(\d+)", txt, re.M)
    if not m:
        return None, "no DONE marker"
    return {"events": int(m.group(1)), "text": txt}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--max-wait", type=int, default=2400)
    args = ap.parse_args()

    st = load_state()
    base = st.get("events", 0)
    t0 = time.time()
    cycles = 0
    last_err = None

    while True:
        cycles += 1
        data, err = poll()
        if data:
            n = data["events"]
            if n > base:
                # isolate the new lines
                tail = data["text"].split("---TAIL---")[-1].split("---ACTIVE---")[0]
                lines = [l for l in tail.splitlines() if l.strip()]
                new = lines[-(n - base):] if (n - base) <= len(lines) else lines
                print("=== NEW COMPLETIONS (%d) ===" % (n - base))
                for l in new:
                    print(l)
                print("\n=== LIVE TABLE ===")
                print(data["text"].split("---ACTIVE---")[-1].strip())
                st["events"] = n
                save_state(st)
                return 0
        else:
            last_err = err

        waited = int(time.time() - t0)
        if waited >= args.max_wait:
            print("=== NO COMPLETION IN %d min (%d polls) ===" % (waited // 60, cycles))
            if last_err:
                print("last ssh problem: %s" % last_err)
            if data:
                print("\n=== LIVE TABLE ===")
                print(data["text"].split("---ACTIVE---")[-1].strip())
            st["events"] = base
            save_state(st)
            return 2
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
