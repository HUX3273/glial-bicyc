# 50-round spiral: R111–R160

Five passes over the same question — *which internal quantity makes H6's mechanism act
differently per protocol, and what replaces it* — each with a higher-resolution measurement
and an explicit right to overturn the previous pass (exercised twice already: R111 overturned
my own R110 boundary claim; the C29 invariant statement was corrected at R112).

Acceptance set: P0 (T=10) and P3 (T=20), against the protocol-matched official B0 **and** the
hyperparameter-aligned control. P4 withdrawn (R109).

---

## S1 · R111–R120 — Boundary and attribution (mostly zero-GPU)

| # | Question | Measurement | Decision rule |
|---|---|---|---|
| R111 | Is the tasks-6..9 deficit caused by APG's index? | natural experiment: frozen (LEBT@5) vs candidate (LEBT@2), APG@6 in both | done: boundary not stable across arms → **claim withdrawn** |
| R112 | What replaces "index causes cost"? | per-arm d_peak vs d_forg by task | done: cost is peak-side and dose-predicted |
| R113 | Does the routing actually engage where claimed? | APG diag: operator norm / refresh count per task | if routing is inactive on tasks 0–5, the boundary story is dead twice over |
| R114 | Is the peak cost the readout or the loss path? | C26/C27 at 200ep (30ep is a biased instrument, R102) | cost in readout → fix the operator; cost in loss → fix the routing scope |
| R115 | How much of the per-task gap is repairable? | decompose per task into peak-vs-aligned and forg-vs-aligned | sets the ceiling for any operator-level fix |
| R116 | Is the aligned control's late-task strength a property of λ_bi or of no-mechanism? | aligned control vs official, per task | if it is λ_bi, the mechanism must beat a moving target |
| R117 | Formalise the cost model | cost_i = constraint × (unrepaid transitions) | gives a testable prediction for any onset rule |
| R118 | Does the model predict arm B (APG count/20)? | model prediction vs measured | a failed prediction kills the model, not just the arm |
| R119 | Literature: EFC's anisotropic importance → operator form | map to `I + Pi(P−I)Pi` vs full-space | selects C29's exact form |
| R120 | S1 verdict | consolidate | proceed to S2 only with a surviving causal statement |

## S2 · R121–R130 — Mechanism mathematics

| # | Question |
|---|---|
| R121 | What exactly does `route_gradient` do to the current task's CE gradient? (read the autograd path, not the comment) |
| R122 | Derive the peak cost as a function of the operator's deviation from identity on the task's own discriminative directions |
| R123 | Is there a protocol-free proxy for "directions the current task needs"? (within-class scatter of the current task, available at training time) |
| R124 | Formalise the candidate: constrain the old span, leave the complement exact |
| R125 | Prove the invariance property and its limits (rank cap, numerical conditioning) |
| R126 | Check the operator stays a contraction / preserves the Bayes readout's assumptions |
| R127 | Interaction with LEBT's `P_A`/`P_D` routing: does the subspace restriction break the cycle term? |
| R128 | Interaction with the Gaussian transport (`_adapt_routed`): do the transported covariances live inside the span? |
| R129 | Derive the prediction table for C29 at P0/P3 |
| R130 | S2 verdict |

## S3 · R131–R140 — Candidate implementation and screening

| # | Question |
|---|---|
| R131 | Implement C29 interface (`--apg-subspace`), identity at default |
| R132 | Unit-test the two properties numerically |
| R133 | Wire into the runner identity (hash isolation) |
| R134 | 10ep screen on P0/P3 (screening only; APG effects are known to be blind at 10ep) |
| R135 | 30ep screen, read with the R102 caveat |
| R136 | Per-task profile at 30ep: does C29 remove the late-task peak cost? |
| R137 | If yes, formal budget on P0 seed 0 |
| R138 | If no, EFC-style per-direction importance instead of a hard span |
| R139 | Compare C29 with C26/C27 to locate the residual cost |
| R140 | S3 verdict |

## S4 · R141–R150 — Formal budget on P0

| # | Question |
|---|---|
| R141 | 200ep x 3 seeds, C29 vs official and vs aligned |
| R142 | Per-task table: how many of 10 tasks now beat the matched baseline |
| R143 | Significance per metric against the aligned control |
| R144 | P_w report (R93 identity) |
| R145 | Cost/benefit: what did the subspace restriction give up in aggregate |
| R146 | If the per-task clause passes, check no protocol-level regression |
| R147 | Reproducibility: cross-commit determinism check |
| R148 | Update the claims ledger with grades |
| R149 | Decide: advance to P3, or iterate the operator again |
| R150 | S4 verdict |

## S5 · R151–R160 — Cross-protocol and verdict

| # | Question |
|---|---|
| R151 | P3 200ep x 3 seeds with the same candidate |
| R152 | P3 aligned baseline comparison |
| R153 | Per-task on P3 (20 tasks): where does it lose |
| R154 | Is the onset rule's 20-class value still right on P3, or does the fraction matter |
| R155 | Protocol-agnosticism audit: list every remaining quantity that differs by protocol |
| R156 | Honest scope: what the rule depends on (label-space scale) |
| R157 | Write the result table with both baselines per protocol |
| R158 | Update RESEARCH_STATE / PAPER_RESULTS / CLAIMS_LEDGER |
| R159 | Reviewer-facing weaknesses and the minimal experiment for each |
| R160 | Final verdict and next-iteration proposal |

---

## Standing rules for this spiral

1. A 30ep ordering may not decide an activation-timing question (R102: cost is immediate,
   benefit scales with the remaining chain).
2. Every per-task statement is reported alongside the aggregate and its MDE.
3. Any claim that the mechanism causes X must survive an arm where the mechanism is absent.
4. When a measurement contradicts a previous round, the previous round is marked superseded
   in place; the old artefact is never rewritten.
