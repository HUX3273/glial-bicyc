import json, statistics as st
A=json.load(open("/tmp/r330_aggregate.json"))
for pr in ("P0","P3"):
    K=10 if pr=="P0" else 20
    pair=A["('%s', 'C017_minus_C016')"%pr]
    print("==",pr)
    for ch in ("cos_CE_D_mean","chi_pulled_k8","chi_post_k8",
               "transport_support_error_mean","gaussian_mean_err_norm_mean","gaussian_cov_err_fro_mean"):
        vals=[(t, pair[ch][str(t)]["mean"], pair[ch][str(t)]["signs"]) for t in range(5,K)]
        absmed=st.median([abs(v) for _,v,_ in vals if v is not None])
        onset=None
        for t,v,s in vals:
            if v is None: continue
            pos=sum(1 for x in s if x>0); neg=sum(1 for x in s if x<0)
            if abs(v)>=absmed and max(pos,neg)>=2:
                onset=t; break
        print("  %-34s onset=%s median|d|=%.4f  %s" % (ch,onset,absmed,
              " ".join("t%d:%+.3f"%(t,v) for t,v,_ in vals)))
