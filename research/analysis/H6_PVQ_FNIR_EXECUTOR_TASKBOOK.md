# Executor Taskbook — C111 PVQ-FNIR

**Candidate:** C111 — Functional-Nullspace Innovation Reinvestment (FNIR)  
**Branch:** brain/C111-PVQ-FNIR  
**Frozen parent:** C101 PVQ 08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b  
**Helper already committed:** src/approach/h6_functional_innovation.py  
**Status:** wire, verify, then staged experiments. No GPU work before Stage 0 passes.

## A. Research intent and strict boundaries

Recover C101 PVQ's late-task immediate acquisition without giving back long-horizon retention. FNIR operates only on the shared 64-D feature gradient of current-task CE.

Keep unchanged:
- C101 PVQ and C074 TTFC evaluation code, stored prototypes/covariances, query pooling and all readout paths;
- H6 KD objective, LEBT A/D maps, Gaussian transport/QMC-GC state, APG state update and refresh schedule;
- optimizer groups, learning rates, lambda_bi=2.95, epochs, data order, seeds, official evaluator and B0;
- no replay, no synthetic old images, no task-ID/protocol/fixed-epoch rule, no new model parameters, no external controller/protector.

Do not merge SCC, SGCP/SBGCP, Pareto, margin losses, UAC, BRAS, 2VBR, LBMT or any other candidate into this run. C109/C110 is a separate pending research bundle; C111 is independent from exact PVQ parent and must not run concurrently with competing experiments on the same GPU allocation.

## B. Source implementation contract

1. Read the full Brain design and helper module first.
2. Append use_functional_innovation_reinvestment: bool = False as the final field of H6InvariantConfig.
3. Register H6-AR-FNIR as an exact copy of C101 PVQ H6-AR config plus this one flag. Do not alter any other field.
4. Add H6-AR-FNIR to candidate_h6_config_ids(), pgq_state.VARIANT_TO_MODE with qmc_gaussian_closure, and fsccl74/run_h6_reset.py seed and PGQ diagnostic allowlists.
5. In bicyc_apg.Appr.train_backbone, after cls_loss/logits and before total_loss.backward():
   - activate only when the config flag is true, features.requires_grad, and the existing APG plastic route actually ran;
   - obtain routed CE feature gradient using torch.autograd.grad(cls_loss, features, retain_graph=True, create_graph=False);
   - assert criterion.head is linear and criterion.smoothing == 0.0; compute raw per-example CE gradient/Fisher with the helper analytic formula;
   - build/cache F_old once per task from self.means, self.covs_inverted, self.is_normalization (invalidate at each task boundary);
   - call functional_innovation_reinvestment(..., P_np, F_old);
   - if fnir_active=1, register a temporary feature hook adding only the returned correction. The helper correction is already in mean-CE scale per example; do not rescale by batch size;
   - remove hook in existing finally on success and exception.
6. Emit h6_functional_innovation per active candidate batch with task/epoch/batch and helper stats. Aggregate per task: APG suppressed norm, correction norm, correction/raw CE cosine, generalized eigen spectrum summaries, old/new Fisher traces/ranks, route-match error, negative-sample fraction, correction activation fraction.
7. Fail closed: if runtime assumptions, tensor shapes, finite checks, APG symmetry, or route-match check fail, apply zero correction and record reason. Do not crash training or silently substitute another formula.

## C. Required Stage 0 tests

Run and extend the already-added tests/test_h6_functional_innovation.py; it currently covers the PSD/permutation, analytic CE gradient, identity APG, attenuation-subspace, boundedness and fail-closed checks. Add the missing finite-difference margin-Jacobian and full training-hook isolation tests. Required checks:
1. Old margin Fisher finite, symmetric PSD, invariant to permutation of stored class order.
2. Jacobian agrees with finite differences of actual normalized Mahalanobis margin at each stored class centre.
3. Empirical CE per-example gradients match autograd for exact H6 linear head and mean-reduced CE.
4. Generalized innovation filter finite and bounded; zero old/new Fisher and one-class memory fail closed.
5. Identity APG gives exactly zero correction.
6. Diagonal APG with attenuated and amplified directions reinvests only attenuated directions.
7. ||correction||_F <= ||lost||_F; per-example raw_CE dot correction >=0; negative rows zeroed.
8. Route mismatch and nonsymmetric APG fail closed.
9. Feature-hook integration changes only CE contribution at shared feature tensor; KD and AC feature gradients, classifier-head gradients, distiller/adapter gradients and all parameter-gradient paths remain unchanged.
10. Hook handles always removed on normal and exceptional exits.
11. Default-off H6-AR remains bit-identical; H6-AR-FNIR differs in exactly the one registered flag.

Run focused FNIR tests, existing PVQ/APG/LEBT/H6 invariant tests, full CPU pytest, py_compile, and runtime identity probe for P0/P3 seed0. Confirm PVQ flag remains active and QMC-GC seed/diagnostic files are correct. No GPU training if any Stage 0 item fails.

## D. Stage 1 — 10ep screen

After Stage 0 passes, run P0/P3 seed0 at 10ep. Use exact matched Official B0 cells; do not rerun identity-matched baselines.

Also compare against exact C101 PVQ parent 10ep cells as paired diagnostic control, reusing only exact identity matches. Parent comparison is not acceptance baseline.

Record canonical A_last/A_inc/F_last from full matrices; per-task diagonal, terminal, I_t/R_t/D_t=I_t+R_t, coverage; PVQ changed-decision fraction, flip chord, pool shift; per-task FNIR activation and all telemetry; old/new Fisher spectra/ranks; generalized eigenvalues/gates; old-energy/new-energy ratio for raw lost and corrected gradients; P0/P3 task-age curves and manifests.

Promotion: all six protocol-metric gains vs Official B0 strictly positive, using ΔA_last=candidate−B0, ΔA_inc=candidate−B0, and ΔF_gain=B0_F_last−candidate_F_last; coverage >=8/10 P0 and >=16/20 P3. Also require no F_last degradation vs exact PVQ parent and coverage not below PVQ parent. If any gate fails, stop; no coefficient/rank/threshold tuning.

## E. Stage 2 — 30ep

Only if Stage 1 passes. Run P0/P3 seed0 at 30ep. Apply same strict B0 metrics/coverage gate and PVQ-parent non-degradation checks. Stop on any failure.

## F. Stage 3 — 200ep

Only if Stage 2 passes. Run P0/P3 seeds0 and1 (four cells). Use exact matched Official B0 references and exact C101 PVQ parent cells when identities match.

Require all six 2-seed mean signed deltas vs Official B0 strictly positive; every individual seed/protocol terminal coverage >=80%; no seed/protocol F_last worse than PVQ parent; no seed/protocol terminal coverage below PVQ parent. No 5-seed expansion and no unauthorized reruns.

## G. Failure-learning contract (mandatory even on no-go)

Preserve complete acc_tag matrices for candidate, Official B0 and PVQ parent; exact source/config/environment/data-order hashes and manifests; per-task diagonal/terminal accuracy, I/R/D, negative-task sets and coverage; dense FNIR telemetry and all no-op/fail-closed reasons; APG eigenvalues/attenuation energy, old-margin Fisher eigenvalues/rank, new Fisher eigenvalues/rank, generalized eigenvalues/gates; old-margin functional energy of correction, current-task Fisher energy, raw-vs-routed-vs-corrected CE norms/cosines; per-task PVQ changed decisions/pool-shift/flip-chord summaries.

Classify failure as: (a) no APG attenuation, (b) old metric full-rank, (c) new Fisher has no novel directions, (d) correction masked by CE safety, (e) acquisition improves but retention degrades, or (f) no acquisition change despite active correction. Do not summarize only means. Export machine-readable JSON/CSV and concise Executor report. Sync evidence to GitHub before stopping.

## H. Deliverables

- production wiring and tests on this branch;
- Stage 0 identity/test report;
- Stage 1/2/3 results only if promoted;
- research/h6_autoresearch/C111_FNIR_EXECUTOR_REPORT.md;
- complete evidence bundle with manifests and per-task telemetry;
- explicit go/no-go and next mechanism recommendation from observed failure signature.

Do not start an autonomous candidate loop or tune FNIR after failure. This is one pre-registered candidate with a fixed mechanism and staged gates.
