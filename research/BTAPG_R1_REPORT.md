# BT-APG R1 Report

**Status:** implementation and preflight/equivalence complete. The 15-run formal matrix has **not** been run. This report therefore contains no performance adjudication and no SOTA claim.

## 1. What was implemented

- `src/approach/apg_geometry.py` — EventCapture, 64-D APG state, gradient preconditioner, B3/B4 control operators, diagnostics.
- `src/approach/bicyc_apg.py` — sibling subclass of the official BiCyC `Appr`; `off` is a direct `super()` call, `all/plastic/shuffled/isotropic` mirror the official `train_backbone` loop with feature-gradient routing.
- `src/approach/test_apg_geometry.py` — mathematical invariants, B1/B2 gradient equations, parameter-isolation tests, B3/B4 controls, task-boundary state, structural B0 dispatch.
- `scripts/run_btapg_round1.sh` — 15-run launcher that reads the archived args, fixes the missing `--seed`, and allocates one process per GPU.
- `scripts/verify_btapg_round1.py` — official-file hash audit, archived-config audit, unit tests, toy B0 equivalence, toy APG-mode smoke.
- `research/BTAPG_R1_PROTOCOL.md` — frozen protocol and design rationale.

No official BiCyC file was modified.

## 2. Archived-config correction

The archived local 200-epoch baseline is:

```
evidence/runs/official_cf_lbi1_s1993/args-2026-11-25-21-51-15.txt
```

It records `lambda_bi=1.0`, `lamb=1.0`, `lambda_cycle=2.0`, `pair_preserve=true`, `lambda_pair=0.05`.

The official implementation default is `lambda_cycle=1.0`. The default is not the archived run value. The launcher reads `lambda_cycle` from the archived args file and asserts the frozen comparison point; it does not hardcode 2.0.

The official five-seed shell script also omits `--seed "$SEED"`. The BT-APG launcher always passes `--seed "$SEED"` explicitly.

## 3. Design decisions

### 3.1 APG time constant

R059's `rho=0.999` was a ~1000-step horizon on 60–500-step toy tasks. BiCyC-CIFAR100-10×10 has 5,000 samples/task; batch 256 with `drop_last=True` gives 19 updates/epoch, i.e. 570 updates for a 30-epoch task and 3,800 for a 200-epoch task (the earlier 39,000 figure incorrectly assumed 50,000 samples/task). R1 uses a task-length-aware horizon

\[
\rho=\exp(-1/H),\quad H=\text{horizon\_tasks}\times H_{\text{task}},
\]

and rescales the innovation weight to preserve the R059 steady-state gain:

\[
\alpha = \alpha_{\text{ref}}\frac{1-\rho}{1-\rho_{\text{ref}}},\quad
\alpha/(1-\rho)=500.
\]

For `H=570` (R1-S), `rho≈0.9982471521`, `alpha≈0.8764239647`; for `H=3,800` (R1-F), `rho≈0.9997368767`, `alpha≈0.1315616359`; `beta=10`. This is a time-unit conversion, not a scan. The resolved values are written to every diagnostic record.

### 3.2 64-D spectral coverage

R059's `top_k=8` covered 8/12 of the representation. R1 preserves that ratio: `top_k=43` for 64-D. The compensation term `0.5*(I-UU^T)` is a positive gain on the complement of the top-k activity subspace, i.e. a plasticity allocation term. It is not an old-knowledge transport claim.

### 3.3 Gradient split

`GradientPrecondition` is identity forward and applies `P.T` only in backward:

\[
g_{\text{backbone}} = g_{\text{out}}P^\top.
\]

- B1: CE, AC, and D all routed: \(P(g_{\text{CE}}+g_D+g_{\text{AC}})\).
- B2: CE and AC routed, D unmodified: \(P(g_{\text{CE}}+g_{\text{AC}})+g_D\).
- B3: B2 with \(QPQ^\top\), fixed Q per seed.
- B4: B2 with \(sI\), \(s=\sqrt{\sum P^2/64}\).

The D path in B2 uses `features.view_as(features)` only so a diagnostic hook can measure it separately. It is an identity operation; the D path gradient is bitwise identical to no-APG in the toy test.

## 4. Verification results

### 4.1 Unit tests

`src/approach/test_apg_geometry.py`: **all tests passed** (T1–T9), including:

- K/P symmetric, PSD, finite, 64×64;
- B1 equation \(P(g_{\text{CE}}+g_D+g_{\text{AC}})\);
- B2 equation \(P(g_{\text{CE}}+g_{\text{AC}})+g_D\);
- classifier, distiller, adapter parameter gradients unchanged;
- B3 eigenvalue preservation and fixed Q;
- B4 Frobenius matching;
- local RNG does not consume global NumPy/Torch RNG;
- task boundary resets `e`/`h_prev` but keeps `c` and K;
- `off` mode calls the official `super().train_backbone`.

### 4.2 B0 equivalence (toy protocol)

Official `bicyc` vs `bicyc_apg --apg-mode off`, 2 tasks × 2 epochs, same seed, deterministic CPU toy data:

| Quantity | Max abs difference |
|---|---|
| initial parameters | 0.0 |
| final backbone parameters | 0.0 |
| distiller parameters | 0.0 |
| adapter parameters | 0.0 |
| prototype means | 0.0 |
| prototype covs | 0.0 |
| per-batch CE loss (20 each) | 0.0 |
| post-step parameter checksums (20 each) | identical |

This is a structural and numerical equivalence test on a toy protocol, not a CIFAR-100 result. The off path is a direct `super()` dispatch, so no separate reimplementation is involved.

### 4.3 APG mode smoke (toy protocol)

B1/B2/B3/B4 each ran 2 tasks × 2 epochs. All diagnostics showed:

- `top_k=43`;
- q nonzero on some batches;
- K nonzero and finite;
- P non-identity and changing;
- B1 D-path gradient moved; B2/B3/B4 D-path gradient remained exactly unchanged;
- task-end records present.

The toy data also produced some `q > 0.99` dimensions (`q_saturated_fraction` nonzero). This is recorded as a feature-scale/protocol observation, not used to change `tau`, `kappa`, or any APG parameter in R1.

The combined `--all` verification wrote `results/BTAPG_R1/code_hashes/verification_all_toy.json` with `ok=true`; its `b0_equivalence` block reports all parameter/loss differences at 0.0 and identical post-step hashes.

## 5. Current lock/protocol caveats

1. `src/approach/models/resnet18.py` is protected by the task spec but has no entry in `BASELINE_CODE_LOCK.md`. Its measured md5 is `63743c728ce58d5ec52e69e0119c340b`; the verifier labels it `OBSERVED_ONLY` and fails closed unless `--accept-observed-resnet18` is passed.
2. The local repo's `data_loader.py` is the upstream snapshot with `TrivialAugmentWide`; the server's is the crop+flip patch. The formal matrix must run on the same track as its B0 comparator.
3. The official `--save-models` logger saves the outer `LLL_Net`, but `bicyc.Appr` replaces `self.model` with its own `resnet18`. Official checkpoints are therefore not the trained backbone. R1 uses metrics and APG diagnostics as primary evidence; a dedicated checkpoint hook is future work.

## 6. Not done

- No 15-run formal matrix.
- No CIFAR-100 200-epoch A_inc/A_last/Forgetting table.
- No B2 vs B0/B3/B4 performance adjudication.
- No A-Jacobian transport.
- No claim that APG improves BiCyC.

The next executable step is the formal matrix on a GPU server after the resnet18 lock gap and data-loader track are explicitly accepted.
