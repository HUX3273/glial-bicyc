#!/usr/bin/env python3
"""R358 Stage B: compact per-task APG/LEBT tables from recovered raw diagnostics."""
import csv, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "research", "r358_forensics", "outputs")
d = json.load(open(os.path.join(OUT, "stageb_apg.json")))
apg_rows = []
lebt_rows = []
summary = {}
for name, r in sorted(d.items()):
    proto = "P0" if "_P0_" in name else "P3"
    stage = 30 if "30ep" in name else 10
    seed = int(name.split("_s")[-1])
    init = r["init"]
    start = int(init.get("start_task", 0))
    bpt = int(init.get("batches_per_task", 0))
    refresh = int(init.get("refresh_eff", init.get("refresh", 10)))
    te = r["task_end"]
    prev_step = 0; prev_rc = 0; prev_ref = 0
    routed_total = 0; refresh_total = 0; steps_total = 0; rc_total = 0
    active = []
    for x in te:
        t = int(x["task"])
        op_step = int(x.get("op_step", 0)); rc = int(x.get("route_calls", 0)); ref = int(x.get("op_refresh_count", 0))
        rpt = int(x.get("routed_per_task", 0)); rb = int(x.get("routed_batches", 0))
        gate = t >= start
        expected = bpt if gate else 0
        row = {"run": name, "protocol": proto, "stage_ep": stage, "seed": seed, "task_0based": t,
               "task_1based": t + 1, "apg_start_task_0based": start, "gate_open": gate,
               "applied_flag": x.get("applied"), "route_calls_cum": rc,
               "route_calls_delta": rc - prev_rc, "routed_batches_cum": rb,
               "routed_per_task": rpt, "routed_expected_per_task": expected,
               "op_step_end": op_step, "op_steps_delta": op_step - prev_step,
               "op_refresh_count_end": ref, "refreshes_delta": ref - prev_ref,
               "P_fro_norm": x.get("P_fro_norm"), "K_trace": x.get("K_trace")}
        apg_rows.append(row)
        routed_total = rb; refresh_total = ref; steps_total = op_step; rc_total = rc
        if rpt > 0:
            active.append(t)
        prev_step, prev_rc, prev_ref = op_step, rc, ref
    K = int(r["summary"].get("num_tasks", 0))
    summary[name] = {
        "protocol": proto, "stage_ep": stage, "seed": seed, "num_tasks": K,
        "commit": r["run_record"].get("commit"), "run_config_hash": r["run_record"].get("run_config_hash"),
        "apg_start_task_0based": start, "apg_first_active_task_0based": active[0] if active else None,
        "apg_last_active_task_0based": active[-1] if active else None,
        "apg_active_task_count": len(active), "routed_batches_total": routed_total,
        "derived_potential_routed_batches": len(active) * bpt,
        "route_calls_total": rc_total, "op_refresh_count_total": refresh_total,
        "op_step_total": steps_total, "batches_per_task_nominal": bpt,
        "refresh_every": refresh, "lebt_start_task": int(r["env"].get("GLIA_LEBT_START_TASK", -1)),
        "lebt_onset": r["env"].get("GLIA_LEBT_ONSET"), "lebt_onset_classes": r["env"].get("GLIA_LEBT_ONSET_CLASSES"),
        "apg_onset": r["env"].get("GLIA_APG_ONSET"), "apg_onset_classes": r["env"].get("GLIA_APG_ONSET_CLASSES"),
    }
    for x in r.get("lebt", []):
        lebt_rows.append({"run": name, "protocol": proto, "stage_ep": stage, "seed": seed,
                          "task_0based": x["task"], "task_1based": x["task"] + 1,
                          "lebt_active": bool(x.get("lebt_n_old")),
                          "lebt_n_old": x.get("lebt_n_old"), "P_A_trace": x.get("P_A_trace"),
                          "P_A_fro": x.get("P_A_fro"), "lebt_rank_k": x.get("lebt_rank_k"),
                          "lebt_old_snr_between_over_within": x.get("lebt_old_snr_between_over_within"),
                          "lebt_bridge_mean": x.get("lebt_bridge_mean"), "lebt_core_mean": x.get("lebt_core_mean"),
                          "lebt_energy_entropy": x.get("lebt_energy_entropy")})

def write_csv(path, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

write_csv(os.path.join(OUT, "apg_task_counters.csv"), apg_rows)
write_csv(os.path.join(OUT, "lebt_task_diag.csv"), lebt_rows)
json.dump(summary, open(os.path.join(OUT, "stageb_summary.json"), "w"), indent=1, sort_keys=True)
print(json.dumps(summary, indent=1, sort_keys=True))
