# H-TSI auto summary

Verdict: **UNSUPPORTED/NO-GO**

## Support by seed

| seed | n | mean | median | p90 | max |
|---|---:|---:|---:|---:|---:|
| 0 | 45 | 1.4458 | 1.3281 | 1.9619 | 2.6052 |
| 1 | 45 | 1.4129 | 1.3155 | 1.9537 | 2.3761 |
| 2 | 45 | 1.4234 | 1.3126 | 2.0147 | 2.5510 |

## Direction by seed (support_mean vs damage_200)

| seed | Pearson | Spearman |
|---|---:|---:|
| 0 | 0.2770 | 0.4012 |
| 1 | 0.3251 | 0.4887 |
| 2 | 0.3569 | 0.4750 |

## Criteria

- `c1_direction_consistent_all_seeds_negative`: `False`
- `c2_incremental_heldout_both_lonto_loso`: `False`
- `c3_not_driven_by_single_task`: `False`
- `c4_200ep_primary_and_30ep_separate`: `True`
- `c5_clustered_uncertainty_support_negative_and_rmse_improves`: `False`
- `lonto_delta_rmse`: `0.0017268378978115076`
- `loso_delta_rmse`: `-0.000597372552327436`
- `lonto_delta_r2`: `-192.25686045799378`
- `loso_delta_r2`: `0.02363300346811159`
- `lonto_negative_folds`: `5`
- `loso_negative_folds`: `3`
- `newtask_negative_correlations`: `6`
- `oldtask_negative_correlations`: `2`
- `support_coef_ci`: `[-0.007468782669682452, 0.07869861081578373]`
- `support_lonto_delta_rmse_ci`: `[-0.0013627236221910796, 0.0009016786864475978]`
