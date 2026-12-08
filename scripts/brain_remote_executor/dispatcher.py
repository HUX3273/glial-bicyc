#!/usr/bin/env python3
"""Owner-gated dispatcher for the FSCCL GPU self-hosted runner."""
import argparse, datetime, json, os, platform, re, shutil, subprocess, sys, urllib.error, urllib.request
from pathlib import Path

OWNER = "HUX3273"
MARKER = "<!-- BRAIN-REMOTE-EXEC -->"
REFS = {"main", "fsccl65-contextual-functional-response"}
ROOTS = ("runners/", "scripts/", "tests/")
ENV_KEYS = {"CUDA_VISIBLE_DEVICES", "PYTHONPATH", "PYTHONUNBUFFERED", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "LD_LIBRARY_PATH", "CIFAR100_ROOT", "GPU_IDS", "JITTOR_HOME", "TORCH_HOME", "HF_HOME", "TRANSFORMERS_CACHE"}
MAX_TIMEOUT = 432000
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "remote_executor_out"

class Reject(Exception):
    pass

def save(text):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.md").write_text(text.rstrip() + "\n", encoding="utf-8")

def safe_path(root, relative):
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        raise Reject("Path escapes checkout: " + relative)
    return path

def capture(args, cwd, timeout=30):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return (p.stdout + p.stderr).strip() or "(exit %s; no output)" % p.returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "(%s: %s)" % (type(exc).__name__, args[0])

def read_task():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    issue, sender = event.get("issue", {}), event.get("sender", {})
    if sender.get("login") != OWNER or issue.get("user", {}).get("login") != OWNER:
        raise Reject("Only repository owner may submit tasks")
    if not issue.get("title", "").startswith("[BRAIN-EXEC]"):
        raise Reject("Issue title must start with [BRAIN-EXEC]")
    body = issue.get("body") or ""
    if MARKER not in body:
        raise Reject("Task marker is missing")
    raw = body.split(MARKER, 1)[1].strip()
    fence = chr(96) * 3
    if raw.startswith(fence):
        lines = raw.splitlines()
        if len(lines) < 3 or lines[-1].strip() != fence:
            raise Reject("Expected a fenced JSON object after task marker")
        raw = "\n".join(lines[1:-1])
    task = json.loads(raw)
    allowed = {"version", "task", "ref", "script", "python_bin", "args", "env", "collect", "timeout_seconds"}
    if not isinstance(task, dict) or task.get("version") != 1 or set(task) - allowed:
        raise Reject("Invalid version-1 task schema")
    task["ref"] = task.get("ref", "fsccl65-contextual-functional-response")
    if task["ref"] not in REFS:
        raise Reject("Source ref is not allowlisted")
    if task.get("task") not in ("status", "run_script"):
        raise Reject("Supported task types: status, run_script")
    task["collect"] = task.get("collect", [])
    if not isinstance(task["collect"], list) or len(task["collect"]) > 50:
        raise Reject("collect must be a list of at most 50 paths")
    for item in task["collect"]:
        if not isinstance(item, str) or not item or item.startswith("/") or "\\" in item or ".." in Path(item).parts:
            raise Reject("Unsafe collect path")
    if task["task"] == "run_script":
        script = task.get("script", "")
        if not isinstance(script, str) or "\\" in script or "\x00" in script or script.startswith("/") or ".." in Path(script).parts:
            raise Reject("Unsafe script path")
        if not script.startswith(ROOTS) or not script.endswith((".py", ".sh")):
            raise Reject("Script must be .py/.sh under runners/, scripts/, or tests/")
        task["args"] = task.get("args", [])
        if not isinstance(task["args"], list) or len(task["args"]) > 100 or any(not isinstance(x, str) or "\x00" in x for x in task["args"]):
            raise Reject("args must be at most 100 strings")
        task["python_bin"] = task.get("python_bin", "python3")
        if not isinstance(task["python_bin"], str) or not task["python_bin"]:
            raise Reject("python_bin must be an executable name or path")
        task["env"] = task.get("env", {})
        if not isinstance(task["env"], dict) or set(task["env"]) - ENV_KEYS or any(not isinstance(v, str) for v in task["env"].values()):
            raise Reject("Unsupported environment key or value")
        timeout = task.get("timeout_seconds", MAX_TIMEOUT)
        if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= MAX_TIMEOUT:
            raise Reject("timeout_seconds must be between 1 and 432000")
        task["timeout_seconds"] = timeout
    return task

def host_status(src):
    rows = [
        "# Host status", "",
        "- UTC: " + datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "- Host: " + platform.node(),
        "- OS: " + platform.platform(),
        "- Python: " + sys.executable,
        "- Git commit: " + capture(["git", "rev-parse", "HEAD"], src),
        "", "## Runtime",
        capture(["python3", "--version"], src),
        capture(["python3", "-c", "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.device_count())"], src, 60),
        capture(["python3", "-c", "import jittor; print(jittor.__version__)"], src, 60),
        capture(["nvidia-smi", "-L"], src),
        "", "## Disk", capture(["df", "-h", str(src)], src)
    ]
    text = "\n".join(rows)
    save(text)
    print(text, flush=True)
    return 0

def run_script(task, src):
    script = safe_path(src, task["script"])
    if not script.is_file():
        raise Reject("Script does not exist in selected ref: " + task["script"])
    if script.suffix == ".sh":
        command = ["bash", str(script)] + task["args"]
    else:
        py = task["python_bin"]
        exe = shutil.which(py) or (py if Path(py).is_absolute() and Path(py).is_file() and os.access(py, os.X_OK) else None)
        if not exe:
            raise Reject("Python executable not found: " + py)
        command = [exe, "-u", str(script)] + task["args"]
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITHUB_", "ACTIONS_", "GH_"))
           and not re.search(r"TOKEN|SECRET|PASSWORD|CREDENTIAL|PRIVATE_KEY|API_KEY", k, re.I)}
    env.update(task["env"])
    env.setdefault("PYTHONUNBUFFERED", "1")
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(command, cwd=src, env=env, capture_output=True, text=True,
                              errors="replace", timeout=task["timeout_seconds"])
        output, code, timed_out = proc.stdout + proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout, stderr = exc.stdout or b"", exc.stderr or b""
        if isinstance(stdout, bytes): stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes): stderr = stderr.decode(errors="replace")
        output, code, timed_out = stdout + stderr + "\n[TASK TIMED OUT]\n", 124, True
    print(output, flush=True)
    tail = output.splitlines()[-300:]
    (OUT / "stdout_tail.txt").write_text("\n".join(tail), encoding="utf-8")
    copied = []
    for relative in task["collect"]:
        src_file = safe_path(src, relative)
        if not src_file.is_file():
            raise Reject("Collected file does not exist: " + relative)
        dst = OUT / "collected" / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst)
        copied.append(relative)
    rows = [
        "# Execution result", "",
        "- UTC: " + datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "- Host: " + platform.node(),
        "- Ref: " + task["ref"],
        "- Commit: " + capture(["git", "rev-parse", "HEAD"], src),
        "- Script: " + task["script"],
        "- Exit code: " + str(code),
        "- Timed out: " + str(timed_out),
        "- Collected: " + (", ".join(copied) if copied else "(none)"),
        "", "## Output tail"
    ] + tail
    save("\n".join(rows))
    return code

def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--validate-only", action="store_true")
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--publish-comment", action="store_true")
    args = parser.parse_args()
    try:
        if args.publish_comment:
            token, repo, number = os.getenv("GH_TOKEN"), os.getenv("GITHUB_REPOSITORY"), os.getenv("ISSUE_NUMBER")
            report = OUT / "summary.md"
            body = "## Brain Remote Executor\n\n" + (report.read_text() if report.exists() else "No summary; inspect workflow logs.")
            if token and repo and number:
                req = urllib.request.Request(
                    f"https://api.github.com/repos/{repo}/issues/{number}/comments",
                    data=json.dumps({"body": body[:60000]}).encode(),
                    headers={"Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
                             "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"},
                    method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=30) as response:
                        print("Issue comment HTTP", response.status)
                except (urllib.error.URLError, urllib.error.HTTPError) as exc:
                    print("Comment failed; artifact/logs remain:", exc)
            return 0
        task = read_task()
        if args.validate_only:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
                handle.write("ref=" + task["ref"] + "\n")
            print("Validated", task["task"], "on", task["ref"])
            return 0
        source = Path(os.environ["BRAIN_SOURCE_DIR"]).resolve()
        if not source.is_dir():
            raise Reject("BRAIN_SOURCE_DIR is not a directory")
        return host_status(source) if task["task"] == "status" else run_script(task, source)
    except (Reject, KeyError, json.JSONDecodeError) as exc:
        save("# Task rejected\n\n" + str(exc))
        print("ERROR:", exc, file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
