#!/usr/bin/env python3
"""R352 telemetry comparison: NORM vs RAW old-query accuracy & takeover by boundary."""
import glob, json, os
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r352_runs")


def load_eval(root_pat):
    d = glob.glob(root_pat)
    if not d:
        return []
    rows = [json.loads(x) for x in open(d[0]) if x.strip()]
    return rows


def main():
    rows = []
    for proto in ("P0", "P3"):
        for role, pat in (
            ("RAW", f"{BASE}/runs/R351_QMC_OFF_s0/H6-RESET_s0_*_R351_QMC_OFF_{proto}_s0/diag/pgq_eval_s0.jsonl"),
            ("NORM", f"{BASE}/runs/R352_NORM_s0/H6-RESET_s0_*_R352_NORM_{proto}_s0/diag/pgq_eval_s0.jsonl"),
        ):
            for r in load_eval(pat):
                if r.get("old_query_all_proto_acc") is None:
                    continue
                c = r.get("old_vs_new_confusion") or {}
                tot = c.get("true_old_pred_new", 0) + c.get("true_old_pred_old", 0)
                rows.append({
                    "protocol": proto, "role": role, "stage": r["stage"], "eval_task": r["eval_task"],
                    "n_old_stage": r["n_old_stage"], "n_seen": r["n_seen"],
                    "readout_kind": r.get("readout_kind"),
                    "old_query_all_proto_acc": r.get("old_query_all_proto_acc"),
                    "old_query_old_proto_acc": r.get("old_query_old_proto_acc"),
                    "new_query_all_proto_acc": r.get("new_query_all_proto_acc"),
                    "all_seen_acc": r.get("all_seen_acc"),
                    "true_old_pred_new": c.get("true_old_pred_new", 0),
                    "true_old_pred_old": c.get("true_old_pred_old", 0),
                    "old_to_new_takeover": (c.get("true_old_pred_new", 0) / tot) if tot else None,
                    "old_total": tot,
                })
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "telemetry_compare.csv"), index=False)
    # terminal stage per protocol/role
    print("=== terminal stage (last eval_task) ===")
    for proto in ("P0", "P3"):
        for role in ("RAW", "NORM"):
            s = df[(df.protocol == proto) & (df.role == role)]
            if s.empty:
                print(proto, role, "MISSING"); continue
            t = s[s.eval_task == s.eval_task.max()]
            print(proto, role, "readout", t.readout_kind.iloc[0],
                  "old_all", round(t.old_query_all_proto_acc.mean(), 4),
                  "old_only", round(t.old_query_old_proto_acc.mean(), 4),
                  "new", round(t.new_query_all_proto_acc.mean(), 4),
                  "takeover", round(t.old_to_new_takeover.mean(), 4),
                  "old_total", int(t.old_total.sum()))
    print("=== mean across all post-onset eval stages ===")
    g = df[df.n_old_stage > 0].groupby(["protocol", "role"]).agg(
        old_all=("old_query_all_proto_acc", "mean"),
        old_only=("old_query_old_proto_acc", "mean"),
        new_acc=("new_query_all_proto_acc", "mean"),
        takeover=("old_to_new_takeover", "mean")).round(4)
    print(g.to_string())
    print("wrote", os.path.join(OUT, "telemetry_compare.csv"))


if __name__ == "__main__":
    main()
