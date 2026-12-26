# C055 USIA — Source, Historical and Numerical Evidence

## 1. Source-level facts (worktree base `d10a9abf`, C015 algorithm tree `7dfec324`)

- `src/approach/bicyc.py:31-37` defines `loss_ac(features, beta)`:
  `cov = torch.cov(features.T)`; `cholesky = torch.linalg.cholesky(cov + 1e-6 * I)`;
  `loss = -torch.clamp(ch_diag, max=beta).mean()`. No safe-Cholesky fallback exists here.
- `src/approach/bicyc_apg.py:950-952` (active H6-AR `train_backbone` loop):
  `if self.alpha > 0: ac, _ = loss_ac(features_cls, self.beta); total_loss = total_loss + self.alpha * ac`.
- `features_cls = route_gradient(features, P)` (`apg_geometry.GradientPrecondition`): forward
  identity, backward `grad_input = grad_output @ P.T`; both CE and `loss_ac` share this tensor,
  so APG preconditioning acts on the anti-collapse gradient as well.
- `run_h6_reset.py` runner argv fixes `--alpha 1.0 --beta 1.0`, `--lr 0.1`, `--lr-backbone 0.01`,
  `--lr-adapter 0.01`, `--momentum 0.9`, `--weight-decay 5e-4`; `FROZEN_H6_EFF` fixes
  `GLIA_LEBT_START_TASK=5`; `bicyc_lebt.pre_train_process` sets `self.lebt_active = (lebt_mode and t >= 5)`.
- `src/approach/glia61/config.py` `candidate_h6_config("H6-AR")` is the only dispatch point for
  candidate flags; `FROZEN_H6_EFF` and `run_h6_reset.py` config hash keys are untouched.
- Source-snapshot audit (`autoresearch-evidence` branch, candidates C001–C054): `bicyc.py` was
  modified only by C027 (cycle helper); no candidate changed any `loss_ac(` call in
  `bicyc.py` / `bicyc_apg.py` / `bicyc_lebt.py`. `mechanism_fingerprints.json` contains zero
  hits for `logdet`, `log det`, `uniformity`, `hyperspherical`.

## 2. Canonical failure evidence (verified matrices)

- C015 10ep seed0 (`autoresearch-lifecycle/verify/7dfec3241f23/result.json`):
  P0 `+1.44 / +0.469 / +1.73`, coverage 8/10, failing terminals t5 `-0.3`, t9 `-2.0`;
  P3 `+1.94 / +0.909 / +0.74`, coverage 16/20, failing t8 `-0.8`, t13 `-2.0`, t14 `-2.4`,
  t19 `-2.6`. Birth/tag diagonals: P0 t5 `-1.2`, t9 `-2.0`; P3 t14 `-4.2`, t19 `-2.6`.
- C015 30ep seed0 (`autoresearch-evidence`, `C015/30ep/result.json`):
  P0 `+0.02 / +0.268 / -0.43`, coverage 5/10; P3 `+1.35 / +0.346 / +0.28`, coverage 13/20.
- C051 30ep seed0: P0 `-0.15 / +0.229 / -0.35`, coverage 5/10, LEBT-era diag deltas
  t5 `-0.4`, t6 `-3.3`, t7 `-0.4`, t8 `-1.4`, t9 `-1.2`; P3 `+1.53 / +0.363 / +0.67`,
  coverage 13/20.
- C053 (RAH, radial-equalized CE head) 10ep: P0 `+1.38 / +0.453 / +1.75` cov 8/10, P3
  `+1.61 / +0.935 / +0.48` cov 15/20; LEBT-era diag deltas barely moved (P0 t9 `-2.2`,
  P3 t19 `-3.2`) — radial equalization at the CE logits did not fix LEBT-era acquisition and
  left backbone `loss_ac` untouched.
- C042 (removed adapter `loss_ac` in boundary fit only) 10ep: P0 `+1.07 / +0.26 / +2.01`
  cov 7/10, P3 `+1.79 / +0.879 / +0.60` cov 15/20 — confirms boundary `loss_ac` differs from
  backbone `loss_ac` and shows variance-target effects on retention.
- Raw covariance/first-moment facts: C015 30ep within-class trace P0 273.6 -> 605.2 (2.2x),
  P3 325.8 -> 1984.6 (6.1x) with between-class scatter flat (cited in C054 design and
  `RESEARCH_KNOWLEDGE.md`); R10 ledger `s2_mean` spans 4.41–15.42; `bicyc_lebt.py` C13 comments
  record raw-feature MSE scale growth 3.4x (T10) / 6x (T20).

## 3. Local CPU numerical sanity checks (not formal evidence)

Executed on local CPU (`torch 2.15.0+cpu`) before implementation; used only to validate
mathematical properties and reject inert doses:

| Check | Parent `loss_ac` | C055 `L_USIA` (gain 1 unless noted) |
|---|---|---|
| Orthogonal rotation difference | `7.72e-2` | `5.96e-8` |
| Global scale 10x value difference | `1.21e-1` | `5.96e-8` |
| 4x-scaled Gaussian cloud feature grad norm | `0.0000` (clamped at beta) | `0.0004` (non-zero) |
| Exact rank-1 covariance (torch 2.15 CPU) | `torch.linalg.cholesky` raised `LinAlgError` | finite loss `-0.0652`, finite grad |
| Gain needed to match parent active grad norm | — | 1.3–4.3 across reference clouds -> fixed `gain=3.0` |

An 8-task 64-D toy continual learner (CE + `2.95 MSE(f, z_old)` anchor + anti-collapse; not a
substitute for formal H6 runs) gave: parent second moment `1.82 -> 3.09`, mean birth `55.55`,
final `44.91`; C055 `gain=3` second moment `1.12 -> 2.53`, mean birth `65.13`, final `46.30`
(reduced norm growth with higher birth and final accuracy in the toy). These are directional
sanity checks only; formal gate outcomes are decided exclusively by Controller GPU runs.

## 4. Historical dedup summary

Nearest mechanisms and distinctions:
- C042: boundary-adapter `loss_ac` removal (no backbone edit, no replacement functional).
- C053: CE logit radial equalization (backbone `loss_ac` unchanged).
- C054: eval-time tangent covariance state edit (`covs_inverted` only).
- C016/C043/C046: readout covariance gauge/pooling/trace edits, not training loss.
- C045/C047/C051: `L_new2old` anchor geometry/reweighting, not anti-collapse.
