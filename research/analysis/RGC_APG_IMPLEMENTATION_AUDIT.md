# RGC-APG implementation and version-binding audit

Status: **implemented on an isolated candidate branch; not yet runtime-tested; no GPU run**.

- Branch: `candidate/RGC-APG-version-bound`
- Frozen parent: `3e2b536147e670a70c746673df5307fc30363518` (C074 H6-AR foundation)
- Current implementation commit at audit creation: `2d73eb69a60adb005b8932769eff60fc3790065a`
- Intended launch: existing `bicyc_lebt_apg` path, `--apg-mode lebt_apg_transport_aware`, `GLIA_H6_VARIANT=RGC-APG`.
- No changes to official B0 or frozen H6 code; this branch changes only the APG/LEBT sibling, candidate config, new RGC module, and tests.

## 1. Implementation map

| File | Change |
|---|---|
| `src/approach/h6_rgc_apg.py` | Split-half class sufficient statistics, Fisher subspaces, principal-angle reliability, (M,H), immutable snapshots, batch rebinding, custom autograd and probes |
| `src/approach/bicyc_lebt_apg.py` | RGC tracker lifecycle, live parent composition, exact snapshot validation, route override, post-step observation |
| `src/approach/bicyc_apg.py` | Small optional post-optimizer/APG-update callback; routed-gradient extension point; per-batch RGC probe fields are persisted |
| `src/approach/glia61/config.py` | Register `RGC-APG` as H6-AR configuration plus the RGC route mechanism |
| `src/approach/pgq_state.py` | Add `RGC-APG` to the strict QMC-GC variant/mode validator |
| `tests/test_h6_rgc_apg.py` | CPU algebra, causal window, immutable metadata, exact autograd matrix and production override tests |

## 2. The version-binding contract is enforced in code

There are two distinct clocks and the code keeps them separate:

1. **Window version**: `RGCTracker.version` increments only when a complete ten-optimizer-step current-task window successfully installs a new (D,R,M,H).
2. **Batch binding**: each call to `_current_operator()` binds the currently installed (H,D,M) to the live H6 parent (P_t), producing a new immutable `RGCSnapshot` with its own `rgc_batch_id). This matters because APG's parent (P_t) evolves each batch, even though RGC's window metric does not.

The actual training order is:

1. At batch start, `bicyc_apg.train_backbone` calls `_current_operator()`.
2. The RGC override computes (H^{1/2}P_tH^{1/2}), stores that exact immutable batch snapshot, and returns its matrix as `P_np`.
3. The base APG route constructs its device tensor from `P_np` and calls the overridable `self._route_gradient(...)`.
4. The RGC override verifies (a) the snapshot window version still equals the live tracker version and (b) the tensor passed by the base route numerically equals the snapshot's composed matrix. Any mismatch raises before backward.
5. `route_gradient_snapshot` saves the **exact operator tensor constructed by the base APG route** plus (D) from the same snapshot into autograd. The backward function uses only those saved tensors. It never reads `self`, the tracker, or mutable controller state.
6. The same backward call computes (D/R) gradient energies, cosine and norm ratio using those saved tensors. Snapshot version and batch ID were attached to the same probe dictionary before backward.
7. The optional `_rgc_after_optimizer_step` callback runs only after `optimizer.step()` **and** `self._apg.form(...)`. It observes the just-finished batch and can install a new window metric only for a later batch.

This structurally removes the C087 failure mode: there is no mutable `tracker.U`/ `tracker.M` dereference inside a gradient hook. A tracker update cannot change the operator or the probe for an in-flight batch.

### Fail-closed behavior

- A nonfinite feature batch clears the partial window and disables the active RGC snapshot.
- A failed Fisher estimate, metric factorization, SPD check or batch rebind leaves the live parent (P_t) in use.
- A snapshot/tracker version mismatch or a routed-tensor/snapshot mismatch raises immediately; it is not silently logged as valid telemetry.
- Snapshot matrices are read-only NumPy arrays; snapshot telemetry is a read-only mapping.
- Every task boundary clears current-task statistics and the active snapshot; the version counter remains monotonic for the run.

## 3. Telemetry emitted

Window install event `rgc_window_install` includes:
- tracker version and ten-step window length;
- split-half Fisher ranks and present class counts;
- principal cosine min/mean/max;
- `tr(D)`, `gamma`;
- (M) eigenvalue range;
- (H) eigenvalue range and condition number;
- parent/composed symmetry residual and composed eigenvalue range.

Per-batch APG records are emitted on **every RGC candidate batch** (not only the ordinary 100-batch sampling cadence) and include:
- tracker/window version and unique batch ID;
- exact version equality flag (`rgc_version_match`);
- route-used flag;
- CE gradient energy in (D) and (R=I-D), before and after routing;
- CE gradient cosine and norm ratio;
- per-batch parent/composed symmetry and eigenvalue diagnostics;
- a task-end exhaustive binding summary with routed batches, parent-only warm-up batches, tracker version, and mismatch count.

The per-batch probe is generated by the same custom autograd function that applies the operator. It is not reconstructed later from mutable tracker state. A task-end binding summary also records the total bound batches, parent-only warm-up batches, tracker version and mismatch count; a mismatch raises before backward, so the expected mismatch count is exactly zero.

## 4. Tests added (not yet executed)

`tests/test_h6_rgc_apg.py` contains:
- split-half window installation and (D,M,H,P_{RGC}) algebraic invariants;
- live parent rebinding while retaining the same window version;
- ten-step install cadence and monotonic versioning;
- task-boundary reset;
- exact custom-autograd gradient equality (g_{out}=P_{RGC}g_{in});
- immutable telemetry metadata;
- direct call through the production `bicyc_lebt_apg.Appr._route_gradient` override, asserting the exact batch snapshot version and route flag;
- candidate registration parity across `candidate_h6_config_ids`, `candidate_h6_config`, and the strict PGQ/QMC-GC mode validator;
- fail-closed tests for a live tracker version mismatch and a routed matrix that differs from the captured snapshot;
- protection against a later live-state change altering an already captured backward operator.

No GitHub Actions check runs were present when inspected (`check_runs=0`), and no Python environment was available through the GitHub connector. Therefore these tests are **authored but unexecuted**. Do not treat this branch as CPU-test-passed until Executor runs the suite.

## 5. Executor handoff — required order

1. Checkout this branch at the exact commit recorded in the branch head; do not cherry-pick onto a different H6 base.
2. Run:
   ```bash
   python -m unittest discover -s tests -p 'test_h6_rgc_apg.py' -v
   python -m unittest discover -s tests -p 'test_*.py'
   ```
3. Run an import/config smoke test for `approach.bicyc_lebt_apg.Appr`, `candidate_h6_config_ids()`, and `RGC-APG`. Confirm `RGC-APG` resolves to the same H6-AR config fields, with no mutation of frozen H6 defaults.
4. Inspect one instrumented batch and confirm:
   - the `P_np` handed to `_route_gradient` equals the immutable snapshot's `composed`;
   - `rgc_version_match=1` on every routed batch;
   - the snapshot version used by backward equals the tracker version captured before forward;
   - tracker version only changes after the tenth post-step observation in each task;
   - a window install affects the following batch, never the batch that completed the window;
   - KD is still identity-routed and LEBT transport/readout remain unchanged.
5. Only after CPU tests and this wiring audit pass, run **10ep seed0 P0 and P3** using the canonical runner, with official protocol-matched B0 results. No 30ep or 200ep run is authorized by this taskbook.
6. Apply the existing strict promotion gate: all three canonical metrics must strictly beat same-protocol/same-budget/same-seed official B0, and final task coverage must be at least 80% (P0 8/10; P3 16/20). Also archive the full task matrix and all RGC/APG telemetry, not only aggregate metrics.

## 6. Known boundaries

- This implementation is an H6-internal plastic-route modification. It does not touch KD, LEBT Gaussian transport, stored state, optimizer, losses, or readout.
- The mathematical design hypothesis remains unproven: stable split-half Fisher directions should preserve the parent's discriminative protection, while the complementary metric should condition plastic updates. The 10ep run tests whether the mechanism is active and whether it helps; it does not prove long-horizon success.
- Do not interpret nonzero RGC telemetry as efficacy. Require the taskwise acquisition/terminal matrix and the full runtime trace.
