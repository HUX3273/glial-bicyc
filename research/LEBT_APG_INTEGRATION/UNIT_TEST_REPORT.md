# R1-S3 Unit Test Report

Executed on the server (`lthpc`, RTX 2080 Ti, torch 1.12.1+cu102) with

```
PYTHONPATH=shims:src
LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
/home/hxz/miniconda3/envs/jittor_env/bin/python scripts/test_lebt_apg_fusion.py
```

Raw JSON: `metrics/unit_tests.json`.

## Test 3 — transport gradient conservation (feature-level, toy 16-D)

`transport_aware` routes only the CE/AC view. The transport (KD/distillation)
view is an identity `view_as`.

| quantity | value |
|---|---:|
| `P_fro` | 3.766176700592041 |
| C3 CE-gradient error vs `P^T g_cls` | 0.0 |
| C3 transport-gradient error vs untouched | 0.0 |
| C3 \(r_T=\lVert g_{T,after}-g_{T,before}\rVert/\lVert g_{T,before}\rVert\) | 0.0 |
| C5 \(r_T\) | 0.4172728657722473 |
| C5 combined error vs `P^T(g_cls+g_kd)` | \(4.77\times10^{-7}\) |

This is the exact linear-backward identity used by C3. It does not yet include
LEBT's full loss graph; the run-level `grad_distill_norm_before/after` probe is
the in-situ check.

## Test 4 — update order / checkpoint repeatability (toy 16-D)

A full cycle was: `zero_grad → forward → route → backward → clip → step →
APG.form → APG.refresh`. State snapshot included model, distiller, optimizer,
`K`, `P`, `P_A`, `P_D` and RNG. The next cycle was replayed after restore.

| quantity | diff |
|---|---:|
| loss step2 vs replay | 0.0 |
| model state | 0.0 |
| optimizer state | 0.0 |
| APG `K` | 0.0 |
| APG `P` | 0.0 |
| LEBT `P_A` | 0.0 |
| LEBT `P_D` | 0.0 |

## Isotropic dose matching

`make_isotropic_operator(P)` matches `||P||_F`:

| quantity | value |
|---|---:|
| `P_fro` | 3.5160906314849854 |
| `iso_fro` | 3.516090806243466 |
| `trace(P, β=1)` | 15.50490665435791 |
| `trace(P, β=10)` | 9.505891799926758 |

The actual CE-gradient ratio is reported per run as the second (audit) metric;
Frobenius equality is not presented as update-norm equality.

## Test 1 — APG-off equivalence

Run-level 2-task smoke: `C1` (`bicyc_lebt`) vs `C1off`
(`bicyc_lebt_apg --apg-mode off`), same seed 1993, same data order, same
archived protocol.

| quantity | C1 | C1off | diff |
|---|---:|---:|---:|
| `A_inc` | 77.075 | 77.075 | 0.000 |
| `A_last` | 65.450 | 65.450 | 0.000 |
| `Forget` | 15.100 | 15.100 | 0.000 |
| `cur9` | 57.300 | 57.300 | 0.000 |
| `task0` | 73.600 | 73.600 | 0.000 |

All three shared `acc_tag` cells (`0,0`, `1,0`, `1,1`) differ by exactly 0.0
after the official logger's 0.1-rounding. The raw official log values are also
identical. **PASS.**

## Test 2 — LEBT-off equivalence

Run-level 2-task smoke: `C2b1` (`bicyc_apg --apg-mode plastic --apg-beta 1`) vs
`C2base` (`bicyc_lebt_apg` with `GLIA_VAR=base`, same APG args), seed 1993.

| quantity | C2b1 | C2base | diff |
|---|---:|---:|---:|
| `A_inc` | 74.950 | 74.950 | 0.000 |
| `A_last` | 61.800 | 61.800 | 0.000 |
| `Forget` | 9.600 | 9.600 | 0.000 |
| `cur9` | 45.100 | 45.100 | 0.000 |
| `task0` | 78.500 | 78.500 | 0.000 |

All three shared matrix cells differ by exactly 0.0. `P_fro`, `P_min_eig`,
`P_max_eig`, `grad_cls_ratio` and `grad_distill_ratio` are also identical
between the two runs (P_fro 2.531/2.510, CE ratio 0.31998, KD ratio 1.0), so the
wrapper did not shift APG's update object or state timing. **PASS.**

Both Test 1 and Test 2 passed before the formal matrix was launched. The full
10-task matrix additionally checks that C0 equals the R1-S B0 baseline where the
protocol is identical.

## Test 5 — C5 diagnostic path (run-level smoke)

`C5b1` (`lebt_apg_naive`, β=1) was run for two tasks on seed 1993 in a separate
results root (`smoke_c5/`) because this arm additionally routes LEBT's adapter
transport update, a path not exercised by Test 1/2.

| quantity | value |
|---|---:|
| `A_inc` | 76.720 |
| `A_last` | 64.750 |
| `Forget` | 12.300 |
| `cur9` | 53.100 |
| runtime errors | none |

The adapter hook ran without shape/device errors and produced a finite metric
matrix. C5's feature-level \(r_T=0.417\) (Test 3) confirms that, unlike C3, it
does change the transport feature gradient; this is intentional for the naive
diagnostic. **PASS (functional smoke only; not a performance claim).**
