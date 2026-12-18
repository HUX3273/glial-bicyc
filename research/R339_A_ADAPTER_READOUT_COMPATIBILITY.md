# R339 — A-adapter support mismatch and readout-consistent Gaussian margin design

Date: 2026-12-18
Brain branch: `brain/r338-h6-mathematical-reconstruction`
Executor evidence base: `executor/h6-autoresearch @ e2cb8be628b6aff47cf8944d5472a8768446ae50`.
Status: **research hypothesis + offline validation specification; no algorithm implementation or training authorized by this document.**

## 1. Research question and evidence chain

The present accuracy bottleneck should not be attacked by another change to D-anchor loss, APG strength, spectral basis, onset or a scalar transport dose. Those families have extensive negative evidence:

- C018 predictive-Fisher D metric: 200ep P0 `+0.050 / -0.006 / -2.417`; P3 `+0.003 / -0.348 / -4.720` (delta A_last/A_inc/F_last). It improves forgetting but not acquisition.
- C019 APG-off: 200ep P0 `-0.077 / -0.070 / -1.853`; P3 `-0.387 / -0.454 / -3.697`. Removing APG does not recover acquisition.
- C020 posterior KL: 30ep P0 `-1.700 / -0.879 / +6.633`; P3 `+2.120 / +0.970 / +5.420`.
- C021 dose-matched posterior KL: 30ep accuracy remains negative on both protocols; F advantage returns close to zero.
- C022 angular D-anchor: 30ep gives accuracy increases but F worsens; terminal-task coverage is only 5/10 P0 and 13/20 P3, below the R338 80% promotion gate. Its early task deficits are substantial.
- C023 was aborted before it produced a summary; no performance conclusion is allowed.

The remaining unaddressed H6 operation with a structurally different role is the task-boundary **A adapter and its push-forward of stored old-class Gaussian distributions**.

### 1.1 Source facts

In `src/approach/bicyc_lebt.py::_adapt_routed`:

1. The adapter A is warm-started from the adapter trained during backbone learning.
2. During task-boundary fitting it sees only current-task images, with frozen features `z_old = old_model(images)` and `z_new = model(images)`.
3. Its direct fit objective is `MSE(A_g(z_old), z_new)` (+ existing AC term when active).
4. After this fit, the same adapter is extrapolated to *every old class Gaussian*: samples are drawn from each stored `(means[c], covs[c])`, passed through A, and used to replace that class's mean/covariance.
5. The final classifier then evaluates all classes using the normalized Mahalanobis path from `src/approach/bicyc.py::eval`.

Thus the support on which A is optimized (current-task image features) is not the support on which A is used (all stored old-class distributions). This is a concrete train/use distribution mismatch, not a generic “geometry inconsistency” claim.

The official readout used by the frozen runner is confirmed by `fsccl74/run_h6_reset.py`: it passes `--normalize`, and the runner's evaluation patch calls the official `bicyc.py::eval` path. The exact final readout is:

```
u(z) = F.normalize(z)
m_c = u(mu_c)
S_c = Sigma_c + 3 * tr(Sigma_c)/S * I + 1e-8 I
R_c = diag(S_c)^(-1/2) S_c diag(S_c)^(-1/2)
P_c = inverse(R_c)
d_c(u) = (u - m_c)^T P_c (u - m_c)
prediction = argmin_c d_c(u)
```

Here `S=64`. The current-task class Gaussians and A-transported old-class Gaussians enter this same readout. In the runner, the adapter-stage `self.shrink` defaults to 0; the final hard-coded `shrink_cov(cov, 3)` is therefore the material shrink in the classifier.

### 1.2 What the old A-side attempts did and did not test

The historical ECAF-R branch (`fsccl73-functional-consequence-memory`) contains important falsification results:

- **ECAF-R5 support NLL:** trained on old Gaussian pseudo-features using `-log pi_c(D(A(z)))`. It placed the output back through frozen D and evaluated the old-class posterior. This is not the final current-space classifier; D can undo part of A's deformation. R5's A support loss caused severe task-0 collapse at its stronger setting. The result rejects that particular `D∘A` old-posterior objective, not every A-side readout objective.
- **ECAF-R2 W2:** matched old Gaussian distributions through `D(A(z))`. The reported loss fell, but class separability collapsed (`sep_all` ended near 0.246). This exposes a non-identifiability: a deformation by A can be undone by D, so the composite target can be met while A's actual readout geometry is wrong.
- **ECAF-R3 pairwise relation:** evaluated old-class pairwise Gaussian Mahalanobis relation directly on A outputs, but used a raw-space affine-invariant relation and only old-old pairs. At 30ep its `sep_all` became worse than baseline (end 0.464 vs 0.506; full arm 0.378). Pairwise capture was nearly inert. The experiment therefore rejects that relation objective; it does not test the actual normalized Mahalanobis readout with old-new competition.

R3's relation
[
J_{cd}=	frac12left[
operatorname{tr}(Sigma_d^{-1}Sigma_c)+
operatorname{tr}(Sigma_c^{-1}Sigma_d)+
delta_{cd}^T(Sigma_c^{-1}+Sigma_d^{-1})delta_{cd}-2S
ight]
]
is invariant to a common invertible affine map ((mu,Sigma)mapsto(Wmu+b,WSigma W^T)). That is a much larger symmetry group than the actual frozen H6 readout.

## 2. Exact readout geometry and the R3 symmetry mismatch

For arbitrary feature vectors, the normalized query is (u(z)=z/|z|). If a linear transformation W is to preserve (u(Wz)) as a common rotation of (u(z)) for every z, then (W^TW=c^2I), i.e. W must be a scalar times an orthogonal matrix.

But the readout also transforms each covariance by diagonal correlation normalization:
[
R(Sigma)=D^{-1/2}left(Sigma+3rac{operatorname{tr}Sigma}{S}Iight)D^{-1/2},
quad D=operatorname{diag}left(Sigma+3rac{operatorname{tr}Sigma}{S}Iight).
]
For generic (Sigma), (operatorname{diag}(QSigma Q^T)) does not commute with a general orthogonal Q. Therefore this normalization is equivariant for signed coordinate permutations, but not for arbitrary rotations. The common generic symmetry of the complete readout is the scalar × signed-permutation subgroup, not all of (GL(S)).

Consequently, a loss invariant to arbitrary invertible affine transforms (R3) can regard two transported Gaussian configurations as equivalent even when the frozen classifier does not. This is a precise reason to measure A's effect in the actual evaluation rule rather than another raw Gaussian distance. It is a mathematical mismatch hypothesis, not proof that it explains R3's negative result.

C018 is also distinct: its predictive Fisher changes the D-anchor metric using fixed stored precision matrices and prototype score sensitivity. It does not differentiate the A push-forward of old ((mu,Sigma)) through the complete `shrink → correlation normalization → inverse` readout-state construction.

## 3. Provisional candidate family: readout-consistent Gaussian margin (RCGM)

The proposal is to change only the **A-adapter task-boundary objective/update**, leaving backbone CE, D-anchor MSE, APG, LEBT masks, cycle/pair losses, and final readout unchanged.

### 3.1 Distributional inputs

Let old stored class statistics be (G_c^o=(mu_c^o,Sigma_c^o)). Let current-task feature statistics, computed with the frozen current backbone on current-task training data, be (G_j^n=(mu_j^n,Sigma_j^n)).

For old classes, define a deterministic spherical-radial cubature with (2S) points. If (L_cL_c^T=Sigma_c^o):
[
x_{c,pm r}=mu_c^opmsqrt{S},L_c e_r,quad
w_r=rac{1}{2S},quad r=1,ldots,S.
]
These points have exactly the Gaussian's first two moments:
[
sum_r w_r x_{c,r}=mu_c^o,qquad
sum_r w_r(x_{c,r}-mu_c^o)(x_{c,r}-mu_c^o)^T=Sigma_c^o.
]
Map old points through the actual routed adapter (y_{c,r}=A_g(x_{c,r})). Their weighted mean/covariance approximate the first two moments of the nonlinear push-forward (A_{g#}G_c^o). For current classes, use their current-backbone feature statistics (no adapter).

For each class i, compute ((	ildemu_i,	ildeSigma_i)) from the appropriate current or transported cubature/statistical representation, then construct (	ilde m_i,	ilde P_i) using the exact frozen readout operations above.

### 3.2 Pairwise readout margin

For every class c and competitor k≠c, evaluate the actual readout distance difference on cubature query points:
[
q_{c,k,r}=d_k(u(y_{c,r}))-d_c(u(y_{c,r})).
]
For new-class query points use their own current-feature cubature. Define weighted mean and variance:
[
ar q_{ck}=sum_r w_r q_{c,k,r},qquad
v_{ck}=sum_r w_r(q_{c,k,r}-ar q_{ck})^2.
]
The dimensionless standardized margin is:
[
ho_{ck}=rac{ar q_{ck}}{sqrt{v_{ck}+epsilon}}.
]
A positive mean margin means class-c queries are, on average, closer to their own prototype than competitor k; variance measures uncertainty in that ordering. The provisional symmetric objective is:
[
L_{mathrm{RCGM}}=
rac{1}{C(C-1)}sum_{c=1}^{C}sum_{k
e c}
operatorname{softplus}(-ho_{ck}).
]
This is a smooth standardized-margin surrogate for pairwise readout error. It includes old-old, old-new, and new-old comparisons, and directly uses the current readout's normalized means and class-specific precisions. It is not claimed to be an exact classification-error probability.

For interpretation, if a pairwise margin random variable Q has mean m>0 and variance v, Cantelli's inequality gives (P(Qle0)le v/(v+m^2)). The cubature estimate of ((ar q,v)) therefore also supplies a conservative pairwise-risk diagnostic when its estimated mean is positive. The optimization loss uses softplus rather than this piecewise bound because the latter is flat when m≤0.

### 3.3 Gradient path and intended effect

The old-class cubature outputs are functions of A. Thus RCGM's gradient includes:
1. query movement (A_g(x_{c,r}));
2. movement of each transported class mean;
3. change of each transported class covariance;
4. change of the final readout precision through shrinkage, correlation normalization and matrix inversion;
5. competition of every old class against current-task classes, and vice versa.

Unlike C018, it is not a D-backbone metric. Unlike R5/R2, it never applies D after A. Unlike R3, it does not preserve a raw affine-invariant old-old relation; it optimizes margins in the actual current classifier, including old-new class competition.

The original A alignment MSE remains the primary H6 anchor:
[
L_A^{base}=mathbb E_{xsim D_t}|A_g(z_o(x))-z_n(x)|^2.
]
RCGM is only a provisional additional distributional objective. Its gradient scale and its conflict with the base A-MSE must be measured from real saved A states before deciding the exact update rule or coefficient. No arbitrary coefficient is authorized by this document.

## 4. Scientificity, feasibility, novelty — provisional review

### Scientificity

Supported source fact: the A mapping is fitted on current-task feature pairs but then transports all old Gaussian classes. The final readout is known exactly. Historical A-side losses either used D∘A, an old-only posterior, or raw affine-invariant pair relations. RCGM tests a different object: the complete current readout's pairwise decision margins after A's push-forward.

Falsifiers:
- A's cubature push-forward poorly approximates the actual Monte-Carlo transport used by BiCyc.
- The real taskwise readout margin is not associated with old/new terminal accuracy losses.
- RCGM does not improve the actual readout margin, or improves the surrogate while worsening true held-out accuracy.
- Its gradient is consistently antagonistic to A-MSE, or requires a coefficient large enough to destroy the existing alignment.
- The effect exists only in one protocol.

### Feasibility

All required raw inputs exist at task boundary: stored old ((mu,Sigma)), current-task features/labels, A adapter and (P_A). No old raw images or future tasks are needed. The 2S cubature is deterministic and exactly moment-matching; no task index or protocol field enters its construction. Matrix operations should be chunked by query class to avoid materializing a ((C,C,S,S)) tensor.

Risks to measure before implementation:
- nonlinear A may make 2S cubature inaccurate relative to BiCyc's actual Monte-Carlo N=10000 transport;
- covariance inverse gradients may be ill-conditioned despite the exact final shrinkage;
- full all-class pair scoring may be computationally expensive;
- the RCGM gradient may overpower or conflict with A-MSE;
- because the objective is calculated from stored Gaussian approximations, it may optimize model-state geometry rather than actual image-level accuracy.

### Novelty

A bare Gaussian pseudo-sample cross-entropy would be too close to generative replay and is not the novelty claim. The provisional distinction is the **self-consistent push-forward/readout functional**: A determines the transported Gaussian state, that state determines the exact H6 normalized Mahalanobis readout, and the same distributional cubature measures pairwise decision margins across old-old and old-new classes. The design is specifically not the earlier D∘A NLL, raw W2, or affine-invariant J objective.

This is not yet a publication-level novelty claim. A targeted literature review and the offline falsification tests below are required before approving an implementation.

## 5. R330 evidence that can settle the offline questions

The GitHub manifest `research/r330_evidence/MANIFEST.json` states that 270 full task-boundary bundles (~30GB) remain on the server and records per-file SHA256 in `bundle_manifests/`. The task manifests list:
- `transport_adapter_state.pt`
- `backbone_adapter_state.pt`
- `model_state.pt`, `old_model_state.pt`
- `stats_pre.pt`, `stats_post.pt`
- `covs_inverted.pt`
- `router.pt`
- `probe_current.pt`, `probe_old.pt`

These files are server-resident; only their manifests and derived R331-A probe arrays are in GitHub. Do not claim to have read the binary tensors until Executor extracts them.

R331-A count correction: `R331A_MANIFEST.json` reports 18 runtime runs, 18 metadata files, 204 NPZ task-gradient files, 408 NPY Fisher files and 204 validated task records. The report's “P3 5–19 × 3 arms × 3 seeds = 171” line is an incorrect potential-count formula: C016/C017 are inactive before LEBT onset and have no pre-onset task records. The 204 actual entries are the valid probe set; do not call them 216.

## 6. Required offline falsification before an implementation

1. Reconstruct the exact R330 state identity from manifests and file hashes. Compare the instrumented code snapshot to the current H6 source for the A adapter, LEBT wrapper and readout. Document any difference.
2. Load representative and then all eligible P0/P3 task-boundary bundles for B0-H6WEIGHT, C016 and C017. Inspect real tensor keys/shapes rather than assuming the serialization schema.
3. Re-run the actual stored A transport from `stats_pre` with `transport_adapter_state.pt` and router state. Compare 2S cubature ((mu,Sigma)) against the saved `stats_post` Monte-Carlo result. Report classwise relative errors for mean, covariance trace/eigenspectrum, correlation matrix, precision, and final readout scores.
4. Compute pairwise old-old, old-new and new-old margins under the **actual normalized readout**, and compare them with the current R3 raw affine-invariant J relation. Determine whether R3's “good” relation can coexist with poor actual readout margins.
5. Compute RCGM values and A-parameter gradients, plus existing A-MSE gradients, at the same frozen snapshots. Report loss/gradient norms, cosine, conflict fraction, per-class contribution, and P0/P3/task dependence. Do not take optimizer steps.
6. Compare the proposed margin/cubature diagnostics with the per-task accuracy matrices from the same runs. Treat correlation as descriptive; do not make a causal claim.
7. Verify global positive feature-scale invariance, class-permutation equivariance, zero-variance/low-norm stability, finite gradients, and positive definiteness on synthetic states.
8. Record before/after hashes of all loaded parameters and buffers. They must be byte-identical.
9. Stop and report to Brain. **No candidate code modification, no GPU training, no new seed, no 10ep/30ep run, and no 200ep run is authorized by the offline task.**

Only if these tests support the hypothesis will Brain freeze the exact RCGM update rule, decide how to constrain/scale its gradient relative to A-MSE, and issue a separate implementation + 10ep/30ep experiment taskbook. The 200ep gate remains the R338 dual gate: overall three metrics on both protocols plus at least 80% terminal-task accuracy coverage on both protocols.
