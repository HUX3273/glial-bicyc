# FSCCL-60：Gate 0 / 10ep / 30ep / 200ep 结果与审计

本目录汇总 FSCCL-60 全部实验材料。协议为 CIFAR-100 BiCyc train-val，10 个任务；流程为 Gate 0（200ep 对照）→ 10ep 快速筛选 → 30ep 三 seed 验证 → 200ep 三 seed 正式验证。

## 结论摘要

- Gate 0：15/15 完成，0 failed。
- 10ep：44/44 完成，0 failed；晋级 6 个候选：R56、R42、R43、R59、R44、R52。
- 30ep：18/18 完成，0 failed；严格判定 **Keep=0**。六个候选相对 H6_eff 的 A_last 有 +0.24～+0.55 的小幅提升，但 t0 全部低约 2.3–2.5pp；R42 的 Forget 略高于门槛。
- 200ep：仅 R44/R42 × seeds 0/1/2，共 6 个 run，全部 rc0；**没有机制通过正式验收**。
  - R44：51.68（51.64 / 51.33 / 52.06），对 Official5 52.07 为 -0.39，对 B0 51.88 为 -0.20。
  - R42：51.79（52.03 / 51.49 / 51.85），对 Official5 -0.28，对 B0 -0.09。
  - H6_eff：53.32；Official 5-seed：52.07；B0 3-seed：51.88。
  - R44/R42 都是 4/10 任务均值高于 Official5、5/10 高于 B0、4/10 过每任务 2/3 seed 门槛。

### fixed-base-action 控制（2026-12-07 完成）

R42、seed0、10ep，固定动作 `[1.0, 0.10, 1.0]`。控制的 `acc_tag` 与 `10ep/H6/s0` **逐字节相同**（md5 `0755e472bdec5700c3412e2d35efad86`），A_last 都是 **19.25**。正常 R42 10ep s0 为 **19.34**，仅高 +0.09；固定动作后差异完全消失。说明 R42 的 10ep 晋级信号完全来自动作中心偏移，不是机制信号。

![FSCCL-60 stage summary](fsccl60_stage_summary.png)

![FSCCL-60 fixed-base control](fsccl60_fixedbase_control.png)

## 关键审计

1. **30ep 选择器单位 bug**：运行中的 pipeline 把 `base30` 的 fraction（0.345）当成 percent（34.9），worst_gap 被算成 +21～+22，导致候选全部 `pass=False`，随后 fallback 按 score 选了 R44/R42。源文件已修复并编译通过，但运行进程未热加载。因此 R44/R42 只能标记为“探索性 200ep 候选”，不是协议意义上的 30ep 通过。
2. **动作中心与 H6_eff 不一致**：FSCCL-60 策略继承 `CENTER = [0.6864, 0.25, 1.0]`，而当前 H6_eff 底座是 `[1.0, 0.10, 1.0]`。动态臂的中性动作实际把 `lambda_bi` 从 2.95 乘到约 2.02（-31%），把 APG blend 从 0.10 提到 0.25（×2.5）。R42 在 200ep 的动作 std 仅 0.0043，functional-damage gate 实际没有打开。因此“当前实现没有机制通过 200ep”成立，但不能据此否定 R42/R44 的机制思想；必须先做 base-action 重标定。
3. **Gate 0 配置边界**：`apply_policy()` 覆盖导致 Gate 0 的 `noLEBT/noAPG/noBoth` 实际落到同一 effective policy，LEBT/APG 独立贡献无法由现有 15 个 run 裁决。

## 文件说明

- `FSCCL60_FINAL_REPORT.md`：最终报告，含 200ep 结果、H6_eff 对照、动作中心审计与结论边界。
- `FSCCL60_ACTION_CENTER_AUDIT.md`：动作中心与 H6_eff 不一致的代码/日志审计，含 fixed-base 控制结果。
- `FSCCL60_FIXEDBASE_CONTROL.md`：fixed-base-action 10ep 控制的独立记录。
- `FSCCL60_30EP_AUDIT.md`：30ep 基线与选择器 bug 审计。
- `FSCCL60_GATE0_AUDIT.md`、`FSCCL60_GATE0_OVERRIDE_AUDIT.md`：Gate 0 配置覆盖与数值审计。
- `fsccl60_stage_summary.png`：四面板阶段图（10ep 筛选、30ep Keep、200ep 逐任务、seed 通过数）。
- `fsccl60_fixedbase_control.png`：fixed-base-action 控制图（10ep 均值与逐任务；H6 与 fixed-base 曲线重合）。
- `data/`：Gate0、10ep/30ep/200ep 摘要 JSON，以及 fixed-base 控制的 `acc_tag` 与摘要。
- `code/`：FSCCL-60 的策略、控制器、runner 与 pipeline 代码快照（commit `cfe2593` 对应版本）。

## 复现说明

代码快照来自服务器 worktree `autoresearch/fsccl60_dev` 的 `cfe2593`（detached HEAD）。该 commit 增加了默认关闭的 `GLIA_FSCCL60_FIXED_ACTION` 控制钩子，用于 fixed-base-action 审计；不设置该环境变量时行为不变。

原始 run 目录、逐任务 `acc_tag` 与动作日志保留在服务器 `runs_fsccl60/` 下；本目录只提交摘要与代码，不提交 checkpoint 和大体量原始日志。
