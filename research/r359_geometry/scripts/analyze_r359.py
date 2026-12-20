#!/usr/bin/env python3
"""R359: old/new competition geometry from captured boundary states (offline)."""
import csv, glob, json, os, sys
from collections import defaultdict
import numpy as np
import torch

BASE="/data/hxz/fsccl74_h6_autoresearch"
RUNS=os.path.join(BASE,"r359_runs")
OUT=os.path.join(RUNS,"outputs")
os.makedirs(OUT,exist_ok=True)
sys.path.insert(0,os.path.join(BASE,"repo_r359","src"))
from official_metrics import compute_official_metrics


def ca_protect_gate(dists, ca_states, beta=0.08):
    c_min, c_max = ca_states.min(), ca_states.max()
    span = (c_max - c_min) if (c_max - c_min) > 1e-8 else None
    norm_ca = ((ca_states - c_min) / span) if span is not None else torch.zeros_like(ca_states)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0).unsqueeze(0)


def write_csv(name, rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT,name),"w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader(); w.writerows(rows)


def load(p):
    return torch.load(p,map_location="cpu")


def distances(z, means, P):
    diff=z[:,None,:]-means[None,:,:]
    res=diff.unsqueeze(2)@P.unsqueeze(0)
    d2=(res@diff.unsqueeze(3)).squeeze(2).squeeze(2).clamp_min(0)
    return d2


man=json.load(open(os.path.join(RUNS,"manifest_all.json")))
states={}
for rec in man:
    tag=rec["tag"]; proto=rec["protocol"]; arm=rec["rapg"]
    K=10 if proto=="P0" else 20
    run_dir=rec["run_dir"]
    accs=glob.glob(os.path.join(run_dir,"**","acc_tag-*.txt"),recursive=True)
    accs.sort(key=os.path.getmtime)
    metrics=None
    matrix=None
    if accs:
        matrix=(np.loadtxt(accs[-1])*100.0).tolist()
        nc=10 if proto=="P0" else 5
        met=compute_official_metrics(matrix,[nc]*K)
        metrics={"A_last":met["A_last"],"A_inc":met["A_inc"],"F_last":met["F_last"]}
    states[tag]={"protocol":proto,"arm":arm,"state_dir":rec["state_dir"],"run_dir":run_dir,
                 "manifest":rec,"matrix":matrix,"metrics":metrics,"boundaries":{}}
    for t in range(1,K):
        sd=os.path.join(rec["state_dir"],f"task{t:02d}")
        pre=load(os.path.join(sd,"pre_state.pt")); mid=load(os.path.join(sd,"mid_state.pt"))
        post=load(os.path.join(sd,"post_state.pt")); val=load(os.path.join(sd,"val_features.pt"))
        states[tag]["boundaries"][t]={"pre":pre,"mid":mid,"post":post,"val":val}

rows=[]; per_class=[]; spectrum=[]; cross=[]; canon=[]
for tag,r in states.items():
    proto=r["protocol"]; arm=r["arm"]
    if r["metrics"]:
        canon.append({"tag":tag,"protocol":proto,"arm":arm,**r["metrics"],
                      "acc_tag":str(r["manifest"].get("acc_tag_sha256"))[:12],
                      "commit":str(json.load(open(os.path.join(r["run_dir"],"run_record.json"))).get("commit"))[:12]})
    for t,b in sorted(r["boundaries"].items()):
        pre=b["pre"]; mid=b["mid"]; post=b["post"]; val=b["val"]
        old_n=int(pre["old_n"]); n=int(post["n_classes"]); new_n=n-old_n
        z=val["z"].float(); y=val["y"].long()
        means=post["means"].float(); P=post["covs_inverted"].float(); ca=post["class_ca_states"].float()
        beta=float(post["readout_config"].get("GLIA_ASG_PROT",0.08))
        hyb=int(post["readout_config"].get("GLIA_EVAL_HYBRID_EARLY_TASKS",0) or 0)
        hw=float(post["readout_config"].get("GLIA_EVAL_HYBRID_WEIGHT",1.0) or 1.0)
        d2=distances(z,means,P)
        gate=ca_protect_gate(d2,ca,beta)
        score=(d2*gate).clone()
        if hyb>0:
            n_early=min(int(post["task_offset"][min(hyb,len(post["task_offset"]))-1]),n)
            if n_early>0:
                zn=torch.nn.functional.normalize(z,p=2,dim=-1)
                mn=torch.nn.functional.normalize(means[:n],p=2,dim=-1)
                dn=distances(zn,mn,P)
                score[:,:n_early]=(1.0-hw)*score[:,:n_early]+hw*dn[:,:n_early]
        old_raw=d2[:,:old_n].min(1).values; new_raw=d2[:,old_n:n].min(1).values
        old_score=score[:,:old_n].min(1).values; new_score=score[:,old_n:n].min(1).values
        pred=score.argmin(1); old_pred=pred<old_n
        # competition row
        rows.append({
            "tag":tag,"protocol":proto,"arm":arm,"task_1based":t+1,
            "old_n":old_n,"new_n":new_n,"n_val":int(z.shape[0]),
            "backbone_sha256":pre["backbone_sha256"],
            "delta_raw_pp":float((old_raw-new_raw).mean()),
            "delta_final_pp":float((old_score-new_score).mean()),
            "old_wins_raw_rate":float((old_raw<new_raw).float().mean()),
            "old_pred_rate":float(old_pred.float().mean()),
            "hybrid_enabled":hyb>0,"n_early":min(int(post["task_offset"][min(hyb,len(post["task_offset"]))-1]),n) if hyb>0 else 0,
        })
        # per-class absorption and spectrum
        for c in range(n):
            cnt=int((pred==c).sum())
            if c<old_n:
                per_class.append({"tag":tag,"protocol":proto,"arm":arm,"task_1based":t+1,
                                  "class":c,"class_type":"old","absorb_count":cnt,
                                  "absorb_rate":cnt/max(1,z.shape[0]),"n_val":int(z.shape[0])})
            else:
                sel=(y==c)
                per_class.append({"tag":tag,"protocol":proto,"arm":arm,"task_1based":t+1,
                                  "class":c,"class_type":"new","absorb_count":cnt,
                                  "absorb_rate":cnt/max(1,z.shape[0]),
                                  "old_pred_rate_on_true_class":float(old_pred[sel].float().mean()) if sel.any() else None,
                                  "n_val":int(sel.sum())})
        if old_n>0:
            cov=post["covs"][:old_n].float(); Pinv=P[:old_n].float()
            dmu=(mid["old_means_transported"].float()-pre["old_means"].float()).norm(dim=1)
            dmu_rel=dmu/pre["old_means"].float().norm(dim=1).clamp_min(1e-12)
            dcov=(mid["old_covs_transported"].float()-pre["old_covs"].float()).norm(dim=(1,2))/pre["old_covs"].float().norm(dim=(1,2)).clamp_min(1e-12)
            for c in range(old_n):
                ev=torch.linalg.eigvalsh(0.5*(cov[c]+cov[c].t())).clamp_min(0)
                evp=torch.linalg.eigvalsh(0.5*(Pinv[c]+Pinv[c].t()))
                p=ev/ev.sum().clamp_min(1e-12); p=p[p>1e-12]
                er=float(torch.exp(-(p*p.log()).sum()))
                spectrum.append({"tag":tag,"protocol":proto,"arm":arm,"task_1based":t+1,"class":c,
                                 "cov_trace":float(ev.sum()),"cov_eig_min":float(ev.min()),"cov_eig_max":float(ev.max()),
                                 "cov_condition":float(ev.max()/ev.min().clamp_min(1e-12)),
                                 "cov_eff_rank":er,"precision_eig_min":float(evp.min()),"precision_eig_max":float(evp.max()),
                                 "mean_disp":float(dmu[c]),"mean_disp_rel":float(dmu_rel[c]),"cov_rel_change":float(dcov[c])})

# cross counterfactual only if backbone hashes equal and query features identical
for proto in ("P0","P3"):
    K=10 if proto=="P0" else 20
    on=states[f"D-{proto}-ON"]; off=states[f"D-{proto}-OFF"]
    homology=[]
    for t in range(1,K):
        a=on["boundaries"][t]; b=off["boundaries"][t]
        same=bool(a["pre"]["backbone_sha256"]==b["pre"]["backbone_sha256"])
        z_same=bool(torch.allclose(a["val"]["z"],b["val"]["z"],atol=0,rtol=0)) if a["val"]["z"].shape==b["val"]["z"].shape else False
        homology.append((t,same,z_same))
        if not (same and z_same):
            cross.append({"protocol":proto,"task_1based":t+1,"allowed":False,
                          "backbone_same":same,"features_same":z_same})
            continue
        cross.append({"protocol":proto,"task_1based":t+1,"allowed":True,
                      "backbone_same":same,"features_same":z_same})
        old_n=int(a["pre"]["old_n"])
        mu_on=a["post"]["means"][:old_n].float(); mu_off=b["post"]["means"][:old_n].float()
        P_on=a["post"]["covs_inverted"][:old_n].float(); P_off=b["post"]["covs_inverted"][:old_n].float()
        z=a["val"]["z"].float()
        for c in range(old_n):
            combos={
                "ON_ON":distances(z,mu_on[c:c+1],P_on[c:c+1]),
                "OFF_OFF":distances(z,mu_off[c:c+1],P_off[c:c+1]),
                "ON_OFF":distances(z,mu_on[c:c+1],P_off[c:c+1]),
                "OFF_ON":distances(z,mu_off[c:c+1],P_on[c:c+1]),
            }
            vals={k:float(v.mean()) for k,v in combos.items()}
            vals.update({"protocol":proto,"task_1based":t+1,"class":c,"allowed":True})
            cross.append(vals)
    print(proto,"backbone homology:",[(t,s,z) for t,s,z in homology])

write_csv("canonical_metrics.csv",canon)
write_csv("boundary_class_statistics.csv",rows)
write_csv("new_old_competition.csv",rows)
write_csv("per_class_absorption.csv",per_class)
write_csv("covariance_spectrum.csv",spectrum)
write_csv("mean_covariance_decomposition.csv",cross)
json.dump({"n_boundaries":len(rows),"n_spectrum":len(spectrum),"n_cross":len(cross)},
          open(os.path.join(OUT,"summary.json"),"w"),indent=1)
print("rows",len(rows),"spectrum",len(spectrum),"cross",len(cross))
