# H6-AR-DABC: Dominance-Aware Block Clipping

Status: **implemented on an isolated candidate branch; CPU tests authored but not executed; no GPU run**.

- Candidate branch: `candidate/H6-AR-DABC`
- Frozen parent: `3e2b536147e670a70c746673df5307fc30363518` (C074 H6-AR foundation)
- Candidate variant: `H6-AR-DABC`
- Launch identity: use the current Controller/Executor runner with candidate variant `H6-AR-DABC` (the harness passes `--variant` to `remote_runner.py`, which passes `--h6-variant` to `run_h6_reset.py`). Keep the existing transport-aware APG arm and QMC-GC settings unchanged; do not rely on a manually injected environment variable.
- The stable `H6-AR` config remains unchanged. The new config is an exact H6-AR clone plus one opt-in flag.
- No Controller, Executor, official B0, frozen H6, loss, optimizer, learning-rate, or schedule changes.

## 1. Why this direction, not another APG geometry tweak

C089 and C090 both passed all six aggregate signed-delta checks against **B0-H6WEIGHT**, but failed task coverage (C089: P0 7/10, P3 15/20; C090: P0 8/10, P3 14/20). These are not official-B0 acceptance results; the formal candidate gate must still use protocol/budget/seed-matched official B0.

The two mechanism probes did not show a sufficiently strong route to the weak-task acquisition problem:

- C089's version-bound RGC route is mechanically sound, but the reliably reserved subspace carries only 4.48% of routed CE gradient energy in P0 and 2.00% in P3; CE gradient cosine remains 0.9836/0.9784. The operator therefore changes the actual plastic gradient only modestly.
- C090's SPTR ratio is below one on most tasks, with very small penalty magnitude; it is nearly inactive at 10ep and does not address immediate acquisition deficits.

The more consequential shared mechanism is in the **base H6 training loop**, not in either candidate's added operator.

### Code-level finding

In `src/approach/bicyc_apg.py`:

1. `flat_params` concatenates model parameters, classifier criterion, distiller, and adapter.
2. The semantic parameter groups already distinguish backbone, classifier, distiller, and adapter.
3. `_apg_capture_gradients` computes the L2 norm across all four groups and records `clip_scale = min(1, 1/(total_norm+1e-6))`.
4. The training loop then calls `torch.nn.utils.clip_grad_norm_(flat_params, 1.0)`.

Therefore the actual update uses one global L2 ball over two fundamentally different parameter blocks:

- **Shared block**: feature model + classifier criterion. These parameters determine the representation/readout used by current-task acquisition and old-task evaluation.
- **Private block**: distiller + adapter. These are task-specific KD/transport modules.

When private gradients dominate, global clipping scales the shared model gradient by the same very small factor, even though private parameters are not part of the shared model update. This is cross-block coupling created by the clipping geometry, not by the objective.

### Evidence from C089/C090 telemetry

The APG telemetry has 20 profiled rows per task (the first and last batch of each epoch). Shared norm below means `sqrt(backbone_norm^2 + classifier_norm^2)`; private norm means `sqrt(distiller_norm^2 + adapter_norm^2)`.

| Run / protocol | Profile rows | Private norm > shared norm | Mean shared post-norm under old global clip | Mean shared post-norm under DABC counterfactual | Mean shared gain |
|---|---:|---:|---:|---:|---:|
| C089 P0 | 200 | 86.5% | 0.578 | 0.736 | 1.40× |
| C089 P3 | 400 | 95.0% | 0.355 | 0.722 | 2.60× |
| C090 P0 | 200 | 87.5% | 0.576 | 0.736 | 1.41× |
| C090 P3 | 400 | 95.0% | 0.357 | 0.722 | 2.63× |

Examples from P3:
- C089 task 13: mean shared/private pre-norms 48.25 / 197.65; old global factor 0.00546; shared post-norm 0.262. Under DABC the shared block receives 0.707 of the same total norm budget.
- C089 task 19: mean shared/private pre-norms 50.16 / 222.83; old global factor 0.00493; shared post-norm 0.249. DABC counterfactual: 0.707.
- C090 independently shows the same pattern: task 13 shared/private 47.01 / 190.40, global factor 0.00570; task 19 65.24 / 289.84, global factor 0.00368.

These are counterfactual calculations from recorded pre-clip group norms, **not measured accuracy gains**. They show that P3's shared representation update is much more heavily suppressed by the private KD modules than P0's.

The C076 P3 200ep diagnostic offers a useful boundary condition: sampled records at tasks 1, 8, and 16 have shared norm at least as large as private norm. DABC therefore falls back to the original global clip on those sampled batches. This does not prove all 200ep batches behave that way, but it motivates making the intervention conditional rather than always changing clipping.

Evidence entry points:
- C089/C090 report: https://github.com/HUX3273/glial-bicyc/blob/evidence/RGC-APG-C089-C090-10ep/research/h6_autoresearch/RGC_APG_C089_C090_BRAIN_REPORT.md
- C089 P3 APG telemetry: `research/h6_autoresearch/candidates/C089/10ep_full/telemetry/P3/seed0/diag/apg_s0.jsonl` (blob `83eec2ff8a2c41cd6939b607f5d1c2d6323ae693`)
- C089 P0 APG telemetry: `research/h6_autoresearch/candidates/C089/10ep_full/telemetry/P0/seed0/diag/apg_s0.jsonl` (blob `b31ebe8e4630d880bce09fe6a342b8019fc05ca0`)
- C090 P3 APG telemetry: `research/h6_autoresearch/candidates/C090/10ep_full/telemetry/P3/seed0/diag/apg_s0.jsonl` (blob `aff51bc66fdcbdc6d2d6a082d1e57a727c010361`)
- C090 P0 APG telemetry: `research/h6_autoresearch/candidates/C090/10ep_full/telemetry/P0/seed0/diag/apg_s0.jsonl` (blob `7a23611a61c1a44cc7e72b81ee653093be8ef7a2`)
- C076 P3 200ep APG telemetry: `research/h6_autoresearch/candidates/C076/200ep_full_diag/telemetry/P3/seed0/apg_s0.jsonl`

## 2. DABC rule

Let the current batch's gradients be partitioned into:

[
g_S = 
abla_{	heta,phi} L,qquad
g_P = 
abla_{psi,omega} L
]

where ((	heta,phi)) are shared model + classifier parameters and ((psi,omega)) are private distiller + adapter parameters. Let the inherited global clipping radius be (	au=1):

[
n_S=|g_S|_2,quad n_P=|g_P|_2,quad
n=sqrt{n_S^2+n_P^2}.
]

DABC is a **dominance-aware projection**:

1. If (nle	au), do not clip.
2. If (n>	au) but (n_Ple n_S), use the original global clipping unchanged.
3. If (n>	au) and (n_P>n_S>0), use two equal block radii:
   [
   r=rac{	au}{sqrt{2}},
   quad
   g'_S=min(1,r/n_S)g_S,
   quad
   g'_P=min(1,r/n_P)g_P.
   ]

### Norm-bound proof

In the only changed branch:

[
|g'_S|_2lerac{	au}{sqrt2},qquad
|g'_P|_2lerac{	au}{sqrt2}
]

so

[
|[g'_S,g'_P]|_2^2
=|g'_S|_2^2+|g'_P|_2^2
le	au^2.
]

Thus DABC **never exceeds the original global L2 clipping bound**. It reallocates that same bound instead of increasing the total step budget.

At the switch boundary (n_P=n_S) with clipping active, original global clipping gives both blocks post-norm (	au/sqrt2), exactly the DABC result. The rule is continuous at the boundary.

### No-op and safety properties

- If the total gradient is already within the original ball, DABC is an exact no-op.
- If the private block does not dominate, DABC uses the original global clip exactly.
- If only one block has a nonzero gradient, DABC uses the original full-radius global clip.
- Each block is scaled isotropically, so it does not rotate gradients within either block.
- Shared CE+KD gradients remain combined before clipping; DABC does not alter their internal direction or relative contribution.
- Losses, `lambda_bi`, optimizer state, learning rates, weight decay, APG operator, LEBT Gaussian state, readout, task schedule, and data path remain unchanged.
- The only inherited numeric constant is the existing global max norm 1.0; `1/sqrt(2)` follows from preserving the two-block global L2 bound, not from a tuned hyperparameter.
- The intervention is based only on the current batch's parameter-gradient norms. It uses no task ID, protocol ID, epoch, replay, future information, or external controller.

## 3. Implementation map

| File | Change |
|---|---|
| `src/approach/h6_dabc_clip.py` | Parameter partition validation and DABC projection helper |
| `src/approach/bicyc_apg.py` | Opt-in dispatch for DABC, per-batch trace, task summary; legacy branch still calls the original global clip |
| `src/approach/h6_invariant_ops.py` | Add default-false `use_dominance_aware_block_clip` config field |
| `src/approach/glia61/config.py` | Register `H6-AR-DABC` as H6-AR plus exactly that one flag |
| `src/approach/pgq_state.py` | Register the variant in the strict QMC-GC validator |
| `tests/test_h6_dabc_clip.py` | Algebraic, boundary, no-op, partition, nonfinite, config, and production-dispatch tests |

The stable `H6-AR` variant has the new field set to False by default. No existing H6-AR behavior is intentionally changed.

## 4. Telemetry contract

Every DABC batch record includes a `dabc_clip` object with:
- `task/epoch/batch` identity;
- `strategy` (`no_clip`, `global`, or `private_dominant_balanced`);
- shared/private pre-norms and global pre-norm;
- actual shared/private scale factors;
- counterfactual original global scale;
- shared/private post-norms and combined post-norm;
- active-block count and block radius.

The APG `param_groups.clip_scale` remains the **counterfactual global-reference scale** for compatibility and is explicitly tagged `clip_scale_is_reference=true` on DABC. It must not be misreported as the applied DABC scale. The actual applied scales are `dabc_clip.shared_scale` and `dabc_clip.private_scale`.

DABC emits every batch, plus one `h6_dabc_task_summary` per task. Required invariants:
- `global_post_norm <= 1 + 1e-5` on every batch;
- `dabc_clip.task/epoch/batch` matches the enclosing APG batch record;
- `balanced_clip_fraction` equals the fraction of batches using `private_dominant_balanced`;
- legacy `H6-AR` emits no DABC trace and retains the original global clip.

## 5. Executor handoff — required order

1. Checkout `candidate/H6-AR-DABC` at its exact branch head; do not rebase onto another candidate or modify the frozen H6 base. Keep the current Executor infrastructure/harness from `executor/h6-infrastructure-v1@b54ff770`; this candidate branch contains model-code changes only and must not roll back the repaired identity-pin snapshot handling.
2. Run:
   ```bash
   python -m unittest discover -s tests -p 'test_h6_dabc_clip.py' -v
   python -m unittest discover -s tests -p 'test_h6_ar_foundation.py' -v
   python -m unittest discover -s tests -p 'test_*.py'
   ```
3. Run config/import smoke tests:
   - `candidate_h6_config_ids()` contains `H6-AR-DABC`;
   - `candidate_h6_config("H6-AR-DABC")` equals `H6-AR` except the DABC flag;
   - `VARIANT_TO_MODE["H6-AR-DABC"] == "qmc_gaussian_closure"`;
   - the intended transport-aware H6 route initializes normally.
4. Audit one CPU/mock batch and one real instrumented batch:
   - shared/private parameter partition is disjoint and exhaustive;
   - DABC activates only when both blocks are active, total norm exceeds 1, and private norm exceeds shared norm;
   - global post-norm never exceeds 1;
   - when shared dominates, observed gradients match the original global clip;
   - task0/no-private-gradient path matches the original global clip;
   - every DABC trace is aligned with its exact task/epoch/batch.
5. **Baseline identity is a pre-run blocker to verify.** The current `executor/h6-infrastructure-v1` `h6_verify.py` and `tools/autoresearch/reference/b0_10ep.json` still point to `B0-H6WEIGHT`. The official launcher `fsccl74/run_b0_official.py` distinguishes `Official-B0` from `B0-H6WEIGHT`. Under the project's acceptance rule, compare against same-protocol/same-budget/same-seed **Official-B0**. If the active Controller still reads B0-H6WEIGHT references, its output is diagnostic only and must not be promoted as an official-B0 gate result; do not silently relabel the reference.
6. Only after CPU tests, wiring checks, and baseline identity verification pass, run **10ep seed0 P0 and P3**. The direct runner form is `python tools/autoresearch/h6_verify.py --stage 10ep --variant H6-AR-DABC`; through the autonomous Controller, set the candidate variant to exactly `H6-AR-DABC`.
7. Apply the existing strict screening gate: all three canonical metrics strictly beat official B0 and terminal task coverage is at least 80% (P0 8/10, P3 16/20). Preserve the full `acc_tag` matrix, immediate-acquisition/terminal decomposition, and complete per-batch DABC/APG telemetry.
8. No 30ep or 200ep run is authorized by this handoff. Promotion is decided after the 10ep evidence is reviewed.

## 6. Scientific boundary

DABC is a targeted hypothesis about **shared-model update starvation under private-module-dominated global clipping**. The C089/C090 telemetry demonstrates the coupling and its cross-protocol asymmetry; the counterfactual norm calculations do not establish an accuracy gain or prove that clipping alone caused their coverage failures.

The 10ep P0/P3 experiment must determine whether the reallocated shared update budget improves immediate acquisition and task coverage without unacceptable forgetting. The 200ep C076 samples suggest the dominance trigger may naturally become inactive when shared/private norms rebalance, but this must be checked in the actual candidate trace rather than assumed.
