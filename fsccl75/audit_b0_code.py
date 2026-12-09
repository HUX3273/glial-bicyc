#!/usr/bin/env python3
"""Read-only identity audit for the FSCCL-75 integration branch."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

BICYC_SHA256 = "55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2"
BICYC_BLOB = "b6b82e4308066d209fd40670d145b8052a4cec49"
OFFICIAL_COMMIT = "989ebd3a969c9f5d9394de8e67151cc3b4d04f82"


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=repo, text=True).strip()


def ast_summary(path: Path) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body
               if isinstance(n, ast.ClassDef) and n.name == "Appr")
    methods = sorted({
        n.name for n in cls.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    })
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imports.append({"module": node.module,
                            "names": [a.name for a in node.names]})
        elif isinstance(node, ast.Import):
            imports.extend({"module": a.name, "names": []} for a in node.names)
    return {"methods": methods, "imports": imports}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--diff-base", default="e7b2946509eefe699e0246096dbd840a49a40476")
    ap.add_argument(
        "--integration-commit",
        default="13ca74081f96d4ad5dff4dabd67396591bff3471")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    head = git(repo, "rev-parse", "HEAD")
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    parents = git(repo, "show", "-s", "--format=%P", "HEAD").split()
    integration = args.integration_commit
    integration_parents = git(
        repo, "show", "-s", "--format=%P", integration).split()
    branch = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    dirty = git(repo, "status", "--porcelain")
    bicyc = repo / "src" / "approach" / "bicyc.py"
    new = repo / "src" / "approach" / "bicyc_iusm_b0.py"
    runner = repo / "fsccl75" / "run_iusm_b0.py"
    tests = repo / "fsccl75" / "tests" / "test_iusm_b0.py"
    identity = repo / "fsccl75" / "tests" / "test_b0_identity.py"

    expected_parents = [
        "e7b2946509eefe699e0246096dbd840a49a40476",
        "cd9ae132942bc62c8ae91e668299edc3c234e5b1",
    ]
    files = {
        "src/approach/bicyc.py": {
            "exists": bicyc.is_file(),
            "sha256": sha256_file(bicyc) if bicyc.is_file() else None,
            "git_blob_sha": git(repo, "hash-object", "src/approach/bicyc.py"),
            "expected_sha256": BICYC_SHA256,
            "expected_git_blob_sha": BICYC_BLOB,
            "match": (bicyc.is_file()
                      and sha256_file(bicyc) == BICYC_SHA256
                      and git(repo, "hash-object", "src/approach/bicyc.py") == BICYC_BLOB),
        },
        "src/approach/bicyc_iusm_b0.py": {
            "exists": new.is_file(),
            "sha256": sha256_file(new) if new.is_file() else None,
        },
        "fsccl75/run_iusm_b0.py": {
            "exists": runner.is_file(),
            "sha256": sha256_file(runner) if runner.is_file() else None,
        },
        "fsccl75/tests/test_iusm_b0.py": {
            "exists": tests.is_file(),
            "sha256": sha256_file(tests) if tests.is_file() else None,
        },
        "fsccl75/tests/test_b0_identity.py": {
            "exists": identity.is_file(),
            "sha256": sha256_file(identity) if identity.is_file() else None,
        },
    }

    official_diff = subprocess.run(
        ["git", "diff", "--quiet", OFFICIAL_COMMIT, "--", "src/approach/bicyc.py"],
        cwd=repo)
    new_ast = ast_summary(new) if new.is_file() else {}
    evidence = {}
    for rel in (
        "FSCCL74_IUSM_20261209/STAGE3_200EP_20261209/RESULTS/"
        "analysis_fsccl74_iusm_200ep_20261209/GATE.json",
        "FSCCL74_IUSM_20261209/STAGE2_30EP_20261209/RESULTS/"
        "analysis_fsccl74_iusm_30ep_20261209/GATE.json",
        "FSCCL74_IUSM_20261209/RESULTS/analysis_fsccl74_iusm_10ep_20261209/GATE.json",
    ):
        p = repo / rel
        evidence[rel] = {"exists": p.is_file(),
                         "sha256": sha256_file(p) if p.is_file() else None}

    diff_stat = git(repo, "diff", "--stat", f"{args.diff_base}..HEAD")
    patch = subprocess.check_output(
        ["git", "diff", f"{args.diff_base}..HEAD", "--",
         "src/approach/bicyc_iusm_b0.py", "fsccl75"],
        cwd=repo, text=True)
    (out / "CODE_DIFF.patch").write_text(patch, encoding="utf-8")
    audit = {
        "generated_utc": utc(),
        "repo": str(repo),
        "head": head,
        "tree": tree,
        "parents": parents,
        "integration_commit": integration,
        "integration_parents": integration_parents,
        "expected_parents": expected_parents,
        "parents_match": integration_parents == expected_parents,
        "head_parent_match": parents[:1] == [integration],
        "branch": branch,
        "worktree_clean": not bool(dirty),
        "dirty_entries": dirty.splitlines(),
        "files": files,
        "official_bicyc_diff_empty": official_diff.returncode == 0,
        "new_module_ast": new_ast,
        "evidence": evidence,
        "diff_stat": diff_stat,
        "code_diff_patch": str(out / "CODE_DIFF.patch"),
    }
    audit["identity_ok"] = bool(
        audit["parents_match"]
        and audit["head_parent_match"]
        and audit["worktree_clean"]
        and files["src/approach/bicyc.py"]["match"]
        and files["src/approach/bicyc_iusm_b0.py"]["exists"]
        and files["fsccl75/run_iusm_b0.py"]["exists"]
        and new_ast.get("methods") == ["__init__", "get_optimizer", "train_backbone"]
        and all(e["exists"] for e in evidence.values())
    )
    (out / "CODE_AUDIT.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    md = [
        "# FSCCL-75 Code Identity Audit",
        "",
        f"- head: `{head}`",
        f"- tree: `{tree}`",
        f"- branch: `{branch}`",
        f"- integration commit: `{integration}`",
        f"- integration parents: `{integration_parents}`",
        f"- HEAD parents: `{parents}`",
        f"- expected integration parents match: **{audit['parents_match']}**",
        f"- HEAD parent match: **{audit['head_parent_match']}**",
        f"- worktree clean: **{audit['worktree_clean']}**",
        f"- official bicyc diff empty: **{audit['official_bicyc_diff_empty']}**",
        f"- identity_ok: **{audit['identity_ok']}**",
        "",
        "## Files",
        "",
        "| file | exists | sha256 | match |",
        "|---|---|---|---|",
    ]
    for rel, v in files.items():
        md.append(f"| `{rel}` | `{v['exists']}` | `{v.get('sha256')}` | "
                  f"`{v.get('match', 'n/a')}` |")
    md += [
        "",
        "## New module lifecycle hooks",
        "",
        f"`{new_ast.get('methods')}`",
        "",
        "## Merge evidence present",
        "",
        "| evidence | exists | sha256 |",
        "|---|---|---|",
    ]
    for rel, v in evidence.items():
        md.append(f"| `{rel}` | `{v['exists']}` | `{v['sha256']}` |")
    md += ["", "## Diff stat", "", "```text", diff_stat, "```", ""]
    (out / "CODE_AUDIT.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({
        "head": head, "tree": tree, "integration": integration,
        "parents_match": audit["parents_match"],
        "head_parent_match": audit["head_parent_match"],
        "worktree_clean": audit["worktree_clean"],
        "official_bicyc_diff_empty": audit["official_bicyc_diff_empty"],
        "identity_ok": audit["identity_ok"],
    }, indent=2))
    return 0 if audit["identity_ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
