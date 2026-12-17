import json, statistics as st, glob, os
D="/data/hxz/fsccl74_h6_autoresearch/runs/_r330_probes/"
for pr in ("P0","P3"):
    K=10 if pr=="P0" else 20
    print("==",pr)
    for prefix in ("chi_pulled_k","chi_post_k","a_pulled_k"):
        for k in (2,4,8,16,32,64):
            deltas=[]
            for t in range(5,K):
                ds=[]
                for s in (0,1,2):
                    a=json.load(open(D+f"{pr}_C016_s{s}.json")); b=json.load(open(D+f"{pr}_C017_s{s}.json"))
                    ra=next((x for x in a["tasks"] if x["task"]==t and x.get("available")),None)
                    rb=next((x for x in b["tasks"] if x["task"]==t and x.get("available")),None)
                    if ra and rb and ra.get(prefix+str(k)) is not None and rb.get(prefix+str(k)) is not None:
                        ds.append(rb[prefix+str(k)]-ra[prefix+str(k)])
                if ds: deltas.append((t,st.mean(ds),sum(1 for x in ds if x>0),sum(1 for x in ds if x<0)))
            negtasks=sum(1 for _,v,p,n in deltas if v<0 and n>=2)
            postasks=sum(1 for _,v,p,n in deltas if v>0 and p>=2)
            print("  %-16s k%-2d  tasks_neg=%2d tasks_pos=%2d  mean_end_t%d=%+.4f" % (prefix,k,negtasks,postasks,K-1,deltas[-1][1] if deltas else 0))
