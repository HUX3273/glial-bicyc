# Erratum — protocol-matched B0 references in H6-EAPG v1

Date: 2026-12-11

A reinspection of `H6_GENERALIZATION/RESULTS_H6_EAPG_V1_20261211/runs.csv` found that all B0 rows for P0, P1, P2 and P3 reuse the same seed-specific run paths:

`runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{seed}`.

Those are canonical T10 B0 runs. The protocol manifests establish:
- P0: canonical T10×10;
- P1: permutation A, T10×10;
- P2: permutation B, T10×10;
- P3: canonical T20×5.

Therefore:
- P0 candidate-vs-B0 is protocol-matched if the canonical class-order hash is confirmed.
- P1/P2 candidate-vs-B0 are not class-order matched.
- P3 candidate-vs-B0 is neither task-count nor task-partition matched.

The reported EAPG-vs-same-commit-H6 paired comparisons remain valid because those controls and candidates used the same protocol, class order, task count, seed and epoch budget. The EAPG-vs-B0 conclusions for P1/P2/P3 must be treated as **not evaluable**, not as evidence of failure or success against official BiCyc.

This does not change the observed EAPG-vs-H6 trade: across all four protocols EAPG reduced paper F_last while also reducing A_last and A_inc. It does change the validity of the cross-protocol B0 comparison. Future acceptance matrices must run official B0 under each exact protocol. H6-TEMA's executor taskbook includes the missing matched B0 runs.


## Scope clarification

The reference mismatch described above is present in the EWK and EAPG `runs.csv` files, which reuse P0/T10 B0 rows for P1/P2/P3. It is **not** present in the H6-RAS/H6-RPB matrices: their result records point P1/P2/P3 to `runs_fsccl76/stage2_validation30_20261210`, with P3 recorded as T20. The H6-TEMA taskbook therefore reuses the already audited RPB matched B0 references rather than wasting compute by rerunning them.
