#!/usr/bin/env python3
"""Build a complete, read-only Candidate -> Experiment -> Evidence -> Decision -> Knowledge graph."""
import datetime
import hashlib
import json
import pathlib


def _read_json(p):
    try:
        p = pathlib.Path(p)
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def build_provenance(lifecycle_dir):
    life = pathlib.Path(lifecycle_dir)
    state = _read_json(life / "state.json") or {}
    decisions = []
    dp = life / "live" / "decisions" / "candidate_gate_decisions.jsonl"
    if dp.is_file():
        for line in dp.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    decisions.append(json.loads(line))
                except Exception:
                    pass
    by_cand = {}
    for d in decisions:
        by_cand.setdefault(d.get("candidate_id"), []).append(d)

    nodes, edges = {}, []

    def add_node(nid, ntype, data):
        nodes[nid] = {"id": nid, "type": ntype, **data}

    def add_edge(src, dst, rel):
        if src and dst:
            edges.append({"from": src, "to": dst, "type": rel})

    # Find candidate successors from state ordering / parent lineage / evolve tasks.
    cand_ids = sorted((state.get("candidates") or {}).keys())
    tdir = life / "agents" / "tasks"
    evolve_pairs = []
    if tdir.is_dir():
        for p in sorted(tdir.glob("evolve_*.json")):
            r = _read_json(p) or {}
            t = r.get("task") or {}
            pm_cid, nx_cid = t.get("failed_candidate_id"), t.get("next_candidate_id")
            if pm_cid and nx_cid:
                evolve_pairs.append((pm_cid, nx_cid, r.get("task_id"), (r.get("output") or {}).get("knowledge_contribution")))

    for cid in cand_ids:
        c = (state.get("candidates") or {}).get(cid) or {}
        cnode = "CAND:%s" % cid
        # Experiment identity + manifest from verify result if available.
        exp_id, man_sha, cfg_sha = None, None, None
        csha = c.get("candidate_sha")
        if csha:
            rj = _read_json(life / "verify" / str(csha)[:12] / "result.json")
            if rj:
                exp_id = rj.get("experiment_identity_hash")
                man_sha = rj.get("manifest_sha256")
                cfg_sha = (rj.get("experiment_identity") or {}).get("file_hashes", {}).get("stage_config")
        add_node(cnode, "Candidate", {
            "candidate_id": cid, "status": c.get("status"), "direction": c.get("direction"),
            "source_sha": csha, "parent_sha": c.get("parent_sha"),
            "parent_candidate": c.get("parent_candidate"), "branch": c.get("branch"),
            "hypothesis": c.get("hypothesis"), "falsification_conditions": c.get("falsification_conditions"),
            "experiment_identity_hash": exp_id, "source_manifest_sha256": man_sha, "config_sha256": cfg_sha,
            "gate_policy_version": c.get("gate_policy"),
        })
        pcid = c.get("parent_candidate")
        if pcid:
            add_edge("CAND:%s" % pcid, cnode, "PARENT_OF")
        # Per-stage per-protocol experiment cells + evidence bundles.
        ev_map = (state.get("evidence_archive") or {}).get(cid) or {}
        for stg in ("10ep", "30ep", "200ep"):
            summary = c.get({"10ep": "stage10_summary", "30ep": "stage30_summary", "200ep": "stage200_summary"}[stg])
            er = ev_map.get(stg) if isinstance(ev_map, dict) else None
            if summary or er:
                for proto in ("P0", "P3"):
                    enode = "EXP:%s:%s:%s" % (cid, stg, proto)
                    cells = []
                    if er and (er.get("files") or {}):
                        for rel, sha in er["files"].items():
                            if rel.startswith("per_seed/%s/" % proto):
                                cells.append({"file": rel, "sha256": sha})
                    add_node(enode, "ExperimentProtocol", {
                        "candidate_id": cid, "stage": stg, "protocol": proto,
                        "seeds": (summary or {}).get("seeds"),
                        "delta": ((summary or {}).get("delta") or {}).get(proto),
                        "coverage": ((summary or {}).get("coverage") or {}).get(proto),
                        "raw_artifact_files": cells,
                    })
                    add_edge(cnode, enode, "MEASURED_ON")
                if isinstance(er, dict) and er:
                    evnode = "EV:%s:%s" % (cid, stg)
                    add_node(evnode, "EvidenceBundle", {
                        "branch": er.get("branch"), "commit": er.get("remote_commit") or er.get("commit"),
                        "remote_verified": er.get("remote_verified"), "status": er.get("status"),
                        "bundle_root": er.get("bundle_root"), "file_count": er.get("file_count"),
                        "manifest_sha256": (er.get("files") or {}).get("manifest.json"),
                        "result_sha256": (er.get("files") or {}).get("result.json"),
                    })
                    add_edge(cnode, evnode, "ARCHIVED_AS")
        # Decisions.
        for d in by_cand.get(cid, []):
            did = d.get("decision_id") or ("D_%s_%s" % (cid, d.get("utc")))
            dnode = "DEC:%s" % did
            add_node(dnode, "GateDecision", {
                "decision_id": did, "stage": d.get("stage"), "verdict": d.get("verdict"),
                "gate_pass": d.get("gate_pass"), "reasons": d.get("reasons"),
                "gate_policy": d.get("gate_policy"), "gate_policy_hash": d.get("gate_policy_hash"),
                "gate_policy_spec_sha256": d.get("gate_policy_spec_sha256"),
                "gate_implementation_sha256": d.get("gate_implementation_sha256"),
                "experiment_identity_hash": d.get("experiment_identity_hash"),
                "raw_matrix_sha256": d.get("raw_matrix_sha256"), "metrics_sha256": d.get("metrics_sha256"),
                "result_sha256": d.get("result_sha256"), "gate_decision_hash": d.get("gate_decision_hash"),
                "evidence_commit": d.get("evidence_commit_sha") or (d.get("evidence_sync") or {}).get("commit"),
                "evidence_result_sha256": d.get("evidence_result_sha256"),
            })
            add_edge(cnode, dnode, "DECIDED_BY")
            evc = d.get("evidence_commit_sha") or (d.get("evidence_sync") or {}).get("commit")
            en = "EV:%s:%s" % (cid, d.get("stage"))
            if en in nodes:
                add_edge(en, dnode, "INPUT_EVIDENCE")
        # Postmortem node + knowledge edges to successors.
        if c.get("postmortem_done") or c.get("postmortem"):
            pmn = "PM:%s" % cid
            kg = c.get("knowledge_gained") or {}
            add_node(pmn, "Postmortem", {
                "candidate_id": cid, "postmortem_done": bool(c.get("postmortem_done")),
                "stage": c.get("postmortem_stage"), "verdict": c.get("postmortem_verdict"),
                "lessons": kg.get("lessons") or (c.get("postmortem") or {}).get("lessons"),
                "validated_facts_count": len(kg.get("validated_facts") or []),
                "do_not_repeat_count": len(kg.get("do_not_repeat") or []),
            })
            add_edge(cnode, pmn, "POSTMORTEM_OF")
    for pm_cid, nx_cid, tid, kc in evolve_pairs:
        if ("PM:%s" % pm_cid) in nodes and ("CAND:%s" % nx_cid) in nodes:
            add_edge("PM:%s" % pm_cid, "CAND:%s" % nx_cid, "INFORMED_NEXT_CANDIDATE")
            add_edge("CAND:%s" % pm_cid, "CAND:%s" % nx_cid, "EVOLVED_INTO")
    out = {
        "schema_version": 2,
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "best_checkpoint": state.get("best_checkpoint"),
        "counts": {"nodes": len(nodes), "edges": len(edges)},
        "nodes": list(nodes.values()),
        "edges": edges,
    }
    return out


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--lifecycle", required=True)
    ap.add_argument("--out")
    args = ap.parse_args()
    g = build_provenance(args.lifecycle)
    text = json.dumps(g, indent=1, ensure_ascii=False)
    if args.out:
        pathlib.Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
