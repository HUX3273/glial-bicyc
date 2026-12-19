# R349 — DSP finite-step feasibility and A0 curvature audit (offline only)

**No training, no optimizer.step, no src/approach change.** Source pinned at `de727ccae259` (clean=True). R348 inputs hashed and immutable. ECAF/ECAFR/ECAFR2/ECAFR3 all inactive (zero keys in exact env.json for P0/P3); GLIA_VAR=lebt (no APG adapter operator); alpha=beta=1.0. A0 = L_MSE + L_AC exactly.

## Q1 — Does raw DSP decrease held-out profile loss in central AND one-sided differences?

| proto | direction | eps | hold n | one-sided + <0 | one-sided − <0 | central slope <0 |
|---|---|---:|---:|---:|---:|---:|
| P0 | raw | 0.0001 | 32 | 32/32 | 3/32 | 32/32 |
| P0 | raw | 0.001 | 32 | 32/32 | 4/32 | 32/32 |
| P0 | raw | 0.01 | 32 | 32/32 | 4/32 | 32/32 |
| P0 | raw | 0.03 | 32 | 32/32 | 3/32 | 32/32 |
| P0 | proj | 0.0001 | 32 | 32/32 | 1/32 | 32/32 |
| P0 | proj | 0.001 | 32 | 32/32 | 3/32 | 32/32 |
| P0 | proj | 0.01 | 32 | 32/32 | 2/32 | 32/32 |
| P0 | proj | 0.03 | 32 | 32/32 | 5/32 | 32/32 |
| P3 | raw | 0.0001 | 72 | 72/72 | 9/72 | 72/72 |
| P3 | raw | 0.001 | 72 | 72/72 | 11/72 | 72/72 |
| P3 | raw | 0.01 | 72 | 72/72 | 23/72 | 72/72 |
| P3 | raw | 0.03 | 72 | 72/72 | 14/72 | 72/72 |
| P3 | proj | 0.0001 | 72 | 72/72 | 5/72 | 72/72 |
| P3 | proj | 0.001 | 72 | 72/72 | 16/72 | 72/72 |
| P3 | proj | 0.01 | 72 | 72/72 | 18/72 | 72/72 |
| P3 | proj | 0.03 | 72 | 72/72 | 21/72 | 72/72 |

Note: these are 4 hold designs × boundaries × eps, clustered by boundary; not independent n.

## Q2 — P3 task 8 A0 increase: first-order, curvature, cancellation?

R348 preserved: A0 0.020024 → 0.023263 (+0.0032386 absolute, +13.92% relative). R349 reconstructs base L_MSE=0.733770, L_AC=-0.710507 (signed), L_A0=0.023263, S_A0=1.444277.
- raw eps=0.0001: analytic g0·d=0.139417, A0 central slope=0.073016 (gap -0.066401), one-sided A0 change=0.000015 vs first-order 0.000014 → curvature residual 0.000001.
- raw eps=0.001: analytic g0·d=0.139417, A0 central slope=0.078261 (gap -0.061156), one-sided A0 change=0.000157 vs first-order 0.000139 → curvature residual 0.000017.
- raw eps=0.01: analytic g0·d=0.139417, A0 central slope=0.161928 (gap 0.022511), one-sided A0 change=0.003239 vs first-order 0.001394 → curvature residual 0.001844.
- raw eps=0.03: analytic g0·d=0.139417, A0 central slope=0.346742 (gap 0.207325), one-sided A0 change=0.020804 vs first-order 0.004183 → curvature residual 0.016622.
- proj eps=0.0001: analytic g0·d=0.000000, A0 central slope=0.003278 (gap 0.003278), one-sided A0 change=0.000001 vs first-order 0.000000 → curvature residual 0.000001.
- proj eps=0.001: analytic g0·d=0.000000, A0 central slope=0.009179 (gap 0.009179), one-sided A0 change=0.000019 vs first-order 0.000000 → curvature residual 0.000019.
- proj eps=0.01: analytic g0·d=0.000000, A0 central slope=0.091568 (gap 0.091568), one-sided A0 change=0.001831 vs first-order 0.000000 → curvature residual 0.001831.
- proj eps=0.03: analytic g0·d=0.000000, A0 central slope=0.275201 (gap 0.275201), one-sided A0 change=0.016512 vs first-order 0.000000 → curvature residual 0.016512.
- raw eps=0.0001 component deltas: L_MSE +0.000016, L_AC -0.000002, total +0.000015, scale-aware +0.000018.
- raw eps=0.001 component deltas: L_MSE +0.000179, L_AC -0.000023, total +0.000157, scale-aware +0.000202.
- raw eps=0.01 component deltas: L_MSE +0.003453, L_AC -0.000215, total +0.003239, scale-aware +0.003668.
- raw eps=0.03 component deltas: L_MSE +0.021454, L_AC -0.000649, total +0.020804, scale-aware +0.022103.
- proj eps=0.0001 component deltas: L_MSE +0.000003, L_AC -0.000003, total +0.000001, scale-aware +0.000006.
- proj eps=0.001 component deltas: L_MSE +0.000050, L_AC -0.000031, total +0.000019, scale-aware +0.000081.
- proj eps=0.01 component deltas: L_MSE +0.002150, L_AC -0.000319, total +0.001831, scale-aware +0.002469.
- proj eps=0.03 component deltas: L_MSE +0.017472, L_AC -0.000960, total +0.016512, scale-aware +0.018433.

## Q3 — How often does raw DSP increase A0 at each epsilon (absolute + scale-aware)?

| proto | eps | n | A0 total + | A0 total − | mean ΔL_A0 | mean ΔL_A0/S_A0 |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 0.0001 | 8 | 3 | 5 | -0.000001 | -0.000001 |
| P0 | 0.001 | 8 | 5 | 3 | +0.000001 | +0.000001 |
| P0 | 0.01 | 8 | 8 | 0 | +0.000751 | +0.000621 |
| P0 | 0.03 | 8 | 8 | 0 | +0.007173 | +0.005950 |
| P3 | 0.0001 | 18 | 5 | 13 | -0.000007 | -0.000005 |
| P3 | 0.001 | 18 | 5 | 13 | -0.000053 | -0.000035 |
| P3 | 0.01 | 18 | 16 | 2 | +0.001190 | +0.000772 |
| P3 | 0.03 | 18 | 18 | 0 | +0.015056 | +0.009803 |

## Q4 — Does half-space projection remove first-order A0 conflict and retain DSP improvement?

- raw: first-order conflict (g0·d > 0) at 8/26 boundaries; median proj_coeff=0.0000; infeasible projections=0.
- proj: first-order conflict (g0·d > 0) at 0/26 boundaries; median proj_coeff=0.0000; infeasible projections=0.

## Q5 — Is there a single common epsilon where raw or projected decreases held-out DSP and does not increase exact A0 on BOTH P0 and P3?

| direction | eps | P0 feasible/P0 n | P3 feasible/P3 n | mean hold ΔDSP P0 | mean hold ΔDSP P3 | mean A0 Δ P0 | mean A0 Δ P3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| raw | 0.0001 | 5/8 | 13/18 | -0.00004 | -0.00004 | -0.000001 | -0.000007 |
| raw | 0.001 | 3/8 | 13/18 | -0.00045 | -0.00043 | +0.000001 | -0.000053 |
| raw | 0.01 | 0/8 | 2/18 | -0.00436 | -0.00416 | +0.000751 | +0.001190 |
| raw | 0.03 | 0/8 | 0/18 | -0.01232 | -0.01154 | +0.007173 | +0.015056 |
| proj | 0.0001 | 5/8 | 16/18 | -0.00004 | -0.00004 | -0.000001 | -0.000010 |
| proj | 0.001 | 3/8 | 13/18 | -0.00045 | -0.00043 | -0.000005 | -0.000080 |
| proj | 0.01 | 0/8 | 2/18 | -0.00436 | -0.00416 | +0.000683 | +0.000914 |
| proj | 0.03 | 0/8 | 0/18 | -0.01231 | -0.01153 | +0.006961 | +0.014171 |

**Common feasible (all boundaries both protocols, held-out DSP down and A0 not up): .**

## Q6 — Does true generating-class accuracy stay within R348 range on every hold design?

- P0 raw eps=0.0001: GC after-step change on 4 designs range [+0.0000, +0.0002]; per-design before range [0.3102, 0.4543], after range [0.3104, 0.4543]; no design drops >1pp=True.
- P0 raw eps=0.001: GC after-step change on 4 designs range [-0.0004, +0.0005]; per-design before range [0.3102, 0.4543], after range [0.3105, 0.4539]; no design drops >1pp=True.
- P0 raw eps=0.01: GC after-step change on 4 designs range [-0.0018, +0.0018]; per-design before range [0.3102, 0.4543], after range [0.3098, 0.4547]; no design drops >1pp=True.
- P0 raw eps=0.03: GC after-step change on 4 designs range [-0.0029, +0.0042]; per-design before range [0.3102, 0.4543], after range [0.3104, 0.4563]; no design drops >1pp=True.
- P0 proj eps=0.0001: GC after-step change on 4 designs range [+0.0000, +0.0002]; per-design before range [0.3102, 0.4543], after range [0.3104, 0.4543]; no design drops >1pp=True.
- P0 proj eps=0.001: GC after-step change on 4 designs range [-0.0004, +0.0005]; per-design before range [0.3102, 0.4543], after range [0.3105, 0.4539]; no design drops >1pp=True.
- P0 proj eps=0.01: GC after-step change on 4 designs range [-0.0018, +0.0018]; per-design before range [0.3102, 0.4543], after range [0.3098, 0.4547]; no design drops >1pp=True.
- P0 proj eps=0.03: GC after-step change on 4 designs range [-0.0029, +0.0042]; per-design before range [0.3102, 0.4543], after range [0.3100, 0.4563]; no design drops >1pp=True.
- P3 raw eps=0.0001: GC after-step change on 4 designs range [-0.0003, +0.0001]; per-design before range [0.1280, 0.5430], after range [0.1280, 0.5430]; no design drops >1pp=True.
- P3 raw eps=0.001: GC after-step change on 4 designs range [-0.0006, +0.0008]; per-design before range [0.1280, 0.5430], after range [0.1279, 0.5430]; no design drops >1pp=True.
- P3 raw eps=0.01: GC after-step change on 4 designs range [-0.0036, +0.0023]; per-design before range [0.1280, 0.5430], after range [0.1280, 0.5430]; no design drops >1pp=True.
- P3 raw eps=0.03: GC after-step change on 4 designs range [-0.0052, +0.0125]; per-design before range [0.1280, 0.5430], after range [0.1276, 0.5500]; no design drops >1pp=True.
- P3 proj eps=0.0001: GC after-step change on 4 designs range [-0.0003, +0.0001]; per-design before range [0.1280, 0.5430], after range [0.1280, 0.5430]; no design drops >1pp=True.
- P3 proj eps=0.001: GC after-step change on 4 designs range [-0.0006, +0.0008]; per-design before range [0.1280, 0.5430], after range [0.1279, 0.5430]; no design drops >1pp=True.
- P3 proj eps=0.01: GC after-step change on 4 designs range [-0.0036, +0.0023]; per-design before range [0.1280, 0.5430], after range [0.1280, 0.5430]; no design drops >1pp=True.
- P3 proj eps=0.03: GC after-step change on 4 designs range [-0.0052, +0.0125]; per-design before range [0.1280, 0.5430], after range [0.1275, 0.5500]; no design drops >1pp=True.

## Bootstrap (all four designs, eps=1e-2)

| direction | design rows | stable improve (hi<0) | stable harm (lo>0) |
|---|---:|---:|---:|
| raw | 104 | 104 | 0 |
| proj | 104 | 104 | 0 |

## Handoff

Geometry diagnostic only. No DSP candidate, no online controller, no source change, no 10ep/30ep/200ep authorized. Return to Brain with CSVs, component A0 tables, curvature residuals, per-design GC/bootstrap and this report.
