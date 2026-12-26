#!/usr/bin/env python3
"""Reference-tracked worktree lifecycle classification & safe GC.

States: ACTIVE | PINNED | ARCHIVED | GC_ELIGIBLE (plus DELETE_DONE after removal).
Default is DRY-RUN (no deletion).  --apply-gc only removes worktrees in GC_ELIGIBLE
via `git worktree remove --force`; never deletes backup directories or branches.
"""
import json
import pathlib
import subprocess
import time


def _git(args, cwd):
    try:
        p = subprocess.run(["git"] + list(args), cwd=str(cwd), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=120)
        return p.returncode, (p.stdout or "").strip()
    except Exception:
        return 128, ""


def classify_worktrees(repo, lifecycle_dir, retention_seconds=3600, now_epoch=None):
    now = time.time() if now_epoch is None else float(now_epoch)
    repo = pathlib.Path(repo)
    life = pathlib.Path(lifecycle_dir)
    # Active claim worktrees.
    active_wts = set()
    retired = []
    tdir = life / "agents" / "tasks"
    if tdir.is_dir():
        for p in tdir.glob("*.json"):
            if p.name.endswith(".output.json"):
                continue
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if rec.get("status") == "claimed" and rec.get("worktree"):
                active_wts.add(str(pathlib.Path(rec["worktree"]).resolve()))
            for rw in (rec.get("retired_worktrees") or []):
                retired.append(rw)
    # Candidate branch names are pinned (scientific history).
    state_p = life / "state.json"
    state = json.loads(state_p.read_text(encoding="utf-8")) if state_p.is_file() else {}
    pinned_branches = set()
    pinned_heads = set()
    for c in (state.get("candidates") or {}).values():
        if c.get("branch"):
            pinned_branches.add(str(c["branch"]))
        if c.get("candidate_sha"):
            pinned_heads.add(str(c["candidate_sha"]))
    if state.get("foundation_sha"):
        pinned_heads.add(str(state["foundation_sha"]))
    controller_worktrees = set()
    strict_wt = life / "strict_wt"
    if strict_wt.exists():
        controller_worktrees.add(str(strict_wt.resolve()))

    rc, raw = _git(["worktree", "list", "--porcelain"], repo)
    items, cur = [], {}
    for line in (raw.splitlines() if rc == 0 else []):
        if line.startswith("worktree "):
            if cur:
                items.append(cur)
            cur = {"path": line.split(" ", 1)[1]}
        elif line.startswith("HEAD "):
            cur["head"] = line.split(" ", 1)[1]
        elif line.startswith("branch "):
            cur["branch"] = line.split(" ", 1)[1].replace("refs/heads/", "")
        elif line.startswith("detached"):
            cur["detached"] = True
    if cur:
        items.append(cur)

    for it in items:
        p = pathlib.Path(it["path"])
        rp = str(p.resolve()) if p.exists() else it["path"]
        it["is_main_worktree"] = (p.resolve() == repo.resolve())
        st_p = _git(["status", "--porcelain"], p)[1] if p.exists() else None
        it["dirty"] = bool(st_p)
        # Remote reachability of HEAD commit.
        on_remote = False
        if it.get("head"):
            r, out = _git(["branch", "-r", "--contains", it["head"]], repo)
            on_remote = bool(r == 0 and out.strip())
        it["head_on_remote"] = on_remote
        branch = it.get("branch")
        retired_hit = next((rw for rw in retired
                            if str(pathlib.Path(rw.get("path") or ".").resolve()) == rp), None)
        age = (now - float(retired_hit.get("retired_epoch") or now)) if retired_hit else None
        if (it["is_main_worktree"] or rp in active_wts or rp in controller_worktrees
                or (branch and branch in pinned_branches)):
            it["state"] = "ACTIVE" if (it["is_main_worktree"] or rp in active_wts or rp in controller_worktrees) else "PINNED"
            it["reason"] = "main/active claim/controller worktree or active candidate branch"
        elif branch in pinned_branches or (it.get("head") and it["head"] in pinned_heads and not it.get("detached")):
            it["state"] = "PINNED"
            it["reason"] = "referenced by candidate branch/sha"
        elif retired_hit and age is not None and age >= float(retention_seconds) and on_remote:
            it["state"] = "GC_ELIGIBLE"
            it["reason"] = "retired claim worktree past retention and commit reachable on remote"
        elif it.get("detached") and not it["dirty"] and on_remote and p.name.endswith("_wt") is False and "worktrees" in p.parts:
            it["state"] = "GC_ELIGIBLE"
            it["reason"] = "unreferenced clean detached lifecycle worktree reachable on remote"
        else:
            it["state"] = "ARCHIVED"
            it["reason"] = "retained for audit (not eligible or retention not elapsed)"
        # Isolated claim worktrees created for C023+ under lifecycle/worktrees and older than retention:
        if (not it["is_main_worktree"] and "worktrees" in p.parts and rp not in active_wts
                and it.get("detached") and on_remote and age is None):
            # Use directory mtime age for unreferenced legacy detached worktrees.
            try:
                d_age = now - p.stat().st_mtime
            except Exception:
                d_age = 0
            if d_age >= float(retention_seconds):
                it["state"] = "GC_ELIGIBLE"
                it["reason"] = "unreferenced detached claim worktree older than retention, remote-reachable"
    return {"schema_version": 1, "generated_at_epoch": now, "retention_seconds": retention_seconds,
            "worktrees": items, "summary": {s: sum(1 for x in items if x["state"] == s)
                                            for s in ("ACTIVE", "PINNED", "ARCHIVED", "GC_ELIGIBLE")}}


def apply_gc(repo, lifecycle_dir, plan, dry_run=True):
    removed = []
    if dry_run:
        return removed
    for it in plan.get("worktrees", []):
        if it.get("state") != "GC_ELIGIBLE" or it.get("is_main_worktree"):
            continue
        p = pathlib.Path(it["path"])
        if str(p.resolve()) == str(pathlib.Path(repo).resolve()):
            continue
        rc, out = _git(["worktree", "remove", "--force", str(p)], repo)
        if rc == 0:
            it["state"] = "DELETE_DONE"
            removed.append(str(p))
        else:
            it["gc_error"] = out[:300]
    return removed


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--lifecycle", required=True)
    ap.add_argument("--apply-gc", action="store_true", help="actually remove GC_ELIGIBLE worktrees (default dry-run)")
    args = ap.parse_args()
    plan = classify_worktrees(args.repo, args.lifecycle)
    removed = apply_gc(args.repo, args.lifecycle, plan, dry_run=not args.apply_gc)
    plan["dry_run"] = not args.apply_gc
    plan["removed"] = removed
    print(json.dumps(plan, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
