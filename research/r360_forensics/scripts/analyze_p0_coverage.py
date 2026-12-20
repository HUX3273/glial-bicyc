#!/usr/bin/env python3
"""R360 Stage C/D: P0 task coverage and LEBT/APG transition DiD from R344/R330 matrices."""
import csv, json, os
import numpy as np
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT=os.path.join(ROOT,"research","r360_forensics","outputs")
R344=os.path.join(ROOT,"research","r344_stage2","outputs","analysis","canonical_cells_full.json")
cells=json.load(open(R344,encoding="utf-8"))
M={(c["role"],c["protocol"],c["seed"]):np.array(c["matrix"],dtype=float)
   for c in cells if "matrix" in c}

def write_csv(name,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT,name),"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)

def metrics(mat,nc):
    K=mat.shape[0]; n=np.full(K,nc)
    stage=[float(np.dot(n[:j+1],mat[j,:j+1])/n[:j+1].sum()) for j in range(K)]
    fin=mat[-1]
    tf=[max(0.0,float(np.max(mat[i:,i]))-float(fin[i])) for i in range(K)]
    return {"A_last":float(np.dot(n,fin)/n.sum()),"A_inc":float(np.mean(stage)),
            "F_last":float(np.dot(n,tf)/n.sum())}

term=[]; stage=[]; did=[]; agg=[]
for proto,nc in (("P0",10),("P3",5)):
    K=10 if proto=="P0" else 20
    for s in (0,1,2):
        h=M[("candidate",proto,s)]; b=M[("baseline",proto,s)]; d=h-b
        am=metrics(h,nc); bm=metrics(b,nc)
        agg.append({"protocol":proto,"seed":s,"H6_A_last":am["A_last"],"B0_A_last":bm["A_last"],
                    "A_last_delta":am["A_last"]-bm["A_last"],"H6_A_inc":am["A_inc"],"B0_A_inc":bm["A_inc"],
                    "A_inc_delta":am["A_inc"]-bm["A_inc"],"H6_F_last":am["F_last"],"B0_F_last":bm["F_last"],
                    "F_last_delta":am["F_last"]-bm["F_last"]})
        for i in range(K):
            fh=max(0.0,float(np.max(h[i:,i]))-float(h[-1,i]))
            fb=max(0.0,float(np.max(b[i:,i]))-float(b[-1,i]))
            term.append({"protocol":proto,"seed":s,"task_1based":i+1,
                         "H6_terminal":float(h[-1,i]),"B0_terminal":float(b[-1,i]),
                         "terminal_delta":float(d[-1,i]),
                         "H6_forgetting":fh,"B0_forgetting":fb,"forgetting_delta":fh-fb,
                         "H6_first_to_final":float(h[i,i]-h[-1,i]),
                         "B0_first_to_final":float(b[i,i]-b[-1,i]),
                         "first_to_final_delta":float((h[i,i]-h[-1,i])-(b[i,i]-b[-1,i])),
                         "strict_win":bool(d[-1,i]>0)})
        prev=None
        for t in range(K):
            rec={"protocol":proto,"seed":s,"task_1based":t+1,"task_0based":t,
                 "old_n":nc*t,"new_n":nc,
                 "new_delta":float(d[t,t]),
                 "old_delta":float(d[t,:t].mean()) if t else None,
                 "row_delta":float(d[t,:t+1].mean()),
                 "lebt_active":t>=5,"apg_active":t>=6}
            if prev is not None:
                rec["D_new"]=rec["new_delta"]-prev["new_delta"]
                rec["D_old"]=(rec["old_delta"]-prev["old_delta"]) if (rec["old_delta"] is not None and prev["old_delta"] is not None) else None
                rec["D_row"]=rec["row_delta"]-prev["row_delta"]
            else:
                rec["D_new"]=None; rec["D_old"]=None; rec["D_row"]=None
            stage.append(rec); prev=rec

# taskwise summary mean/sd/sign
summary=[]
for proto in ("P0","P3"):
    K=10 if proto=="P0" else 20
    for i in range(K):
        rr=[r for r in term if r["protocol"]==proto and r["task_1based"]==i+1]
        vals=[r["terminal_delta"] for r in rr]
        summary.append({"protocol":proto,"task_1based":i+1,
                        "mean_delta":float(np.mean(vals)),"sd_delta":float(np.std(vals,ddof=1)),
                        "n_positive":sum(v>0 for v in vals),"n_seeds":len(vals),
                        "sign_consistent":all(v>0 for v in vals) or all(v<0 for v in vals),
                        "per_seed":[round(v,3) for v in vals]})
# DiD summary around onsets
onset=[]
for proto in ("P0","P3"):
    for t in (5,6,7):
        rr=[r for r in stage if r["protocol"]==proto and r["task_0based"]==t]
        onset.append({"protocol":proto,"task_0based":t,"task_1based":t+1,
                      "LEBT_first":t==5,"APG_first":t==6,"old_n":10*t,
                      "D_new_mean":float(np.mean([r["D_new"] for r in rr])),
                      "D_old_mean":float(np.mean([r["D_old"] for r in rr if r["D_old"] is not None])),
                      "D_row_mean":float(np.mean([r["D_row"] for r in rr])),
                      "per_seed_D_new":[round(r["D_new"],3) for r in rr],
                      "per_seed_D_old":[round(r["D_old"],3) for r in rr],
                      "per_seed_D_row":[round(r["D_row"],3) for r in rr]})
# matched old-class count P0 vs P3
matched=[]
for t in range(1,10):
    a=[r for r in stage if r["protocol"]=="P0" and r["task_0based"]==t]
    b=[r for r in stage if r["protocol"]=="P3" and r["task_0based"]==2*t]
    matched.append({"old_classes":10*t,"P0_task_1based":t+1,"P3_task_1based":2*t+1,
                    "P0_D_new":float(np.mean([r["D_new"] for r in a])),
                    "P3_D_new":float(np.mean([r["D_new"] for r in b])),
                    "P0_D_old":float(np.mean([r["D_old"] for r in a if r["D_old"] is not None])) if any(r["D_old"] is not None for r in a) else None,
                    "P3_D_old":float(np.mean([r["D_old"] for r in b if r["D_old"] is not None])) if any(r["D_old"] is not None for r in b) else None,
                    "P0_D_row":float(np.mean([r["D_row"] for r in a])),
                    "P3_D_row":float(np.mean([r["D_row"] for r in b]))})

write_csv("canonical_metrics.csv",agg)
write_csv("p0_taskwise_seed_deltas.csv",term)
write_csv("p0_taskwise_summary.csv",summary)
write_csv("p0_stagewise_transition_did.csv",stage)
write_csv("onset_transition_summary.csv",onset)
write_csv("p3_matched_control.csv",matched)
print("P0 terminal summary:")
for r in summary:
    if r["protocol"]=="P0":
        print(f"  t{r['task_1based']:2d} mean {r['mean_delta']:+.2f} sd {r['sd_delta']:.2f} pos {r['n_positive']}/3 seeds {r['per_seed']}")
print("Onset DiD:")
for r in onset: print(" ",r["protocol"],"t",r["task_0based"],"D_new",round(r["D_new_mean"],2),"D_old",round(r["D_old_mean"],2),"D_row",round(r["D_row_mean"],2))
