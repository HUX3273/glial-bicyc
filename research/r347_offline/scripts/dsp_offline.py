#!/usr/bin/env python3
"""R347 Stage 0B/0C: offline teacher reliability, score-profile drift, A-only gradient.

No training, no optimizer.step, no model update. Existing R346 capsules only.
"""
import glob, hashlib, json, os, sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

BASE="/data/hxz/fsccl74_h6_autoresearch"; OUT=os.path.join(BASE,"r347_offline")
REPO=os.path.join(BASE,"repo_r343_stage10")
for p in (os.path.join(REPO,"src"), os.path.join(REPO,"research","r346_capsules","scripts"),
          os.path.join(REPO,"research","r345_stage0","scripts")):
    sys.path.insert(0,p)
import capsule as caplib
from score_helper import official_scores, lebt_scores, covs_to_inverted, centered_profile
from approach.bicyc import loss_ac
from approach.pgq_state import derive_quadrature_seed, QuadratureState, safe_cholesky_pgq

RUN_SEED=0; S=64; SEED_BASE=derive_quadrature_seed(RUN_SEED,S)
FLOOR=1e-3
DEGENERATE=1e-4

def load(d):
    return caplib.load_capsule(d)

def safe_chol(cov):
    cov=0.5*(cov.float()+cov.float().t()); I=torch.eye(cov.shape[0])
    for j in (0.0,1e-6,1e-5,1e-4,1e-3):
        try: return torch.linalg.cholesky(cov+j*I)
        except RuntimeError: pass
    ev,V=torch.linalg.eigh(cov)
    return torch.linalg.cholesky((V*ev.clamp_min(1e-6))@V.T)

def build_A(tensors, trainable=False):
    net=torch.nn.Sequential(torch.nn.Linear(S,32*S),torch.nn.GELU(),torch.nn.Linear(32*S,S))
    with torch.no_grad():
        for k,v in tensors.items():
            if k.startswith("adapter_state."):
                parts=k.split(".")[1:]
                mod=net[int(parts[0])]
                setattr(mod,parts[1],torch.nn.Parameter(v.clone()))
    P=tensors["P_A"].float() if "P_A" in tensors else torch.eye(S)
    class Wrapped(torch.nn.Module):
        def __init__(self,net,P):
            super().__init__(); self.net=net; self.register_buffer("P",P)
        def forward(self,x): return x+(self.net(x)-x)@self.P
    m=Wrapped(net,P)
    if not trainable:
        for p in m.parameters(): p.requires_grad_(False)
    return m

def scores_for(meta, X, means, invs, ca):
    if (not bool(meta.get("lebt_active"))) or str(meta.get("lebt_scope"))=="train":
        return official_scores(X,means,invs,normalize=bool(meta.get("is_normalization")))
    return lebt_scores(X,means,invs,ca,float(meta.get("beta_asg_prot",0.08)),
                       int(meta.get("hybrid_tasks",0)),float(meta.get("hybrid_weight",1.0)))

_QSTATE=QuadratureState("qmc_gaussian_closure",10000,S,RUN_SEED,torch.device("cpu"))
def gen_support(means,covs,K,offset=0):
    """Exact QMC-GC support nodes: same Z as the run, disjoint row blocks."""
    Z=_QSTATE.Z[offset:offset+K]
    xs=[]
    for mu,cov in zip(means,covs):
        L,_,_=safe_cholesky_pgq(cov.float())
        xs.append(mu.float().unsqueeze(0)+Z@L.t())
    return torch.stack(xs,0)  # (C_old,K,S)

_Z_ALT=QuadratureState("qmc_gaussian_closure",10000,S,RUN_SEED+999,torch.device("cpu")).Z
def gen_support_alt(means,covs,K):
    """Independent deterministic design for held-out queries (run-seed derived)."""
    xs=[]
    for mu,cov in zip(means,covs):
        L,_,_=safe_cholesky_pgq(cov.float())
        xs.append(mu.float().unsqueeze(0)+_Z_ALT[:K]@L.t())
    return torch.stack(xs,0)

def profile_metrics(st,te,old_n,gamma_check=True):
    q_s=centered_profile(st); q_t=centered_profile(te)
    d=q_s-q_t
    C=d.shape[-1]
    per=(d*d).sum(-1)/C
    rms=torch.sqrt((te-te.mean(-1,keepdim=True)).pow(2).mean(-1))
    tp_t=te.argmax(-1); tp_s=st.argmax(-1)
    sorted_t=torch.topk(te,2,dim=-1).values
    gamma=(sorted_t[:,0]-sorted_t[:,1]).abs()
    frac_gamma=(d.abs().max(-1).values < gamma/2).float().mean().item()
    # pairwise sign agreement on a subset
    idx=torch.linspace(0,per.shape[0]-1,steps=min(64,per.shape[0])).long()
    tt=te[idx]; ss=st[idx]
    sign_t=torch.sign(tt.unsqueeze(-1)-tt.unsqueeze(-2))
    sign_s=torch.sign(ss.unsqueeze(-1)-ss.unsqueeze(-2))
    mask=(sign_t!=0)
    sign_agree=float((sign_t[mask]==sign_s[mask]).float().mean())
    return {"profile_mse":float(per.mean()),"profile_raw":float((d*d).sum(-1).mean()),
            "max_coord_error":float(d.abs().max()),"centered_score_rms":float(rms.mean()),
            "degenerate_frac":float((rms<DEGENERATE).float().mean()),
            "teacher_top1":float((tp_t<old_n).float().mean()),
            "student_top1":float((tp_s<old_n).float().mean()),
            "top1_agreement":float((tp_t==tp_s).float().mean()),
            "old_to_new_takeover":float((tp_s>=old_n).float().mean()),
            "gamma_half_frac":frac_gamma,"sign_agreement":sign_agree}

rows=[]; grad_rows=[]; block_rows=[]
for proto in ("P0","P3"):
    root=os.path.join(BASE,"r346_stage0b_attempt2","capsules",proto)
    dirs=sorted(glob.glob(os.path.join(root,"task*")))
    by_task={int(Path(d).name.replace("task","")):d for d in dirs}
    nc=10 if proto=="P0" else 5
    for t in sorted(by_task):
        if t<2 or (t-1) not in by_task:
            block_rows.append({"protocol":proto,"task":t,"status":"PRESTATE_UNAVAILABLE"})
            continue
        prev_meta,prev_t,prev_ok=load(by_task[t-1])
        cur_meta,cur_t,cur_ok=load(by_task[t])
        if not (prev_ok and cur_ok):
            block_rows.append({"protocol":proto,"task":t,"status":"CAPSULE_INCOMPLETE"})
            continue
        off=cur_t["task_offset"].tolist(); o_t=off[t]
        if prev_t["old_means"].shape[0]!=o_t:
            block_rows.append({"protocol":proto,"task":t,"status":"STATE_CHAIN_MISMATCH"})
            continue
        A=build_A(cur_t)
        probe=cur_t.get("wrapped_probe")
        if probe is None:
            block_rows.append({"protocol":proto,"task":t,"status":"NO_PROBE"}); continue
        if "P_A" in cur_t:
            fp=hashlib.sha256()
            for k in sorted(k for k in cur_meta["files"] if k.startswith("adapter_state.")):
                fp.update(k.encode()); fp.update(cur_t[k].numpy().tobytes())
            fp.update(cur_t["P_A"].numpy().tobytes())
            if fp.hexdigest()!=cur_meta["meta"].get("wrapped_A_fingerprint"):
                block_rows.append({"protocol":proto,"task":t,"status":"A_FINGERPRINT_MISMATCH"}); continue
        Z=cur_meta["meta"].get("quadrature",{}).get("Z_sha256")
        if Z!=prev_meta["meta"].get("quadrature",{}).get("Z_sha256"):
            block_rows.append({"protocol":proto,"task":t,"status":"Z_MISMATCH"}); continue
        pre_m=prev_t["old_means"].float(); pre_c=prev_t["old_covs"].float()
        # current-class old-space proxy from paired z_old
        zold=cur_t["z_old_pairs"].float(); labs=cur_t["pair_labels"].long()
        cm=[]; cc=[]
        for j in range(o_t,o_t+nc):
            z=zold[labs==j]
            if z.shape[0]<2: cm.append(torch.zeros(S)); cc.append(torch.eye(S))
            else: cm.append(z.mean(0)); cc.append(torch.cov(z.t()))
        means_T=torch.cat([pre_m[:o_t],torch.stack(cm)],0)
        covs_T=torch.cat([pre_c[:o_t],torch.stack(cc)],0)
        invsT_old=prev_t["covs_inverted"].float()[:o_t]
        invsT_new=covs_to_inverted(torch.stack(cc),normalize=True)
        invs_T=torch.cat([invsT_old,invsT_new],0)
        means_S=cur_t["old_means"].float(); covs_S=cur_t["old_covs"].float(); invs_S=cur_t["covs_inverted"].float()
        ca=cur_t["class_ca_states"].float()
        # support sets
        support=gen_support(pre_m[:o_t],pre_c[:o_t],K=128,offset=256)
        hold=gen_support(pre_m[:o_t],pre_c[:o_t],K=128,offset=512)
        with torch.no_grad():
            Xt=support.reshape(-1,S)
            te=scores_for(prev_meta["meta"],Xt,means_T,invs_T,ca)
            xs=torch.cat([A(x.unsqueeze(0)) for x in Xt],0)
            st=scores_for(cur_meta["meta"],xs,means_S,invs_S,ca)
            m1=profile_metrics(st,te,o_t)
            Xh=hold.reshape(-1,S)
            teh=scores_for(prev_meta["meta"],Xh,means_T,invs_T,ca)
            xsh=torch.cat([A(x.unsqueeze(0)) for x in Xh],0)
            sth=scores_for(cur_meta["meta"],xsh,means_S,invs_S,ca)
            mh=profile_metrics(sth,teh,o_t)
        # class bootstrap for teacher vs student accuracy
        acc_t=(te.argmax(-1)<o_t).float().reshape(o_t,-1).mean(1)
        acc_s=(st.argmax(-1)<o_t).float().reshape(o_t,-1).mean(1)
        g=torch.Generator().manual_seed(SEED_BASE+31)
        diffs=[]
        for _ in range(200):
            idx=torch.randint(0,o_t,(o_t,),generator=g)
            diffs.append(float(acc_t[idx].mean()-acc_s[idx].mean()))
        lo,hi=float(np.percentile(diffs,2.5)),float(np.percentile(diffs,97.5))
        row={"protocol":proto,"task":t,"n_old":o_t,"teacher_top1":m1["teacher_top1"],
             "student_top1":m1["student_top1"],"teacher_minus_student_boot_mean":float(np.mean(diffs)),
             "boot_lo":lo,"boot_hi":hi,"profile_mse":m1["profile_mse"],
             "profile_above_floor":bool(m1["profile_mse"]>FLOOR),
             "degenerate_frac":m1["degenerate_frac"],"top1_agreement":m1["top1_agreement"],
             "old_to_new_takeover":m1["old_to_new_takeover"],"gamma_half_frac":m1["gamma_half_frac"],
             "sign_agreement":m1["sign_agreement"],"centered_score_rms":m1["centered_score_rms"],
             "held_profile_mse":mh["profile_mse"],"held_teacher_top1":mh["teacher_top1"],
             "held_student_top1":mh["student_top1"],"Z_sha256":Z,
             "A_fingerprint_match":True,"status":"OK"}
        rows.append(row)
        if hi<0: row["status"]="FAIL_TEACHER_UNRELIABLE"
        elif m1["profile_mse"]<=FLOOR or m1["degenerate_frac"]>0.05: row["status"]="FAIL_SCORE_ALREADY_CLOSED"
        continue

# Stage 0C gradient for rows passing 0B
for row in rows:
    if row["status"]!="OK": continue
    proto,t=row["protocol"],row["task"]
    cur=load(os.path.join(BASE,"r346_stage0b_attempt2","capsules",proto,f"task{t:02d}"))[1]
    prev=load(os.path.join(BASE,"r346_stage0b_attempt2","capsules",proto,f"task{t-1:02d}"))[1]
    off=cur["task_offset"].tolist(); o_t=off[t]; nc=10 if proto=="P0" else 5
    A=build_A(cur,trainable=True)
    pre_m=prev["old_means"].float(); pre_c=prev["old_covs"].float()
    fit=gen_support(pre_m[:o_t],pre_c[:o_t],K=10000,offset=0)
    hold=gen_support_alt(pre_m[:o_t],pre_c[:o_t],K=128)
    # teacher frozen from prev stats and paired z_old
    zold=cur["z_old_pairs"].float(); labs=cur["pair_labels"].long()
    cm=[];cc=[]
    for j in range(o_t,o_t+nc):
        z=zold[labs==j]; cm.append(z.mean(0)); cc.append(torch.cov(z.t()))
    means_T=torch.cat([pre_m[:o_t],torch.stack(cm)],0)
    covs_T=torch.cat([pre_c[:o_t],torch.stack(cc)],0)
    invs_T=torch.cat([prev["covs_inverted"].float()[:o_t],covs_to_inverted(torch.stack(cc),normalize=True)],0)
    meta=load(os.path.join(BASE,"r346_stage0b_attempt2","capsules",proto,f"task{t:02d}"))[0]["meta"]
    ca=cur["class_ca_states"].float()
    with torch.no_grad():
        teacher_hold=centered_profile(scores_for(meta,hold.reshape(-1,S),means_T,invs_T,ca)).reshape(o_t,128,-1).detach()
    # student stats differentiable through A(fit)
    Kfit=fit.shape[1]
    Y=A(fit.reshape(-1,S)).reshape(o_t,Kfit,S)
    mu=Y.mean(1); cov=torch.cov(Y[0].t()) if False else None
    covs=[]
    for c in range(o_t):
        z=Y[c]; covs.append(torch.cov(z.t()))
    cov_stack=torch.stack(covs,0)
    # official processing: shrink(3), norm, inv
    proc=[]
    for cv in cov_stack:
        d=cv.shape[0]; I=torch.eye(d); dm=torch.diagonal(cv).mean()
        c=cv+3*dm*I+1e-8*I
        sd=torch.sqrt(torch.diagonal(c)+1e-12)
        c=c/(sd[:,None]*sd[None,:]+1e-12)
        proc.append(torch.linalg.inv(c))
    inv_S=torch.stack(proc,0)
    means_S=torch.cat([mu,cur["old_means"].float()[o_t:]],0)
    invs_S=torch.cat([inv_S,cur["covs_inverted"].float()[o_t:]],0)
    # reproduce saved old-class post moments
    with torch.no_grad():
        m_err=float((mu-cur["old_means"].float()[:o_t]).abs().max())
    if m_err>1e-2:
        grad_rows.append({"protocol":proto,"task":t,"status":"POST_MOMENT_PARITY_FAIL","max_mean_err":m_err})
        continue
    def loss_dsp(Hs,Ht):
        d=Hs-Ht
        return (d*d).sum(-1).mean()/float(Hs.shape[-1])
    # full gradient
    Yh=A(hold.reshape(-1,S)).reshape(o_t,128,S)
    # student scores need means/invs; for held-out queries we do not recompute stats (fit nodes define stats)
    s_h=scores_for(meta,Yh.reshape(-1,S),means_S,invs_S,ca).reshape(o_t,128,-1)
    q_s=centered_profile(s_h)
    L=loss_dsp(q_s,teacher_hold)
    A.zero_grad(set_to_none=True)
    L.backward(retain_graph=True)
    g_full=torch.cat([p.grad.detach().flatten() for p in A.parameters() if p.grad is not None])
    # query-only gradient (stats detached)
    A.zero_grad(set_to_none=True)
    L_q=loss_dsp(centered_profile(scores_for(meta,Yh.reshape(-1,S),means_S.detach(),invs_S.detach(),ca).reshape(o_t,128,-1)),teacher_hold)
    L_q.backward()
    g_q=torch.cat([p.grad.detach().flatten() for p in A.parameters() if p.grad is not None])
    g_stats=g_full-g_q
    # base adapter objective
    A.zero_grad(set_to_none=True)
    yhat=A(zold)
    base=F.mse_loss(yhat,zold*0+cur["z_new_pairs"].float())+1.0*loss_ac(yhat,1.0)[0]
    base.backward()
    g_base=torch.cat([p.grad.detach().flatten() for p in A.parameters() if p.grad is not None])
    ratio=float(g_full.norm()/max(g_base.norm(),1e-12))
    cos=float(F.cosine_similarity(g_full.unsqueeze(0),g_base.unsqueeze(0)).item())
    # held-out directional derivative (manual clone, no optimizer.step)
    with torch.no_grad():
        A2=build_A(cur,trainable=True)
        for p,gg in zip(A2.parameters(),g_full): p.data.sub_(1e-3*gg/(g_full.norm()+1e-12))
        s2=scores_for(meta,torch.cat([A2(x.unsqueeze(0)) for x in hold.reshape(-1,S)],0),
                      means_S.detach(),invs_S.detach(),ca)
        L2=loss_dsp(centered_profile(s2).reshape(o_t,128,-1),teacher_hold)
    grad_rows.append({"protocol":proto,"task":t,"status":"OK" if torch.isfinite(g_full).all() and g_full.norm()>0 else "FAIL_GRADIENT_PATH",
                      "dsp_loss":float(L.detach()),"grad_norm":float(g_full.norm()),
                      "grad_query_norm":float(g_q.norm()),"grad_stats_norm":float(g_stats.norm()),
                      "base_grad_norm":float(g_base.norm()),"ratio":ratio,"cosine":cos,
                      "held_loss_before":float(L.detach()),"held_loss_after_step":float(L2.detach()),
                      "held_direction_delta":float(L2.detach()-L.detach()),
                      "post_moment_max_err":m_err})

pd.DataFrame(rows).to_csv(os.path.join(OUT,"stage0b_boundary_metrics.csv"),index=False)
pd.DataFrame(grad_rows).to_csv(os.path.join(OUT,"stage0c_gradient_metrics.csv"),index=False)
pd.DataFrame(block_rows).to_csv(os.path.join(OUT,"blocked_boundaries.csv"),index=False)
verdict="INCONCLUSIVE"
n_bad=sum(1 for r in rows if r["status"]=="FAIL_TEACHER_UNRELIABLE")
frac_bad=(n_bad/len(rows)) if rows else 0.0
if frac_bad>0.5: verdict="FAIL_TEACHER_UNRELIABLE"
elif any(r["status"]=="FAIL_SCORE_ALREADY_CLOSED" for r in rows): verdict="FAIL_SCORE_ALREADY_CLOSED"
elif rows and all(r["status"]=="OK" for r in rows) and grad_rows:
    if any(g.get("status")!="OK" for g in grad_rows): verdict="FAIL_GRADIENT_PATH"
    else: verdict="PASS_DSP_OFFLINE_FEASIBILITY" if all(g.get("held_direction_delta",1)<0 for g in grad_rows) else "FAIL_GRADIENT_PATH"
if verdict=="INCONCLUSIVE" and grad_rows and all(g.get("status")=="OK" for g in grad_rows):
    n_neg=sum(1 for g in grad_rows if g.get("held_direction_delta",1)<0)
    verdict="FAIL_GRADIENT_PATH" if n_neg < len(grad_rows) else "PASS_DSP_OFFLINE_FEASIBILITY"
json.dump({"verdict":verdict,"n_boundaries":len(rows),"n_gradient":len(grad_rows),
           "teacher_unreliable_fraction":frac_bad,
           "floor":FLOOR,"degenerate_threshold":DEGENERATE,
           "rows":rows,"grad_rows":grad_rows,"blocked":block_rows},
          open(os.path.join(OUT,"dsp_offline_result.json"),"w"),indent=1,sort_keys=True)
print(json.dumps({"verdict":verdict,"n":len(rows),"n_grad":len(grad_rows),
                  "teacher_minus_student":[round(r["teacher_minus_student_boot_mean"],4) for r in rows],
                  "profile_mse":[round(r["profile_mse"],5) for r in rows],
                  "held_delta":[round(g.get("held_direction_delta",float('nan')),5) for g in grad_rows]},indent=1))
