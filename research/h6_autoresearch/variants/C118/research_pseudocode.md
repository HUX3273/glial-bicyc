# C118 — CSWR statement-level pseudocode

## Module `src/approach/h6_c118_cswr.py`

```
ENV_FLAG = "GLIA_H6_C118"
JITTER_REL = 1e-4; DIAG_EPS = 1e-8; FALLBACK_MIN_WEIGHT_MEAN = 1e-6

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "") == "0": return False
    return bool(getattr(cfg, "use_old_support_weighted_refit", False))

function _precision_logdet(cov):
    try:
        c = sym(cov); L = cholesky(c + 1e-12 I)
        logdet = 2 sum(log(diag(L))); prec = cholesky_inverse(L); prec = sym(prec)
        if finite(prec) and finite(logdet): return (prec, logdet, True)
    except: pass
    try:
        vals, vecs = eigh(sym(cov)); vals = clamp_min(vals, 1e-8)
        logdet = sum(log(vals)); prec = sym(vecs diag(1/vals) vecs^T)
        if finite: return (prec, logdet, True)
    except: pass
    return (zeros, 0, False)

class OldSupportModel(means (C,S), covs (C,S,S)):
    validate shapes/finite/positive counts
    cs = sym(covs); dg = mean_c diag(cs) clamp 1e-8
    reg = cs + (1e-4*dg + 1e-8) I
    for c in range(C):
        prec_c, logdet_c, ok = _precision_logdet(reg[c]); if not ok: raise
    log_const_c = -0.5 * (S log(2pi) + logdet_c)

    function weights(z_old):
        z = detach(z_old.float()); B = len(z)
        if B<1 or dim mismatch: return ones(B), stats(fallback=True)
        try:
            diff = z[:,None,:] - means[None,:,:]              # (B,C,S)
            proj = einsum("bcs,cst->bct", diff, prec)         # (B,C,S)
            quad = clamp_min(sum(proj*diff, -1), 0)           # (B,C)
            logp_c = log_const[None,:] - 0.5*quad
            log_p = logsumexp(logp_c, dim=1) - log(C)
            mq = mean(z, 0); zc = z - mq
            covq = (zc^T zc)/(B-1); dq = mean(diag(covq)) clamp 1e-8
            covq = sym(covq) + (1e-4*dq + 1e-8) I
            precq, logdetq, ok = _precision_logdet(covq); if not ok: raise
            log_q = -0.5 * (S log(2pi) + logdetq + sum((zc @ precq)*zc, -1))
            w = sigmoid(log_p - log_q)
            if not finite(w).all() or sum(w) <= 1e-6*B:
                return ones(B), stats(weight_mean=1, weight_max=1, ess=1,
                                      logp_gap=mean(log_p-log_q), fallback=True)
            return w, stats(weight_mean=mean(w), weight_max=max(w),
                            ess=(sum w)^2/(B sum w^2),
                            logp_gap=mean(log_p-log_q), fallback=False)
        except Exception:
            return ones(B), stats(fallback=True)

function build_old_support_model(means, covs):
    try: return OldSupportModel(means, covs)
    except: return None

function weighted_mse(pred, target, weights):
    require same 2-D shapes
    w = weights.to(pred).reshape(-1); if len(w)!=B: return mse_loss(pred,target)
    per_row = mean((pred-target)^2, dim=1)
    return sum(w * per_row) / clamp_min(sum(w), 1e-12)

class WeightStatsAccumulator:
    fields batches, fallback_batches, logp_gap_sum, weight_mean_sum,
           weight_max, ess_sum, loss_sum
    function update(stats, loss_value): accumulate; weight_max = max(weight_max, stats.max)
    function summary():
        return {c118_batches, c118_fallback_batches,
                c118_weight_mean = mean, c118_weight_max, c118_weight_ess_frac = mean,
                c118_logp_gap_mean = mean, c118_weighted_loss_mean = mean}

function telemetry_record(acc, task):
    return {event:"h6_c118_cswr", phase:"boundary_refit", task:task,
            c118_active:1, **acc.summary()}
```

## `bicyc_lebt.Appr` boundary refit (`_adapt_unrouted_quadrature` and `_adapt_routed`)

```
old_means = self.means.clone(); old_covs = self.covs.clone()   # old classes only

# ---- C118 setup (once per boundary) ----
cfg = self._h6_hooks.cfg if self._h6_hooks else None
c118_on = h6_c118_cswr.flag_enabled(cfg)
c118_model = None; c118_acc = WeightStatsAccumulator()
if c118_on:
    c118_model = h6_c118_cswr.build_old_support_model(old_means, old_covs)

for epoch in range(self.nepochs // 2):
    for images, targets in trn_loader:
        z_old, z_new = frozen features
        z_old_to_new = adapter(z_old)   # or A_g(z_old) in routed refit

        # ---- C118 weighted pair loss (only loss_cur changes) ----
        if c118_model is not None:
            w, st = c118_model.weights(z_old)
            loss_cur = h6_c118_cswr.weighted_mse(z_old_to_new, z_new, w)
            c118_acc.update(st, float(loss_cur.detach()))
        else:
            loss_cur = F.mse_loss(z_old_to_new, z_new)

        loss = loss_cur + unchanged support anchor + alpha*loss_ac + optional terms
        loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    lr_scheduler.step()

# ---- C118 telemetry (once per boundary) ----
if c118_on and c118_model is not None:
    rec = h6_c118_cswr.telemetry_record(c118_acc, int(t))
    if hasattr(self, "_apg_emit"): self._apg_emit(rec)

... unchanged QMC transport write and new prototype creation ...
```

## Configuration

```
H6InvariantConfig (append last):
    use_old_support_weighted_refit: bool = False
glia61.candidate_h6_config("H6-AR")["use_old_support_weighted_refit"] = True
```
