#!/usr/bin/env python3
"""R344 Stage 2 analysis: canonical gates, telemetry, transport, resources."""
import glob, hashlib, json, os, sys
import numpy as np, pandas as pd
BASE="/data/hxz/fsccl74_h6_autoresearch"
OUT=os.path.join(BASE,"r344_stage2_outputs")
ANA=os.path.join(OUT,"analysis"); os.makedirs(ANA,exist_ok=True)
REPO=os.path.join(BASE,"repo_r343_stage10")
sys.path.insert(0,os.path.join(REPO,"src"))
from official_metrics import compute_official_metrics

def J(p): return json.load(open(p,encoding="utf-8"))
def sha(p):
    h=hashlib.sha256()
    with open(p,"rb") as f:
        for c in iter(lambda:f.read(1<<20),b""): h.update(c)
    return h.hexdigest()
def acc_tag(root):
    hs=glob.glob(os.path.join(root,"**","acc_tag-*.txt"),recursive=True)
    hs.sort(key=os.path.getmtime); return hs[-1]
def cell(path,role,proto,seed):
    ds=glob.glob(path)
    if not ds: raise FileNotFoundError(path)
    d=sorted(ds)[-1]; a=acc_tag(d); mat=np.loadtxt(a)*100
    K,nc=(10,10) if proto=="P0" else (20,5)
    if mat.shape!=(K,K): raise ValueError((d,mat.shape))
    met=compute_official_metrics(mat,[nc]*K)
    rec={"role":role,"protocol":proto,"seed":int(seed),"run_dir":d,
         "acc_tag":a,"acc_tag_sha256":sha(a),
         "A_last":met["A_last"],"A_inc":met["A_inc"],"F_last":met["F_last"],
         "P_w":met["A_last"]+met["F_last"],"terminal":met["per_task_final_accuracy"],
         "matrix":mat.tolist(),"evaluator_version":met["metric_definition_version"]}
    if role=="candidate":
        rr=J(os.path.join(d,"run_record.json")); ident=J(os.path.join(d,"runtime_identity.json"))
        rec.update({"commit":rr.get("commit"),"source_manifest_sha256":rr.get("source_manifest_sha256"),
                    "run_config_hash":rr.get("run_config_hash"),"h6_variant":ident.get("h6_variant"),
                    "quadrature_run_seed":ident.get("quadrature_run_seed"),
                    "pgq_diag":ident.get("pgq_diag_path"),"pgq_eval_diag":ident.get("pgq_eval_diag_path")})
    else:
        ident=J(os.path.join(d,"b0_identity.json"))
        rec.update({"official_commit":ident.get("official_repo",{}).get("commit"),
                    "lambda_bi":ident.get("hyperparameters",{}).get("lambda_bi"),
                    "nepochs":ident.get("nepochs")})
    return rec
def jsonl(p):
    if not os.path.isfile(p): return []
    return [json.loads(x) for x in open(p,encoding="utf-8") if x.strip()]

cells=[]
for proto in ("P0","P3"):
    for s in (0,1,2):
        cells.append(cell(os.path.join(BASE,"runs","QMC-GC_STAGE30_R344",f"H6-RESET_s{s}_*_R344S30QMC_GC{proto}"),"candidate",proto,s))
        bp=os.path.join(BASE,"runs","BASELINE30_MATCHED_20261215",f"B0-H6WEIGHT-P0_s{s}_*_B0H6W30P0") if proto=="P0" else \
           os.path.join(BASE,"runs","B0_P3_STAGE30_R344_RETRY1",f"B0-H6WEIGHT-P3_s{s}_*_B0H6W30P3R344")
        cells.append(cell(bp,"baseline",proto,s))
pd.DataFrame([{k:v for k,v in c.items() if k not in ("matrix","terminal")} for c in cells]).to_csv(os.path.join(ANA,"canonical_cells.csv"),index=False)
json.dump(cells,open(os.path.join(ANA,"canonical_cells_full.json"),"w"),indent=1,sort_keys=True)

rows=[]; taskrows=[]
for proto in ("P0","P3"):
    for s in (0,1,2):
        c=next(x for x in cells if x["protocol"]==proto and x["seed"]==s and x["role"]=="candidate")
        b=next(x for x in cells if x["protocol"]==proto and x["seed"]==s and x["role"]=="baseline")
        for m in ("A_last","A_inc","F_last","P_w"):
            rows.append({"protocol":proto,"seed":s,"metric":m,"B0":b[m],"QMC_GC":c[m],"delta":c[m]-b[m]})
        for i,(cv,bv) in enumerate(zip(c["terminal"],b["terminal"])):
            taskrows.append({"protocol":proto,"seed":s,"task":i,"B0":bv,"QMC_GC":cv,"delta":cv-bv})
paired=pd.DataFrame(rows); paired.to_csv(os.path.join(ANA,"paired_canonical_deltas.csv"),index=False)
taskdf=pd.DataFrame(taskrows); taskdf.to_csv(os.path.join(ANA,"per_task_terminal.csv"),index=False)
summary=paired.groupby(["protocol","metric"]).agg(B0_mean=("B0","mean"),cand_mean=("QMC_GC","mean"),
    delta_mean=("delta","mean"),delta_sd=("delta","std"),per_seed=("delta",list),
    n_pos=("delta",lambda x:int((x>0).sum()))).reset_index()
summary.to_csv(os.path.join(ANA,"paired_canonical_summary.csv"),index=False)
cover=taskdf.groupby(["protocol","task"]).agg(delta_mean=("delta","mean"),
    n_seeds_pos=("delta",lambda x:int((x>0).sum()))).reset_index()
cover.to_csv(os.path.join(ANA,"per_task_coverage.csv"),index=False)
gate={}
for proto in ("P0","P3"):
    sub=summary[summary.protocol==proto].set_index("metric")
    cov=cover[cover.protocol==proto]
    need=8 if proto=="P0" else 16
    gate[proto]={"aggregate":{m:{"B0_mean":float(sub.loc[m,"B0_mean"]),
                                 "cand_mean":float(sub.loc[m,"cand_mean"]),
                                 "delta":float(sub.loc[m,"delta_mean"]),
                                 "per_seed":[float(x) for x in sub.loc[m,"per_seed"]]}
                              for m in ("A_last","A_inc","F_last","P_w")},
                 "coverage":{"tasks_nonneg":int((cov["delta_mean"]>=0).sum()),"required":need,
                             "K":int(len(cov)),"pass":bool((cov["delta_mean"]>=0).sum()>=need)},
                 "three_metric_pass":bool(sub.loc["A_last","delta_mean"]>0 and sub.loc["A_inc","delta_mean"]>0 and sub.loc["F_last","delta_mean"]<0)}
    gate[proto]["pass"]=bool(gate[proto]["three_metric_pass"] and gate[proto]["coverage"]["pass"])
json.dump(gate,open(os.path.join(OUT,"stage2_gate.json"),"w"),indent=1,sort_keys=True)

# telemetry (candidate only)
tel=[]; diag=[]
for c in cells:
    if c["role"]!="candidate": continue
    for r in jsonl(c["pgq_eval_diag"]):
        if r.get("split")!="test": continue
        pc=r.get("per_class",{})
        n_old=int(r.get("n_old_stage",0)); n_seen=int(r.get("n_seen",0))
        old=[pc[str(i)] for i in range(min(n_old,n_seen)) if str(i) in pc]
        new=[pc[str(i)] for i in range(n_old,n_seen) if str(i) in pc]
        tel.append({"protocol":c["protocol"],"seed":c["seed"],"stage":int(r["stage"]),
                    "readout_kind":r.get("readout_kind"),"lebt_active":r.get("lebt_active"),
                    "beta":r.get("beta"),"hybrid_tasks":r.get("hybrid_tasks"),
                    "n_old":n_old,"n_seen":n_seen,"n_samples":int(r.get("n_samples",0)),
                    "all_seen_acc":r.get("all_seen_acc"),
                    "old_query_all_proto_acc":r.get("old_query_all_proto_acc"),
                    "old_query_old_proto_acc":r.get("old_query_old_proto_acc"),
                    "new_query_all_proto_acc":r.get("new_query_all_proto_acc"),
                    "old_class_margin_mean":float(np.mean([x["margin_mean"] for x in old])) if old else None,
                    "old_class_margin_median":float(np.median([x["margin_median"] for x in old])) if old else None,
                    "old_vs_new_confusion":r.get("old_vs_new_confusion"),
                    "pred_sha256":r.get("pred_sha256")})
    for r in jsonl(c["pgq_diag"]):
        diag.append({"protocol":c["protocol"],"seed":c["seed"],"task":int(r["task"]),
                     "phase":r.get("phase"),"N":r.get("N"),"S":r.get("S"),
                     "Z_sha256":r.get("Z_sha256"),"quadrature_seed":r.get("quadrature_seed"),
                     "cloud_count":r.get("cloud_count"),"state_sha256":r.get("state_sha256"),
                     "transport_wall_sec":r.get("transport_wall_sec"),
                     "birth_wall_sec":r.get("birth_wall_sec"),
                     "jitter":r.get("mapped_jitter_count"),"fallback":r.get("mapped_fallback_count"),
                     "host_rss_mb":r.get("host_rss_mb"),"cuda_memory":r.get("cuda_memory"),
                     "skew":r.get("mapped_skew_absmean_mean"),"kurt":r.get("mapped_kurt_absmean_mean")})
pd.DataFrame(tel).to_csv(os.path.join(ANA,"deployed_telemetry.csv"),index=False)
pd.DataFrame(diag).to_csv(os.path.join(ANA,"transport_diagnostics.csv"),index=False)
stage0=J(os.path.join(BASE,"r344_stage0_outputs","stage0_audit.json"))
ident={"candidate_cloud_count_always_zero":int(stage0["qmc_gc_no_persistent_cloud"]["clouds_len"])==0,
       "diag_cloud_count_note":"QMC-GC diag cloud_count counts last mapped/hash entries, not persistent clouds; persistent cloud count verified zero in Stage 0 audit",
       "candidate_Z_sha_by_seed":{str(s):sorted(set(r["Z_sha256"] for r in diag if r["seed"]==s)) for s in (0,1,2)},
       "candidate_commit":sorted(set(c.get("commit") for c in cells if c["role"]=="candidate")),
       "candidate_source_manifest":sorted(set(c.get("source_manifest_sha256") for c in cells if c["role"]=="candidate")),
       "b0_official_commit":sorted(set(c.get("official_commit") for c in cells if c["role"]=="baseline"))}
json.dump(ident,open(os.path.join(ANA,"identity_summary.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"gate":gate,"identity":ident},indent=1)[:3000])
