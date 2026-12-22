> **SUPERSEDED (2026-12-22, later same day):** The uniform two-seed 10ep/30ep policy below is replaced by stage-dependent policy v3 (10ep seed0, 30ep seed0, 200ep seeds0/1). Kept as historical record; do not execute the uniform rule.

# Seed Policy Amendment — 2026-12-22

Effective immediately and with precedence over the earlier H6 continuous
autoresearch mandate and the pre-registered 3-seed wording of
`research/EXPERIMENT_PROTOCOL.md` §9:

* Every budget — 10ep, 30ep, 200ep and any future budget — uses **exactly
  seeds 0 and 1**.
* **Seed 2, seed 3 and any 3-seed experiment are prohibited.** No catch-up
  runs are scheduled to recreate the old three-seed configuration.
* Candidate and official **B0-H6WEIGHT** are paired on the same
  `(protocol, budget, seed)`.
* 10ep screen: P0 and P3 × seeds 0,1 = **4 training cells**; promotion gate =
  all three 2-seed-mean metrics strictly beat matched B0 **and** the mean
  paired terminal per-task accuracy is strictly positive on ≥70% of tasks
  (P0 ≥7/10, P3 ≥14/20), separately on each protocol.
* 30ep confirmation and 200ep final validation: the same 4 cells; gates use
  the 2-seed paired means with the same terminal-coverage requirement.
* `search_score` = mean of all 12 signed deltas (P0,P3 × seeds 0,1 ×
  {d_A_last, d_A_inc, d_F_last}); ranking only, never the acceptance rule.
* Every report keeps both seeds' individual metrics, both means, paired
  deltas and the complete task-level `acc_tag` matrices.
* Protocol note: the repository's registered protocols remain P0 (T10) and P3
  (T20) only (R144). There are no P1/P2 definitions in this repository, so
  the 2-seed acceptance set is 2 protocols × 3 metrics = 6 conditions; P1/P2
  will not be invented.
* Consequence for in-flight work (recorded in the lifecycle state): candidate
  C003's 30ep validation (which had been launched with seeds 0,1,2 under the
  old rule) was aborted at 2026-12-22 ~02:30 UTC; C003 is marked superseded
  and its promising 10ep-seed0 mechanism is handed to C004 for re-screening
  under the 2-seed rule. C001/C002 had already failed 30ep.
