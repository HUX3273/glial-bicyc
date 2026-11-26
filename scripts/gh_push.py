"""Push the staged snapshot in `_gh/` to https://github.com/HUX3273/glial-bicyc.

Token handling: the PAT is read from a local file (default /d/Desktop/glial_token.txt,
or ~/.workbuddy/glial_github_token). It is passed to git through a throw-away
GIT_ASKPASS helper, so it never appears in the remote URL, in argv, or in .git/config,
and the helper is deleted afterwards.

Usage:
    python scripts/gh_push.py [--message "..."] [--re-stage]
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / "_gh"
DELIV = ROOT / "ASTRO_MEM_SPECTRAL_GLIAL_20261126"
REPO_URL = "https://github.com/HUX3273/glial-bicyc.git"
TOKEN_CANDIDATES = [
    Path("D:/Desktop/glial_token.txt"),
    Path.home() / ".workbuddy" / "glial_github_token",
]


def read_token() -> str:
    for p in TOKEN_CANDIDATES:
        if p.is_file():
            t = p.read_text(encoding="utf-8", errors="ignore").strip()
            # tolerate "token=..." / "https://user:token@..." / bare token
            if "=" in t and " " not in t:
                t = t.split("=", 1)[1]
            for sep in ("\r", "\n", " "):
                t = t.split(sep)[0]
            if len(t) >= 20:
                print(f"[token] using {p} ({len(t)} chars, prefix {t[:4]}…)")
                return t
    raise SystemExit(
        "No token found. Put a fine-grained PAT (Contents: read/write) in "
        "D:/Desktop/glial_token.txt and run again."
    )


REPO_ONLY = {".git", ".gitignore", ".gitattributes"}   # never deleted by --re-stage
GITIGNORE = """# ---- Python ----
__pycache__/
*.py[cod]
*.egg-info/
.venv/

# ---- local / private (never publish) ----
docs/
*.token
*.pem
token.txt

# ---- experiment leftovers / binaries ----
packs/
_ARCHIVE/
_gh/
_zipcheck/
*.ckpt
*.pth
*.tar.gz
*.zip

# ---- OS ----
.DS_Store
Thumbs.db
"""
GITATTRIBUTES = """# keep bytes exactly as produced: md5 claims in BASELINE_CODE_LOCK.md / VERIFICATION.md
# must survive a clone on any OS (no CRLF conversion)
* -text
"""


def re_stage() -> None:
    """Refresh _gh from the delivery folder + src, keeping the git history intact.

    Only the repo-only files (.git, .gitignore, .gitattributes) survive; everything
    else is replaced by the current delivery snapshot.
    """
    if STAGE.exists():
        for child in STAGE.iterdir():
            if child.name in REPO_ONLY:
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    else:
        STAGE.mkdir(parents=True)
    if not (STAGE / ".gitignore").is_file():
        (STAGE / ".gitignore").write_text(GITIGNORE, encoding="utf-8", newline="\n")
    if not (STAGE / ".gitattributes").is_file():
        (STAGE / ".gitattributes").write_text(GITATTRIBUTES, encoding="utf-8", newline="\n")
    n = 0
    for base in (DELIV, ROOT / "src"):
        for p in base.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(DELIV) if base == DELIV else p.relative_to(ROOT)
            if rel.as_posix() == "SHA256SUMS":
                continue
            dst = STAGE / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            n += 1
    print(f"[stage] {n} files -> {STAGE}")


def run(cmd: list[str], env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=STAGE, text=True, capture_output=True, env=env)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--message", default="")
    ap.add_argument("--re-stage", action="store_true")
    a = ap.parse_args()

    if a.re_stage:
        re_stage()
    if not (STAGE / ".git").is_dir():
        raise SystemExit("_gh is not a git repo; run with --re-stage or git init manually")

    token = read_token()

    # fresh askpass helper: username prompt -> x-access-token, password prompt -> token
    fd, helper = tempfile.mkstemp(prefix="ghaskpass_", suffix=".sh")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('#!/bin/sh\ncase "$1" in\n  *sername*) echo "HUX3273" ;;\n'
                 '  *) cat "$GH_TOKEN_FILE" ;;\nesac\n')
    os.chmod(helper, stat.S_IRWXU)

    tokfd, tokfile = tempfile.mkstemp(prefix="ghtok_", suffix=".txt")
    with os.fdopen(tokfd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(token + "\n")

    env = dict(os.environ)
    env.update({"GIT_ASKPASS": helper, "GH_TOKEN_FILE": tokfile, "GIT_TERMINAL_PROMPT": "0"})
    try:
        if a.message:
            r = run(["git", "add", "-A"])
            r = run(["git", "-c", "user.name=HUX3273",
                     "-c", "user.email=HUX3273@users.noreply.github.com",
                     "commit", "-m", a.message])
            if r.returncode != 0 and "nothing to commit" not in (r.stdout + r.stderr):
                print(r.stdout, r.stderr)
                return 1
        subprocess.run(["git", "remote", "remove", "origin"], cwd=STAGE,
                       capture_output=True, text=True)
        subprocess.run(["git", "remote", "add", "origin", REPO_URL], cwd=STAGE,
                       capture_output=True, text=True, check=True)
        r = run(["git", "push", "-u", "origin", "HEAD:main"], env=env)
        print(r.stdout.strip())
        if r.returncode != 0:
            print("[push] FAILED\n", r.stderr[-4000:])
            return 1
        print("[push] OK ->", REPO_URL)
        return 0
    finally:
        for f in (helper, tokfile):
            try:
                os.unlink(f)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
