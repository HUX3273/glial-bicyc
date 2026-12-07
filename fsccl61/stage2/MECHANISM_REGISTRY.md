> **永久作废 / 已作废 / INVALID_STAGE2_MAPPING — 仅历史取证，不得执行**
> 本文件全文（包括下方旧“授权范围”、R41–R60映射、动作坐标与适配器说明）
> 均属于已撤销的错误研究定义。它不代表当前授权，也不得用于配置、实现、
> 选择或汇总任何 Stage 2 实验。旧80-run批次保持无效。
> 当前唯一权威定义见 `AUTHORITATIVE_MECHANISMS.md`；当前实现规格见
> `MECHANISM_COMPUTATIONAL_PATHS.md`；历史暂停与恢复审计见
> `STAGE2_PAUSE_AUDIT.md`。

# FSCCL-61 Stage 2 — 20 个竞争性机制假设（作废的旧映射，仅作工程记录）

- 冻结代码提交：`8454051e160de5ebfc4f78e2caac1895fbcd2934`
- 实现提交：`43ac811`（机制适配器）、`22047ac`（身份白名单）、`8454051`（并行调度）
- 授权范围：仅 M01–M20 的 10ep、seed 0/1 并行筛选；30ep/200ep 未授权。

## 一、定义来源与不变性

20 个机制的**决策规则**逐字复用仓库中已存在的 FSCCL-60 架构假设
`src/approach/glia60/policies.py` 的 R41–R60，该文件在 Stage 2 中未做任何修改。
FSCCL-61 只改变这些规则所处的动作坐标系：

| 坐标 | FSCCL-60 | FSCCL-61 |
|---|---|---|
| 中性动作中心 | `[0.6864, 0.2500, 1.0000]` | `[1.0000, 0.1000, 1.0000]`（冻结 H6_eff） |
| 动作维度 | 3 标量 | 7 维（3 标量 + 4 `layer_scales`） |

适配器 `src/approach/glia61/mechanisms.py` 只做两件事：
1. `a61 = BASE_ACTION + (rule_action − R40_CENTER)`，再做 H6_eff 安全区间裁剪；
2. 显式写入完整 7 维动作与 schema 指纹。

`DoseBalancer` 仍以 H6_eff 中性点为中心扣除长程平均偏移，因此不存在用动作中心
偏移冒充机制效应的通路。FSCCL-40/60 中已证明的“空转红利/中心偏移”问题在
FSCCL-61 坐标下被消除。

## 二、M01–M20 ↔ R41–R60 映射

| ID | 源规则 | 架构假设（一句话） |
|---|---|---|
| M01 | R41 | 基础路径 + 状态条件化的 H6 残差通路 |
| M02 | R42 | 蒸馏/回放由实测历史功能损伤门控，而非梯度冲突 |
| M03 | R43 | 仅当获取增益超过损伤时允许 LEBT 迁移 |
| M04 | R44 | LEBT 与 APG 分离门控，避免单一标量绑定 |
| M05 | R45 | 仅当批次功能上接近旧类时施加 APG |
| M06 | R46 | 同时按功能状态与更新后果匹配历史转移 |
| M07 | R47 | 蒸馏剂量跟随教师可靠性估计 |
| M08 | R48 | 更新大但无效时恢复可塑性下限 |
| M09 | R49 | 带迟滞的旁路决策，避免快速切换 |
| M10 | R50 | 检测到损伤后主动恢复功能，而非仅阻断更新 |
| M11 | R51 | 跟踪旧类功能间隔的下尾风险 |
| M12 | R52 + layer-wise | 旧类关系图断裂检测，并把功能后果分配到 4 个残差层的梯度尺度 |
| M13 | R53 | 传输后的功能签名 + 传输可靠性学习 |
| M14 | R54 | 只捕获可重复、可预测的状态—动作—后果关系 |
| M15 | R55 | 快/慢双时间尺度功能记忆 |
| M16 | R56 | 用实际更新/梯度滞后而非梯度范数做门控 |
| M17 | R57 | 递归预测获取、保留与更新效能 |
| M18 | R58 | 剂量匹配的 ± 对称探针估计局部因果效应 |
| M19 | R59 | 用获取/保留的下置信界做稳定性—可塑性仲裁 |
| M20 | R60 | 独立模块的预测误差倒数元仲裁（可消融） |

M12 是唯一使用 `layer_scales` 的机制：关系漂移 `‖[s23,s24]‖` 与旧类间隔压力
`1−s21` 共同决定 4 层梯度尺度；控制器裁剪到 `[0.5,1.5]` 并均值归一到 1，
不引入额外全局学习率预算。其余 19 个机制显式写 `[1,1,1,1]`。

## 三、冻结配置

每个机制在 `fsccl61/stage2/mechanisms/Mxx.json` 中有唯一配置：

```json
{
  "GLIA_FSCCL61_MECHANISM_ID": "Mxx",
  "GLIA_FSCCL61_SOURCE_RULE": "R4x/R5x/R60",
  "GLIA_FSCCL61_STATE_CONDITIONED": "1",
  "GLIA_FSCCL61_LAYER_ACTION": "0 或 1（仅 M12 为 1）",
  "GLIA_FSCCL61_LR": "0.02",
  "GLIA_FSCCL61_EPS": "0.35"
}
```

所有键均为 `GLIA_FSCCL61_*`，不触碰 H6_eff 的 LEBT/APG 键。`config.py` 的
`FROZEN_H6_EFF` 与 20 个机制定义零改动；10/30/200ep 阈值零改动。

## 四、并行执行协议

- 80 个不可变 run：20 机制 × seed 0/1 × （候选 + dose-matched State-shuffled 对照）。
- GPU：`1,2,3,4,5,6,7` 共 7 张，**GPU0 全程排除**；开跑前已逐卡确认显存与占用。
- 单个 run：CIFAR-100 10 tasks、10 epochs/task、batch 256、official eval、H6_eff 冻结底座。
- 每个候选 run 的 `actions.jsonl` 作为其配对 SHUF 对照的唯一 dose bank 来源；
  `R61-M*-SHUF` 强制 `require_source=True`，缺失源立即失败。
- 聚合器 `aggregate61.py` 只在 seed 0/1 全部 COMPLETED、配置/身份一致、
  dose 多重集一致且时序变化时调用 selector；Keep=0 是合法结果。
- 调度脚本 `launch.sh` / `worker.sh` 幂等：已 COMPLETED 的 run 不重跑，
  历史 run 不覆盖；中断后重跑 `launch.sh` 即可续跑。
