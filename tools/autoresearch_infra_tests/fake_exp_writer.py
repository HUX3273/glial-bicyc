#!/usr/bin/env python3
"""Staging fake experiment writer (runs inside an isolated experiment worktree).

Simulates an experiment subprocess: sleeps briefly, then writes a result.json with
real candidate SHA and real manifest/experiment identity computed from that commit,
inside $H6_AR_ROOT/autoresearch-lifecycle/... so the Controller harvest path can
verify and evaluate it.  Not used in production.
"""
import argparse
import json
import os
import pathlib
import sys
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--candidate-sha", required=True)
    ap.add_argument("--candidate-id", required=True)
    ap.add_argument("--sleep", type=float, default=1.0)
    args = ap.parse_args()
    root = pathlib.Path(os.environ.get("H6_AR_ROOT") or os.getcwd()).resolve()
    os.environ["H6_AR_ROOT"] = str(root)
    sys.path.insert(0, str(root / "tools" / "autoresearch"))
    import h6_common as C  # noqa: E402
    import h6_verify as V  # noqa: E402

    time.sleep(max(0.0, float(args.sleep)))
    sha = args.candidate_sha
    res = json.loads(pathlib.Path(args.fixture).read_text(encoding="utf-8"))
    res["head"] = sha
    res["candidate_sha"] = sha
    res["stage"] = args.stage
    res["ok"] = True
    variant = res.get("variant") or C.CFG.get("candidate_variant")
    res["variant"] = variant
    seeds = [int(x) for x in (res.get("seeds") or C.CFG["stages"][args.stage]["seeds"])]
    res["seeds"] = seeds
    man = C.source_manifest_commit(sha, repo=str(root))
    ident = V.experiment_identity(man, args.stage, variant, seeds, commit=sha)
    res["manifest_sha256"] = man.get("manifest_sha256")
    res["experiment_identity_hash"] = ident.get("identity_hash")
    if args.stage == "10ep":
        d = root / "autoresearch-lifecycle" / "verify" / sha[:12]
    else:
        d = root / "autoresearch-lifecycle" / "validation" / args.candidate_id / args.stage
    d.mkdir(parents=True, exist_ok=True)
    (d / "result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (d / "report.md").write_text("# synthetic staging experiment report\n", encoding="utf-8")
    print("FAKE_EXP_DONE stage=%s sha=%s root=%s" % (args.stage, sha[:12], root), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
