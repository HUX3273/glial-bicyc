# Long-Horizon Diagnostics Brief

Core principle: local updates T_t compose as S_T = T_{T-1} o ... o T_0(S_0) with non-commuting errors; every candidate card must state >=1 concrete falsifiable long-horizon prediction with measurement definition, scope and expected sign (training-time telemetry or offline held-out diagnostics, never loss input, no replay).

Six observable families (choose those tied to your mechanism):
1. Support transport displacement: mean ||mu_old(after T) - mu_old(before T)|| under identity target (expect < 0 delta vs baseline).
2. Transport composition / closure residual error across operator chains (expect lower).
3. A-map composition contraction: composed A-map step norms vs sum of step norms (expect contraction without worse task fit).
4. LEBT basis drift: principal-angle / effective-rank change across boundaries (expect reduced drift, separability kept).
5. APG exposure interaction: refresh counts and old-class readout delta per refresh at fixed budget.
6. Task-age tail curve: per-task terminal accuracy delta by task age (early-task collapse reduction, not newest-only gain).
Read related module code in worktree for exact measurement hooks; full formula sheet in research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md if needed.
