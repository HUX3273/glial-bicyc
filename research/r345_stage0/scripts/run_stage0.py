#!/usr/bin/env python3
"""R345 Stage 0 offline feasibility: identity, artifact inventory, Ca gate, score parity.

No training, no optimizer step, no training-path source edits. Exact artifacts from
R344 are required for teacher/gradient checks; if absent, report BLOCKED_MISSING_ARTIFACTS.
"""
from __future__ import annotations

import glob, hashlib, json, os, re, subprocess, sys
from pathlib import Path

import numpy as np
import torch
from torchmetrics import Accuracy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from score_helper import ca_gate_local, official_scores, lebt_scores  # noqa: E402

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r345_stage0_outputs")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "fsccl74"))
import run_h6_reset as runner  # noqa: E402
from approach.bicyc import Appr as OfficialAppr  # noqa: E402
from approach.bicyc_lebt import Appr as LEBTAppr, ca_protect_gate  # noqa: E402

EXPECTED_HEAD = "c708c38bfd561abc6d4a20379da1e24772239de5"
PARENT_HEAD = "f0410afc5671876b210b51a1005a86d26a1bdc4b"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def J(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- 1. identity
head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip()
man = runner.source_manifest(Path(REPO))
identity = {
    "head": head, "expected_head": EXPECTED_HEAD, "parent_head": PARENT_HEAD,
    "clean_tree": not dirty, "source_manifest_sha256": man["manifest_sha256"],
    "source_manifest_files": man["n_files"],
    "head_ok": head == EXPECTED_HEAD and not dirty,
}

# ---------------------------------------------------------------- 2. artifact inventory
def scan_snapshots(roots, label):
    hits = []
    pats = ("*.pt", "*.pth", "*.npz")
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dp, _, fs in os.walk(root):
            for f in fs:
                if f.endswith(pats):
                    p = os.path.join(dp, f)
                    hits.append({"path": p, "sha256": sha(p)})
    return {"label": label, "roots": roots, "n_files": len(hits), "files": hits[:200]}

r344_roots = [
    os.path.join(BASE, "runs", "QMC-GC_STAGE30_R344"),
    os.path.join(BASE, "runs", "B0_P3_STAGE30_R344_RETRY1"),
    os.path.join(BASE, "runs", "BASELINE30_MATCHED_20261215"),
]
r344_scan = scan_snapshots(r344_roots, "R344 exact run dirs")
# restrict to state-like names (non-acc_tag npz/text artefacts)
state_like = [h for h in r344_scan["files"] if any(k in os.path.basename(h["path"]).lower()
              for k in ("model", "adapter", "router", "state", "means", "cov", "ca"))]
r344_scan["state_like_files"] = state_like
r344_scan["state_like_count"] = len(state_like)

r340_tals = sorted(glob.glob(os.path.join(BASE, "runs", "R330_*", "tals", "task*")))
required = ["model_state.pt", "old_model_state.pt", "backbone_adapter_state.pt",
            "backbone_distiller_state.pt", "router.pt", "transport_adapter_state.pt",
            "stats_pre.pt", "stats_post.pt", "covs_inverted.pt", "probe_current.pt",
            "probe_old.pt", "manifest.json"]
complete = [d for d in r340_tals if all(os.path.isfile(os.path.join(d, f)) for f in required)]
r340_inventory = {
    "n_boundary_dirs": len(r340_tals), "n_complete_14file_bundles": len(complete),
    "required_files": required,
    "sample_complete_bundle": complete[0] if complete else None,
    "sample_hashes": ({f: sha(os.path.join(complete[0], f)) for f in required} if complete else {}),
    "provenance_note": ("Historical R330/R340 H6/B0/C016/C017 evidence at source e2e5ef5; "
                        "NOT R344 QMC-GC snapshots at f0410af. No substitution was made."),
    "class_ca_states_snapshot_found": any("class_ca_states" in os.path.basename(h["path"])
                                          for h in r344_scan["files"] + [{"path": p} for p in glob.glob(os.path.join(BASE, "runs", "R330_*", "tals", "task*", "*"))]),
}

# ---------------------------------------------------------------- 3. Ca gate audit
grep = subprocess.check_output(["git", "grep", "-n", "class_ca_states", "HEAD", "--", "src", "fsccl74"],
                               cwd=REPO, text=True).strip().splitlines()
write_lines = []
for line in grep:
    code = line.split(":", 3)[-1] if line.count(":") >= 3 else line
    if re.search(r"class_ca_states\s*(\[[^\]]+\])?\s*[-+*/]?=", code) and "==" not in code:
        write_lines.append(line)
ca_audit = {
    "grep_lines": grep,
    "write_like_lines": write_lines,
    "init_line": [x for x in grep if "torch.zeros(100" in x],
    "read_lines": [x for x in grep if "ca_protect_gate" in x or "getattr(appr" in x],
    "runtime_values_available": False,
    "verdict": "CA_GATE_IDENTITY" if (len(write_lines) == 1 and any("torch.zeros(100" in x for x in write_lines)) else "CA_WRITE_PATH_FOUND",
    "note": ("R342.1 DummyAppr used manually populated nonzero values for formula parity; "
             "that is not evidence of production population. No runtime class_ca_states snapshot exists."),
}

# ---------------------------------------------------------------- 4. score parity
class DummyAppr:
    def __init__(self, lebt_active=False, scope="full", normalize=True, ca=None, hybrid=0):
        self.device = torch.device("cpu")
        self.lebt_active = lebt_active
        self.lebt_scope = scope
        self.is_normalization = normalize
        self.classifier = "bayes"
        self.model = torch.nn.Identity()
        g = torch.Generator().manual_seed(31)
        self.means = torch.randn(4, 3, generator=g)
        A = torch.randn(3, 3, generator=g) / 3
        inv = torch.linalg.inv(A @ A.T + 0.5 * torch.eye(3))
        self.covs_inverted = inv.unsqueeze(0).repeat(4, 1, 1)
        self.class_ca_states = (ca.clone() if ca is not None else torch.zeros(4))
        self.task_offset = [0, 2, 4]
        self.classes_in_tasks = [2, 2, 2]
        self._lebt = None
        self._pgq_stage_eval_active = False
        os.environ["GLIA_ASG_PROT"] = "0.08"
        if hybrid:
            os.environ["GLIA_EVAL_HYBRID_EARLY_TASKS"] = str(hybrid)
            os.environ["GLIA_EVAL_HYBRID_WEIGHT"] = "0.4"
        else:
            os.environ.pop("GLIA_EVAL_HYBRID_EARLY_TASKS", None)
            os.environ.pop("GLIA_EVAL_HYBRID_WEIGHT", None)


def batch():
    g = torch.Generator().manual_seed(77)
    X = torch.randn(12, 3, generator=g)
    y = torch.tensor([0, 1] * 6, dtype=torch.long)
    return [(X, y)]


def truth_official(appr, X):
    means, invs = appr.means, appr.covs_inverted
    if appr.is_normalization:
        diff = (torch.nn.functional.normalize(X.unsqueeze(1), p=2, dim=-1)
                - torch.nn.functional.normalize(means.unsqueeze(0), p=2, dim=-1))
    else:
        diff = X.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return -(res.squeeze(2).squeeze(2))


def truth_lebt(appr, X):
    means, invs = appr.means, appr.covs_inverted
    diff = X.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ invs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    gate = ca_protect_gate(dist, appr.class_ca_states[:4], 0.08)
    scores = -(dist * gate)
    h = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
    if h > 0:
        n_early = int(appr.task_offset[min(h, len(appr.task_offset)) - 1])
        n_early = min(n_early, 4)
        if n_early > 0:
            fn = torch.nn.functional.normalize(X, p=2, dim=-1)
            mn = torch.nn.functional.normalize(means[:n_early], p=2, dim=-1)
            dn = fn.unsqueeze(1) - mn.unsqueeze(0)
            rn = dn.unsqueeze(2) @ invs.unsqueeze(0)
            rn = rn @ dn.unsqueeze(3)
            dnn = rn.squeeze(2).squeeze(2).clamp_min(0)
            w = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0"))
            scores[:, :n_early] = -((1.0 - w) * (dist * gate)[:, :n_early] + w * dnn)
    return scores


parity_rows = []
for norm in (True, False):
    for ca_nonzero in (False, True):
        for hybrid in (0, 3):
            ca = torch.tensor([0.9, 0.3, 0.6, 0.1]) if ca_nonzero else torch.zeros(4)
            for active, scope in ((False, "full"), (True, "train"), (True, "full"), (True, "readout")):
                appr = DummyAppr(lebt_active=active, scope=scope, normalize=norm, ca=ca, hybrid=hybrid)
                X, y = batch()[0]
                if (not active) or scope == "train":
                    helper = official_scores(X, appr.means, appr.covs_inverted, normalize=norm)
                    truth = truth_official(appr, X)
                    canon = OfficialAppr.eval(appr, 0, [(X, y)])[2]
                    kind = "official_normalized_mahalanobis"
                else:
                    h = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
                    helper = lebt_scores(X, appr.means, appr.covs_inverted, appr.class_ca_states, 0.08,
                                         h, float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0")),
                                         appr.task_offset)
                    truth = truth_lebt(appr, X)
                    canon = LEBTAppr._evaluate_raw_gate(appr, 0, [(X, y)])[2]
                    kind = "lebt_raw_ca_hybrid" if h else "lebt_raw_ca_gate"
                max_abs = float((helper - truth).abs().max())
                arg_same = bool(torch.equal(helper.argmax(1), truth.argmax(1)))
                canon_same = bool(abs(canon - float((helper.argmax(1) == y).float().mean())) < 1e-9)
                parity_rows.append({"normalize": norm, "ca_nonzero": ca_nonzero, "hybrid": hybrid,
                                    "lebt_active": active, "scope": scope, "readout_kind": kind,
                                    "max_abs_score_diff": max_abs, "argmax_matches_truth": arg_same,
                                    "accuracy_matches_canonical": canon_same,
                                    "all_seen_classes_in_order": bool(helper.shape[1] == len(appr.means))})
parity_ok = all(r["max_abs_score_diff"] <= 1e-6 and r["argmax_matches_truth"]
                and r["accuracy_matches_canonical"] and r["all_seen_classes_in_order"]
                for r in parity_rows)

result = {
    "purpose": "R345 Stage 0 offline feasibility",
    "identity": identity,
    "artifact_inventory": {"R344": r344_scan, "R340": r340_inventory},
    "ca_gate_audit": ca_audit,
    "score_parity": {"all_ok": parity_ok, "n_cases": len(parity_rows), "rows": parity_rows},
    "teacher_reliability": {"status": "NOT_EVALUATED_BLOCKED",
                            "reason": "R344 exact adapter/D-map/Gaussian/paired-feature snapshots absent; R340 historical bundles not substituted"},
    "gradient_feasibility": {"status": "NOT_EVALUATED_BLOCKED",
                             "reason": "same artifact gap; no optimizer step or synthetic substitute performed"},
    "verdict": "",
}
if not identity["head_ok"]:
    result["verdict"] = "BLOCKED_MISSING_ARTIFACTS"  # head mismatch is reported separately in report
elif not parity_ok:
    result["verdict"] = "FAIL_SCORE_PARITY"
elif r344_scan["state_like_count"] == 0 or not r340_inventory["class_ca_states_snapshot_found"] and r344_scan["state_like_count"] == 0:
    result["verdict"] = "BLOCKED_MISSING_ARTIFACTS"
else:
    result["verdict"] = "BLOCKED_MISSING_ARTIFACTS"

with open(os.path.join(OUT, "stage0_feasibility.json"), "w", encoding="utf-8") as fh:
    json.dump(result, fh, indent=1, sort_keys=True)
print(json.dumps({
    "head_ok": identity["head_ok"], "source_manifest": identity["source_manifest_sha256"],
    "R344_state_like_files": r344_scan["state_like_count"],
    "R340_complete_bundles": r340_inventory["n_complete_14file_bundles"],
    "ca_verdict": ca_audit["verdict"], "parity_ok": parity_ok,
    "parity_max_abs": max(r["max_abs_score_diff"] for r in parity_rows),
    "verdict": result["verdict"],
}, indent=1))
