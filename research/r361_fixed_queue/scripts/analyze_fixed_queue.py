#!/usr/bin/env python3
"""R361: fixed-task-column H6-B0 trajectories and fixed-old-set transition deltas.

Offline only. Uses R344 QMC-GC H6-base and R330 B0-H6WEIGHT canonical matrices
embedded in research/r344_stage2/outputs/analysis/canonical_cells_full.json.
"""
import csv, json, os
import numpy as np

ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT=os.path.join(ROOT,"research","r361_fixed_queue","outputs")
SRC=os.path.join(ROOT,"research","r344_stage2","outputs","analysis","canonical_cells_full.json")
cells=json.load(open(SRC,encoding="utf-8"))
M={(c["role"],c["protocol"],c["seed"]):np.array(c["matrix"],dtype=float)
   for c in cells if "matrix" in c}

def write_csv(name,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT,name),"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)

traj=[]; trans=[]; task6=[]; task9=[]; matched=[]; other=[]
for proto,nc in (("P0",10),("P3",5)):
    K=10 if proto=="P0" else 20
    for s in (0,1,2):
        d=M[("candidate",proto,s)]-M[("baseline",proto,s)]
        # per-task-column trajectory from acquisition stage j to final
        for j in range(K):
            prev=None
            for stage in range(j,K):
                val=float(d[stage,j])
                inc=val-prev if prev is not None else None
                traj.append({"protocol":proto,"seed":s,"task_1based":j+1,"task_0based":j,
                             "stage_0based":stage,"stage_1based":stage+1,
                             "delta_pp":round(val,4),
                             "increment_pp":round(inc,4) if inc is not None else None,
                             "stage_since_acquisition":stage-j,
                             "old_classes_at_stage":nc*stage,
                             "is_acquisition":stage==j,"is_final":stage==K-1})
                prev=val
        # fixed-old-set transition deltas
        for t in range(1,K):
            old_vals=[float(d[t,j]-d[t-1,j]) for j in range(t)]
            delta_old=float(np.mean(old_vals))
            new_acq=float(d[t,t])
            rec={"protocol":proto,"seed":s,"transition_task_1based":t+1,"task_0based":t,
                 "old_task_count":t,"old_classes_before":nc*t,
                 "delta_old_fixed_set_pp":round(delta_old,4),
                 "new_acquisition_delta_pp":round(new_acq,4),
                 "old_per_task_changes_pp":[round(v,3) for v in old_vals],
                 "lebt_first_active":t==5,"apg_first_active":t==6}
            trans.append(rec)
            if proto=="P0" and t==5: task6.append(rec)
            if proto=="P0" and t==8: task9.append(rec)
            if proto=="P0" and t not in (5,8): other.append(rec)
# matched old-class count: P0 task t vs P3 task 2*t (old classes nc*t = 10*t)
for t in range(1,10):
    a=[r for r in trans if r["protocol"]=="P0" and r["task_0based"]==t]
    b=[r for r in trans if r["protocol"]=="P3" and r["task_0based"]==2*t]
    matched.append({"old_classes":10*t,"P0_task_1based":t+1,"P3_task_1based":2*t+1,
                    "P0_delta_old_mean":float(np.mean([r["delta_old_fixed_set_pp"] for r in a])),
                    "P3_delta_old_mean":float(np.mean([r["delta_old_fixed_set_pp"] for r in b])),
                    "P0_delta_old_seeds":[r["delta_old_fixed_set_pp"] for r in a],
                    "P3_delta_old_seeds":[r["delta_old_fixed_set_pp"] for r in b],
                    "P0_new_acq_mean":float(np.mean([r["new_acquisition_delta_pp"] for r in a])),
                    "P3_new_acq_mean":float(np.mean([r["new_acquisition_delta_pp"] for r in b])),
                    "P0_new_acq_seeds":[r["new_acquisition_delta_pp"] for r in a],
                    "P3_new_acq_seeds":[r["new_acquisition_delta_pp"] for r in b]})

write_csv("task_column_trajectories.csv",traj)
write_csv("fixed_old_set_transitions.csv",trans)
write_csv("p0_task6_retention.csv",task6)
write_csv("p0_task9_acquisition.csv",task9)
write_csv("p0_other_transitions.csv",other)
write_csv("p0_p3_matched_old_class_count.csv",matched)
json.dump({"n_trajectory_rows":len(traj),"n_transition_rows":len(trans),
           "source":"research/r344_stage2/outputs/analysis/canonical_cells_full.json",
           "definition_delta_old":"mean over j<t of (H6-B0)[t,j]-(H6-B0)[t-1,j]",
           "definition_new_acq":"(H6-B0)[t,t] at acquisition stage only"},
          open(os.path.join(OUT,"analysis_manifest.json"),"w"),indent=1)

print("=== corrected onset (fixed old set) ===")
for proto in ("P0","P3"):
    for t in (5,6):
        rr=[r for r in trans if r["protocol"]==proto and r["task_0based"]==t]
        print(proto,"task",t+1,"delta_old",[r["delta_old_fixed_set_pp"] for r in rr],
              "new_acq",[r["new_acquisition_delta_pp"] for r in rr])
print("=== P0 task6 column trajectory (per seed) ===")
for s in (0,1,2):
    rr=[r for r in traj if r["protocol"]=="P0" and r["seed"]==s and r["task_1based"]==6]
    print(" seed",s,[r["delta_pp"] for r in rr])
print("=== P0 task9 acquisition ===")
for r in task9: print(" seed",r["seed"],"new_acq",r["new_acquisition_delta_pp"])
