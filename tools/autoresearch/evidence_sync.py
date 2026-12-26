#!/usr/bin/env python3
"""Versioned, remotely verified evidence bundles for H6 autoresearch stages.

Policy (stage_config.json evidence_policy):
  * every completed stage (pass, fail, or incomplete) exports a complete
    reproducibility bundle under
    research/h6_autoresearch/candidates/<candidate>/<stage>/ on the dedicated
    git branch `autoresearch-evidence`;
  * export never modifies the working tree or current HEAD (in-memory git
    tree/commit only, like the GitHub ledger watcher), so it is safe while a
    worker runs in another checkout;
  * push is followed by a remote read-back (fetch of the evidence branch and
    byte comparison of every file); only then is the stage SYNCED;
  * failures preserve local artifacts and return SYNC_PENDING with retry;
  * historical failures/passes are never overwritten in place (separate
    candidate/stage paths; corrections use separate records).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import h6_rules as R  # noqa: E402

NO_WINDOW = 0x08000000 if os.name == "nt" else 0
# Network git operations must fail fast when GitHub is unreachable/hanging:
# abort a transfer that stays below 1 KB/s for 30 s instead of stalling the
# caller for the full subprocess timeout.
NET_OPTS = ["-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=30"]
BRANCH_DEFAULT = "autoresearch-evidence"
EVIDENCE_ROOT_REL = "research/h6_autoresearch/candidates"
REPO_SLUG = "HUX3273/glial-bicyc"


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _load_token():
    candidates = [os.environ.get("GITHUB_TOKEN", "")]
    p = pathlib.Path(str(C.ROOT)).resolve()
    for parent in [p] + list(p.parents):
        candidates.append(str(parent / "github token  4agent.txt"))
    for cand in candidates:
        try:
            if cand and os.path.isfile(cand):
                with open(cand, "r", encoding="utf-8-sig") as fh:
                    tok = fh.read().strip()
                if tok:
                    return tok
        except Exception:
            pass
    return ""


def _redact(text: str, token: str = "") -> str:
    out = str(text)
    if token:
        out = out.replace(token, "[REDACTED]")
    out = re.sub(r"x-access-token:[^@\s]+@", "x-access-token:[REDACTED]@", out)
    return out


def _git(args, repo, input_bytes=None, timeout=180, check=True, env=None):
    # A detached controller may have no valid inherited stdin handle; git
    # subprocesses must never depend on the parent's console/stdin.
    proc = subprocess.run(["git"] + list(args), cwd=str(repo), input=input_bytes,
                          stdin=(subprocess.DEVNULL if input_bytes is None else None),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, creationflags=NO_WINDOW, env=env)
    if check and proc.returncode != 0:
        raise RuntimeError("git %s failed (%s): %s%s" % (
            " ".join(args), proc.returncode, proc.stderr.decode("utf-8", "replace")[:500],
            (" | stdout=" + proc.stdout.decode("utf-8", "replace")[:200]) if proc.stdout else ""))
    return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", "replace")


def _git_out(args, repo, input_bytes=None, timeout=180):
    _, out, _ = _git(args, repo, input_bytes=input_bytes, timeout=timeout)
    return out.decode("utf-8", "replace").strip()


def _evidence_config():
    cfg = C.CFG.get("evidence_policy") or {}
    return {
        "branch": cfg.get("branch", BRANCH_DEFAULT),
        "root": cfg.get("root", EVIDENCE_ROOT_REL),
        "require_remote_readback": bool(cfg.get("require_remote_readback", True)),
    }


def _b0_cell(stage, proto, seed):
    try:
        b0 = C.load_b0_reference(stage)
        cell = (b0.get(proto) or {}).get(str(int(seed)))
        if cell:
            return {"metrics": {m: float(cell[m]) for m in ("A_last", "A_inc", "F_last")},
                    "matrix": cell.get("matrix"), "acc_tag_sha256": cell.get("acc_tag_sha256"),
                    "source": "tools/autoresearch/reference/b0_%s.json" % stage}
    except Exception:
        pass
    return None


def _attach_source_snapshot(files, commit, expected_manifest=None):
    """Embed the complete source tree at ``commit`` into an evidence bundle.

    A source manifest hash alone is not reproducible: the actual source bytes
    must be recoverable from the archive.  Uses one ``git archive`` call and
    verifies that the resulting manifest hash matches the result artifact's
    recorded source manifest (fail-closed).
    """
    try:
        repo = pathlib.Path(C.ROOT)
        # Read the exact git blob bytes (same bytes source_manifest_commit and
        # the Linux runner hash); `git archive` can apply eol filters on a
        # Windows checkout and would not be byte-identical.
        raw = C.git("ls-tree", "-r", commit, "--", "src", "fsccl74", "fsccl61/pipeline", cwd=repo)
        hashes = {}
        for line in raw.splitlines():
            if "\t" not in line:
                continue
            meta, rel = line.split("\t", 1)
            parts = meta.split()
            if len(parts) < 3 or parts[1] != "blob":
                continue
            proc = subprocess.run(["git", "cat-file", "blob", parts[2]], cwd=str(repo),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  creationflags=NO_WINDOW, timeout=120)
            if proc.returncode != 0:
                raise RuntimeError("git cat-file failed for %s" % rel)
            data = proc.stdout
            files["source_snapshot/" + rel] = data
            hashes[rel] = sha256_bytes(data)
        payload = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
        manifest_sha = sha256_bytes(payload)
        if expected_manifest and manifest_sha != expected_manifest:
            raise RuntimeError(
                "source snapshot manifest mismatch: snapshot=%s result=%s (commit %s)" % (
                    manifest_sha[:16], str(expected_manifest)[:16], str(commit)[:12]))
        files["source_manifest.json"] = json_bytes({
            "schema_version": 1, "commit": commit, "n_files": len(hashes),
            "manifest_sha256": manifest_sha, "files": hashes,
        })
        return {"status": "INCLUDED", "commit": commit, "n_files": len(hashes),
                "manifest_sha256": manifest_sha}
    except Exception as exc:  # noqa: BLE001
        return {"status": "UNAVAILABLE", "commit": commit, "error": str(exc)[:500]}


def bundle_from_result(candidate_id, stage, result, report_path=None, meta=None):
    """Build {relative_path: bytes} for one completed stage result."""
    meta = meta or {}
    if stage not in ("10ep", "30ep", "200ep"):
        raise ValueError("unknown stage %r" % stage)
    if not isinstance(result, dict) or not result.get("ok"):
        raise ValueError("result is not a successful artifact")
    cfg = C.CFG
    seeds = [int(x) for x in (result.get("seeds") or [])]
    protocols = list((result.get("protocols") or {}).keys())
    if sorted(protocols) != ["P0", "P3"]:
        raise ValueError("unexpected protocols %r" % protocols)
    cand_sha = result.get("head") or result.get("candidate_sha")
    manifest_sha = result.get("manifest_sha256")
    config_path = C.TOOLS / "stage_config.json"
    eval_path = C.ROOT / "src" / "official_metrics.py"
    config_sha = C.sha256_text_normalized(config_path) if config_path.is_file() else None
    eval_sha = C.sha256_text_normalized(eval_path) if eval_path.is_file() else None
    if cand_sha:
        # Bind config/evaluator hashes to the exact measured commit, never to a
        # mutable main worktree that may have switched branches or be dirty.
        for _key, _rel in (("config", "tools/autoresearch/stage_config.json"),
                           ("eval", "src/official_metrics.py")):
            proc = subprocess.run(["git", "show", "%s:%s" % (cand_sha, _rel)],
                                  cwd=str(C.ROOT), stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if proc.returncode == 0:
                val = hashlib.sha256(proc.stdout.replace(b"\r\n", b"\n")).hexdigest()
                if _key == "config":
                    config_sha = val
                else:
                    eval_sha = val
    files = {}
    result_bytes = json_bytes(result)
    files["result.json"] = result_bytes
    if report_path and pathlib.Path(report_path).is_file():
        files["report.md"] = pathlib.Path(report_path).read_bytes()
    else:
        files["report.md"] = R.format_stage_report(
            "H6 %s evidence — %s" % (stage, candidate_id), result,
            {"sha": cand_sha, "config_sha256": config_sha,
             "result_sha256": sha256_bytes(result_bytes)}).encode("utf-8")

    manifest = {
        "schema_version": 1,
        "bundle_kind": "stage_result",
        "candidate_id": candidate_id,
        "stage": stage,
        "epochs": int(cfg["stages"][stage]["epochs"]),
        "variant": result.get("variant"),
        "protocols": protocols,
        "seeds": seeds,
        "seed_policy_version": (result.get("seed_policy_version")
                                or meta.get("historical_seed_policy")
                                or cfg.get("stage_seed_policy_version")),
        "evidence_scope": result.get("evidence_scope"),
        "historical_seed_policy": meta.get("historical_seed_policy"),
        "code_sha": cand_sha,
        "code_source_manifest_sha256": manifest_sha,
        "code_source_manifest_n_files": result.get("manifest_n_files"),
        "parent_sha": meta.get("parent_sha"),
        "gate_policy": result.get("gate_policy_version") or result.get("gate_policy"),
        "gate_verdict": result.get("gate_verdict"),
        "gate_pass": (result.get("gate_pass") if stage != "10ep"
                      else result.get("gate_pass_10ep", result.get("gate_pass"))),
        "gate_reasons": result.get("gate_reasons"),
        "gate_rule": result.get("gate_rule"),
        "search_score": result.get("search_score"),
        "vector": R.vector_from_result(result),
        "evaluator": {
            "path": "src/official_metrics.py",
            "sha256": eval_sha,
            "metric_definition_version": cfg["metric_definition_version"],
        },
        "frozen_base_hash": cfg.get("frozen_base_hash"),
        "stage_config_sha256": config_sha,
        "worktree": result.get("worktree"),
        "remote_run": result.get("remote_run"),
        "artifacts": {
            "result_sha256": sha256_bytes(result_bytes),
            "report_sha256": None,
        },
        "created_utc": utc(),
        "source_artifact": meta.get("source_artifact"),
        "notes": meta.get("notes"),
        "synthetic_fixture": bool(result.get("synthetic_fixture")),
        "source_snapshot": {"status": "SKIPPED_SYNTHETIC_FIXTURE" if result.get("synthetic_fixture")
                            else ("MISSING_CODE_SHA" if not cand_sha else "PENDING")},
    }
    if cand_sha and not result.get("synthetic_fixture"):
        manifest["source_snapshot"] = _attach_source_snapshot(files, cand_sha,
                                                              expected_manifest=manifest_sha)
    if "report.md" in files:
        manifest["artifacts"]["report_sha256"] = sha256_bytes(files["report.md"])
    for proto in protocols:
        po = (result.get("protocols") or {}).get(proto) or {}
        for ps in po.get("per_seed") or []:
            seed = int(ps.get("seed"))
            if seed not in seeds:
                continue
            base = "per_seed/%s/seed%d/" % (proto, seed)
            metrics = {
                "protocol": proto, "seed": seed, "budget": stage,
                "epochs": int(cfg["stages"][stage]["epochs"]),
                "candidate_metrics": ps.get("candidate_metrics"),
                "b0_metrics": ps.get("b0_metrics"),
                "signed_deltas": ps.get("signed_deltas"),
                "terminal_coverage_count": ps.get("terminal_coverage_count", ps.get("coverage_count")),
                "terminal_deltas": ps.get("terminal_deltas"),
                "diag_counts": ps.get("diag_counts"),
                "identity_audit_subset": ps.get("identity_audit_subset"),
                "acc_tag_sha256": ps.get("acc_tag_sha256"),
                "run_dir": ps.get("run_dir"),
            }
            files[base + "metrics.json"] = json_bytes(metrics)
            matrix = ps.get("matrix")
            files[base + "acc_tag_matrix.json"] = json_bytes({
                "schema_version": 1, "protocol": proto, "seed": seed,
                "rows": "training stage", "cols": "evaluation task",
                "matrix": matrix,
                "acc_tag_sha256": ps.get("acc_tag_sha256"),
            })
            # Paired official B0 reference (metrics + raw matrix).
            b0_ref = None
            if ps.get("b0_metrics") is not None or ps.get("b0_matrix") is not None:
                b0m = ps.get("b0_metrics") or (R._b0_metrics(ps) if hasattr(R, "_b0_metrics") else {})
                b0_ref = {"metrics": b0m, "matrix": ps.get("b0_matrix"),
                          "source": "result_artifact"}
            if not b0_ref or b0_ref.get("matrix") is None:
                b0_ref = _b0_cell(stage, proto, seed) or b0_ref or {"metrics": ps.get("b0_metrics"), "matrix": None}
            files[base + "b0_metrics.json"] = json_bytes(
                {"protocol": proto, "seed": seed, "metrics": b0_ref.get("metrics"),
                 "source": b0_ref.get("source")})
            files[base + "b0_acc_tag_matrix.json"] = json_bytes(
                {"schema_version": 1, "protocol": proto, "seed": seed,
                 "matrix": b0_ref.get("matrix"), "source": b0_ref.get("source")})
            files[base + "run_manifest.json"] = json_bytes({
                "candidate_id": candidate_id, "stage": stage, "protocol": proto, "seed": seed,
                "code_sha": cand_sha, "code_source_manifest_sha256": manifest_sha,
                "variant": result.get("variant"), "config_sha256": config_sha,
                "run_dir": ps.get("run_dir"), "acc_tag_sha256": ps.get("acc_tag_sha256"),
                "identity_audit_subset": ps.get("identity_audit_subset"),
                "diag_counts": ps.get("diag_counts"),
            })
    diag_all = {}
    for proto in protocols:
        po = (result.get("protocols") or {}).get(proto) or {}
        diag_all[proto] = {str(ps.get("seed")): ps.get("diag_counts") for ps in po.get("per_seed") or []}
    files["mechanism_diagnostics/diag_counts.json"] = json_bytes(diag_all)
    for rel, data in (meta.get("extra_files") or {}).items():
        files["mechanism_diagnostics/" + rel.lstrip("/")] = data if isinstance(data, bytes) else str(data).encode("utf-8")
    for rel, data in (meta.get("extra_root_files") or {}).items():
        files["raw/" + rel.lstrip("/")] = data if isinstance(data, bytes) else str(data).encode("utf-8")
    files["manifest.json"] = json_bytes(manifest)
    return files


def build_failure_bundle(candidate_id, stage, failure, cand=None, meta=None):
    """Bundle for a failed/incomplete stage that produced no valid result."""
    meta = meta or {}
    cfg = C.CFG
    cand = cand or {}
    files = {}
    obj = {
        "schema_version": 1, "bundle_kind": "stage_failure",
        "candidate_id": candidate_id, "stage": stage,
        "candidate_sha": cand.get("candidate_sha"), "parent_sha": cand.get("parent_sha"),
        "failure": failure, "created_utc": utc(),
        "historical_seed_policy": meta.get("historical_seed_policy"),
    }
    files["failure.json"] = json_bytes(obj)
    report = ("# %s %s — failure evidence\n\n- result: FAILED / no valid complete result\n"
              "- reason: %s\n- candidate_sha: `%s`\n- parent_sha: `%s`\n"
              "- generated: %s\n" % (
                  candidate_id, stage, json.dumps(failure, ensure_ascii=False)[:1200],
                  cand.get("candidate_sha"), cand.get("parent_sha"), utc()))
    files["report.md"] = report.encode("utf-8")
    manifest = {
        "schema_version": 1, "bundle_kind": "stage_failure",
        "candidate_id": candidate_id, "stage": stage,
        "epochs": int(cfg["stages"][stage]["epochs"]) if stage in cfg.get("stages", {}) else None,
        "seeds": cfg.get("stages", {}).get(stage, {}).get("seeds"),
        "seed_policy_version": cfg.get("stage_seed_policy_version"),
        "code_sha": cand.get("candidate_sha"), "parent_sha": cand.get("parent_sha"),
        "gate_policy": cand.get("gate_policy"), "gate_verdict": "FAILED_OR_INCOMPLETE",
        "failure": failure, "created_utc": utc(),
        "stage_config_sha256": C.sha256_text_normalized(C.TOOLS / "stage_config.json"),
        "evaluator": {"path": "src/official_metrics.py",
                      "sha256": C.sha256_text_normalized(C.ROOT / "src" / "official_metrics.py"),
                      "metric_definition_version": cfg.get("metric_definition_version")},
        "source_snapshot": {"status": "MISSING_CODE_SHA"},
    }
    if cand.get("candidate_sha"):
        manifest["source_snapshot"] = _attach_source_snapshot(files, cand["candidate_sha"])
    files["manifest.json"] = json_bytes(manifest)
    return files


def _validate_source_snapshot(files, man):
    """Verify the embedded source snapshot against its manifest (fail-closed)."""
    errs = []
    try:
        sm = json.loads(files["source_manifest.json"].decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return ["source_manifest.json missing/invalid: %r" % (exc,)]
    files_map = sm.get("files") or {}
    if not files_map:
        return ["source manifest is empty"]
    missing = []
    bad = []
    for rel, digest in files_map.items():
        key = "source_snapshot/" + rel
        if key not in files:
            missing.append(rel)
            continue
        if sha256_bytes(files[key]) != digest:
            bad.append(rel)
    if missing:
        errs.append("source snapshot missing %d file(s): %s" % (len(missing), missing[:3]))
    if bad:
        errs.append("source snapshot hash mismatch: %s" % bad[:3])
    payload = json.dumps(files_map, sort_keys=True, separators=(",", ":")).encode("utf-8")
    computed = sha256_bytes(payload)
    if sm.get("manifest_sha256") != computed:
        errs.append("source manifest self-hash mismatch")
    snap = man.get("source_snapshot") or {}
    if snap.get("manifest_sha256") and snap["manifest_sha256"] != computed:
        errs.append("source snapshot manifest does not match result manifest")
    if snap.get("n_files") not in (None, len(files_map)):
        errs.append("source snapshot file count mismatch")
    return errs


def validate_bundle(files):
    """Return list of validation errors (empty == complete bundle)."""
    errs = []
    if "manifest.json" not in files:
        return ["manifest.json missing"]
    try:
        man = json.loads(files["manifest.json"].decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return ["manifest.json invalid JSON: %r" % (exc,)]
    kind = man.get("bundle_kind")
    snapshot = man.get("source_snapshot") or {}
    if kind == "stage_failure":
        for req in ("failure.json", "report.md"):
            if req not in files:
                errs.append("missing %s" % req)
        # Failure evidence must still be archived even when the historical
        # commit is no longer resolvable; the manifest records the limitation.
        if snapshot.get("status") == "INCLUDED":
            errs.extend(_validate_source_snapshot(files, man))
        return errs
    for req in ("result.json", "report.md", "manifest.json", "mechanism_diagnostics/diag_counts.json"):
        if req not in files:
            errs.append("missing %s" % req)
    if not man.get("synthetic_fixture") and snapshot.get("status") != "INCLUDED":
        errs.append("source snapshot not included (status=%r): evidence is not reproducible"
                    % snapshot.get("status"))
    if snapshot.get("status") == "INCLUDED":
        errs.extend(_validate_source_snapshot(files, man))
    try:
        res = json.loads(files["result.json"].decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return errs + ["result.json invalid JSON: %r" % (exc,)]
    if not res.get("ok"):
        errs.append("result.json ok != true")
    if "result_sha256" in (man.get("artifacts") or {}):
        if man["artifacts"]["result_sha256"] != sha256_bytes(files["result.json"]):
            errs.append("manifest result_sha256 mismatch")
    seeds = [int(x) for x in (man.get("seeds") or [])]
    for proto in ("P0", "P3"):
        po = (res.get("protocols") or {}).get(proto) or {}
        per = po.get("per_seed") or []
        got = sorted(int(ps.get("seed")) for ps in per)
        if got != sorted(seeds):
            errs.append("%s seeds %r != manifest %r" % (proto, got, seeds))
            continue
        for ps in per:
            seed = int(ps.get("seed"))
            base = "per_seed/%s/seed%d/" % (proto, seed)
            for fn in ("metrics.json", "acc_tag_matrix.json", "run_manifest.json",
                       "b0_metrics.json", "b0_acc_tag_matrix.json"):
                if base + fn not in files:
                    errs.append("missing %s%s" % (base, fn))
            if base + "metrics.json" in files:
                try:
                    mj = json.loads(files[base + "metrics.json"].decode("utf-8"))
                    if mj.get("protocol") != proto or int(mj.get("seed")) != seed:
                        errs.append("%s metrics identity mismatch" % base)
                    for k in ("candidate_metrics", "signed_deltas"):
                        if not mj.get(k):
                            errs.append("%s missing %s" % (base, k))
                    for v in (mj.get("candidate_metrics") or {}).values():
                        if not math.isfinite(float(v)):
                            errs.append("%s non-finite metric" % base)
                except Exception as exc:  # noqa: BLE001
                    errs.append("%s invalid metrics.json: %r" % (base, exc))
            if base + "b0_acc_tag_matrix.json" in files:
                try:
                    bm = json.loads(files[base + "b0_acc_tag_matrix.json"].decode("utf-8"))
                    if bm.get("matrix") is None:
                        errs.append("%s missing paired B0 acc_tag matrix" % base)
                except Exception as exc:  # noqa: BLE001
                    errs.append("%s invalid b0 matrix: %r" % (base, exc))
    return errs


# --------------------------------------------------------------------------
# In-memory git tree commit + remote verified push
# --------------------------------------------------------------------------
def _read_tree_files(repo, commit):
    out = {}
    if not commit:
        return out
    rc, raw, _ = _git(["ls-tree", "-r", "-z", commit], repo, check=False)
    if rc != 0:
        return out
    for entry in raw.split(b"\x00"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        parts = meta.split()
        if len(parts) < 3 or parts[1] != b"blob":
            continue
        rc, blob, _err = _git(["cat-file", "blob", parts[2].decode()], repo, check=False)
        if rc == 0:
            out[path.decode("utf-8", "replace")] = blob
    return out


def _make_commit(repo, branch, files_fullpath, message):
    """Create a commit that overlays ``files_fullpath`` onto ``branch``.

    Uses a temporary git index (``GIT_INDEX_FILE``) and ``read-tree`` +
    ``update-index --cacheinfo`` so the cost is proportional to the CHANGED
    files, not to every historical file in the branch.  The previous
    implementation re-read and re-hashed the complete tree on every publish
    (O(total evidence history)); as the archive grew this made every stage
    hand-off take tens of seconds.
    """
    old = None
    local_exists = False
    rc, out, rerr = _git(["rev-parse", "--verify", "refs/heads/" + branch], repo, check=False)
    if rc == 0:
        old = out.decode().strip()
        local_exists = True
    else:
        # A fresh clone / restored workspace may have the remote tracking ref
        # but no local branch yet.  Base the new commit on the remote tip so
        # the push stays fast-forward instead of creating an orphan branch.
        trc, tout, _terr = _git(["rev-parse", "--verify", "refs/remotes/origin/" + branch],
                                repo, check=False)
        if trc != 0:
            _git(NET_OPTS + ["fetch", "--quiet", "origin",
                  "+refs/heads/%s:refs/remotes/origin/%s" % (branch, branch)],
                 repo, check=False, timeout=120)
            trc, tout, _terr = _git(["rev-parse", "--verify", "refs/remotes/origin/" + branch],
                                    repo, check=False)
        if trc == 0:
            old = tout.decode().strip()
        try:
            import os as _os
            with open(pathlib.Path(repo) / "autoresearch-lifecycle" / "logs" / "make_commit_debug.log",
                      "a", encoding="utf-8") as _fh:
                _fh.write("rev-parse failed rc=%s out=%r err=%r repo=%s branch=%s cwd=%s GIT_DIR=%r GIT_INDEX_FILE=%r fallback_old=%s\n" % (
                    rc, out[:200], rerr[:300], repo, branch, _os.getcwd(),
                    _os.environ.get("GIT_DIR"), _os.environ.get("GIT_INDEX_FILE"), old))
        except Exception:
            pass
    # Resolve the real git dir (worktrees store .git as a file).
    try:
        git_dir = pathlib.Path(_git_out(["rev-parse", "--absolute-git-dir"], repo))
    except Exception:
        git_dir = pathlib.Path(repo) / ".git"
    tmp_index = git_dir / ("h6_tmp_index_%s" % uuid.uuid4().hex)
    env = dict(os.environ)
    env["GIT_INDEX_FILE"] = str(tmp_index)
    try:
        if old:
            _git(["read-tree", old], repo, env=env)
        else:
            _git(["read-tree", "--empty"], repo, env=env)
        for rel, data in sorted(files_fullpath.items()):
            blob = data if isinstance(data, bytes) else str(data).encode("utf-8")
            _, out, _ = _git(["hash-object", "-w", "--stdin"], repo, input_bytes=blob)
            sha = out.decode().strip()
            _git(["update-index", "--add", "--cacheinfo", "100644,%s,%s" % (sha, rel)], repo, env=env)
        _, out, _ = _git(["write-tree"], repo, env=env)
        tree = out.decode().strip()
        args = ["commit-tree", tree, "-m", message]
        if old:
            args = ["commit-tree", tree, "-p", old, "-m", message]
        _, out, _ = _git(args, repo)
        commit = out.decode().strip()
        if local_exists and old:
            _git(["update-ref", "refs/heads/" + branch, commit, old], repo)
        else:
            _git(["update-ref", "refs/heads/" + branch, commit, "0" * 40], repo)
        return commit, old
    finally:
        try:
            tmp_index.unlink()
        except BaseException:
            # Some sandbox guards raise SystemExit/KeyboardInterrupt on file
            # deletion; a leftover temp index must never kill the controller.
            pass


def _push_and_verify(repo, commit, branch, full_files, remote_url=None, token=None, verify=True):
    token = token if token is not None else _load_token()
    url = remote_url
    temp_token = False
    if not url:
        if not token:
            return {"ok": False, "status": "SYNC_PENDING", "error": "no GitHub token available"}
        url = "https://x-access-token:%s@github.com/%s.git" % (token, REPO_SLUG)
        temp_token = True
    try:
        _git(NET_OPTS + ["push", "--quiet", url, "%s:refs/heads/%s" % (commit, branch)], repo, timeout=300)
        verified = False
        if verify:
            tmp_ref = "refs/remotes/evidence_verify_%s" % uuid.uuid4().hex[:8]
            try:
                _git(NET_OPTS + ["fetch", "--quiet", url, "+refs/heads/%s:%s" % (branch, tmp_ref)], repo, timeout=180)
                remote_commit = _git_out(["rev-parse", tmp_ref], repo)
                if remote_commit != commit:
                    raise RuntimeError("remote commit mismatch: local %s remote %s" % (commit, remote_commit))
                for rel, data in full_files.items():
                    blob = _git(["cat-file", "blob", "%s:%s" % (tmp_ref, rel)], repo, timeout=60)[1]
                    if sha256_bytes(blob) != sha256_bytes(data):
                        raise RuntimeError("remote content differs for %s" % rel)
                verified = True
            finally:
                _git(["update-ref", "-d", tmp_ref], repo, check=False)
        return {"ok": True, "status": "SYNCED", "remote_verified": verified,
                "remote_commit": commit, "branch": branch,
                "files_verified": len(full_files) if verify else 0}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": "SYNC_PENDING",
                "error": _redact(str(exc), token if temp_token else ""), "branch": branch,
                "local_commit": commit}


def publish_branch_ref(commit, branch, repo=None, remote_url=None, token=None):
    """Publish one candidate commit as a real remote branch and verify it.

    Candidate branches are mutable development refs owned by the Controller,
    never historical evidence branches.  ``--force-with-lease`` is used only
    when the remote branch already exists; the resulting remote SHA must equal
    ``commit`` before the call reports ok.  This makes the candidate SHA
    resolvable from GitHub (reproducibility requirement).
    """
    repo = pathlib.Path(repo or C.ROOT)
    token = token if token is not None else _load_token()
    url = remote_url
    temp_token = False
    if not url:
        if not token:
            return {"ok": False, "status": "SKIPPED_NO_TOKEN", "branch": branch,
                    "error": "no GitHub token available"}
        url = "https://x-access-token:%s@github.com/%s.git" % (token, REPO_SLUG)
        temp_token = True
    try:
        rc, out, _ = _git(NET_OPTS + ["ls-remote", url, "refs/heads/" + branch], repo,
                          check=False, timeout=120)
        cur = ""
        if rc == 0 and out.strip():
            cur = out.decode("utf-8", "replace").strip().split()[0]
        args = NET_OPTS + ["push", "--quiet"]
        if cur:
            args.append("--force-with-lease=refs/heads/%s:%s" % (branch, cur))
        args += [url, "%s:refs/heads/%s" % (commit, branch)]
        _git(args, repo, timeout=300)
        rc, out, _ = _git(NET_OPTS + ["ls-remote", url, "refs/heads/" + branch], repo,
                          check=False, timeout=120)
        remote = out.decode("utf-8", "replace").strip().split()[0] if out.strip() else ""
        if remote != commit:
            raise RuntimeError("remote branch mismatch: local %s remote %s" % (commit, remote or "missing"))
        return {"ok": True, "status": "SYNCED", "branch": branch,
                "commit": commit, "remote_verified": True}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": "SYNC_PENDING", "branch": branch,
                "commit": commit, "error": _redact(str(exc), token if temp_token else "")[:500]}


def _resolve_remote_url(remote_url=None, token=None):
    token = token if token is not None else _load_token()
    if remote_url:
        return remote_url, token, False
    if not token:
        return None, token, False
    return "https://x-access-token:%s@github.com/%s.git" % (token, REPO_SLUG), token, True


def retry_stage_bundle_sync(record, repo=None, remote_url=None, token=None, verify=True):
    """Push an already locally-committed evidence bundle and verify remote bytes.

    Retrying a SYNC_PENDING stage must reuse the exact local evidence commit
    instead of regenerating a new bundle commit on every attempt.  The local
    commit tree is re-read and checked against the recorded file manifest before
    any network call, then the same commit SHA is pushed and read back.
    """
    rec = dict(record or {})
    repo = pathlib.Path(repo or C.ROOT)
    commit = rec.get("commit")
    branch = rec.get("branch") or _evidence_config()["branch"]
    broot = (rec.get("bundle_root") or "").rstrip("/") + "/"
    files = rec.get("files") or {}
    if not commit or not files or not rec.get("bundle_root"):
        out = dict(rec)
        out.update({"ok": False, "status": "SYNC_PENDING", "updated_utc": utc(),
                    "error": "record missing local commit/files; cannot retry push"})
        return out
    try:
        tree = _read_tree_files(repo, commit)
        full = {}
        for rel, digest in files.items():
            data = tree.get(broot + rel)
            if data is None:
                raise RuntimeError("local evidence commit %s missing %s" % (str(commit)[:12], rel))
            if sha256_bytes(data) != digest:
                raise RuntimeError("local evidence commit %s hash mismatch for %s" % (
                    str(commit)[:12], rel))
            full[broot + rel] = data
    except Exception as exc:  # noqa: BLE001
        out = dict(rec)
        out.update({"ok": False, "status": "SYNC_PENDING", "updated_utc": utc(),
                    "error": _redact(str(exc))[:500]})
        return out
    res = _push_and_verify(repo, commit, branch, full, remote_url=remote_url,
                           token=token, verify=verify)
    out = dict(rec)
    out.update({
        "ok": bool(res.get("ok")),
        "status": res.get("status", "SYNC_PENDING"),
        "remote_verified": bool(res.get("remote_verified")),
        "remote_commit": res.get("remote_commit"),
        "error": res.get("error"),
        "updated_utc": utc(),
    })
    if res.get("ok"):
        out["remote_verified_utc"] = utc()
    return out


def push_branch_tip_and_verify_bundles(branch, records, repo=None, remote_url=None,
                                       token=None, verify=True):
    """Push the local evidence branch tip once and verify pending bundles on remote.

    ``records`` are previously-committed bundle sync records (commit /
    bundle_root / files).  One fast-forward push of the branch tip covers every
    pending local commit; the remote branch is then fetched and each record's
    commit reachability and file bytes are verified against the fetched tree.
    Returns ``{"ok", "status", "remote_tip", "verified": [record indexes],
    "unverified": [{"index", "error"}], "error"}``.  ``ok=True`` means the
    push + remote tip read-back succeeded; individual record verification is
    reported separately.
    """
    repo = pathlib.Path(repo or C.ROOT)
    url, token, temp_token = _resolve_remote_url(remote_url, token)
    if not url:
        return {"ok": False, "status": "SYNC_PENDING", "verified": [], "unverified": [],
                "error": "no GitHub token available"}
    redact_tok = token if temp_token else ""
    tmp_ref = None
    try:
        rc, out, _ = _git(["rev-parse", "--verify", "refs/heads/" + branch], repo, check=False)
        if rc != 0 or not out.strip():
            return {"ok": False, "status": "SYNC_PENDING", "verified": [], "unverified": [],
                    "error": _redact("local evidence branch missing: %s" % branch, redact_tok)}
        tip = out.decode().strip()
        _git(NET_OPTS + ["push", "--quiet", url, "%s:refs/heads/%s" % (tip, branch)], repo, timeout=300)
        if not verify:
            return {"ok": True, "status": "SYNCED", "remote_tip": tip,
                    "remote_verified": False, "verified": list(range(len(records))),
                    "unverified": []}
        tmp_ref = "refs/remotes/evidence_verify_%s" % uuid.uuid4().hex[:8]
        _git(NET_OPTS + ["fetch", "--quiet", url, "+refs/heads/%s:%s" % (branch, tmp_ref)], repo, timeout=180)
        remote_tip = _git_out(["rev-parse", tmp_ref], repo)
        if remote_tip != tip:
            raise RuntimeError("remote commit mismatch: local %s remote %s" % (tip, remote_tip))
        verified, unverified = [], []
        for idx, rec in enumerate(records):
            rec = rec or {}
            commit = rec.get("commit")
            broot = (rec.get("bundle_root") or "").rstrip("/")
            files = rec.get("files") or {}
            try:
                if not commit or not broot or not files:
                    raise RuntimeError("record missing commit/bundle_root/files")
                anc = _git(["merge-base", "--is-ancestor", commit, tmp_ref], repo, check=False)
                if anc[0] != 0:
                    raise RuntimeError("commit %s not reachable from remote tip" % str(commit)[:12])
                # Verify the record's own immutable commit tree (not the tip tree,
                # which may have been overwritten by a newer bundle at the same
                # path).  The commit is an ancestor of the fetched remote tip, so
                # its objects were transferred by the same fetch.
                for rel, digest in files.items():
                    blob = _git(["cat-file", "blob", "%s:%s/%s" % (commit, broot, rel)],
                                repo, timeout=60)[1]
                    if sha256_bytes(blob) != digest:
                        raise RuntimeError("remote content differs for %s" % rel)
                verified.append(idx)
            except Exception as exc:  # noqa: BLE001
                unverified.append({"index": idx, "error": _redact(str(exc), redact_tok)[:300]})
        return {"ok": True, "status": "SYNCED", "remote_tip": tip,
                "remote_verified": True, "verified": verified,
                "unverified": unverified, "files_verified": len(verified)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "status": "SYNC_PENDING", "verified": [], "unverified": [],
                "error": _redact(str(exc), redact_tok)[:500]}
    finally:
        if tmp_ref:
            _git(["update-ref", "-d", tmp_ref], repo, check=False)


def sync_stage_bundle(candidate_id, stage, result=None, cand=None, failure=None,
                      report_path=None, meta=None, remote_url=None, branch=None,
                      repo=None, verify=True, write_local=True, on_progress=None):
    """Build + validate + commit to evidence branch + push + remote read-back.

    Returns a sync record; ok=False/status=SYNC_PENDING on any failure, with
    local bundle preserved under autoresearch-lifecycle/evidence/<cid>/<stage>/.
    ``on_progress(state_name, info)`` is called at the real ordering steps
    (GENERATING -> LOCAL_VALIDATED -> REMOTE_VERIFIED/PUSHED -> SYNC_PENDING)
    so the live state machine can record evidence states truthfully.
    """
    repo = pathlib.Path(repo or C.ROOT)
    meta = dict(meta or {})
    ecfg = _evidence_config()
    branch = branch or ecfg["branch"]
    out_root = repo / "autoresearch-lifecycle" / "evidence" / candidate_id / stage

    def _notify(state_name, info=None):
        if on_progress is None:
            return
        try:
            on_progress(state_name, info or {})
        except Exception:  # noqa: BLE001
            pass

    _notify("GENERATING", {"bundle_root": "%s/%s/%s/" % (ecfg["root"], candidate_id, stage)})
    try:
        if result is not None:
            files = bundle_from_result(candidate_id, stage, result,
                                       report_path=report_path, meta=meta)
        else:
            files = build_failure_bundle(candidate_id, stage, failure or {"reason": "unknown"},
                                         cand=cand, meta=meta)
        errs = validate_bundle(files)
        if errs:
            raise RuntimeError("bundle validation failed: %s" % "; ".join(errs[:12]))
        _notify("LOCAL_VALIDATED", {"file_count": len(files), "validation_errors": []})
        # Local audit copy (git-ignored runtime area, never the worktree).
        if write_local:
            for rel, data in files.items():
                p = out_root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data if isinstance(data, bytes) else str(data).encode("utf-8"))
        prefix = "%s/%s/%s/" % (ecfg["root"], candidate_id, stage)
        full = {prefix + rel: (data if isinstance(data, bytes) else str(data).encode("utf-8"))
                for rel, data in files.items()}
        msg = "evidence %s %s (%s) %s" % (candidate_id, stage, utc(),
                                          meta.get("label") or "stage_bundle")
        commit, old = _make_commit(repo, branch, full, msg)
        res = _push_and_verify(repo, commit, branch, full,
                               remote_url=remote_url, verify=bool(verify and ecfg["require_remote_readback"]))
        if res.get("ok"):
            _notify("REMOTE_VERIFIED" if res.get("remote_verified") else "PUSHED",
                    {"commit": res.get("remote_commit") or commit, "file_count": len(files),
                     "remote_verified": bool(res.get("remote_verified"))})
        else:
            _notify("SYNC_PENDING", {"commit": commit, "error": res.get("error")})
        record = {
            "candidate_id": candidate_id, "stage": stage, "updated_utc": utc(),
            "ok": bool(res.get("ok")), "status": res.get("status", "SYNC_PENDING"),
            "branch": branch, "commit": commit, "previous_commit": old,
            "remote_verified": bool(res.get("remote_verified")),
            "remote_commit": res.get("remote_commit"),
            "bundle_root": prefix,
            "file_count": len(files),
            "files": {rel: sha256_bytes(data if isinstance(data, bytes) else str(data).encode("utf-8"))
                      for rel, data in sorted(files.items())},
            "error": res.get("error"),
            "historical_seed_policy": meta.get("historical_seed_policy"),
        }
        if write_local:
            out_root.mkdir(parents=True, exist_ok=True)
            (out_root / "sync_record.json").write_text(
                json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
        return record
    except Exception as exc:  # noqa: BLE001
        _notify("SYNC_PENDING", {"error": _redact(str(exc))})
        record = {
            "candidate_id": candidate_id, "stage": stage, "updated_utc": utc(),
            "ok": False, "status": "SYNC_PENDING", "branch": branch,
            "commit": None, "remote_verified": False,
            "bundle_root": "%s/%s/%s/" % (ecfg["root"], candidate_id, stage),
            "error": _redact(str(exc)), "file_count": 0,
        }
        try:
            out_root.mkdir(parents=True, exist_ok=True)
            (out_root / "sync_record.json").write_text(
                json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
        except Exception:
            pass
        return record
