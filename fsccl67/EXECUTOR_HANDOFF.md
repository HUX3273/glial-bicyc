# FSCCL-67 — Executor handoff

**Code status:** CPU contract suite passed on the code commit immediately preceding this handoff document:
`9bf8992a16a2b1c3c56f418021a36f850af1e762`

**Branch:** `fsccl67-m07-ipw-causal-audit`

**Base:** `fsccl66-m07-propensity-contract`

**Scope:** M07 causal-response estimator and transition/audit contract only. H6_eff, official metrics, selector thresholds, benchmark, and FSCCL research constitution are unchanged.

## What changed

1. The adaptive dimension and sign assignment probabilities are logged as a joint propensity:
   `e(d,s|x,h)=q_d(x,h)p_s(x,d,h)`.
2. M07 response-model updates now use stabilized inverse-joint-propensity weighted RLS against a fixed uniform reference assignment over three contrasts and two signs:
   `w=(1/6)/e(d,s|x,h)`.
3. The contrast basis and propensity semantics live in one shared module, `src/approach/glia61/m07_contract.py`.
4. The controller binds each M07 intervention record to the canonical seven-dimensional action actually applied and records the realised dose.
5. The offline audit checks propensity factorisation, weight, scalar neutrality, realised signed dose, contrast purity, and requires an M07 intervention record on every candidate transition. The SHUF arm is intentionally not required to carry candidate-side M07 intervention metadata.
6. The new contract module is included in the runtime source manifest.

## CPU verification

Push workflow #247 succeeded:
- compile and launcher syntax checks passed;
- 70 tests passed;
- 14 subtests passed.

No GPU experiment was run by Brain. The earlier FSCCL-65/66 failed runs remain immutable and invalid.

## Executor-owned next step

Executor should independently decide the validation design, run count, training budget, GPU/resource schedule, and parallelization. Do not treat this handoff as a prescribed run matrix.

For any validation chosen, preserve the exact checked-out commit and report:
- runtime identity and source manifest including `m07_contract.py`;
- candidate transition audit and the per-row M07 propensity/action binding;
- realised contrast dose, assignment probabilities, and stabilized IPW weights;
- delayed-credit alignment and the number of credited versus right-censored actions;
- official continual-learning metrics and paired counterfactual evidence under the unchanged selector.

The M07 outcomes remain training-batch acquisition/old-prototype-retention proxies. Passing these code contracts does not establish a causal gain in final A_last or Forget. Only Executor's official benchmark evidence can decide whether the mechanism merits further development.
