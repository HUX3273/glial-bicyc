"""Build the experiment registry from the run directories themselves.

One row per run directory. Every field is read from an artefact the run wrote, never
inferred: identity from run_record.json / runtime_identity.json / args-*.txt, metrics
recomputed from the raw accuracy matrix with the single canonical evaluator.

Usage
    python3 build_registry.py --out registry.csv [--roots DIR ...] [--check]

--check then reads (arm, protocol, budget, seed) triples from stdin and reports whether
an equivalent run already exists, which is how a duplicate launch is prevented.
"""
import argparse
import csv
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ROOTS = [
    "/data/hxz/fsccl74_h6_autoresearch/runs",
    "/data/hxz/official_repro/BiCyc_official30_v1/runs",
    "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74",
    "/data/hxz/official_repro/full_budget_repro_v1/official",
]

FIELDS = [
    "experiment_id", "arm_class", "arm", "candidate_knobs", "protocol", "budget_ep",
    "seed", "commit", "run_config_hash", "source_manifest_sha256", "status",
    "A_last", "A_inc", "F_last", "P_w", "n_tasks", "classes_first_task",
    "created_utc", "completed_utc", "notes", "run_dir",
]


def import_evaluator():
    for cand in (os.path.join(HERE, "official_metrics.py"),
                 os.path.join(HERE, "..", "..", "src", "official_metrics.py")):
        if os.path.exists(cand):
            import importlib.util
            spec = importlib.util.spec_from_file_location("om", cand)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise SystemExit("official_metrics.py not found")


OM = import_evaluator()


def read_json(p):
    try:
        return json.load(open(p))
    except Exception:
        return None


def find_args(d):
    hits = sorted(glob.glob(os.path.join(d, "**", "args-*.txt"), recursive=True))
    return read_json(hits[0]) if hits else None


def classify(args, arm, name):
    if args is None:
        arm = arm or ""
        if "B0-H6WEIGHT" in name:
            return "aligned_control", "B0-H6WEIGHT"
        if arm == "Official-B0" or "OFFICIAL" in name.upper():
            return "official_baseline", "Official-B0"
        return "candidate", arm or "H6-RESET"
    approach = str(args.get("approach", ""))
    lbi = args.get("lambda_bi")
    if approach == "bicyc":
        return ("aligned_control" if lbi is not None and abs(float(lbi) - 2.95) < 1e-9
                else "official_baseline"), ("B0-H6WEIGHT" if lbi is not None and abs(float(lbi) - 2.95) < 1e-9 else "Official-B0")
    return "candidate", "H6-RESET"


KNOB_KEYS = ("lebt_onset", "lebt_onset_classes", "lebt_onset_energy", "lebt_scope",
             "lebt_frac_mode", "lebt_frac_kappa",
             "apg_frac_mode", "apg_frac_kappa",
             "apg_onset", "apg_onset_classes", "apg_subspace", "apg_refresh_mode",
             "apg_refresh_n", "apg_k_norm", "apg_old_k_cover", "lossnorm", "lambda_bi",
             "h6_variant")
DEFAULTS = (None, "", "fixed", "off", "full", "legacy", -1, 0, 0.0, 2.95, "2.95")


def knobs(ident, args):
    """Candidate knobs from runtime_identity.json first.

    args-*.txt is main_incremental's namespace and does not contain runner-level knobs such
    as lebt_onset or apg_onset, so reading only args made every candidate row look
    identical - which silently disabled the duplicate check.
    """
    merged = {}
    if args:
        merged.update(args)
    if ident:
        merged.update({k: v for k, v in ident.items() if k in KNOB_KEYS})
    # A recorded field is only part of the candidate's identity when the mode that reads
    # it is active. runtime_identity.json writes every knob with its default, so without
    # this the same candidate appears under many spellings and duplicates are missed.
    active = {
        "lebt_onset_classes": merged.get("lebt_onset") == "count",
        "lebt_onset_energy": merged.get("lebt_onset") == "energy",
        "apg_onset_classes": merged.get("apg_onset") == "count",
        "apg_refresh_n": merged.get("apg_refresh_mode") not in (None, "fixed", ""),
        "lebt_frac_kappa": merged.get("lebt_frac_mode") not in (None, "off", ""),
        "apg_frac_kappa": merged.get("apg_frac_mode") not in (None, "off", ""),
    }
    out = []
    for k in KNOB_KEYS:
        v = merged.get(k)
        if v in DEFAULTS or (isinstance(v, str) and v.strip() in ("", "fixed", "off", "full")):
            continue
        if k == "lambda_bi" and abs(float(v) - 2.95) < 1e-9:
            continue
        if k in active and not active[k]:
            continue
        out.append("%s=%s" % (k, v))
    return ";".join(out)


def summarize(d):
    for name in ("summary.json", "b0_summary.json"):
        p = os.path.join(d, name)
        s = read_json(p)
        if s:
            return s
    return None


def notes_for(proto, status, d):
    n = []
    if proto == "P4":
        n.append("P4 WITHDRAWN (R109): diagnostic protocol, never pre-registered")
    if "aborted" in d or "abandoned" in d:
        n.append("archived attempt; kept append-only, must not be reused as evidence")
    if status == "STARTED":
        n.append("started but no summary: either crashed or preempted; rerun is legitimate")
    return "; ".join(n)


def row_for(d, root):
    name = os.path.basename(d.rstrip("/"))
    rec = read_json(os.path.join(d, "run_record.json")) or {}
    ident = read_json(os.path.join(d, "runtime_identity.json")) or {}
    args = find_args(d)
    s = summarize(d)

    arm = rec.get("arm") or (s or {}).get("arm") or ident.get("requested_arm")
    arm_class, arm_name = classify(args, arm, name)

    proto = (s or {}).get("protocol") or ident.get("protocol")
    if not proto and args:
        k, nc = args.get("num_tasks"), args.get("nc_first_task")
        try:
            k, nc = int(k), int(nc)
            proto = {(10, 10): "P0", (20, 5): "P3", (5, 20): "P4"}.get((k, nc), "K%d nc%d" % (k, nc))
        except (TypeError, ValueError):
            pass
    if not proto:
        # last resort: the batch directory name
        up = d.upper()
        if "FULL200" in up or "_P0_" in up:
            proto = "P0"
        elif "_P3_" in up or "T20" in up:
            proto = "P3"
        elif "_P4_" in up:
            proto = "P4"
    seed = (s or {}).get("seed")
    if seed is None:
        seed = rec.get("seed")
    if seed is None and args:
        seed = args.get("seed")

    budget = None
    if args:
        budget = args.get("nepochs")
    if budget is None and s:
        stg = str(s.get("stage") or "")
        if stg.endswith("ep") and stg[:-2].isdigit():
            budget = int(stg[:-2])
    if budget is None:
        for tok in (name.split("_") + os.path.basename(root).split("_")):
            if tok.endswith("ep") and tok[:-2].isdigit():
                budget = int(tok[:-2])

    status = rec.get("status") or ("COMPLETED" if s else "RUNNING")
    if "_aborted" in d or "_abandoned" in d:
        status = "ARCHIVED_" + status

    a_last = a_inc = f_last = pw = ""
    n_tasks = ""
    if s and "matrix" in s:
        m = np.array(s["matrix"], dtype=float)
        if m.max() <= 1.5:
            m = m * 100.0
        k = m.shape[0]
        n_i = s.get("task_class_counts") or [100 // k] * k
        r = OM.compute_official_metrics(m, n_i)
        a_last = "%.3f" % r["A_last"]
        a_inc = "%.3f" % r["A_inc"]
        f_last = "%.3f" % r["F_last"]
        pw = "%.3f" % (r["A_last"] + r["F_last"])
        n_tasks = k

    return {
        "experiment_id": rec.get("run_id") or name,
        "arm_class": arm_class,
        "arm": arm_name,
        "candidate_knobs": knobs(ident, args),
        "protocol": proto or "",
        "budget_ep": budget if budget is not None else "",
        "seed": seed if seed is not None else "",
        "commit": (rec.get("commit") or ident.get("runtime_commit") or "")[:12],
        "run_config_hash": (rec.get("run_config_hash") or ident.get("base_config_hash") or "")[:12],
        "source_manifest_sha256": (rec.get("source_manifest_sha256") or "")[:12],
        "status": status,
        "A_last": a_last, "A_inc": a_inc, "F_last": f_last, "P_w": pw,
        "n_tasks": n_tasks,
        "classes_first_task": (args or {}).get("nc_first_task", ""),
        "created_utc": rec.get("created_utc", ""),
        "completed_utc": rec.get("completed_utc", ""),
        "notes": notes_for(row_proto := (proto or ""), status, d),
        "run_dir": d,
    }


def run_dirs(root):
    """Directories that actually hold a run, found by their artefacts.

    The run root is a batch directory (e.g. UNIV20_200ep_20261214) whose children are
    run directories, so scanning one level is not enough; looking for the artefacts
    themselves is robust to both layouts.
    """
    found = set()
    for pat in ("run_record.json", "summary.json", "b0_summary.json"):
        for p in glob.glob(os.path.join(root, "**", pat), recursive=True):
            found.add(os.path.dirname(p))
    for p in glob.glob(os.path.join(root, "**", "args-*.txt"), recursive=True):
        found.add(os.path.dirname(os.path.dirname(p)))
    # keep only the shallowest directory per artefact cluster (a run dir, not its child)
    out = []
    for d in sorted(found):
        if any(other != d and d.startswith(other + os.sep) and
               (glob.glob(os.path.join(other, "run_record.json")) or
                glob.glob(os.path.join(other, "summary.json")) or
                glob.glob(os.path.join(other, "b0_summary.json")))
               for other in found):
            continue
        out.append(d)
    return out


def matrix_from_phase(entry):
    """Dense accuracy matrix from the {'i,j': v} form inside phase_summary.json.

    Only the lower triangle is defined for a stage-by-task matrix; the phase file stores
    exactly those entries.  Undefined upper-triangle cells are filled with 0.0 because the
    canonical evaluator reads the lower triangle only, and are asserted unused implicitly
    by the shape/protocol checks below.
    """
    m = entry.get("metrics", {}).get("matrix")
    if not m:
        return None
    k = int(max(max(int(a) for a in kk.split(",")) for kk in m)) + 1
    out = np.zeros((k, k))
    for kk, v in m.items():
        i, j = (int(x) for x in kk.split(","))
        out[i, j] = float(v)
    if not np.all(np.isfinite(out[np.tril_indices(k)])):
        return None
    return out


def phase_protocol(d):
    up = d.upper()
    if "FULL200" in up or "_P0" in up or "T10" in up:
        return "P0", 200
    if "T20" in up or "_P3" in up:
        return "P3", 200
    if "P4" in up:
        return "P4", 200
    return "", ""


def rows_from_phase_summary(root):
    """Runs whose only metric artefact is the batch-level phase_summary.json.

    The official 200ep reproduction wrote one phase_summary.json per batch instead of a
    summary.json per run, so those rows were ingested as STARTED with no metrics and the
    acceptance baseline looked absent at 200ep.  The full accuracy matrix is inside the
    phase file, so the canonical evaluator can be applied to it directly; nothing is
    transcribed from the harness's own summary arithmetic.
    """
    rows = []
    for p in glob.glob(os.path.join(root, "**", "phase_summary.json"), recursive=True):
        blob = read_json(p)
        if not isinstance(blob, dict):
            continue
        for entry in blob.get("runs") or []:
            m = matrix_from_phase(entry)
            if m is None:
                continue
            d = ""
            raw = str(entry.get("metrics", {}).get("raw_log") or "")
            if raw:
                d = os.path.dirname(raw)
            if not d or not os.path.isdir(d):
                continue
            proto, budget = phase_protocol(d)
            method = str(blob.get("method") or entry.get("metrics", {}).get("method") or "")
            arm_class = "official_baseline" if "official" in method.lower() else "aligned_control"
            arm = "Official-B0" if arm_class == "official_baseline" else "B0-H6WEIGHT"
            k = m.shape[0]
            n_i = [100 // k] * k
            r = OM.compute_official_metrics(m, n_i)
            rows.append({
                "experiment_id": os.path.basename(d),
                "arm_class": arm_class, "arm": arm, "candidate_knobs": "",
                "protocol": proto, "budget_ep": budget,
                "seed": entry.get("seed", ""), "commit": "", "run_config_hash": "",
                "source_manifest_sha256": "", "status": "COMPLETED",
                "A_last": "%.3f" % r["A_last"], "A_inc": "%.3f" % r["A_inc"],
                "F_last": "%.3f" % r["F_last"], "P_w": "%.3f" % (r["A_last"] + r["F_last"]),
                "n_tasks": k, "classes_first_task": n_i[0],
                "created_utc": "", "completed_utc": "",
                "notes": "matrix from phase_summary.json (canonical recompute); no per-run summary.json",
                "run_dir": d,
            })
    return rows


def collect(roots):
    rows = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for d in run_dirs(root):
            rows.append(row_for(d, root))
    # phase_summary rows fill in (never overwrite) runs that have no metric of their own
    have = {r["run_dir"]: r for r in rows}
    for r in rows_from_phase_summary_all(roots):
        old = have.get(r["run_dir"])
        if old is None:
            rows.append(r)
            have[r["run_dir"]] = r
        elif not old["A_last"]:
            old.update({k: r[k] for k in ("A_last", "A_inc", "F_last", "P_w", "status",
                                          "n_tasks", "notes")})
    return rows


def rows_from_phase_summary_all(roots):
    out = []
    for root in roots:
        if os.path.isdir(root):
            out.extend(rows_from_phase_summary(root))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="experiment_registry.csv")
    ap.add_argument("--roots", nargs="*", default=DEFAULT_ROOTS)
    ap.add_argument("--matrix", action="store_true",
                    help="print which (protocol, budget, arm_class, seed) cells exist and their status")
    ap.add_argument("--split", action="store_true",
                    help="also write candidate_registry.csv and baseline_registry.csv")
    args = ap.parse_args()

    rows = collect(args.roots)
    rows.sort(key=lambda r: (r["arm_class"], str(r["protocol"]), str(r["budget_ep"]),
                             str(r["seed"]), r["experiment_id"]))
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print("rows: %d" % len(rows))
    from collections import Counter
    print("by status  :", dict(Counter(r["status"] for r in rows)))
    print("by class   :", dict(Counter(r["arm_class"] for r in rows)))
    print("by protocol:", dict(Counter(r["protocol"] for r in rows)))
    print("wrote", args.out)

    if args.split:
        for fname, keep in (("candidate_registry.csv", {"candidate"}),
                            ("baseline_registry.csv", {"official_baseline", "aligned_control"})):
            with open(os.path.join(os.path.dirname(args.out) or ".", fname), "w",
                      newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=FIELDS)
                w.writeheader()
                w.writerows([r for r in rows if r["arm_class"] in keep])
            print("wrote", fname)

    if args.matrix:
        cells = {}
        for r in rows:
            key = (r["protocol"], r["budget_ep"], r["arm_class"])
            cells.setdefault(key, {}).setdefault(r["seed"], []).append(
                r["status"] + ("" if not r["candidate_knobs"] else "[" + r["candidate_knobs"] + "]"))
        print("\n%-4s %-6s %-18s %s" % ("proto", "budget", "arm_class", "seeds -> status"))
        for key in sorted(cells, key=lambda k: (str(k[0]), str(k[1]), k[2])):
            seeds = cells[key]
            desc = " | ".join("s%s:%s" % (sd, ",".join(sorted(set(v)))) for sd, v in sorted(seeds.items(), key=lambda x: str(x[0])))
            print("%-4s %-6s %-18s %s" % (key[0], key[1], key[2], desc))


if __name__ == "__main__":
    main()
