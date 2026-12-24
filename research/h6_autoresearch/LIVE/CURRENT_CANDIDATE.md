# Candidate C030

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `pivot: identity-risk-normalized A-map transport objective`  gate_policy: `v3_strict`
- parent: `C015` (C030)  parent_sha: `7dfec3241f23`
- branch: `ar/C030-10ep`  candidate_code_sha: `7d9ef798277c4729b0b18de872586c9aae8400e0`
- hypothesis: The parent's raw-coordinate A-map MSE measures absolute error, so identical relative transport quality can produce different effective A-map doses as old/new feature displacement changes across protocols and budgets. Normalizing only direct old-to-new A regression by the detached identity-map risk should make A training scale-invariant without creating C029's radial nullspace, thereby preserving plasticity while reducing dose-driven recursive old-support damage.
- created_utc: 2026-12-24T07:41:10Z  updated_utc: 2026-12-24T08:11:20Z

