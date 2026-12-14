# Attribution audit: aligned control vs protocol-matched official B0, field-by-field

Generated 2026-12-14T11:10:56Z from the resolved argparse namespaces (args-*.txt) the runs themselves wrote.

## P3 (T20), 200ep, seed 0
```
A = /data/hxz/fsccl74_h6_autoresearch/runs/P3_200ep_20261214/Official-B0-P3_s0_73c9717621cf_B0200P3/cifar100_icarl_bicyc_Official-B0_P3_200ep_s0/args-2026-12-14-05-42-01.txt
B = /data/hxz/fsccl74_h6_autoresearch/runs/ALIGNED200_P3_20261214/B0-H6WEIGHT-P3_s0_73c9717621cf_ALIGNP3200/cifar100_icarl_bicyc_B0-H6WEIGHT_P3_200ep_s0/args-2026-12-14-17-55-35.txt

identical: 60 fields
  DA_lr, DA_wd, N, S, adaptation_strategy, alpha, approach, batch_size, beta, classifier, clipping, criterion, datasets, distillation, eval_on_train, extra_aug, fix_bn, fp_use_grad_norm, gpu, gridsearch_tasks, keep_existing_head, lambda_cycle, lambda_fp_ce, lambda_fp_gn, lambda_pair, last_layer_analysis, log, lr, lr_adapter, lr_backbone, lr_factor, lr_min, lr_patience, momentum, multi_softmax, multiplier, nc_first_task, nepochs, network, nnet, no_cudnn_deterministic, normalize, num_tasks, num_workers, pair_preserve, pin_memory, pretrained, pretrained_net, rho_ce, rotation, save_models, seed, shrink, stop_at_task, use_224, use_test_as_val, use_valid_only, warmup_lr_factor, warmup_nepochs, weight_decay

treatment (4):
  exp_name             'Official-B0_P3_200ep_s0'  vs  'B0-H6WEIGHT_P3_200ep_s0'
  lamb                 5.0  vs  1.0
  lambda_bi            5.0  vs  2.95
  results_path         '/data/hxz/fsccl74_h6_autoresearch/runs/P3_200ep_20261214/Official-B0-P3_s0_73c9717621cf_B0200P3'  vs  '/data/hxz/fsccl74_h6_autoresearch/runs/ALIGNED200_P3_20261214/B0-H6WEIGHT-P3_s0_73c9717621cf_ALIGNP3200'

UNEXPLAINED (0):

absent in one side (0):

VERDICT: ALIGNED on every shared field
```

## P0 (T10), 200ep, seed 0
```
A = /data/hxz/official_repro/full_budget_repro_v1/official/cifar100_icarl_bicyc_FULL200_OFFICIAL_s0/args-2026-11-30-18-43-35.txt
B = /data/hxz/fsccl74_h6_autoresearch/runs/B0H6W_200ep_20261213/B0-H6WEIGHT-P0_s0_73c9717621cf_H6W200_20261213/cifar100_icarl_bicyc_B0-H6WEIGHT_P0_200ep_s0/args-2026-12-13-22-40-01.txt

identical: 60 fields
  DA_lr, DA_wd, N, S, adaptation_strategy, alpha, approach, batch_size, beta, classifier, clipping, criterion, datasets, distillation, eval_on_train, extra_aug, fix_bn, fp_use_grad_norm, gpu, gridsearch_tasks, keep_existing_head, lambda_cycle, lambda_fp_ce, lambda_fp_gn, lambda_pair, last_layer_analysis, log, lr, lr_adapter, lr_backbone, lr_factor, lr_min, lr_patience, momentum, multi_softmax, multiplier, nc_first_task, nepochs, network, nnet, no_cudnn_deterministic, normalize, num_tasks, num_workers, pair_preserve, pin_memory, pretrained, pretrained_net, rho_ce, rotation, save_models, seed, shrink, stop_at_task, use_224, use_test_as_val, use_valid_only, warmup_lr_factor, warmup_nepochs, weight_decay

treatment (4):
  exp_name             'FULL200_OFFICIAL_s0'  vs  'B0-H6WEIGHT_P0_200ep_s0'
  lamb                 5.0  vs  1.0
  lambda_bi            5.0  vs  2.95
  results_path         '/data/hxz/official_repro/full_budget_repro_v1/official'  vs  '/data/hxz/fsccl74_h6_autoresearch/runs/B0H6W_200ep_20261213/B0-H6WEIGHT-P0_s0_73c9717621cf_H6W200_20261213'

UNEXPLAINED (0):

absent in one side (0):

VERDICT: ALIGNED on every shared field
```

## Reading

Only four fields differ at either protocol: `exp_name` and `results_path` (labels) plus `lamb` and `lambda_bi`.
`lamb` is inert when `lambda_bi` is supplied (`bicyc.py`: `lambda_bi = lamb if lambda_bi is None else lambda_bi`, and `self.lamb` has no other reader in the tree), so the single effective difference is **lambda_bi 5.0 -> 2.95**, i.e. the aligned control isolates exactly the one official hyper-parameter that the H6 line had already changed.

This is the attribution control the acceptance claim needs: it is protocol-matched (same num_tasks / nc_first_task), budget-matched (200ep) and seed-matched, and it differs from the official baseline in a single effective knob.
