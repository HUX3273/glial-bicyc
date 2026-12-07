# FSCCL-60 fixed-base-action 控制结果

日期：2026-12-07（CST）
目的：验证 FSCCL-60 候选臂在“正确 H6_eff 动作基座”上是否仍有机制增量。动作中心审计发现，R41–R60 的中性动作继承自旧 H6 的 `[0.6864, 0.25, 1.0]`，而 H6_eff 底座是 `[1.0, 0.10, 1.0]`；因此在比较机制前，候选臂已经系统性降低了 `lambda_bi`、提高了 APG blend。

## 控制设置

- 机制：R42（seed 0，10ep）
- 固定动作：`GLIA_FSCCL60_FIXED_ACTION=1.0,0.10,1.0`
- 代码：`autoresearch/fsccl60_dev`，commit `cfe2593`
- GPU：6
- 输出：`runs_fsccl60/pipeline/fixedbase_control/R42/s0/`
- 启动日志确认：`commit cfe2593, dirty=false`

## 结果

| Run | A_last（10ep，seed0） | 与 H6 10ep s0 |
|---|---:|---:|
| H6 10ep s0 | 19.25 | 基准 |
| R42 正常 10ep s0（旧中心 `0.686/0.25`） | 19.34 | +0.09 |
| R42 fixed-base 10ep s0（`1.0/0.10`） | 19.25 | 0.00 |

关键证据：

- fixed-base run 的 `acc_tag` 与 `10ep/H6/s0` 的 `acc_tag` **逐字节相同**，md5 均为 `0755e472bdec5700c3412e2d35efad86`。
- 动作日志中 effective action 恒为 `distill_mult=1.0, apg_blend=0.1, lr_mult=1.0`；不是旧中心 `0.686/0.25`。
- 正常 R42 10ep 的 +0.09 在固定动作后完全消失。

## 结论

R42 的 10ep “晋级”信号完全来自动作中心偏移，不是 R42 机制本身。把动作固定回 H6_eff 后，R42 与 H6 的输出 bit-identical，说明 10ep 层面 R42 的机制增量为 0。

这条结论只直接覆盖 10ep seed0。30ep/200ep 的现有结果仍然混有旧动作中心偏移；它们不能作为 R42/R44 机制思想的否证，也不能作为机制优势的证据。下一步必须先重标定 `BASE_ACTION60 = [1.0, 0.10, 1.0]`，再在新中心上重跑 30ep/200ep，才能做机制归因。
