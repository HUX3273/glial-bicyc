# C122 — JB-PVT (Joint-Batch Pooled-View Training)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C101 PVQ and stored prototypes consume the pooled two-view statistic, while current-task losses and the old teacher are single-view. Train on the pooled statistic produced by one joint 2B train-mode backbone forward so both views share BatchNorm statistics and the running buffers update once symmetrically; pool the frozen old teacher in eval mode. This may repair late-task immediate acquisition while preserving PVQ relative retention.","falsifier":"Paired-view chord/pool shift is negligible; or JB-PVT is active and BN invariants pass but late-task I_t does not improve; or I_t improves only by sacrificing R_t/Forget/coverage; or any current strict gate fails.","activation_counts":["jbpvt_active_batches","jbpvt_bn_update_delta_min","jbpvt_bn_update_delta_max"],"effect_counters":{"jbpvt_view_chord_mean":0.0001,"jbpvt_pool_shift_mean":0.0001,"jbpvt_bn_running_mean_delta_norm":0.0001}} -->

- **Candidate:** C122
- **Full name:** Joint-Batch Pooled-View Training (JB-PVT)
- **Parent:** exact C101 PVQ commit 08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b
- **Brain design:** research/analysis/C122_PVQ_JB_PVT_BRAIN_DESIGN.md
- **Executor taskbook:** research/h6_autoresearch/C122_JB_PVT_EXECUTOR_TASKBOOK.md
- **Candidate config:** H6-AR-JB-PVT
- **New mathematical object:** pooled two-view feature from a joint 2B batch using shared BatchNorm statistics
- **Training change:** CE, AC, APG and LEBT consume the pooled feature; old teacher is pooled under eval/no-grad
- **Preserved:** C101 PVQ readout, stored prototype estimator, all loss weights, APG operator, LEBT maps, Gaussian transport, optimizer and schedules
- **Distinction from C114:** C114 used two separate train-mode forwards, so each view had separate BN batch statistics and running buffers updated twice. C122 uses one concatenated paired forward, one shared BN transform and one running-buffer update.
- **Status:** research/taskbook only; implementation and GPU runs pending Executor and Controller availability.
