# R358 Brain Design — H6 task-boundary dynamics and protocol interaction

**Status:** Brain design / offline forensic handoff.  
**Base:** executor/h6-autoresearch@141bb5fd68a50b66bd81425af1da54e7493d08d5  
**Scope:** no training, no candidate, no H6 math change, no baseline rerun, no 200ep authorization.  
**Question:** why does the H6 no-RAPG control's advantage over matched B0 contract on P0 as budget rises, but grow on P3?

---

## 1. Correct the object being explained

R357's decomposition is valid as an arm decomposition:

\[
\Delta_{\mathrm{H6,no\text{-}RAPG}-B0}
=
\mathrm{CTRL}-B0,\qquad
\Delta_{\mathrm{RAPG\ probe}}
=
\mathrm{ON}-\mathrm{CTRL}.
\]

But the CTRL−B0 term must **not** be interpreted as the isolated contribution of the QMC-GC quadrature rule. The R344/R357 control is the complete H6-RESET / bicyc_lebt_apg path with QMC-GC and RAPG disabled. It still contains the H6 LEBT adapter/distribution transport and APG feature-gradient routing. B0 is the official BiCyc path with matched lambda_bi=2.95. Thus the ~90% statement is about the **non-RAPG H6 path relative to B0**, not a causal attribution to QMC-GC alone.

Evidence in the checked source and committed diagnostics:

- research/r357_forensics/collected_diag.json: R344 control argv selects H6-RESET and QMC-GC; apg_init.mode=lebt_apg_transport_aware; apg_init.start_task=6.
- src/approach/bicyc_apg.py: APG is applied in bicyc_apg / combined LEBT+APG training, and its gate is evaluated per batch.
- src/approach/bicyc_lebt.py::_adapt_routed: the LEBT A adapter is trained at each boundary and then used to transport every old class Gaussian.
- R341/R344 established PGQ and QMC-GC as two state-handling variants inside the H6 path. Their near-parity does not isolate H6-vs-B0 contributions.

This correction is important: R357 identified **where the total gain collapse sits (the H6 no-RAPG path)**, but it did not identify which H6 operator causes it.

## 2. Source-derived protocol geometry

P0 and P3 hold the CIFAR-100 class order fixed but partition it differently:

| Quantity | P0 | P3 |
|---|---:|---:|
| Tasks | 10 | 20 |
| Classes per task | 10 | 5 |
| Training examples per task | 5,000 | 2,500 |
| Backbone batches/epoch | 17 | 8 |
| 30ep backbone batches/task | 510 | 240 |
| 30ep A-adaptation epochs/task | 15 | 15 |
| A optimizer steps/boundary | 255 | 120 |
| A boundaries | 9 | 19 |
| Nominal total A steps | 2,295 | 2,280 |
| Old-class Gaussian transport operations | 450 | 950 |
| Mean transport hops per class | 4.5 | 9.5 |

The adapter step counts are derived from the checked _adapt_routed loop (range(nepochs // 2)) and the logged batches_per_task. For 10ep, the corresponding totals are 765 vs 760. Therefore total A optimizer steps are almost matched, but their **partition into optimization blocks is not**: P0 has fewer, longer A fits; P3 has more, shorter A fits. _adapt_routed creates a new optimizer/scheduler at each boundary, while loading the current task's adapter weights from self.adapter_module ("Warm-start adapter from backbone training"). The optimizer state is therefore reinitialized at every boundary.

The number of old Gaussian class transports is

\[
N_{\mathrm{transport}}(K,n_c)
=\sum_{t=1}^{K-1} t n_c
=n_c K(K-1)/2.
\]

It is 450 in P0 and 950 in P3 (2.11×). Every previously learned class is transported once per subsequent task, so P3 also nearly doubles the number of repeated moment-projection events per class.

These facts expose a key asymmetry that epoch count hides: **total adaptation steps are similar, but the number, size, and composition of boundary updates differ substantially.**

## 3. APG is another measured protocol interaction (not yet a causal explanation)

The R357 raw diagnostic object contains APG initialization values for the exact R351 10ep and R344 30ep controls:

| Logged APG quantity | P0 | P3 |
|---|---:|---:|
| start_task (0-based) | 6 | 6 |
| Tasks after onset | 4/10 | 14/20 |
| batches_per_task (30ep) | 510 | 240 |
| Potential routed batches after onset (30ep) | 2,040 | 3,360 |
| Potential routed share of nominal task batches | 40% | 70% |
| refresh_eff | 10 | 10 |
| Expected refreshes/task (floor(batches/10)) | 51 | 24 |
| Expected refreshes after onset | 204 | 336 |
| APG rho | 0.998041 | 0.995842 |
| APG alpha | 0.979432 | 2.078999 |

The potential routed-batch counts are derived from the gate (t >= start_task) and per-task batch count; they are not copied from apg_n_batch_events. **apg_n_batch_events counts emitted telemetry records, not routed optimizer steps.** Raw APG JSONL counters must be checked before treating these derived values as actual route calls.

The APG source gives:

\[
H = \text{horizon\_tasks}\times\text{batches\_per\_task},\quad
\rho=e^{-1/H},\quad
\alpha=\alpha_{\rm ref}\frac{1-\rho}{1-\rho_{\rm ref}}.
\]

This preserves the nominal steady-state gain alpha/(1-rho), but the state is calibrated in task-sized batch units. APG uses a fixed 10-batch operator refresh in these runs. Its event-capture fast state is reset at task boundaries while the slow state is retained (src/approach/apg_geometry.py::EventCapture.reset_fast). Thus T10/T20 changes both the active fraction and the number of state resets/refresh opportunities.

This is a **protocol-exposure confound to measure**, not a proposed APG redesign. Historical R121 records C28 as NULL on P0/10ep and states that APG internal knobs (including refresh cadence) were null in those tested conditions. Do not revive those knobs as a new candidate without new discriminating evidence.

The current committed collected_diag.json does not contain sufficient per-task APG route counters to establish actual dose. R358 must recover the original apg_s*.jsonl and inspect route_calls, routed_batches, per-task counters and op_refresh_count.

## 4. Leading mathematical hypothesis: boundary-local transport versus coarse transport

At each task boundary t, H6 trains a task-local adapter A_t from paired features of current-task images (z_old from the frozen previous model and z_new from the current model). The adapter is then applied to all old class Gaussian states. QMC-GC regenerates a deterministic Gaussian design from each current Gaussian, maps the cloud through A_t, and writes back its moments (plus the existing covariance processing).

The effective old-class state update is therefore

\[
\mathcal G_{c,t}
=
\Pi_{\mathcal G}\!\left((A_t)_\#\mathcal G_{c,t-1}\right),
\]

where Pi_G projects the mapped distribution back to a Gaussian by retaining its first two moments. Repeating this operation gives

\[
\mathcal G_{c,T}
=
(\Pi_{\mathcal G}\circ A_T)\circ
\cdots\circ(\Pi_{\mathcal G}\circ A_{b(c)+1})
(\mathcal G_{c,b(c)}).
\]

In general,

\[
\Pi_{\mathcal G}\!\left(A_{t+1}\#\Pi_{\mathcal G}(A_t\#\mathcal G)\right)
\ne
\Pi_{\mathcal G}\!\left((A_{t+1}\circ A_t)\#\mathcal G\right),
\]

because the intermediate Gaussian projection discards higher-order structure and the task-local maps need not commute. More boundaries therefore mean more map fits, optimizer resets, and Gaussian closure operations.

A useful error recurrence to organize diagnostics is

\[
e_{c,t}
\lesssim
L_t e_{c,t-1}
+\epsilon^{\rm map}_{c,t}
+\epsilon^{\rm closure}_{c,t},
\]

where L_t is a local sensitivity/Lipschitz factor of A_t, epsilon_map is its extrapolation error on old-class support (the adapter is trained on current-task pairs), and epsilon_closure is moment-projection error. This is a diagnostic decomposition, not yet a proved bound for the implemented nonlinear adapter.

### H1 — local transport advantage under finer task increments (rank 1)

P3's five-class increments may induce smaller per-boundary representation changes and smaller per-boundary adapter fits. Although P3 performs about twice as many transports, each transport may be more local and therefore more accurate. P0's ten-class increments may produce larger task-local feature shifts and more severe A extrapolation onto old-class support, especially at 30ep when each boundary's A optimizer has 255 rather than 120 steps.

This can explain the sign pattern without claiming it is already proven:
- P0: fewer but coarser A fits; at 30ep the H6 no-RAPG advantage over B0 nearly disappears.
- P3: more but smaller boundary updates; the cumulative local tracking benefit can grow with budget.

**Falsification:** at matched old-class counts, if P3 does not have smaller per-boundary feature displacement / A transport residual / old-Gaussian moment displacement than P0, or if these quantities do not associate with subsequent old-task accuracy changes, H1 loses support.

### H2 — APG task-index exposure interaction (rank 2)

The same APG onset start_task=6 leaves 4 active tasks in P0 but 14 in P3. Its potential active batch exposure is 2,040 vs 3,360 at 30ep. This could amplify a P3-specific H6 advantage. It is secondary because the actual route counters are not yet recovered and historical APG-internal interventions were often null.

**Falsification:** if raw per-task APG counters show materially lower-than-derived routing, or the stagewise H6−B0 advantage does not change after APG activation / does not covary with actual APG exposure, H2 is downgraded.

### H3 — readout-only explanation (rank 3, currently disfavored)

R351 corrected the telemetry/readout interpretation: canonical acc_tag evaluation uses the official normalized Mahalanobis evaluator even when LEBT is active. The R344 raw-gate telemetry must not be mistaken for the canonical evaluation path. A readout-only explanation is therefore not the first hypothesis for the canonical R357 matrices.

### H4 — feature versus readout/prototype decomposition (measurement requirement)

Accuracy matrices alone cannot distinguish backbone representation loss from transported-prototype or classifier/readout mismatch. At a matched checkpoint, a frozen-feature LP probe and an NMC/oracle-readout counterfactual can help separate these effects. The relevant literature supports the diagnostic logic, but does not prove that H6 has the same mechanism.

## 5. Literature read for this bottleneck (new to this R358 search)

These papers are not being used as plug-in methods. They inform the measurements and the limits of causal interpretation.

1. **Computationally Budgeted Continual Learning: What Does Matter?** — CVPR 2023 [Pra23c]. Defines compute in training iterations and explicitly matches total compute when varying stream steps. It demonstrates why "epochs per task" alone is not a compute contract. It does not test fixed-class-order segmentation with fixed epochs per task. Public code: drimpossible/BudgetCL.
2. **On the Stability-Plasticity Dilemma of Class-Incremental Learning** — CVPR 2023 [Kim23]. Compares 5 increments of 100 classes with 10 increments of 50 classes and separates feature plasticity from classifier effects using frozen features and a retrained analysis classifier. It does not isolate boundary frequency under a fixed example order. The paper motivates stagewise class-subset accuracy, LP and CKA diagnostics.
3. **Knowledge Accumulation in Continually Learned Representations and the Issue of Feature Forgetting** — TMLR 2023 [Hes23b]. Defines relative forgetting by normalizing lost LP/output gain by the gain at task acquisition. Its 20×5 Split MiniImageNet / 10×10 Split CIFAR-100 analyses distinguish representation-level retention from output-level accuracy. Public code: TimmHess/KAaFF.
4. **Chunking: Continual Learning Is Not Just About Distribution Shift** — CoLLAs 2024 [Lee23c]. Shows that chunk size and boundary frequency can affect accuracy even when chunks are drawn from the same distribution. However, its construction randomizes/repartitions examples and does not hold the exact stream order fixed while moving only boundaries. Public code: Tlee43/Chunking-Setting.
5. **Exploring the Stability Gap in Continual Learning: The Role of the Classification Head** — WACV 2025 [Lap24]. Defines a boundary-time stability gap and uses same-backbone oracle NMC versus linear-head comparisons to implicate readout effects. Public code: WojciechL02/stability-gap-nmc. Its exemplar-based protocol differs from H6's Gaussian prototype path.
6. **Heads Collapse, Features Stay: Why Replay Needs Big Buffers** — ICLR 2026 [Lan25] (the arXiv preprint appeared in 2025; the accepted venue is ICLR 2026). Separates deep feature forgetting from shallow classifier forgetting and uses mean/covariance swaps to diagnose statistical/readout mismatch. Public release of the paper's own modified code is not established in the full text; it uses the public Mammoth benchmark.
7. **Parameter-Efficient Fine-Tuning for Continual Learning: A Neural Tangent Kernel Perspective** — TPAMI 2026 [Liu24b]. Provides a kernel view of within-task versus cross-task interactions, but its main setting is frozen pretrained ViT PEFT, not H6/ResNet. Treat only as a theory analogy; no fixed-order T10/T20 boundary sweep is reported.
8. **Nearly Optimal Bounds for Cyclic Forgetting** — NeurIPS 2023 [Jeo23]. Studies products of linear-subspace projections under cyclic repetition and bounds forgetting by O(T^2/m). This is a weak mathematical analogy for composed boundary operators, not a theorem about H6's nonlinear Gaussian transport.

## 6. R358 Executor handoff — OFFLINE ONLY

### Objective

Determine whether the observed P0/P3 budget interaction is better explained by:
1. boundary-local A transport quality and repeated Gaussian moment projection (H1);
2. APG's protocol-dependent active exposure / refresh / state reset (H2);
3. a feature-versus-prototype/readout effect (H4).

### Stage A — reproduce the committed matrix/exposure tables

1. Check out this Brain branch and run:
   python research/r358_forensics/analyze_boundary_dynamics.py
2. Verify the three outputs:
   - research/r358_forensics/outputs/apg_transport_exposure.csv
   - research/r358_forensics/outputs/stagewise_h6_minus_b0.csv
   - research/r358_forensics/outputs/matched_old_class_count.csv
3. Report seed0 10ep→30ep separately from the 3-seed 30ep mean. Do not compare a single seed with a three-seed mean as if it were paired evidence.
4. Verify every matrix source and src/official_metrics.py canonical identity. Do not replace missing cells or rerun baselines.

### Stage B — recover existing raw diagnostics, no new training

For the exact runs listed in research/r357_forensics/collected_diag.json:
- R351 QMC-GC CTRL 10ep: P0/P3, seed0.
- R344 QMC-GC CTRL 30ep: P0/P3, seeds0/1/2.

Recover the original apg_s*.jsonl, lebt_s*.jsonl, and pgq_s*.jsonl from the recorded run_dir values if they still exist. Preserve the original directories and hashes; copy only into an analysis bundle.

**APG extraction**
- Parse the actual per-task route_calls, routed_batches, routed_per_task, op_refresh_count, op_step, op_refresh_every, P_is_identity, and task-boundary state-reset records where present.
- Do not use apg_n_batch_events as a route-step count; it is only the number of emitted telemetry records.
- Verify the gate's actual first and last active tasks, not just the configured start_task.
- Record rho, alpha, refresh_mode, and actual operator refreshes by task.

**LEBT/A extraction**
- Recover the effective GLIA_LEBT_START_TASK / onset configuration from the run environment snapshot or authoritative manifest. If unavailable, mark it NOT_RECOVERABLE; do not infer it from the code default.
- Extract per-boundary A adaptation epochs/steps and any logged pair-loss, cycle-loss, adapter diagnostics, old/new feature residuals, or covariance-transport diagnostics.
- Confirm the optimizer is newly constructed per boundary and the exact adapter weights used for warm-start.
- Distinguish the APG rho from the ASP probe rho and from any other similarly named variable.

### Stage C — reuse the existing R346 10ep boundary capsules

Locate the R346 Stage0B P0/P3 QMC-GC seed0 capsules on the server sidecar. Verify capsule hashes against their manifest before reading them. Do not modify or repackage the originals.

For each boundary, where fields exist, measure:
- current-task feature shift: ||z_new-z_old||, normalized by feature scale;
- A fit residual on the captured paired current-task support: ||A_t(z_old)-z_new||;
- adapter displacement from identity / previous task adapter (only if both states are actually present);
- old Gaussian mean and covariance displacement before versus after transport;
- class-wise transport displacement and its dependence on class age / number of prior transports;
- P_A/P_D and U_new/U_old changes across boundaries.

Do not infer a 30ep state trajectory from 10ep capsules. Clearly label the capsule evidence as 10ep-only.

### Stage D — integrated analysis and falsifiable verdict

Produce research/r358_forensics/R358_OFFLINE_REPORT.md plus machine-readable tables. It must answer:

1. Does the stagewise H6−B0 advantage begin, grow, or disappear around the APG/LEBT activation boundaries?
2. At matched old-class counts, are P3's per-boundary new-task and old-task deltas different from P0's?
3. Does P3 show smaller per-boundary A fit residual / feature shift despite more total transport hops?
4. Does class-age-conditioned transport displacement grow with hop count?
5. Do APG's actual routed batches and operator refreshes match the source-derived potential exposure?
6. Which of H1/H2/H4 is supported, weakened, or not identifiable from existing artifacts?

For every conclusion label it VERIFIED, DERIVED, HYPOTHESIS, or NOT_IDENTIFIABLE, and state one falsification condition.

### Stop boundary

- **No training of any kind** (10ep, 30ep, 200ep or diagnostic smoke).
- No H6 math/code change under src/.
- No APG/LEBT onset, refresh, learning-rate, lambda, QMC design, covariance, or readout tuning.
- No new candidate or broad autoresearch sweep.
- Do not substitute other commit provenance or unrelated historical capsules for exact R344/R351/R346 identities.
- If raw logs/capsules are unavailable, report the exact missing artifact and stop. Do not fabricate proxy telemetry.

Return the offline report, hashes, output tables, exact missing-artifact list, and a ranked falsifiable hypothesis to Brain. Brain will then decide whether one minimal 30ep diagnostic experiment is necessary and specify its exact capture fields before any training is authorized.

## 7. Brain's provisional decision rule after R358

- If H1 is supported: design one internal H6 transport-math modification that controls **per-boundary transport displacement from observed feature/adapter shift**, not task index or a fixed epoch schedule. Do not implement until the mathematical form is derived from the measured recurrence and checked against prior failed mechanisms.
- If H2 is supported but H1 is not: do not simply retune APG onset/refresh; first check the R121 nulls and whether the observed dose is actually causally linked. A new APG candidate requires evidence beyond the existing null results.
- If H4 dominates: do not modify the transport update until a same-checkpoint LP/NMC/mean-covariance counterfactual identifies the failing layer.
- If none is identifiable: authorize one instrumented 30ep seed0 diagnostic pair P0/P3 only after Brain writes a preregistered capture plan. This is a diagnostic experiment, not a performance candidate and does not authorize 200ep.

**No candidate is proposed or authorized in this document.** The current best research bet is H1 (boundary-local A transport) because it is tied directly to H6's core operation, explains why equal total A steps need not imply equal dynamics, and yields measurable falsification tests using existing artifacts.
