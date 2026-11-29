# R1-S3 — LEBT × APG Integration Protocol

Status: formal 10-task matrix running (2026-11-29 23:57); smoke and all four
equivalence/unit checks passed.

## 0. Frozen baseline

| item | value |
|---|---|
| branch | `btapg-r1s3-lebt-apg` |
| baseline commit | `b9cfc1f` (`btapg-r1-implementation`) |
| `main` HEAD | `81ee8d9` |
| merge-base(`main`, baseline) | `81ee8d9` |
| server worktree | `/data/hxz/official_repro/BiCyc_btapg_r1s` |
| data | CIFAR-100, 10×10, 5,000 train / 1,000 test per task |
| protocol | 30 epochs/task, batch 256, `drop_last=True` → 19 updates/epoch, 570/task |
| seed | 1993, 1994 (paired with R1-S) |
| official config | `lamb=1.0`, `lambda_bi=1.0`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=1.0`, `beta=1.0`, `S=64`, `classifier=bayes`, `criterion=ce`, `rotation=true`, `normalize=true`, `use_test_as_val=true` |

`C0` is reused from R1-S only where the data track, code path, seed and
protocol are identical. `C1` is re-run on the R1-S3 worktree because the local
LEBT controller contains a diagnostics-only `probe()` fix relative to the
R1-S server copy.

## 1. Hypothesis

The two mechanisms are assigned different functional channels:

- **LEBT — plasticity/transport channel.** `P_A/P_D` route the A/D adapters and
  the bidirectional distillation losses; they make new-task representation
  enter the old system. LEBT does **not** own a separate backbone optimizer
  step in the audited code.
- **APG — stability channel.** `P_APG` is a soft spectral preconditioner on the
  64-D feature gradient of the new-task CE/anti-collapse path. It is not a
  parameter-space projection and it does not touch classifier, adapter or
  distiller parameters.

The tested update is

\[
\Delta\theta_{\rm fused}=P_{\rm APG}\Delta\theta_{\rm plastic}+\Delta\theta_{\rm transport}.
\]

Because backward through the two feature views is linear, this is implemented
at the feature tensor:

- `transport_aware`: `features_cls = P(features)`, `features_kd = features`;
- `naive`: both feature views are `P(features)`.

This is an honest decomposition of the real code, not an invented parameter
group. The audit is in `IMPLEMENTATION_AUDIT.md`.

## 2. Explicit non-goals

- No Fisher / `U_F` / discriminative-subspace mechanism in this round.
- No change to APG's original `K` update, eigendecomposition, `P=(I+βK)^(-1/2)`
  construction, `top_k=43`, `free_gain=0.5`, `refresh=10`.
- No search over β for a better number. `β=1` and `β=3` are pre-registered
  dose candidates; `β=10` remains only the R1-S reference.
- No claim that APG's activity covariance is the old-class discriminative
  structure. R1-S already showed the isotropic control can match it.

## 3. Arms

| ID | method | purpose |
|---|---|---|
| C0 | official BiCyC | baseline |
| C1 | LEBT (`shared=1`, `R1=off`, `GLIAL=off`) | reproduce plasticity advantage |
| C2b1 / C2b3 | APG-PLASTIC β=1 / 3, no LEBT | weak stability constraint |
| C3b1 / C3b3 | LEBT + transport-aware APG β=1 / 3 | main candidate |
| C4b1 / C4b3 | LEBT + isotropic APG β=1 / 3 | dose-only control for C3 |
| C5b1 | LEBT + naive APG β=1 | channel-separation diagnostic |

`C1off` (fusion wrapper, APG off) and `C2base` (fusion wrapper, LEBT off) are
test-only arms and are never part of the formal table.

## 4. Dose matching for C4

`C4` uses `make_isotropic_operator(P) = scale * I` with

\[
\mathrm{scale}=\sqrt{\frac{\lVert P\rVert_F^2}{S}},
\]

so `||P_iso||_F = ||P||_F` by construction. This is the pre-registered matching
definition. The actual CE/AC feature-gradient ratio
`grad_cls_norm_after / before` is reported from the same run as the audit
metric. The converse is not claimed: Frobenius matching does not guarantee the
same update norm after the backbone Jacobian.

## 5. Run order

1. Unit tests (transport gradient, update/checkpoint, isotropic dose).
2. 2-task smoke: C0, C1, C1off, C2b1, C2base, C3b1, C4b1; one seed.
3. 10-task formal matrix: C0, C1, C2b1, C2b3, C3b1, C3b3, C4b1, C4b3, C5b1 ×
   seeds 1993/1994, on GPUs 2–5 (GPU 0 excluded).
4. Conditional third seed / longer training only if the C3 Gate conditions in
   the task book are met.

## 6. Metrics

Every complete run must provide `A_inc`, `A_last`, `Forgetting`, `cur9`,
`task0`, per-task accuracy, APG `K/P` spectrum, LEBT `P_A/P_D` trace/Frobenius,
per-semantic-group gradient and update norms, and `grad_distill`/`grad_cls`
before/after ratios.

## 7. Gates

- **Gate A**: at least one C3 has a clear two-way gain over C1 (old knowledge
  clearly better, new-task learning essentially retained) and beats C4.
- **Gate B**: C3 improves old knowledge but loses some new-task ability, or C3
  ≈ C4. Diagnose direction/scope/transport before expanding.
- **Gate C**: no stable gain over C1, or only an ordinary stability–plasticity
  trade-off without beating isotropic. Stop expanding this implementation.
