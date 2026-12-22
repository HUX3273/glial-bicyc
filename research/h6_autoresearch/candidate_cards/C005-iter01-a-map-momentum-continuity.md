# C005 iteration 1 — A-map momentum continuity

- **Parent:** `cfe3886d6e71`
- **Candidate:** C005, 10ep screening
- **Direction key:** `a_map_continuity` (A: boundary-local A-map dynamics / optimizer continuity)
- **Observed evidence:** C004's affine-anchor gains did not survive its 30ep gate (P0 A_last -0.300 pp, F_last -0.640 pp, coverage 5/10; P3 coverage 13/20). This candidate moves to the assigned optimizer-continuity direction. R358 reports similar total A optimization work but different boundary segmentation, making the fresh momentum reset at each boundary a plausible source of composition mismatch.

## Hypothesis and derivation

At each task boundary, H6 constructs a new adapter optimizer even when the adapter starts from the same warm-start parameter state. With SGD momentum 0.9, the first local updates discard the previous boundary's velocity. If the local A-map updates are composed across tasks, that repeated zero-velocity restart can create inconsistent update directions and accumulate old-support displacement. Reusing only the prior `momentum_buffer` for the matching adapter parameters carries the first-order optimizer state across the composition while retaining the current boundary's learning rate, weight decay, scheduler, batches, objective, clipping, and epoch budget.

Formally, for boundary-local gradient (g_t^k), the control resets (v_{t,0}=0) and updates (v_{t,k}=0.9v_{t,k-1}+g_t^k). This candidate initializes the next boundary from the previous terminal buffer (v_{t+1,0}=v_{t,K}), with the same parameter order and shapes. No task index or protocol-specific behavior is used; incompatible optimizer structure fails closed to a fresh optimizer.

## Code path and mechanism evidence

- `Appr._adapt_unrouted_quadrature` and `Appr._adapt_routed` in `src/approach/bicyc_lebt.py` restore and snapshot the optimizer state for H6-AR only.
- `src/approach/h6_a_optimizer_continuity.py` copies and validates momentum buffers, leaves fresh optimizer-group settings intact, and emits a record only after a nonzero buffer was restored and followed by an optimizer step.
- `fsccl74/run_h6_reset.py` routes successful carry records to `diag/lebt_s<seed>.jsonl`; regular controller telemetry stays in `diag/lebt_controller_s<seed>.jsonl`. This makes the verifier's fixed `diag_counts['lebt']` effect counter count successful momentum-carry events.
- **Ablation:** clear `_h6_a_optimizer_state` before each boundary while keeping the same implementation, current-task objective, and all training settings. This removes only the carried momentum.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"Carry nonzero SGD momentum buffers across H6-AR boundary-local A-map adapters to reduce accumulated composition mismatch while leaving each boundary's fit and scheduler unchanged.","activation_counts":["pgq","pgq_eval","lebt","apg"],"effect_counters":{"lebt":1},"falsifier":"No successful nonzero momentum-buffer reuse after a boundary, no lower long-horizon A-map composition/update displacement, or degraded A_last/A_inc while F_last improves."} -->

## Predictions and falsifiers

- **Expected metrics:** reduce `F_last` on P0 and P3 by stabilizing old-Gaussian transport; keep `A_last` and `A_inc` near or above the H6-AR foundation by leaving current-task fitting unchanged.
- **Long-horizon composition prediction:** mean old-Gaussian support displacement from pre/post adaptation sufficient statistics should be lower than the matched H6-AR reset-momentum control, while per-boundary `a_parameter_update_norm` and `last_current_pair_loss` in the mechanism records show that the effect did not come from suppressing current-pair fitting. Expected signs are lower old-support displacement and comparable current-pair loss.
- **Falsifier:** no successful nonzero momentum reuse; no reduction in old-support displacement/update accumulation; or A_last/A_inc degrade while F_last improves.

## Verification record

- **Implementation SHA:** pending `autoresearch.py finish`.
- **Evidence:** pending fixed 10ep Verify and Guard (P0/P3, seeds 0 and 1 only).
- **Verdict:** pending screening.
