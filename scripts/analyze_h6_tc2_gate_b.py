#!/usr/bin/env python3
"""CPU-only offline integrity and descriptive analysis of H6-TC2 Gate B artifacts."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

EPS = 1e-12
OPS = ("lebt_P_A", "lebt_P_D", "lebt_U_old", "lebt_U_new",
       "lebt_M_A", "lebt_M_D", "apg_K", "apg_P")


def read_json(path):
    with path.open("r", encoding="utf-8") as f:
        obj = json.load(f)
    if not isinstance(obj, dict):
        raise ValueError("expected JSON object: %s" % path)
    return obj


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_manifest(run_dir):
    root = run_dir / "diag" / "h6_internal"
    manifest = read_json(root / "manifest.json")
    if manifest.get("schema") != "h6_tc2_instrumentation_v1":
        raise ValueError("unexpected schema: %s" % run_dir)
    seen = set()
    for item in manifest.get("artifacts", []):
        rel = item["path"]
        if rel in seen:
            raise ValueError("duplicate manifest path: %s" % rel)
        seen.add(rel)
        path = root / rel
        if not path.is_file():
            raise FileNotFoundError(path)
        if path.stat().st_size != int(item["bytes"]):
            raise ValueError("byte-size mismatch: %s" % path)
        if file_hash(path) != item["sha256"]:
            raise ValueError("SHA256 mismatch: %s" % path)
    if not seen:
        raise ValueError("empty artifact manifest: %s" % run_dir)
    return root, manifest


def load_npz(path):
    with np.load(str(path), allow_pickle=False) as z:
        out = {k: np.asarray(z[k]) for k in z.files}
    for key, value in out.items():
        if np.issubdtype(value.dtype, np.number) and not np.isfinite(value).all():
            raise ValueError("non-finite NPZ values: %s:%s" % (path, key))
    return out


def flag(obj, key):
    v = np.asarray(obj.get(key, 0))
    return bool(v.item()) if v.size == 1 else False


def avg(values):
    return float(np.mean(values)) if values else None


def rankdata(x):
    order = np.argsort(np.asarray(x), kind="mergesort")
    ranks = np.empty(len(order), dtype=float)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and x[order[j]] == x[order[i]]:
            j += 1
        ranks[order[i:j]] = (i + j - 1) / 2.0 + 1.0
        i = j
    return ranks


def corr(x, y):
    if len(x) < 3 or len(x) != len(y):
        return None
    a, b = np.asarray(x, float), np.asarray(y, float)
    if np.std(a) <= EPS or np.std(b) <= EPS:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def spearman(x, y):
    return corr(rankdata(x), rankdata(y)) if len(x) >= 3 else None


def write_rows(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def run_analysis(label, run_dir):
    root, manifest = verify_manifest(run_dir)
    meta = manifest.get("run", {})
    ntasks = int(meta.get("num_tasks") or len(manifest.get("tasks_completed", [])))
    if sorted(manifest.get("tasks_completed", [])) != list(range(ntasks)):
        raise ValueError("%s incomplete task list" % label)
    supports, readouts, gaussians, operators, adapters = [], [], [], [], []
    readout_map = {}
    for task in range(ntasks):
        s = read_json(root / "support" / ("task_%02d_class_conditional.json" % task))
        r = read_json(root / "readout" / ("task_%02d_per_class.json" % task))
        ident = read_json(root / "identity" / ("task_%02d_backbone_hashes.json" % task))
        for name, obj in (("support", s), ("readout", r)):
            if obj.get("audit_device") != "cpu" or obj.get("live_forward_used") is not False:
                raise ValueError("%s task %d %s not CPU shadow" % (label, task, name))
            if obj.get("missing_classes") or obj.get("extra_classes"):
                raise ValueError("%s task %d %s coverage mismatch" % (label, task, name))
            if obj.get("rng_restored") is False or obj.get("parameters_unchanged") is False or obj.get("buffers_unchanged") is False:
                raise ValueError("%s task %d %s isolation failure" % (label, task, name))
        if ident.get("chain_ok") is not True:
            raise ValueError("%s task %d backbone hash chain failed" % (label, task))
        for x in s.get("classes", []):
            supports.append(dict(run=label, task=task, lebt_active=s.get("lebt_active"),
                class_id=int(x["class_id"]), first_task=int(x["first_task"]),
                task_age=int(x["task_age"]), split=x.get("split"), count=int(x["count"]),
                raw_backbone_drift_mse=x.get("raw_backbone_drift_mse"),
                mapped_mse=x.get("mapped_mse"),
                normalized_mapped_mse=x.get("normalized_mapped_mse"),
                mean_cosine_similarity=x.get("mean_cosine_similarity")))
        for x in r.get("classes", []):
            row = dict(run=label, task=task, class_id=int(x["class_id"]),
                first_task=int(x["first_task"]), task_age=int(x["task_age"]),
                count=int(x["count"]), accuracy=float(x["accuracy"]),
                correct=int(x["correct"]), classes_in_readout=int(x["classes_in_readout"]))
            readouts.append(row)
            readout_map[(row["class_id"], task)] = row

        g = load_npz(root / "state" / ("task_%02d_gaussian_prepost.npz" % task))
        old_n = int(g.get("pre_means", np.empty((0,))).shape[0])
        if old_n and flag(g, "transport_applied"):
            for cid in range(old_n):
                pm, qm = g["pre_means"][cid], g["post_means"][cid]
                pc, qc = g["pre_covs"][cid], g["post_covs"][cid]
                pr, qr = g["pre_covs_raw"][cid], g["post_covs_raw"][cid]
                md = float(np.linalg.norm(qm - pm))
                gaussians.append(dict(run=label, task=task, class_id=cid,
                    mean_delta_l2=md,
                    mean_delta_over_pre_std=md / max(float(np.sqrt(np.mean(np.diag(pc)))), EPS),
                    cov_delta_fro=float(np.linalg.norm(qc-pc, ord="fro")),
                    cov_relative_delta_fro=float(np.linalg.norm(qc-pc, ord="fro") / max(float(np.linalg.norm(pc, ord="fro")), EPS)),
                    cov_raw_delta_fro=float(np.linalg.norm(qr-pr, ord="fro")),
                    cov_raw_relative_delta_fro=float(np.linalg.norm(qr-pr, ord="fro") / max(float(np.linalg.norm(pr, ord="fro")), EPS))))

        a = load_npz(root / "state" / ("task_%02d_adapters.npz" % task))
        jk = sorted(k for k in a if k.startswith("a_joint__"))
        tk = sorted(k for k in a if k.startswith("a_transport__"))
        ad = dict(run=label, task=task, available=bool(jk and tk),
                  relative_parameter_delta=None, parameter_cosine=None)
        if jk and tk:
            if len(jk) != len(tk):
                raise ValueError("adapter parameter count mismatch")
            jv, tv = [], []
            for x, y in zip(jk, tk):
                if x.replace("a_joint__", "") != y.replace("a_transport__", "") or a[x].shape != a[y].shape:
                    raise ValueError("adapter tensor identity mismatch")
                jv.append(a[x].astype(float).ravel()); tv.append(a[y].astype(float).ravel())
            j, t = np.concatenate(jv), np.concatenate(tv)
            ad["relative_parameter_delta"] = float(np.linalg.norm(t-j) / max(np.linalg.norm(j), EPS))
            ad["parameter_cosine"] = float(np.dot(j,t) / max(np.linalg.norm(j)*np.linalg.norm(t), EPS))
        adapters.append(ad)

        o = load_npz(root / "state" / ("task_%02d_operators_start_end.npz" % task))
        op = dict(run=label, task=task, lebt_active=flag(o, "start_lebt_active"),
                  apg_available=flag(o, "start_apg_P_available"),
                  apg_applied_first_batch=flag(o, "start_apg_P_applied_first_batch"))
        for name in OPS:
            key = "start_" + name
            present = flag(o, key + "_matrix_available")
            op[name + "_available"] = present
            op[name + "_relative_fro_delta"] = None
            op[name + "_rank_start"] = None
            op[name + "_rank_end"] = None
            if present and flag(o, "end_" + name + "_matrix_available"):
                x, y = o[key].astype(float), o["end_" + name].astype(float)
                op[name + "_relative_fro_delta"] = float(np.linalg.norm(y-x) / max(np.linalg.norm(x), EPS))
                if x.ndim == 2:
                    op[name + "_rank_start"] = int(np.linalg.matrix_rank(x))
                    op[name + "_rank_end"] = int(np.linalg.matrix_rank(y))
        operators.append(op)

    # Current-vs-historical support gap per boundary; class-macro means.
    task_gaps = []
    for task in range(ntasks):
        rows = [x for x in supports if x["task"] == task and x["mapped_mse"] is not None]
        cur = [x["mapped_mse"] for x in rows if x["split"] == "current"]
        old = [x["mapped_mse"] for x in rows if x["split"] == "historical"]
        cur_n = [x["normalized_mapped_mse"] for x in rows if x["split"] == "current"]
        old_n = [x["normalized_mapped_mse"] for x in rows if x["split"] == "historical"]
        task_gaps.append(dict(run=label, task=task, n_current=len(cur), n_historical=len(old),
            current_mapped_mse_macro=avg(cur), historical_mapped_mse_macro=avg(old),
            historical_minus_current_mapped_mse=(avg(old)-avg(cur) if cur and old else None),
            current_normalized_mapped_mse_macro=avg(cur_n),
            historical_normalized_mapped_mse_macro=avg(old_n),
            historical_minus_current_normalized_mapped_mse=(avg(old_n)-avg(cur_n) if cur_n and old_n else None)))

    # For each class, ask whether its task-t mapping residual predicts its t->t+1 readout change.
    xs_map, xs_raw, ys = [], [], []
    trajectories = []
    for x in readouts:
        base = readout_map.get((x["class_id"], x["first_task"]))
        trajectories.append(dict(run=label, class_id=x["class_id"], task=x["task"],
            first_task=x["first_task"], task_age=x["task_age"], accuracy=x["accuracy"],
            accuracy_at_introduction=(base["accuracy"] if base else None),
            delta_from_introduction=(x["accuracy"]-base["accuracy"] if base else None)))
        nxt = readout_map.get((x["class_id"], x["task"]+1))
        sup = next((z for z in supports if z["class_id"] == x["class_id"] and z["task"] == x["task"]), None)
        if nxt and sup and sup["mapped_mse"] is not None:
            xs_map.append(float(sup["mapped_mse"]))
            xs_raw.append(float(sup["raw_backbone_drift_mse"]))
            ys.append(float(nxt["accuracy"]-x["accuracy"]))
    assoc = dict(n_transitions=len(ys),
        spearman_mapped_mse_vs_next_readout_delta=spearman(xs_map, ys),
        spearman_raw_drift_vs_next_readout_delta=spearman(xs_raw, ys),
        note="descriptive only; repeated class-boundary observations are dependent")
    return dict(label=label, run_dir=str(run_dir), meta=meta, supports=supports,
        readouts=readouts, gaussians=gaussians, operators=operators, adapters=adapters,
        task_gaps=task_gaps, trajectories=trajectories, association=assoc)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", action="append", required=True, help="LABEL=/absolute/run_dir; exactly three")
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    specs = [x.split("=", 1) for x in a.run if "=" in x]
    if len(specs) != 3 or len({x[0] for x in specs}) != 3:
        p.error("provide exactly three unique LABEL=PATH runs")
    out = a.out.expanduser().resolve()
    results = []
    for label, raw in specs:
        run_dir = Path(raw).expanduser().resolve()
        if out == run_dir or run_dir in out.parents:
            p.error("output directory must be outside each input run")
        results.append(run_analysis(label, run_dir))
    out.mkdir(parents=True, exist_ok=True)
    all_rows = [
        ("support_class.csv", [x for r in results for x in r["supports"]],
         ("run","task","class_id","first_task","task_age","split","count","lebt_active","raw_backbone_drift_mse","mapped_mse","normalized_mapped_mse","mean_cosine_similarity")),
        ("support_task_comparison.csv", [x for r in results for x in r["task_gaps"]],
         ("run","task","n_current","n_historical","current_mapped_mse_macro","historical_mapped_mse_macro","historical_minus_current_mapped_mse","current_normalized_mapped_mse_macro","historical_normalized_mapped_mse_macro","historical_minus_current_normalized_mapped_mse")),
        ("readout_class.csv", [x for r in results for x in r["readouts"]],
         ("run","task","class_id","first_task","task_age","count","correct","accuracy","classes_in_readout")),
        ("readout_trajectory.csv", [x for r in results for x in r["trajectories"]],
         ("run","class_id","task","first_task","task_age","accuracy","accuracy_at_introduction","delta_from_introduction")),
        ("gaussian_transport.csv", [x for r in results for x in r["gaussians"]],
         ("run","task","class_id","mean_delta_l2","mean_delta_over_pre_std","cov_delta_fro","cov_relative_delta_fro","cov_raw_delta_fro","cov_raw_relative_delta_fro")),
        ("operator_dynamics.csv", [x for r in results for x in r["operators"]],
         ("run","task","lebt_active","apg_available","apg_applied_first_batch", *[n+s for n in OPS for s in ("_available","_relative_fro_delta","_rank_start","_rank_end")])),
        ("adapter_dynamics.csv", [x for r in results for x in r["adapters"]],
         ("run","task","available","relative_parameter_delta","parameter_cosine")),
    ]
    for name, rows, fields in all_rows:
        write_rows(out/name, rows, fields)
    summary = dict(schema="h6_tc2_gate_b_offline_analysis_v1",
        runs=[dict(label=r["label"], run_dir=r["run_dir"], run_identity=r["meta"],
            association=r["association"],
            median_support_gap=float(np.median([x["historical_minus_current_mapped_mse"] for x in r["task_gaps"] if x["historical_minus_current_mapped_mse"] is not None]))
                if any(x["historical_minus_current_mapped_mse"] is not None for x in r["task_gaps"]) else None)
            for r in results],
        caveats=["one seed per protocol; classes/tasks are not independent seeds",
            "30ep only; do not infer 200ep", "mapped feature MSE is not Gaussian transport error",
            "associations are descriptive, not causal"])
    (out/"analysis_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print("PASS: verified and analyzed three Gate B runs; output=%s" % out)


if __name__ == "__main__":
    main()
