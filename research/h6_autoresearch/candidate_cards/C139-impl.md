# Candidate C139 — PVQ Boundary-Aware Tangent Release (BATR)

- status: `stage2_channel_b_exploration_complete_user_reported_evidence_sync_pending`
- stage_status: `10ep_passed; 30ep_channel_a_failed_channel_b_passed; no_200ep_authorized`
- direction: selective within-class LEBT anchor release using current-task discriminative scatter versus stored old Gaussian decision-boundary sensitivity
- parent: C101 PVQ
- parent_sha: `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`
- research_branch: `brain/C139-PVQ-BATR`
- implementation_branch: `ar/C139-BATR-10ep` (the old `ar/C139-10ep` name is occupied by a different C139-EBPC candidate parented on C120; never reuse it)
- candidate_code_sha: pending remote identity verification; user reports 30ep execution, but the corresponding BATR evidence branch is not yet visible in the GitHub branch list
- candidate_config: `H6-AR-C139-BATR` (Brain research alias; production Controller numeric candidate ID must be newly allocated, not `C139`)
- new_module: `src/approach/h6_c139_batr.py`
- research_design: `research/analysis/C139_PVQ_BATR_BRAIN_DESIGN.md`
- executor_taskbook: `research/h6_autoresearch/C139_BATR_EXECUTOR_TASKBOOK.md`

## Hypothesis

C101 PVQ preserves old knowledge but late-hop new-class diagonal acquisition is suppressed by the within-class component of the routed LEBT instance anchor. C138 showed that removing most of this component restores immediate acquisition but destroys retention. C139 therefore removes only the bounded part of the within-class anchor aligned with current-task between-class directions that have low sensitivity under the stored old Gaussian Bayes decision boundaries. The class-centroid anchor and old-boundary-sensitive within anchor remain intact; the detached counterpart preserves the full distiller-parameter gradient.

## Mechanism summary

1. Build old boundary sensitivity \(F_o\) from pairwise gradients of the exact stored normalized Mahalanobis scores.
2. Build current-task class-balanced between-class scatter \(B_n\) from detached current-batch normalized features and local labels.
3. Compute \(A_o=(I+S F_o)^{-1/2}\) and \(P_{\mathrm{safe}}=A_oB_nA_o\), so \(0\preceq P_{\mathrm{safe}}\preceq I\).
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
- 30ep Channel B is an exploratory stop; 200ep is not authorized. The latest live Controller readback at 2027-01-01T23:56:24Z shows C140 RUNNING_200EP, not C137; always refresh before scheduling.
- Promotion uses `research/EXPERIMENT_PROTOCOL.md` §9.6 (R356: 70% terminal coverage) plus active `v4_dual_channel`; Channel B is exploratory at 10/30ep only, while 200ep final acceptance is Channel A only.


## User-reported stage outcome (awaiting immutable raw-bundle readback)

- 10ep: PASS under R356 / active dual-channel decision; P0 coverage 8/10, P3 15/20; all six P0/P3 aggregate signed deltas positive.
- 30ep: Channel A FAIL; P0 coverage 6/10 and P3 F_last worsens by 0.22pp. Channel B tail exploration PASS under the reported 1.5pp non-catastrophic guard. P0 TailI +2.133 / TailD +2.833 / coverage 3/3; P3 TailI +4.433 / TailD +5.600 / coverage 6/6 / TailR +1.167. No 200ep promotion.
- The user-reported archive branch `evidence/C139-BATR` (HEAD prefix `067dfa18`) was not resolvable in the current GitHub branch listing at audit time. Do not treat these numbers as raw-file-verified until the report, result JSON, matrices, manifests and Controller decision are remotely readable.
