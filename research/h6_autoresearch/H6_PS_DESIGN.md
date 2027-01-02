# H6 Plasticity Sidecar (H6-PS) — Formal Design

**Status:** Research Brain design specification; implementation is not authorized by this document alone.  
**Design branch:** brain/h6-plasticity-sidecar-design  
**Intended frozen base:** H6_eff / H6-RESET, with candidate-only operators disabled except the explicitly registered H6-PS switch.  
**Primary protocols:** P0 (T10, 10 classes/task) and P3 (T20, 5 classes/task).  
**Primary readout:** LEBT raw-feature Mahalanobis + Ca-protection gate, the deployed acc_tag path.

---

## 1. Executive decision

H6-PS adds a task-local, independently parameterized plasticity path alongside the unchanged H6 stable path.

- **Stable path:** H6 backbone, LEBT, APG, Gaussian transport and the existing raw-gate readout remain intact.
- **Plastic path:** one compact image encoder per task, trained only on that task's training split and frozen at the task boundary.
- **No feature drift:** a sidecar consumes raw images, never the continually changing H6 64-D feature tensor.
- **No replay:** no old images, exemplars, generated images or old-task data loaders are retained or revisited.
- **No task-ID at inference:** every stored sidecar is evaluated for every query; each sidecar writes only to its own global class indices. There is no task selector or task-conditioned inference route.
- **Calibrated fusion:** sidecar class evidence is normalized using its own held-out current-task validation split, then gated by the current H6 Gaussian geometry and scaled into the units of the deployed H6 logits.
- **Persistence:** sidecar weights and calibration state are saved separately under GLIA_FSCCL61_RUN_DIR; the existing logger.save_model(net.state_dict()) path remains unchanged.

This is an architectural extension, not another relaxation of LEBT/APG protection. The design intentionally chooses a small independent encoder per task for v1. A shared mutable H6 feature stem is rejected because later H6 updates would invalidate frozen sidecars.

## 2. Evidence motivating the design

The recent H6-internal candidates repeatedly improved aggregate retention/Forget while failing to sustain late-task acquisition. C137/C140 are representative: positive relative retention can coexist with negative immediate acquisition and negative terminal tail performance. C142 improved all three aggregate metrics at 30ep but failed the task-coverage gate (P3 11/20; P0 8/10), so it does not advance to 200ep.

The engineering audit establishes three implementation facts:

1. The primary LEBT inference route is bicyc_lebt.py::_evaluate_raw_gate: raw H6 features → class Mahalanobis distances → Ca gate → logits = -(dist * gate) → argmax. Modifying only the official normalized Appr.eval path would not alter formal LEBT acc_tag.
2. Inc_Learning_Appr.train calls pre_train_process, train_loop, then post_train_process. The task-end hook is the natural point to train and freeze a sidecar after H6 has completed the current task.
3. logger.save_model saves net.state_dict(), not arbitrary Appr attributes. Sidecar state therefore needs explicit run-directory persistence.

The detailed read-only engineering evidence is in _h6ps_audit/H6_PS_ARCHITECTURE_READINESS_AUDIT.md in the Executor's working tree. The audit was reported as local-only and was not found on the remote branch at design time; treat the user-supplied audit summary as the source for its exact line references and have Executor re-verify against the implementation commit.

## 3. Mathematical formulation

### 3.1 H6 stable score

For an input image x, the H6 path computes its current feature z_H(x) in R^64. For each seen class c, let stored mean and covariance be mu_c and Sigma_c. The raw quadratic distance is

\[
d_c(x)=(z_H(x)-\mu_c)^\top\Sigma_c^{-1}(z_H(x)-\mu_c).
\]

The deployed Ca-protection factor is a_c (the same ca_protect_gate value used by H6). The primary H6 score is

\[
\ell_c^H(x)=-a_c d_c(x).
\]

H6-PS must add its residual **after** any existing optional hybrid-readout adjustment and **before** both task-agnostic and task-aware argmax operations. It must not replace, renormalize or recompute ell^H.

### 3.2 Independent task-local sidecar

For task t, let its global class set be

\[
C_t=\{o_t,\ldots,o_t+n_t-1\},\quad
o_t=\text{task\_offset[t]},\quad
n_t=\text{classes\_in\_tasks[t]}.
\]

The sidecar image encoder f_{psi_t} is independent of H6 and of every other sidecar:

\[
h_t(x)=\frac{f_{\psi_t}(x)}{\|f_{\psi_t}(x)\|_2+\epsilon}\in\mathbb R^{128}.
\]

For each c in C_t, construct a normalized class prototype p_{t,c} from the sidecar embeddings of that class in the task's training split. The class-vs-rest margin is

\[
m_{t,c}(x)=h_t(x)^\top p_{t,c}
-\max_{k\in C_t,\ k\ne c}h_t(x)^\top p_{t,k}.
\]

This margin is independent of H6's mutable feature space. All sidecar parameters, normalization buffers, prototypes and calibration values are frozen after task t.

### 3.3 Sidecar training objective

Train the current sidecar on the current task's training split only. The v1 objective is

\[
\mathcal L_t=\mathcal L_{\mathrm{CE}}+
\beta_{\mathrm{SC}}\mathcal L_{\mathrm{SupCon}}.
\]

The supervised-contrastive term on normalized embeddings is

\[
\mathcal L_{\mathrm{SupCon}}
=-\frac{1}{|\mathcal I|}
\sum_{i\in\mathcal I}
\frac{1}{|P(i)|}
\sum_{p\in P(i)}
\log\frac{\exp(h_i^\top h_p/\tau)}
{\sum_{a\ne i}\exp(h_i^\top h_a/\tau)}.
\]

Use only current-task labels. No old-class samples, replay, pseudo-replay or future data may enter this loss. CE is the primary objective; SupCon is a compact geometric regularizer that makes the frozen prototypes useful at inference. If a minibatch has no positive pair for an anchor, omit that anchor from the SupCon average rather than producing NaN.

**Initial fixed defaults (one configuration shared by P0/P3):**
- embedding dimension: 128;
- sidecar architecture: compact CIFAR-resolution depthwise-separable CNN;
- per-sidecar parameter target: 0.20–0.40M, hard maximum 0.40M;
- tau=0.10, beta_SC=0.10;
- optimizer: SGD + momentum, with a single pre-registered sidecar LR and weight decay;
- training epochs: exactly the H6 task budget (nepochs), no protocol-specific schedule and no test-driven early stopping.

These are starting design constants, not claims of measured optimality. Executor must report exact parameter/FLOP counts before any GPU experiment. Do not tune them independently for P0 and P3.

### 3.4 Within-sidecar class calibration

Raw cosine margins from independently trained sidecars are not directly comparable. For each class c in C_t, use only the current task's held-out validation split V_t (the training-derived validation split, never the test loader) to compute:

\[
b_{t,c}=Q_{0.95}\{m_{t,c}(x):x\in V_t,\ y\ne c\},
\]
\[
q_{t,c}=Q_{0.50}\{m_{t,c}(x):x\in V_t,\ y=c\}.
\]

If q_{t,c} <= b_{t,c}+epsilon, mark that class calibration invalid and set its residual to zero (fail closed). Otherwise define

\[
r_{t,c}(x)=
\operatorname{clip}\left(
\frac{m_{t,c}(x)-b_{t,c}}{q_{t,c}-b_{t,c}+\epsilon},0,1
\right).
\]

Thus r=0 at the within-task negative 95th percentile and r=1 at the positive median. This is a one-sided, bounded class-evidence score, not a calibrated posterior probability. The calibration split is used only for this score mapping and H6-logit scale measurement.

### 3.5 H6-Gaussian non-owned-class gate

A sidecar must not freely claim inputs belonging to other seen classes. It cannot be calibrated on old images because replay is forbidden. Instead, use the H6 Gaussian memory as a **feature-space synthetic null**, not as synthetic images.

For the current H6 feature state, let

\[
\tilde d_j(z)=a_j(z-\mu_j)^\top\Sigma_j^{-1}(z-\mu_j),
\]

using the same covariance regularization and Ca factor as the deployed raw gate. For sidecar t, define its non-owned set N_t={j : j not in C_t} among all currently seen classes, and

\[
u_t(z)=\min_{j\in N_t}\tilde d_j(z).
\]

At every task boundary, calibrate this gate from deterministic Gaussian draws from the stored H6 class distributions:

- **Negative/null draws:** for every j in N_t, draw z~N(mu_j,Sigma_j). Since class j is included in N_t, u_t(z) is no greater than its own-class distance.
- **Positive/owned draws:** for every c in C_t, draw z~N(mu_c,Sigma_c) and compute u_t(z) against N_t.
- Use a deterministic seed derived from run seed, task index and class index; do not draw from or store images.

Set

\[
\alpha_t=Q_{0.99}(u_t^{\mathrm{null}}),\qquad
\gamma_t=Q_{0.50}(u_t^{\mathrm{owned}}).
\]

If gamma_t <= alpha_t+epsilon, disable this sidecar's residual for the current stage. Otherwise

\[
g_t(z)=\operatorname{clip}
\left(\frac{u_t(z)-\alpha_t}{\gamma_t-\alpha_t+\epsilon},0,1\right).
\]

Interpretation: 99% of the synthetic non-owned Gaussian null is below the activation threshold, while the median owned Gaussian draw reaches full gate. This is a conservative, model-based false-activation control, not a guarantee on the real image distribution. Its validity depends on the quality of H6's stored Gaussian memory; that dependency is measured explicitly.

**Recalibration rule:** recompute (alpha_t,gamma_t) for every stored sidecar at every task boundary, after H6 has completed its Gaussian update. This includes newly arrived classes in N_t. Sidecar weights/prototypes/calibration remain frozen; only the gate derived from the current H6 Gaussian state changes. No historical images are needed.

For task 0, N_0 is empty. Set g_0=1 because no old classes exist. If the current seen-class set is entirely owned by a sidecar, also set its gate to 1.

This gate is evaluated for all sidecars at inference. It uses global class membership to exclude the sidecar's own classes, not a task ID supplied by the caller. A future class is in N_t for every earlier sidecar and therefore suppresses those earlier sidecars when its H6 Gaussian is well formed.

### 3.6 Cross-module score scale and final fusion

For each sidecar t, compute its H6 score scale from deterministic feature-space Gaussian draws of its owned classes, using the **current** H6 Gaussian state:

\[
z\sim\mathcal N(\mu_c,\Sigma_c),\quad c\in C_t,
\]
\[
A_t=\operatorname{median}_{z}
\left[Q_{0.90}(\ell^H(z))-Q_{0.10}(\ell^H(z))\right],
\]

where \(\ell^H(z)\) is the current raw-gate H6 score vector for the synthetic feature z and quantiles are over currently seen classes. Recompute A_t for every stored sidecar at every task boundary, after H6 has updated its Gaussian memory. This keeps residuals in current H6 logit units without retaining or replaying old images. Use the same deterministic Gaussian draws and numerical covariance convention as §3.5. Clamp A_t to a finite positive range using a documented numerical floor; if it is non-finite or effectively zero, disable that sidecar.

The v1 residual is

\[
\Delta_{t,c}(x)=\lambda_{\mathrm{PS}} A_t\,g_t(z_H(x))\,r_{t,c}(x),
\quad c\in C_t,
\]

and zero for c not in C_t. The single shared initial coefficient is lambda_PS=0.5, identical for every task and protocol. The final score is

\[
\boxed{\ell_c^{\mathrm{H6-PS}}(x)=\ell_c^H(x)+
\sum_{t:c\in C_t}\Delta_{t,c}(x).}
\]

Since class sets are disjoint, each class receives at most one sidecar residual. The residual is nonnegative and bounded by 0.5 A_t; it cannot globally rescale H6 scores or directly subtract from old-class scores. The H6 Gaussian gate suppresses sidecar activation on non-owned classes.

The coefficient lambda_PS is not protocol-dependent. The first registered experiment uses 0.5. A later sensitivity check may compare 0.25 and 1.0 only after the primary candidate's first gate, and must be a separately registered candidate—not an in-place rescue.

### 3.7 Important limitation

The Gaussian gate is only as good as the current H6 Gaussian feature model. If an owned class overlaps heavily with non-owned class Gaussians, then gamma_t <= alpha_t and the sidecar is disabled. This may sacrifice acquisition on exactly those hard overlaps, but it prevents an uncalibrated independent classifier from overriding H6 broadly. Do not weaken this gate globally because a few classes are blocked. First report the overlap and gate-open coverage by class/task; any alternative must have a new mathematical justification and a separate candidate.

## 4. Architecture and state lifecycle

    raw image x
       |---------------------------|
       |                           |
    H6 stable encoder         all frozen sidecar encoders
       |                       |  |  | ... |
    z_H(x) in R^64            h_0 h_1 h_2 ... h_T
       |                       |  |  |
    H6 Gaussian distances   task-local class margins
       |                       |  |  |
    raw + Ca logits         calibrated r_t,c
       |                       |  |
    H6 Gaussian non-owned gates g_t(z_H)
       |---------------------------|
                    |
            bounded residual fusion
                    |
             final seen-class argmax

Task lifecycle:

1. H6 runs its existing task training and distribution creation unchanged.
2. At post_train_process(t, trn_loader), train exactly one new compact sidecar on the current task only. The implementation must make the current val_loader available to the hook without changing H6's optimizer or training loop; use a narrow wrapper around Appr.train if needed, and preserve the existing MRO/super calls.
3. Compute class prototypes and per-class margin calibration from current-task validation data. Compute A_t from current H6 Gaussian synthetic draws as specified in §3.6.
4. Freeze the sidecar completely: requires_grad=False, eval(), no future BN-stat updates, no optimizer references.
5. Recompute all Gaussian gates and H6 score scales from current self.means, self.covs, self.covs_inverted and Ca state. This is statistics-only; it does not update any sidecar weight.
6. Atomically persist the new sidecar plus updated gate table/manifest under the run directory.
7. During each _evaluate_raw_gate call, run H6 once, run every stored sidecar on the same raw image batch, compute all gate/residual values, add them to the H6 logits, then perform the existing argmax and accuracy accounting.

No sidecar may be trained on a later task's data. Later data may only enter the current H6 Gaussian gate recalibration and the current task's own sidecar.

## 5. Capacity and compute budget

| Resource | v1 target / hard limit |
|---|---:|
| Sidecar parameters | 0.20–0.40M per task; hard max 0.40M |
| P0 total (10 tasks) | 2–4M |
| P3 total (20 tasks) | 4–8M |
| Additional inference FLOPs | audit estimate 0.2–0.6 GFLOPs/image at P3; hard max 0.6 GFLOPs/image |
| Embedding dimension | 128 |
| Sidecar count | one per completed task |
| Replay memory | zero images / zero exemplars |

Executor must profile actual parameters, serialized bytes, peak extra GPU memory, per-image latency and FLOPs on the real CIFAR input size. If P3 exceeds 8M parameters or 0.6 GFLOPs/image, stop before experiments and return an engineering redesign; do not silently shrink or alter the model after seeing accuracy.

The independent CNN is selected for correctness first, not because it is the only possible architecture. A shared frozen stem with task-specific adapters may be investigated later, but only if it preserves a single immutable feature space and demonstrates equivalent acquisition without hidden feature drift. It is not the v1 acceptance implementation.

## 6. Persistence and identity

- Store under $GLIA_FSCCL61_RUN_DIR/h6_ps/.
- Required files: manifest.json, task_XXXX.pt per task, and a small gate_state.json (or equivalent tensor file) updated atomically after each task boundary.
- Manifest records: schema version, task/class mapping, architecture name, parameter count, training epoch count, run seed, sidecar checkpoint SHA-256, calibration quantiles, A_t, gate thresholds/status, code commit, config hash and H6 source-manifest hash.
- Use temp-file + atomic rename. Never overwrite a different run directory or reuse a run ID.
- The existing H6 net.state_dict() save remains untouched. Sidecar files are a separate artifact family.
- Require a non-empty GLIA_FSCCL61_RUN_DIR when H6-PS is enabled. Fail fast rather than run an unpersisted candidate.
- Add a default-off use_plasticity_sidecar: bool = False field at the end of H6InvariantConfig (preserve positional field layout). Register a dedicated H6_PS variant that enables only this flag; all other H6 invariant operators remain off.
- Do not change FROZEN_H6_EFF, its hash, the 26 identity pins, lambda_bi=2.95, LEBT/APG settings or the official BiCyc source. The candidate source manifest is expected to change because new source files are tracked; record the new manifest rather than rewriting the frozen baseline.
- The current run_h6_reset.py already exposes --h6-variant; use --h6-variant H6_PS rather than adding an unnecessary second switch unless code audit proves otherwise.

## 7. Telemetry required for every run

Per task and per class, record:

- sidecar train CE, SupCon, validation accuracy and embedding/prototype norms;
- positive/negative margin quantiles, invalid calibration count;
- A_t, alpha_t, gamma_t, gate-open fraction on current-task validation;
- synthetic null gate false-open fraction and owned gate-open fraction;
- sidecar residual mean/p50/p95/max, H6-vs-PS decision flips, old-class score displacement (must be zero except for the H6 score itself);
- sidecar parameter count, FLOPs, latency, peak memory, checkpoint bytes;
- class-wise immediate acquisition I_j, terminal D_j, relative retention R_j, and final-row coverage;
- tail I/D/coverage separately for the final 3 tasks in P0 and final 6 tasks in P3.

Canonical metrics must always be computed from the full task matrix using the official metric implementation. Forget improvement alone is not evidence of improved acquisition.

## 8. Risks and mitigations

| Risk | Mechanism | Required mitigation / observable |
|---|---|---|
| H6 feature drift | Sidecar does not consume H6 features for its embedding | Verify fixed-image sidecar output is invariant to H6 parameter changes |
| Old/future class false activation | Non-owned H6 Gaussian gate | Synthetic null q99; report real per-task decision flips and class coverage |
| Cross-sidecar score-scale mismatch | Margin quantile calibration + H6 score spread A_t | Report calibration quantiles and residual/H6 score ratios |
| Sidecar overfit | Held-out current-task validation, SupCon, fixed epoch budget | Train/val gap, class-wise calibration validity |
| H6 Gaussian misspecification | Synthetic gate depends on stored Gaussian memory | Compare synthetic gate quantiles with actual H6 validation distributions; no claim of formal FPR guarantee |
| Compute growth | Compact network and hard caps | P3 FLOPs/params/latency gate before GPU runs |
| State loss on restart | Explicit run-dir checkpoint/manifest | Save/load round-trip and checksum tests |
| Silent metric-path bypass | Fuse inside _evaluate_raw_gate before both argmaxes | Integration test proves acc_tag uses fused logits; flag-off parity exact |

## 9. Ablation plan

Do not launch a large factorial at the start. The first candidate is the complete v1 design above. After it reaches 10ep, use only separately registered follow-up candidates for targeted attribution:

1. **H6-only control:** sidecar flag off; must be bit-identical to the matched frozen H6 run.
2. **No SupCon:** beta_SC=0; tests whether class geometry adds value beyond CE.
3. **No Gaussian gate:** diagnostic only, never a promotion candidate unless a replacement safety argument is provided; measures how much old/future-class protection the gate contributes.
4. **No margin calibration:** raw cosine margins mapped with a fixed common scale; tests cross-module calibration value.
5. **Independent-encoder vs shared-frozen-stem:** only after the independent v1 is fully evaluated; compare acquisition, drift invariance, parameter/FLOP cost. A shared mutable stem is not an admissible variant.
6. **Residual coefficient sensitivity:** lambda_PS in {0.25,1.0}, one value per candidate and identical across protocols.

Ablations must preserve the same B0 pairing, seed policy and promotion gate. Do not use test results to select per-task thresholds or per-protocol coefficients.

## 10. Design acceptance criteria

The design is ready for implementation only if Executor verifies:

- actual H6 raw-gate logits and task-end lifecycle match this specification;
- current-task validation data can be passed to post_train_process without changing H6 training;
- the H6 Gaussian gate can be computed from current stored means/covs/covs_inverted using the exact raw-gate metric;
- all sidecars can be loaded and run without a task-ID input;
- state persistence and default-off bit identity are testable;
- P3 parameter/FLOP caps are achievable.

If any condition fails, stop and return the smallest corrective design question to Brain. Do not improvise a different architecture or start a GPU run.

---

## 11. Repository interfaces to verify

The implementation audit/taskbook should verify these interfaces against the exact candidate source commit before editing:

- src/approach/bicyc_lebt.py: Appr.eval, _evaluate_raw_gate, ca_protect_gate, H6 Gaussian fields.
- src/approach/bicyc_lebt_apg.py: Appr.post_train_process, MRO and task lifecycle hooks.
- src/approach/incremental_learning.py: Inc_Learning_Appr.train and post_train_process.
- src/approach/h6_invariant_ops.py: H6InvariantConfig.
- src/approach/glia61/config.py: candidate_h6_config, FROZEN_H6_EFF, config_hash.
- fsccl74/run_h6_reset.py: --h6-variant, source manifest, immutable run directory.
- fsccl61/pipeline/run_manager.py: run-directory reservation and immutable run record.

This specification is not permission to edit or run experiments. The paired Executor taskbook controls implementation order and stop conditions.
