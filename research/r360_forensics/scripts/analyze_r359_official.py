#!/usr/bin/env python3
"""R360 Stage B/E: recompute R359 competition under exact official evaluator."""
import csv, glob, json, os, sys
import numpy as np
import torch
import torch.nn.functional as F
from scipy.stats import spearmanr

BASE="/data/hxz/fsccl74_h6_autoresearch"
RUNS=os.path.join(BASE,"r359_runs")
REPO=os.path.join(BASE,"repo_r359")
OUT=os.path.join(RUNS,"r360_outputs")
os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(REPO,"src"))
from approach.bicyc import Appr as OfficialAppr

def load(p): return torch.load(p,map_location="cpu")

def write_csv(name,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT,name),"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)

def raw_dist(z,means,P):
    diff=z[:,None,:]-means[None,:,:]
    res=diff.unsqueeze(2)@P.unsqueeze(0)
    d=(res@diff.unsqueeze(3)).squeeze(2).squeeze(2).clamp_min(0)
    return d

def official_dist(z,means,P):
    zn=F.normalize(z.unsqueeze(1),p=2,dim=-1)
    mn=F.normalize(means.unsqueeze(0),p=2,dim=-1)
    diff=zn-mn
    res=diff.unsqueeze(2)@P.unsqueeze(0)
    return (res@diff.unsqueeze(3)).squeeze(2).squeeze(2)

class Identity(torch.nn.Module):
    def forward(self,x): return x

man=json.load(open(os.path.join(RUNS,"manifest_all.json")))
states={}
for rec in man:
    tag=rec["tag"]; proto=rec["protocol"]
    K=10 if proto=="P0" else 20
    accs=glob.glob(os.path.join(rec["run_dir"],"**","acc_tag-*.txt"),recursive=True)
    accs.sort(key=os.path.getmtime)
    mat=np.loadtxt(accs[-1])*100.0 if accs else None
    states[tag]={"protocol":proto,"arm":rec["rapg"],"state_dir":rec["state_dir"],"matrix":mat,
                 "run_dir":rec["run_dir"],"gpu":rec["gpu"]}

rows=[]; perclass=[]; normdiag=[]; parity=[]; cross=[]
for tag,r in states.items():
    proto=r["protocol"]
    K=10 if proto=="P0" else 20
    for t in range(1,K):
        sd=os.path.join(r["state_dir"],f"task{t:02d}")
        pre=load(os.path.join(sd,"pre_state.pt")); post=load(os.path.join(sd,"post_state.pt"))
        val=load(os.path.join(sd,"val_features.pt"))
        z=val["z"].float(); y=val["y"].long()
        means=post["means"].float(); P=post["covs_inverted"].float()
        old_n=int(pre["old_n"]); n=int(means.shape[0]); offset=int(post["task_offset"][t])
        dr=raw_dist(z,means,P); dn=official_dist(z,means,P)
        pr=dr.argmin(1); pn=dn.argmin(1)
        ta_pr=dr[:,old_n:n].argmin(1)+old_n
        ta_pn=dn[:,old_n:n].argmin(1)+old_n
        # direct official evaluator parity via dummy module
        dummy=type("D",(),{})()
        dummy.model=Identity().eval(); dummy.device="cpu"; dummy.means=means
        dummy.covs_inverted=P; dummy.classes_in_tasks=post["classes_in_tasks"].tolist()
        dummy.task_offset=post["task_offset"].tolist(); dummy.is_normalization=True; dummy.classifier="bayes"
        loader=[(z,y)]
        _, taw_direct, tag_direct=OfficialAppr.eval(dummy,t,loader)
        taw_ours=float((ta_pn==y).float().mean()*100.0)
        tag_ours=float((pn==y).float().mean()*100.0)
        diag=float(r["matrix"][t,t]) if r["matrix"] is not None else None
        parity.append({"tag":tag,"protocol":proto,"task_1based":t+1,
                       "official_taw_direct":taw_direct*100.0,"official_taw_ours":taw_ours,
                       "abs_diff_taw":abs(taw_direct*100.0-taw_ours),
                       "official_tag_direct":tag_direct*100.0,"official_tag_ours":tag_ours,
                       "abs_diff_tag":abs(tag_direct*100.0-tag_ours),
                       "canonical_diag_acc":diag,"taw_minus_canonical":taw_ours-diag if diag is not None else None})
        rho=spearmanr(dr.flatten().numpy(),dn.flatten().numpy())[0]
        rows.append({
            "tag":tag,"protocol":proto,"arm":r["arm"],"task_1based":t+1,
            "old_n":old_n,"new_n":n-old_n,"n_val":int(z.shape[0]),
            "raw_delta_score":float(dr[:,:old_n].min(1).values.mean()-dr[:,old_n:n].min(1).values.mean()),
            "official_delta_score":float(dn[:,:old_n].min(1).values.mean()-dn[:,old_n:n].min(1).values.mean()),
            "raw_old_pred_rate":float((pr<old_n).float().mean()),
            "official_old_pred_rate":float((pn<old_n).float().mean()),
            "raw_old_wins":float((dr[:,:old_n].min(1).values<dr[:,old_n:n].min(1).values).float().mean()),
            "official_old_wins":float((dn[:,:old_n].min(1).values<dn[:,old_n:n].min(1).values).float().mean()),
            "raw_vs_official_pred_disagreement":float((pn!=pr).float().mean()),
            "raw_vs_official_score_spearman":float(rho),
            "official_taw_acc":taw_ours,"canonical_diagonal_acc":diag,
        })
        for c in range(n):
            cnt=int((pn==c).sum()); cnt_raw=int((pr==c).sum())
            if c>=old_n:
                sel=(y==c)
                oldrate=float((pn<old_n)[sel].float().mean()) if sel.any() else None
                oldrate_raw=float((pr<old_n)[sel].float().mean()) if sel.any() else None
                perclass.append({"tag":tag,"protocol":proto,"arm":r["arm"],"task_1based":t+1,
                                 "class":c,"class_type":"new","n_true":int(sel.sum()),
                                 "official_pred_count":cnt,"raw_pred_count":cnt_raw,
                                 "official_old_pred_rate_on_true_class":oldrate,
                                 "raw_old_pred_rate_on_true_class":oldrate_raw})
            else:
                perclass.append({"tag":tag,"protocol":proto,"arm":r["arm"],"task_1based":t+1,
                                 "class":c,"class_type":"old","n_true":0,
                                 "official_pred_count":cnt,"raw_pred_count":cnt_raw,
                                 "official_old_pred_rate_on_true_class":None,
                                 "raw_old_pred_rate_on_true_class":None})
        # feature-norm / angular diagnostics
        zn=F.normalize(z,p=2,dim=-1); mn=F.normalize(means,p=2,dim=-1)
        qn=z.norm(dim=-1)
        sim=zn@mn.t()
        cos_nearest=sim.max(1).values
        mean_norms=means.norm(dim=-1)
        mn_old=mn[:old_n]; mn_new=mn[old_n:n]
        cross_cos=float((mn_old@mn_new.t()).mean()) if old_n>0 and n>old_n else None
        normdiag.append({"tag":tag,"protocol":proto,"arm":r["arm"],"task_1based":t+1,
                         "query_norm_median":float(qn.median()),"query_norm_iqr":float(qn.quantile(.75)-qn.quantile(.25)),
                         "query_norm_p90":float(qn.quantile(.9)),
                         "mean_norm_median":float(mean_norms.median()),"mean_norm_iqr":float(mean_norms.quantile(.75)-mean_norms.quantile(.25)),
                         "mean_norm_p90":float(mean_norms.quantile(.9)),
                         "query_nearest_mean_cos_mean":float(cos_nearest.mean()),
                         "old_new_mean_cos":cross_cos,
                         "raw_official_score_spearman":float(rho),
                         "raw_official_pred_disagreement":float((pn!=pr).float().mean())})

# normalized 2x2 cross-counterfactual on homologous boundaries
for proto in ("P0","P3"):
    on=states[f"D-{proto}-ON"]; off=states[f"D-{proto}-OFF"]
    K=10 if proto=="P0" else 20
    for t in range(1,K):
        sd1=os.path.join(on["state_dir"],f"task{t:02d}"); sd2=os.path.join(off["state_dir"],f"task{t:02d}")
        p1=load(os.path.join(sd1,"pre_state.pt")); p2=load(os.path.join(sd2,"pre_state.pt"))
        if p1["backbone_sha256"]!=p2["backbone_sha256"]:
            cross.append({"protocol":proto,"task_1based":t+1,"allowed":False}); continue
        a=load(os.path.join(sd1,"post_state.pt")); b=load(os.path.join(sd2,"post_state.pt"))
        v1=load(os.path.join(sd1,"val_features.pt")); v2=load(os.path.join(sd2,"val_features.pt"))
        if not torch.equal(v1["z"],v2["z"]):
            cross.append({"protocol":proto,"task_1based":t+1,"allowed":False}); continue
        cross.append({"protocol":proto,"task_1based":t+1,"allowed":True})
        old_n=int(p1["old_n"]); z=v1["z"].float()
        mu1=a["means"][:old_n].float(); mu2=b["means"][:old_n].float()
        P1=a["covs_inverted"][:old_n].float(); P2=b["covs_inverted"][:old_n].float()
        for c in range(old_n):
            combos={
              "ON_ON":official_dist(z,mu1[c:c+1],P1[c:c+1]),
              "OFF_OFF":official_dist(z,mu2[c:c+1],P2[c:c+1]),
              "ON_OFF":official_dist(z,mu1[c:c+1],P2[c:c+1]),
              "OFF_ON":official_dist(z,mu2[c:c+1],P1[c:c+1]),
            }
            rec={"protocol":proto,"task_1based":t+1,"class":c,"allowed":True}
            rec.update({k:float(v.mean()) for k,v in combos.items()})
            cross.append(rec)

write_csv("r359_raw_vs_official_normalized.csv",rows)
write_csv("r359_per_class_official_normalized.csv",perclass)
write_csv("r359_official_normalized_cross_counterfactual.csv",cross)
write_csv("feature_norm_and_angular_diagnostics.csv",normdiag)
write_csv("r359_official_evaluator_parity.csv",parity)
json.dump({"n_rows":len(rows),"n_perclass":len(perclass),"n_cross":len(cross),
           "max_abs_taw_diff":max(x["abs_diff_taw"] for x in parity),
           "max_abs_tag_diff":max(x["abs_diff_tag"] for x in parity)},
          open(os.path.join(OUT,"r360_summary.json"),"w"),indent=1)
print(json.dumps({"n_rows":len(rows),"max_abs_taw_diff":max(x["abs_diff_taw"] for x in parity),
                  "max_abs_tag_diff":max(x["abs_diff_tag"] for x in parity)},indent=1))
