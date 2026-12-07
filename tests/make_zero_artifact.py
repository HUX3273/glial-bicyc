"""Emit zero_intervention_bit_equivalence.json for zero_equiv_v4."""
from __future__ import annotations

import glob
import hashlib
import json
import os

R = "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b/zero_equiv_v4"
OUT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b/zero_intervention_bit_equivalence.json"
KEYS = ["task", "epoch", "batch_idx", "loss", "cls_loss", "kd_loss",
        "param_sha256", "grad_sha256", "optimizer_sha256", "lr"]


def rows(x):
    with open(os.path.join(R, x, "trace.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def canon(rs):
    h = hashlib.sha256()
    for r in rs:
        h.update(json.dumps({k: r[k] for k in KEYS}, sort_keys=True).encode())
        h.update(b"\n")
    return h.hexdigest()


def acc(x):
    ps = glob.glob(os.path.join(R, x, "**", "results", "acc_tag-*.txt"), recursive=True)
    if not ps:
        return None, None
    p = max(ps, key=os.path.getmtime)
    return hashlib.sha256(open(p, "rb").read()).hexdigest(), p


def main():
    data = {x: rows(x) for x in "ABC"}
    hashes = {x: canon(data[x]) for x in "ABC"}
    accs = {x: acc(x) for x in "ABC"}
    # Raw trace difference: verify it is confined to the action field.
    def no_action(rs):
        return [{k: v for k, v in r.items() if k != "action"} for r in rs]
    raw_non_action_equal = {
        "AB": no_action(data["A"]) == no_action(data["B"]),
        "AC": no_action(data["A"]) == no_action(data["C"]),
    }
    identity = {}
    for x in "BC":
        p = os.path.join(R, x, "runtime_identity.json")
        if os.path.isfile(p):
            identity[x] = json.load(open(p))
    out = {
        "protocol": "CIFAR-100 seed0; 1 epoch per task; tasks 0-6; H6_eff base",
        "n_steps": {x: len(data[x]) for x in "ABC"},
        "fields": KEYS,
        "canonical_trace_sha256": hashes,
        "identical_AB": hashes["A"] == hashes["B"],
        "identical_AC": hashes["A"] == hashes["C"],
        "raw_trace_non_action_equal": raw_non_action_equal,
        "raw_trace_byte_identical": {
            "AB": open(os.path.join(R, "A", "trace.jsonl"), "rb").read()
            == open(os.path.join(R, "B", "trace.jsonl"), "rb").read(),
            "AC": open(os.path.join(R, "A", "trace.jsonl"), "rb").read()
            == open(os.path.join(R, "C", "trace.jsonl"), "rb").read(),
        },
        "raw_difference": "action field only: A={} vs B/C=BASE_ACTION",
        "acc_tag_sha256": {x: accs[x][0] for x in "ABC"},
        "acc_tag_path": {x: accs[x][1] for x in "ABC"},
        "checkpoint": "NOT_EMITTED_BY_H6_PROTOCOL",
        "identity": identity,
        "v3_invalidated": {
            "path": "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b/zero_equiv_v3",
            "reason": "A used legacy apply_policy (APG blend 0.25/start 5), not H6_eff",
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({k: out[k] for k in ("n_steps", "canonical_trace_sha256",
                                          "identical_AB", "identical_AC",
                                          "raw_trace_non_action_equal",
                                          "acc_tag_sha256")}, indent=1))


if __name__ == "__main__":
    main()
