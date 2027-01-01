# Candidate C139 — PVQ Boundary-Aware Tangent Release (BATR)

- status: \`design_ready_not_implemented\`
- stage_status: \`WAITING_FOR_EXECUTOR_CPU_IMPLEMENTATION\`
- direction: selective within-class LEBT anchor release using current-task discriminative scatter versus stored old Gaussian decision-boundary sensitivity
- parent: C101 PVQ
- parent_sha: \`08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b\`
- research_branch: \`brain/C139-PVQ-BATR\`
- implementation_branch: \`ar/C139-10ep\` (to be created by Executor from exact parent SHA)
- candidate_code_sha: pending
- candidate_config: \`H6-AR-C139-BATR\`
- new_module: \`src/approach/h6_c139_batr.py\`
- research_design: \`research/analysis/C139_PVQ_BATR_BRAIN_DESIGN.md\`
- executor_taskbook: \`research/h6_autoresearch/C139_BATR_EXECUTOR_TASKBOOK.md\`

## Hypothesis

C101 PVQ preserves old knowledge but late-hop new-class diagonal acquisition is suppressed by the within-class component of the routed LEBT instance anchor. C138 showed that removing most of this component restores immediate acquisition but destroys retention. C139 therefore removes only the bounded part of the within-class anchor aligned with current-task between-class directions that have low sensitivity under the stored old Gaussian Bayes decision boundaries. The class-centroid anchor and old-boundary-sensitive within anchor remain intact; the detached counterpart preserves the full distiller-parameter gradient.

## Mechanism summary

1. Build old boundary sensitivity \(F_o\) from pairwise gradients of the exact stored normalized Mahalanobis scores.
2. Build current-task class-balanced between-class scatter \(B_n\) from detached current-batch normalized features and local labels.
3. Compute \(P_{\mathrm{safe}}=(B_n+F_o+\epsilon I)^{-1/2}B_n(B_n+F_o+\epsilon I)^{-1/2}\), with \(\epsilon=1/S\), so \(0\preceq P_{\mathrm{safe}}\preceq I\).
4. Apply \(g(D)=\min(1,(D/20)^2)\) only to the tangent-mapped within-class residual of the LEBT new-to-old anchor, retaining the centroid anchor and full distiller gradient.
5. Fail closed to exact parent behavior when inputs or geometry are invalid.

## Evidence basis

- C101 P3 200ep, seed0/1 matrices: mean last-eight-task \(I=-13.98\), \(D=-5.60\), \(R=+8.38\) pp.
- C129 MGBR gives the best late P3 immediate-acquisition movement among the inspected C120-lineage candidates, but its last-eight-task \(I\) remains about -11.09pp.
- C131 MGO and C136 ARPR activate their intended release mechanisms, but late P3 \(I\) remains about -16.10pp and -14.81pp respectively.
- C138 BCA yields late P3 \(I=+10.06\)pp but \(R=-9.25\)pp, proving global within-anchor release is too destructive.
- C130/C131/C135/C136/C138 are C120-parented evidence, not C101-based performance tests. C139 is deliberately implemented on exact C101 PVQ.

## Current execution state

- No implementation or experiment has started.
- CPU implementation/tests may proceed.
- GPU submission is blocked until C137 200ep is terminal and the latest live Controller state has been re-read; do not create a second writer.
- Promotion gates, seeds, protocols, and strict 80% coverage remain unchanged.
