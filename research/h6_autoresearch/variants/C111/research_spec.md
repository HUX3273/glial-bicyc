# C111 — PVQ-FNIR: Functional-Nullspace Innovation Reinvestment

Variant A (`variant_worktrees[0]`), candidate **C111**, task `evolve_C111_01_b2921524`
(generation 1), base `09f9b2352a684f4dbdde5efc00e7fa7b6478ed5d`
(= C074 TTFC `3e2b5361` + harness sync `320acf09`).

Lineage: C015 → C074 TTFC → **C101 PVQ** (`08d06ee8`, ported into this worktree as the
frozen readout parent per Brain design) → **C111 FNIR** (this candidate).
Source of the design: `origin/brain/C111-PVQ-FNIR` @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b`
(`H6_PVQ_FNIR_BRAIN_DESIGN.md`, `H6_PVQ_FNIR_EXECUTOR_TASKBOOK.md`,
`src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py`).
The helper module is copied byte-identically from the Brain branch; production wiring,
telemetry, unittest conversion and config registration are this Worker's work.

## 1. Scientific problem and core hypothesis

H6-AR's only backbone-reaching acquisition objective on a LEBT/APG-active task is the
task-local linear-head cross-entropy on the **APG-routed** feature view
`features_cls = route_gradient(features, P)`: forward is identity, backward multiplies
the CE feature gradient by `P = P_APG_old ∘ P_APG` (symmetric PSD). On H6-AR the operator
is a heavy protection filter: `P_eff ≈ 0.25 P_APG + 0.75 (I − 0.475 Q Q^T)` with
`Q` the top-16 stored old-class between-class directions, plus `(1+βK)^{-1/2}` attenuation
on the high-activity directions and `free_gain·(I−UU^T)` on the complement. The
retention side is carried by the identity-path anchor `L_new2old = MSE(D_g(z_new), z_old)`.

C101 PVQ (eval-only pooled-view readout, `z_pool = 0.5(f(x)+f(flip x))`, normalise then
score once) passed the 10ep screen and at 200ep showed a positive aggregate metric
profile against B0-H6WEIGHT but a task-level decomposition dominated by an **immediate
acquisition deficit**: P0 mean `I = −1.00pp`, `R = +1.22pp`; P3 mean `I = −7.34pp`,
`R = +7.55pp` (P3 task 19 `D = I = −13.8/−15.4pp`). The training trajectory of PVQ is
bit-identical to C074; the deficit is therefore a property of the H6-AR training-side
acquisition path, not of the readout.

**Core hypothesis (C111 FNIR).** Part of the CE gradient that APG suppresses is
*functionally redundant for the stored old-class Gaussian decision margins* yet
*discriminative for the current task*. Reinvesting only this component — bounded by the
APG-suppressed gradient budget, gated by the generalized spectrum of the current-task
empirical CE Fisher against the local old-margin Jacobian Fisher, and confined to the
APG-attenuated eigenspace — should recover immediate acquisition on late tasks while
leaving KD, the AC term, the classifier head, distiller/adapter parameters, LEBT,
Gaussian transport and the PVQ readout untouched, so PVQ's long-horizon relative
retention is preserved.

The causal object is **not** CE/KD conflict (C099/C109), not a new loss term (C110 RGF),
not a fixed-rank LEBT basis (C003/C016/C105), not a boundary/A-map edit
(C106/C073/C030/C037/C090), and not a readout edit (C046/C053/C054/C071/C072/C074/C101).
It is a **functional-sensitivity × current-Fisher decomposition of the APG-attenuated
CE gradient**.

## 2. Manual research requirements (read from lifecycle request)

`task.manual_research` is `null` in this task JSON (the task was claimed at
`2026-12-29T06:41:08Z`). A user manual research request was created 3 minutes later:
`MR-20261229T064436Z-849563` (title "C111 PVQ-FNIR — exact Brain branch bf657daa",
read-only from `autoresearch-lifecycle/manual_research_request.json`; Controller state
`waiting_for_slot`, `wait_reason=existing_auto_task_claimed:evolve_C111_01_b2921524`).
Its requirements were treated as binding user requirements for C111 and are addressed
item by item:

| Requirement (from MR-20261229T064436Z-849563) | How C111 addresses it |
| --- | --- |
| Fix the research question to: keep PVQ's long-horizon relative-retention gain while improving late-task immediate acquisition, without sacrificing early tasks, increasing forgetting, or only optimizing P3. | C111 = exact C101 PVQ readout parent + FNIR on the training-side CE gradient. PVQ readout code is unchanged; KD/AC/heads/transport unchanged. Evaluation reports P0 and P3 separately, per-task diagonal/terminal/I/R/D. |
| Use C101-PVQ as the fixed base, not raw H6, and do not re-prove PVQ as an independent candidate. | Worktree A ports C101 PVQ (`08d06ee8`: `h6_c101_pvq.py`, `bicyc.py` eval branch, telemetry, tests) as the frozen readout parent; C111's only mechanism flag beyond PVQ is `use_functional_innovation_reinvestment`. `H6-AR` and `H6-AR-FNIR` differ from C101 PVQ only by this one flag. |
| Find where "new-task effective information entering the shared representation" is lost; design a training-side change complementary to PVQ. | FNIR acts on the APG-routed CE feature gradient at `bicyc_apg.Appr.train_backbone`; it does not touch the readout. |
| Must distinguish whether the algorithm fixes acquisition, changes later retention, or only shifts the trade-off. | Telemetry `h6_functional_innovation` records per-task activation fraction, APG-suppressed vs correction norm, correction/raw CE cosine, generalized eigen spectrum, old/new Fisher traces/ranks, route-match error, negative-sample fraction and old/new quadratic energies; Controller canonical matrices give per-task `I_t/R_t/D_t`. |
| Avoid mixing "gradient conflict", "basis drift", "Gaussian transport" into one unattributable module. | FNIR is a single isolated operator on the CE-only feature gradient; it does not merge CE/KD (C099/C109), does not rebuild any basis (C003/C016/C105), and does not touch the boundary transport (C107/C108 family is C112, a separate candidate). |
| Do not simply raise CE weight, lower KD weight or turn off APG. | `lambda_bi=2.95`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=1.0`, `beta=1.0`, APG operator and schedule are unchanged. FNIR adds at most the APG-suppressed component norm and is masked to never point against raw CE per sample. |
| Pre-register failure signatures: (a) no APG attenuation, (b) old Fisher full-rank/no useful innovation, (c) current Fisher lacks novel directions, (d) CE safety mask removes most corrections, (e) acquisition improves but retention degrades, (f) active correction but no acquisition change. | All six signatures are observable in the telemetry and listed as falsification conditions §8. |
| Required branch/commit anchors: config `H6-AR-FNIR`; files `src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py`; telemetry `h6_functional_innovation`; source branch `brain/C111-PVQ-FNIR` @ `bf657daa`. | All four anchors are present exactly (see §5, §7). Because the Controller runs `--h6-variant H6-AR` (`stage_config.candidate_variant`), the FNIR switch is enabled on the registered `H6-AR` entry and `H6-AR-FNIR` is an exact identical alias (same precedent as C109/C110); a literal "alias only, H6-AR unchanged" registration would leave FNIR off in formal runs. This is the only deviation from the literal taskbook wording and is documented here. |
| Promotion: strict Official-B0 gates at 10ep/30ep seed0 and 200ep seeds 0/1, plus no F_last / coverage degradation vs exact PVQ parent; no tuning after a failed stage. | §9 experiment plan; all formal runs are Controller-scheduled; Worker runs no GPU training. |

## 3. Historical basis and mechanism-level deduplication

Relevant history (verified from `knowledge_archive/` and `mechanism_fingerprints.json`,
snapshot `ms_84a6b15d31b08609`):

- **C074 TTFC** (`3e2b5361`): 10ep PASS (P0 8/10, P3 16/20), 30ep FAIL (P0 `d_F_last
  −0.23`, cov 7/10; P3 cov 14/20), 200ep FAIL (P0 `d_A_last −0.16`, cov 6/10 both seeds;
  P3 cov 9–10/20 with late-task immediate collapse).
- **C101 PVQ** (`08d06ee8`): 10ep PASS; 30ep FAIL (P0 `d_F_last −0.92`, cov 6/10; P3
  `d_F_last −0.01`, cov 16/20); 200ep positive aggregate metric deltas vs B0-H6WEIGHT
  but P0 cov 6/10, P3 cov 9–10/20; task decomposition `I = −1.00 / −7.34pp`,
  `R = +1.22 / +7.55pp`. `do_not_repeat` forbids re-submitting PVQ *as a coverage fix*;
  C111 does not modify PVQ and does not claim PVQ as its mechanism — PVQ is the frozen
  parent whose acquisition deficit FNIR targets with a new training-side mechanism.
- **C110 RGF** (`6389063a`, failed reference): added a label-aware within/between-class
  angular loss on raw features with weight 1.0; catastrophic 10ep failure (P0
  `−1.45/−1.40/−5.52`, cov 3/10; P3 `−2.00/−3.16/−33.08`, cov 4/20). This shows an
  *additive* full-rank feature-shaping loss is destructive; FNIR is not additive: it
  changes no loss value, only reallocates a bounded part of the existing CE gradient.
- **C109 SCC** (`fb8c6940`, sibling): symmetric removal of opposing CE/KD feature
  gradient components; 10ep six positive deltas but P3 cov 14/20. FNIR does not touch
  the KD gradient at all.
- **C099 Pareto** (`6a7d402f`): norm-preserving minimum-norm CE/KD merge; 10ep cov
  6/10 & 15/20; its own telemetry showed positive mean CE/KD cosine, so the conflict
  premise was false.
- **C065/C034** one-sided PCGrad/TCP-APG, **C019** APG-off, **C087/C088/C089** APG
  operator edits, **C093 DABC** clip-budget reallocation: all failed coverage; none
  decomposes the *attenuated* CE gradient by old-readout functional sensitivity.
- **C003/C016/C105** fixed old-class routing bases; **C094–C098/C100–C103** anchor/readout
  metric edits; **C104 UAC** unrouted anti-collapse (near miss P3 15/20): none uses
  the local Jacobian of the stored old-class Mahalanobis decision margin or the
  current-batch empirical CE Fisher.

7-field fingerprint for C111:
1. failure_source: APG suppresses a large part of the CE feature gradient along
   old-class-protected directions; the task-local linear-head CE cannot distinguish
   directions that are functionally invisible to old Gaussian margins from directions
   that move old decision boundaries.
2. core_hypothesis: reinvesting the APG-attenuated CE component filtered by the
   generalized spectrum of current-task empirical CE Fisher vs stored old-margin
   Jacobian Fisher recovers acquisition without touching retention objectives.
3. intervened_mechanism: `bicyc_apg.Appr.train_backbone` CE-only feature gradient at the
   shared 64-D tensor (temporary backward hook), using the exact APG operator `P_np`
   and stored `means`/`covs_inverted`.
4. key_math_change: `g_corr = D_att R^{-1/2} Q diag(h_k) Q^T R^{1/2} g_lost`,
   `g_lost = D_att g_CE`, `h_k = λ_k/(1+λ_k)`, bounded by `||g_lost||` and masked by
   per-example CE dot product; `g_CE,new = g_routed + g_corr`.
5. expected_path: restores suppressed CE energy only in directions with high current
   Fisher / low old-margin Fisher ratio, lifting late-task diagonal accuracy `I_t`
   while KD/AC/adapter/readout paths stay bit-identical.
6. falsifying_prediction: no APG attenuation (`fnir_lost_norm ~ 0`), or no generalized
   innovation (`fnir_max_gen_eig`/`fnir_mean_gate ~ 0`), or negative-sample mask removes
   corrections (`fnir_negative_sample_frac ~ 1`), or active correction with no
   late-task `I_t`/coverage improvement, or retention degradation.
7. verification_result: engineering/Stage-0 CPU verification only in this round; formal
   10ep/30ep/200ep results are Controller-owned and not yet available.

## 4. Mathematical derivation

Let `z ∈ R^S` (`S=64`) be the shared raw feature tensor, `y ∈ {0..C-1}` the current-task
label, `W ∈ R^{C×S}` the linear CE head (no bias; `smoothing=0`), and
`p_i = softmax(W z_i)`. The mean-reduced CE feature gradient is exact:

```
g_i = W^T (p_i − e_{y_i}),        g_CE = (1/B) Σ_i g_i.
```

Because CE reads `route_gradient(z, P)` (identity forward, backward `· P^T`), the
backbone receives `g_routed = P^T g_CE` and `g_CE = P g_routed` for symmetric PSD `P`.
The APG-suppressed component is

```
P = U diag(p_k) U^T,   D_att = U diag((1 − p_k)_+) U^T,   g_lost = D_att g_CE.
```

### 4.1 Old-readout functional sensitivity

Stored old classes have means `μ_c` and readout precisions `Λ_c = covs_inverted[c]`
(`inv(norm_cov(shrink_cov(Σ_c,3)))`), with `u_c = μ_c/||μ_c||`, `m_j = μ_j/||μ_j||`.
The canonical readout score is `q_j(u) = (u − m_j)^T Λ_j (u − m_j)`. For each old class
`c`, the nearest competitor is `j(c) = argmin_{j≠c} q_j(u_c)` (since `q_c(u_c)=0`), and
the local decision margin is `m_c(u) = q_{j(c)}(u) − q_c(u)`. At `u = u_c`, `∇_u q_c = 0`
and `∇_u m_c = 2 Λ_{j(c)} (u_c − u_{j(c)})`. Pulling back through `u = z/||z||` at
`z = μ_c` gives the row Jacobian

```
J_c = (1/||μ_c||) (I − u_c u_c^T) · 2 Λ_{j(c)} (u_c − u_{j(c)}),
F_old = (1/C_old) Σ_c J_c^T J_c  (symmetric PSD, S×S).
```

`F_old` measures which feature directions locally move the actual stored Gaussian
decision boundaries. It uses only stored sufficient statistics (no replay, no images,
no task id).

### 4.2 Current-task empirical CE Fisher

`F_new = (1/B) Σ_i g_i g_i^T` (exact, analytic, no extra backward pass). Both matrices
are trace-normalised (`F̄ = F/tr(F)`); the old metric is floored isotropically:

```
R = F̄_old + I/S,   A = R^{-1/2} F̄_new R^{-1/2} = Q diag(λ_k) Q^T,
h_k = λ_k / (1 + λ_k) ∈ [0, 1).
```

A direction with large `λ_k` carries strong current-task discriminative gradient
energy per unit old-readout sensitivity; `h_k` is a smooth, parameter-free gate with no
rank cutoff, task index or protocol constant.

### 4.3 Bounded reinvestment

```
g_corr = D_att R^{-1/2} Q diag(h_k) Q^T R^{1/2} g_lost,
g_corr ← g_corr · min(1, ||g_lost||_F / ||g_corr||_F),
g_corr[i,:] ← 0  if  <g_CE[i,:], g_corr[i,:]> < 0,
g_CE,new = g_routed + g_corr.
```

Properties: (i) `||g_corr||_F ≤ ||g_lost||_F`; (ii) the outer `D_att` keeps the
correction inside the APG-attenuated eigenspace, so APG-amplified axes are never
reinjected; (iii) the per-example safety mask prevents any sample's correction from
opposing its own raw CE descent; (iv) `h_k ∈ [0,1)` bounds the spectral gain; (v) the
correction is a detached constant added to the shared feature gradient through a
temporary backward hook, so head, distiller, adapter and all parameter-gradient paths
are unchanged except the backbone's feature gradient; (vi) fail-closed: non-linear or
smoothed head, non-finite gradients, non-symmetric `P` (`sym_err > 1e-4`), route
mismatch (`route_rel > 2e-3`), zero Fisher trace, or any exception → zero correction
with a numeric reason code, never a crash.

## 5. Mechanism path and code mapping

- `src/approach/h6_functional_innovation.py` (new; byte-identical to Brain branch
  `bf657daa`): `old_readout_margin_fisher`, `empirical_ce_fisher`,
  `functional_innovation_reinvestment`.
- `src/approach/bicyc_apg.py`:
  - imports the helper;
  - `pre_train_process` clears `_fnir_old_cache` / `_fnir_acc`;
  - `train_backbone`: after `cls_loss`/KD/AC and before `total_loss.backward()`, when
    `_fnir_enabled()` and `t > 0` and `features.requires_grad` and the APG plastic
    route actually ran (`features_cls is not features and features_kd is not features`),
    calls `_fnir_apply_correction(...)`, which computes `g_routed = autograd.grad(cls_loss,
    features, retain_graph=True)`, builds/caches `F_old` from `self.means`,
    `self.covs_inverted`, `self.is_normalization`, calls the helper, and appends
    `features.register_hook(grad → grad + g_corr)` to the existing `handles` list
    removed in the existing `finally` block;
  - emits `{"event": "h6_functional_innovation", ...}` at profile batches and a
    `phase="task_end"` aggregate (activation/fail-closed fraction and means of norms,
    cosines, generalized spectrum, old/new Fisher traces/ranks and energies).
- `src/approach/h6_c101_pvq.py` (new, ported verbatim from C101 `08d06ee8`), with the
  C101 PVQ branch in `src/approach/bicyc.py` and telemetry in
  `src/approach/bicyc_lebt_apg.py` (frozen readout parent).
- `src/approach/h6_invariant_ops.py`: appends
  `use_functional_innovation_reinvestment: bool = False` as the final dataclass field.
- `src/approach/glia61/config.py`: `H6-AR` carries the PVQ + TTFC + FNIR flags;
  `H6-AR-FNIR` is an exact identical copy; `H6-AR-FNIR` added to
  `candidate_h6_config_ids()`.
- `src/approach/pgq_state.py`: `VARIANT_TO_MODE["H6-AR-FNIR"] = "qmc_gaussian_closure"`.
- `fsccl74/run_h6_reset.py`: `H6-AR-FNIR` added to the `GLIA_H6_RUN_SEED` and PGQ
  diagnostic allowlists.
- `tests/test_h6_functional_innovation.py` (new, unittest, 11 tests) and
  `tests/test_h6_c101_pvq.py` (ported, 14 tests), `tests/test_h6_c074_ttfc.py`
  (ported PVQ isolation update).

## 6. Invariants and constraints

- No task id, protocol literal, task count, future information, replay/exemplars, new
  parameters, new loss weight, or protocol-specific coefficient enters FNIR.
- `lambda_bi=2.95`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=1.0`, `beta=1.0`,
  optimizer, schedule, APG operator, LEBT masks, Gaussian transport and the PVQ readout
  are unchanged.
- Flag off (`H6InvariantConfig()` default or `GLIA_H6_FNIR=0`) reproduces the parent
  path bit-for-bit: no Fisher build, no extra autograd call, no hook.
- All failures fail closed to zero correction with numeric reason codes.
- Protected files (`autoresearch-lifecycle/`, `tools/`, `src/official_metrics.py`,
  `src/datasets/dataset_config.py`, pinned identity files, main worktree) are untouched.

## 7. Verification contract

Stage-0 CPU tests (`tests/test_h6_functional_innovation.py`, V1–V11):
old-margin Fisher PSD/permutation invariance; finite-difference Jacobian check; analytic
CE gradient vs autograd; degenerate Fisher fail-closed; identity APG zero correction;
attenuated-subspace confinement, norm bound and per-example safety mask; non-symmetric
APG/route mismatch fail-closed; feature-hook isolation (head/adapter/KD parameter
gradients unchanged, backbone gradient equals explicit CE+corr+KD); training-helper
hook lifecycle and non-zero-smoothing fail-closed; handle removal on normal/exception
paths; config/registry/source wiring including required file and telemetry event.

Server CPU (independent fresh directory per candidate, SHA256 manifest, AST, new tests
and related regression modules) and formal Controller experiments are reported in the
bundle's `verification_plan` and `research_evidence.md`.

## 8. Falsification conditions and failure signatures

- (a) No APG attenuation: `fnir_lost_norm_mean ~ 0` on routed batches → no gradient
  source to reinvest.
- (b) Old Fisher full-rank / no low-sensitivity directions: `fnir_old_rank ~ 64`,
  `fnir_mean_gate` small, correction ~ 0.
- (c) Current Fisher has no novel directions: `fnir_max_gen_eig` / `fnir_mean_gate`
  small, correction norm ~ 0.
- (d) CE safety mask removes corrections: `fnir_negative_sample_frac ~ 1`.
- (e) Acquisition improves (`I_t` up) but retention degrades (`F_last` worse or
  coverage lost): local margin sensitivity insufficient for long-horizon protection.
- (f) Correction active (`fnir_active=1`, `fnir_corr_norm_mean > 0`) but no late-task
  `I_t` / coverage change: APG suppression is not the binding acquisition bottleneck.
- Any 10ep seed0 v3_strict gate failure (any of six signed deltas ≤ 0, or P0 coverage
  < 8/10, P3 coverage < 16/20) stops promotion; no coefficient/rank/threshold tuning
  after failure. 200ep additionally requires no `F_last` and no coverage degradation
  relative to the exact PVQ parent.

## 9. Experiment plan (Controller-scheduled; Worker runs no GPU training)

- **Stage 1 — 10ep, seeds [0], P0 and P3**: v3_strict screening (`ΔA_last>0`,
  `ΔA_inc>0`, `ΔF_last = B0_F_last − cand_F_last > 0`, coverage ≥ 8/10 P0 and ≥ 16/20
  P3), plus paired diagnostic comparison against exact C101 PVQ 10ep cells (non-degradation
  of `F_last` and coverage). Observables: canonical matrices, per-task diagonal/terminal,
  `I_t/R_t/D_t`, FNIR activation/norm/cosine/energy/Fisher/spectrum telemetry, PVQ
  changed-decision/pool-shift/flip-chord telemetry.
- **Stage 2 — 30ep, seeds [0]**: only after Stage 1 passes; same strict gate and PVQ
  parent non-degradation.
- **Stage 3 — 200ep, seeds [0,1]**: only after Stage 2 passes; all six 2-seed mean
  signed deltas > 0 vs matched Official B0, every seed/protocol coverage ≥ 80%, no
  `F_last` or coverage worse than the exact PVQ parent.
- Stop at first failure; no tuning; no extra seeds; all formal runs, identity checks,
  Gate and Evidence remain Controller-owned.

## 10. Startup Read Manifest (abbreviated; full list in research_evidence.md)

Read before hypothesis formation: task JSON gates/postmortem, `RESEARCH_CONSTITUTION.md`,
`H6_CURRENT_ARCHITECTURE.md`, `bicyc_apg.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`,
`bicyc.py`, `apg_geometry.py`, `lebt_controller.py`, `glia61/config.py`,
`h6_invariant_ops.py`, `official_metrics.py`, `run_h6_reset.py`.
Then read: C110/C109 evidence and archives, `RESEARCH_KNOWLEDGE.md`,
`mechanism_fingerprints.json`, `candidate_history.json`, C074/C101/C104 archives,
`manual_research_request.json`, Brain branch `brain/C111-PVQ-FNIR` design/taskbook/helper.
The frontier summary was seen in the task JSON before the source review; the hypotheses
above were re-derived from the source paths and raw C110/C109/C101/C074 evidence rather
than adopted from the frontier text.
