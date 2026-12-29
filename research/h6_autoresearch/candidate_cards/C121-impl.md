> **SUPERSEDED — DO NOT EXECUTE.** This C121/AAGF proposal did not honor the user's fixed C101-PVQ-base research requirement. The corrected research direction and Executor taskbook are C122 JB-PVT on branch `brain/C122-JVPT`, based exactly on C101 PVQ commit `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`. C121 is retained only as an audit trail; it is not the current candidate.

# C121 — Acquisition-Aligned Anchor Gradient Filter (AAGF)

- **Parent/base:** `419a499dfd09fdccf301caedefb2c968421d1193`
- **Brain design:** `research/h6_autoresearch/C121_AAGF_EXECUTOR_TASKBOOK.md`
- **Target:** H6-AR, plastic APG route only
- **Status:** taskbook prepared; implementation/GPU run pending Executor
- **Mechanism family:** H6-internal shared-feature gradient routing; one-sided anchor conflict projection

## Hypothesis

At long P3 horizons the identity-routed LEBT (L_{new\to old}) backbone anchor gradient can be comparable to or larger than the APG-routed current-task plastic gradient. When its per-sample component opposes the current-task CE+AC gradient, it can cancel acquisition. C113 200ep P3 seed0 APG telemetry shows anchor/plastic norm ratios of 0.98–1.69 over tasks 10–19, while taskwise immediate acquisition becomes strongly negative. Directional conflict has not yet been established; C121 must measure it.

## Intervention

Keep the raw plastic gradient (g_p) and existing APG transform unchanged. For each sample, replace only the anchor gradient (g_a) by its projection onto the half-space (langle g_p,g_a^{safe}angle\ge0):

[
g_a^{safe}=g_a-\frac{\min(\langle g_a,g_p\rangle,0)}{\|g_p\|^2+\epsilon}g_p.
]

Then return (P^Tg_p+g_a^{safe}) to the backbone. This preserves compatible anchor components and removes only the component that directly opposes the plastic objective. It gives a first-order non-interference inequality when (P\succeq0).

## Distinction from C109 SCC

C109's symmetric conflict merge changed both CE and KD gradients and restored the merged norm; its 10ep P3 coverage was 14/20. C121 is asymmetric, per-sample, modifies only the (L_{new\to old}) anchor gradient, does not rescale the merged norm, and leaves the plastic gradient invariant.

## Frozen constraints

No gate, baseline, seed policy, hyperparameter, APG/LEBT activation, readout, refit, or Controller change. C121 must be a sibling from the exact base above; do not stack C119 RHA or C120 VPL. Implement and CPU-test while C120 finishes, then request the standard 10ep P0/P3 seed0 screen through the existing Controller.
