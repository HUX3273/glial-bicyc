# FSCCL-75 Code Identity Audit

- head: `a22c77b2c7915e0619f66820247ee5028043d55d`
- tree: `d4309919e056a3589766b4170dc0fa1785beb854`
- branch: `fsccl75-iusm-b0-20261209`
- integration commit: `13ca74081f96d4ad5dff4dabd67396591bff3471`
- integration parents: `['e7b2946509eefe699e0246096dbd840a49a40476', 'cd9ae132942bc62c8ae91e668299edc3c234e5b1']`
- HEAD parents: `['13ca74081f96d4ad5dff4dabd67396591bff3471']`
- expected integration parents match: **True**
- HEAD parent match: **True**
- worktree clean: **True**
- official bicyc diff empty: **True**
- identity_ok: **True**

## Files

| file | exists | sha256 | match |
|---|---|---|---|
| `src/approach/bicyc.py` | `True` | `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2` | `True` |
| `src/approach/bicyc_iusm_b0.py` | `True` | `82f41cabd4acdbef57c89466a53243d28a51b8665fba65b349d2e19c46694230` | `n/a` |
| `fsccl75/run_iusm_b0.py` | `True` | `2649edd09f5a059fe02b74bf1c9b6fb6074ef51f64c27ea436543152495afae8` | `n/a` |
| `fsccl75/tests/test_iusm_b0.py` | `True` | `2c25c1c08fa48edb3a63538fd9f92fac93d3e06018e6709c4b8856331e3bf1bf` | `n/a` |
| `fsccl75/tests/test_b0_identity.py` | `True` | `cba3ab8aba4bc45af17276b7289d9d54041a52c3edbde53d77c9ced0a5a3ad9c` | `n/a` |

## New module lifecycle hooks

`['__init__', 'get_optimizer', 'train_backbone']`

## Merge evidence present

| evidence | exists | sha256 |
|---|---|---|
| `FSCCL74_IUSM_20261209/STAGE3_200EP_20261209/RESULTS/analysis_fsccl74_iusm_200ep_20261209/GATE.json` | `True` | `c395118849e96ee312e02317995e98818112b9732fb5a3286f9f7614b86b786e` |
| `FSCCL74_IUSM_20261209/STAGE2_30EP_20261209/RESULTS/analysis_fsccl74_iusm_30ep_20261209/GATE.json` | `True` | `3298b86b9874b73b62a3b504cee810c48c9d80d99f7506f753c3a5e5c17d2d55` |
| `FSCCL74_IUSM_20261209/RESULTS/analysis_fsccl74_iusm_10ep_20261209/GATE.json` | `True` | `3e3c5153760c77fd25ab08e9ba849077a76a8f61d124320367978e9563e4fc77` |

## Diff stat

```text
FSCCL74_IUSM_20261209/CODE_DIFF.patch              |  858 +++
 FSCCL74_IUSM_20261209/COMMANDS.md                  |   64 +
 FSCCL74_IUSM_20261209/README.md                    |   45 +
 .../RESULTS/RUN_20261209/README.md                 |   31 +
 .../RESULTS/RUN_20261209/fsccl74_artifacts.tgz     |  Bin 0 -> 557920 bytes
 .../analysis_fsccl74_iusm_10ep_20261209/GATE.json  |  389 ++
 .../OFFICIAL_S0.csv                                |   11 +
 .../analysis_fsccl74_iusm_10ep_20261209/PAIRED.csv |    4 +
 .../PER_SEED_TASK.csv                              |   61 +
 .../PER_TASK.csv                                   |   11 +
 .../analysis_fsccl74_iusm_10ep_20261209/RUNS.csv   |    7 +
 .../analysis_fsccl74_iusm_10ep_20261209/SHA256SUMS |   11 +
 .../fig_arms.png                                   |  Bin 0 -> 33954 bytes
 .../fig_per_task_delta.png                         |  Bin 0 -> 37999 bytes
 .../summary.json                                   |  334 ++
 FSCCL74_IUSM_20261209/SHA256SUMS                   |   25 +
 .../STAGE2_30EP_20261209/COMMANDS.md               |   76 +
 .../STAGE2_30EP_20261209/README.md                 |   59 +
 .../RUN_20261209/fsccl74_iusm_30ep_analysis.tgz    |  Bin 0 -> 105809 bytes
 .../RUN_20261209/fsccl74_iusm_30ep_artifacts.tgz   |  Bin 0 -> 1331148 bytes
 .../analysis_fsccl74_iusm_30ep_20261209/GATE.json  |  826 +++
 .../HISTORICAL_H6.csv                              |    4 +
 .../HISTORICAL_H6.json                             |  465 ++
 .../HISTORICAL_PER_TASK.csv                        |   11 +
 .../OFFICIAL_B0_30EP.csv                           |    4 +
 .../OFFICIAL_B0_30EP.json                          |  420 ++
 .../OFFICIAL_COMPARISON.csv                        |    3 +
 .../OFFICIAL_PER_TASK.csv                          |   11 +
 .../analysis_fsccl74_iusm_30ep_20261209/PAIRED.csv |    4 +
 .../PER_SEED_TASK.csv                              |   61 +
 .../PER_TASK.csv                                   |   11 +
 .../analysis_fsccl74_iusm_30ep_20261209/RUNS.csv   |    7 +
 .../analysis_fsccl74_iusm_30ep_20261209/SHA256SUMS |   19 +
 .../aggregate_iusm.py                              |  333 +
 .../aggregate_iusm_30ep.py                         |  590 ++
 .../fig_arms.png                                   |  Bin 0 -> 32991 bytes
 .../fig_official_compare.png                       |  Bin 0 -> 34120 bytes
 .../fig_per_task_delta.png                         |  Bin 0 -> 45795 bytes
 .../launch_iusm_30ep.sh                            |   29 +
 .../summary.json                                   |  775 +++
 .../STAGE2_30EP_20261209/RUN_PROVENANCE.md         |   52 +
 .../STAGE2_30EP_20261209/SHA256SUMS                |   36 +
 .../code/CODE_DIFF_76a4f5e_to_e7b2946.patch        |   13 +
 .../code/aggregate_iusm_30ep.py                    |  590 ++
 .../STAGE2_30EP_20261209/code/launch_iusm_30ep.sh  |   29 +
 .../STAGE2_30EP_20261209/code/run_iusm_30ep.py     |  367 ++
 .../controls/h6eff_30ep_per_seed_results.json      |  461 ++
 .../s0/acc_tag-2026-12-03-17-35-26.txt             |   10 +
 .../controls/official_b0_30ep/s0/meta.json         |   70 +
 .../s1/acc_tag-2026-12-03-17-37-23.txt             |   10 +
 .../controls/official_b0_30ep/s1/meta.json         |   70 +
 .../s2/acc_tag-2026-12-03-17-37-23.txt             |   10 +
 .../controls/official_b0_30ep/s2/meta.json         |   70 +
 .../STAGE2_30EP_20261209/summary.md                |  156 +
 .../STAGE3_200EP_20261209/COMMANDS.md              |   88 +
 .../STAGE3_200EP_20261209/FORGET_METRIC_AUDIT.md   |   30 +
 .../GATE_PREREGISTRATION.SHA256                    |    2 +
 .../GATE_PREREGISTRATION.json                      |   92 +
 .../STAGE3_200EP_20261209/GATE_PREREGISTRATION.md  |   99 +
 .../STAGE3_200EP_20261209/README.md                |  102 +
 .../RUN_20261209/fsccl74_iusm_200ep_analysis.tgz   |  Bin 0 -> 182054 bytes
 .../RUN_20261209/fsccl74_iusm_200ep_artifacts.tgz  |  Bin 0 -> 7236664 bytes
 .../STAGE3_200EP_20261209/RESULTS/SHA256SUMS       |   69 +
 .../ACC_TAG_MANIFEST.csv                           |   15 +
 .../COMMANDS.md                                    |   88 +
 .../CONFIG_AUDIT.csv                               |    7 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   36 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   36 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   36 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   34 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   34 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../args.full.txt                                  |   70 +
 .../config_hash.json                               |   32 +
 .../effective_config.env.json                      |   29 +
 .../env.json                                       |   34 +
 .../requested_config.original.json                 |    1 +
 .../run_record.json                                |   38 +
 .../FORGET_METRIC_AUDIT.md                         |   30 +
 .../analysis_fsccl74_iusm_200ep_20261209/GATE.json | 1080 ++++
 .../GATE_PREREGISTRATION.SHA256                    |    2 +
 .../GATE_PREREGISTRATION.json                      |   92 +
 .../GATE_PREREGISTRATION.md                        |   99 +
 .../HISTORICAL_H6_COMPARISON.csv                   |    3 +
 .../IUSM_SAVE_RESTORE.csv                          |   58 +
 .../OFFICIAL_COMPARISON.csv                        |    3 +
 .../PAIRED_DELTA.csv                               |    4 +
 .../PER_SEED.csv                                   |    7 +
 .../PER_SEED_TASK.csv                              |   61 +
 .../PER_TASK.csv                                   |   11 +
 .../PIDS_FORMAL.csv                                |    7 +
 .../analysis_fsccl74_iusm_200ep_20261209/README.md |   27 +
 .../RESET_STATE_AUDIT.csv                          |    4 +
 .../RUN_MANIFEST.csv                               |    7 +
 .../RUN_PROVENANCE.md                              |   70 +
 .../SHA256SUMS                                     |   69 +
 .../STATE_CHECKSUMS.csv                            |   31 +
 .../aggregate_iusm_200ep.py                        |  661 ++
 .../audit_200ep_metadata.py                        |  108 +
 .../fig_metrics.png                                |  Bin 0 -> 59054 bytes
 .../fig_paired_delta.png                           |  Bin 0 -> 33718 bytes
 .../fig_per_task.png                               |  Bin 0 -> 41634 bytes
 .../fig_stability_plasticity.png                   |  Bin 0 -> 30048 bytes
 .../render_200ep_report.py                         |  172 +
 .../summary.json                                   |  497 ++
 .../summary.md                                     |  110 +
 .../watch_aggregate_200ep.sh                       |   35 +
 .../STAGE3_200EP_20261209/RUN_PROVENANCE.md        |   70 +
 .../STAGE3_200EP_20261209/SHA256SUMS               |   87 +
 .../code/aggregate_iusm_200ep.py                   |  661 ++
 .../code/audit_200ep_metadata.py                   |  108 +
 .../STAGE3_200EP_20261209/code/check_200ep.py      |   10 +
 .../code/launch_iusm_200ep.sh                      |   32 +
 .../STAGE3_200EP_20261209/code/preflight_200ep.py  |  218 +
 .../code/render_200ep_report.py                    |  172 +
 .../code/watch_aggregate_200ep.sh                  |   35 +
 .../controls/historical_h6_200ep/s0_acc_tag.txt    |   10 +
 .../controls/historical_h6_200ep/s1_acc_tag.txt    |   10 +
 .../controls/historical_h6_200ep/s2_acc_tag.txt    |   10 +
 .../official5_paired_baseline.json                 |  505 ++
 .../code/fsccl74/aggregate_iusm.py                 |  333 +
 FSCCL74_IUSM_20261209/code/fsccl74/run_iusm.py     |  367 ++
 .../code/fsccl74/tests/test_iusm_state.py          |  114 +
 FSCCL74_IUSM_20261209/code/launch_iusm.sh          |   20 +
 .../code/src/approach/bicyc_iusm.py                |  333 +
 .../controls/B0_official_10ep_s0_acc_tag.txt       |   10 +
 FSCCL74_IUSM_20261209/controls/config_stage1c.py   |  109 +
 .../controls/old_10ep_summary.json                 | 3327 ++++++++++
 .../controls/stage1c_h6_10ep.json                  |   74 +
 FSCCL74_IUSM_20261209/summary.md                   |  127 +
 fsccl60/FSCCL60_30EP_AUDIT.md                      |   57 +
 fsccl60/FSCCL60_ACTION_CENTER_AUDIT.md             |  117 +
 fsccl60/FSCCL60_FINAL_REPORT.md                    |  141 +
 fsccl60/FSCCL60_FIXEDBASE_CONTROL.md               |   33 +
 fsccl60/FSCCL60_GATE0_AUDIT.md                     |  135 +
 fsccl60/FSCCL60_GATE0_OVERRIDE_AUDIT.md            |  142 +
 fsccl60/README.md                                  |   46 +
 fsccl60/code/make_fsccl60_final.py                 |  277 +
 fsccl60/code/pipeline_fsccl60.py                   |  478 ++
 fsccl60/code/runners/run_t05_autoresearch.py       |  228 +
 fsccl60/code/src/approach/ar_policy_overrides.json |    1 +
 fsccl60/code/src/approach/bicyc_lebt.py            | 1123 ++++
 fsccl60/code/src/approach/bicyc_lebt_apg.py        |  253 +
 fsccl60/code/src/approach/glia40/__init__.py       |    5 +
 fsccl60/code/src/approach/glia40/controller.py     |  529 ++
 fsccl60/code/src/approach/glia40/policies.py       | 1011 ++++
 fsccl60/code/src/approach/glia40/state.py          |  431 ++
 fsccl60/data/200ep_summary.json                    |  409 ++
 fsccl60/data/fixedbase_R42_s0_acc_tag.txt          |   10 +
 fsccl60/data/fixedbase_R42_s0_summary.json         |   24 +
 fsccl60/data/h6_eff_summary.json                   |   22 +
 fsccl60/data/pipeline_summary.json                 | 6336 ++++++++++++++++++++
 fsccl60/data/summary_gate0.json                    | 1086 ++++
 fsccl60/fsccl60_fixedbase_control.png              |  Bin 0 -> 185398 bytes
 fsccl60/fsccl60_stage_summary.png                  |  Bin 0 -> 326390 bytes
 fsccl61/FSCCL61_BASELINE_LOCK.md                   |  134 +
 fsccl61/FSCCL61_MECHANISM_REGISTRY.md              |   26 +
 fsccl61/FSCCL61_PIPELINE_AUDIT.md                  |   83 +
 fsccl61/FSCCL61_RUNTIME_AUDIT.md                   |   58 +
 fsccl61/FSCCL61_STAGE1_AUDIT.md                    |  188 +
 fsccl75/aggregate_iusm_b0.py                       |  149 +
 fsccl75/audit_b0_code.py                           |  219 +
 fsccl75/audit_official_config.py                   |  278 +
 fsccl75/launch_iusm_b0.sh                          |   56 +
 fsccl75/run_iusm_b0.py                             |  472 ++
 fsccl75/tests/test_b0_identity.py                  |   63 +
 fsccl75/tests/test_iusm_b0.py                      |  249 +
 research/FSCCL_RESEARCH_MEMORY_2026-12-09.md       |  165 +
 ...L_TRANSPORT_SUPPORT_IDENTIFIABILITY_TASKBOOK.md |  129 +
 src/approach/bicyc_iusm_b0.py                      |  347 ++
 194 files changed, 34825 insertions(+)
```
