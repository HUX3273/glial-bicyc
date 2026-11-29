# R1-S3 — LEBT × APG 融合：正式结果与 Gate 裁决

执行日期：2026-11-29 / 2026-11-30（Asia/Shanghai）
分支：`btapg-r1s3-lebt-apg`（基线 `b9cfc1f`；`main` HEAD `81ee8d9`）
数据：CIFAR-100，10×10；30 epoch/task；batch 256；19 updates/epoch；570 updates/task
种子：1993、1994（与 R1-S 配对）

## 0. 结论先行

**本轮没有出现“双向突破”，出现的是稳定性—可塑性折中。**

- LEBT 单独（C1）确实提高整体增量学习能力：`A_inc +2.30`、`A_last +1.70`、`cur9 +10.15`（相对 C0），但 `Forgetting +5.03` 变差，`task0 -5.35`。
- APG 单独（C2b1/C2b3）把 `Forgetting` 压低约 4.5 点，但 `A_inc -4.13`、`A_last -4.51`、`cur9 -12.65`；它不是可单独使用的稳定性方案。
- 融合 C3 把 LEBT 的遗忘从 20.28 压到 17.46（β=1）/17.09（β=3），但 `A_inc` 从 55.06 降到 51.64/51.56，`A_last` 降到 37.15/37.43，`cur9` 降到 41.65/42.30。**旧知识改善的代价几乎正好是新任务能力的损失**。
- C3 相对 C0 仍然 `A_inc -1.13`、`A_last -2.43`、`Forgetting +2.20` 更差；只在小数点后 `cur9 +0.70` 略高。**C3 没有超过官方基线。**
- C4（isotropic，Frobenius 剂量匹配）在 `A_inc`、`A_last`、`cur9` 上均优于对应 C3，只在 `Forgetting` 上略差 0.9–1.1 点；而 C3 的实际 CE 梯度衰减更强（CE ratio 0.296 vs C4 0.307）。**这 1 点遗忘优势可以用剂量解释，不能归因于谱几何方向。**
- C5（naive，同时约束 transport）把 KD 梯度压到 0.18×，结果 `Forgetting 21.33`、`task0 35.3`，比 C3 更差；说明“不要用 APG 压 LEBT 的运输梯度”这个方向是对的，但通道分离本身并不产生净收益。

**Gate 裁决：Gate A 不成立；C3 落在 Gate B/C 边界，按“未优于 isotropic、无双向改善”条款判为当前融合候选的 Gate C。**
更精确地说：**工程与机制分解通过（可审计、等价性通过）；“APG 谱几何提供独立稳定性收益”这一科学假设失败；“LEBT+APG 可以形成普通折中”得到部分支持。** 因此不启动第三 seed、不启动 200 epoch、不把当前 C3 作为下一轮主方法；也不应在没有解决剂量混淆前直接叠加 Fisher/U_F。

## 1. 真实代码路径与融合定义

完整审计见 `IMPLEMENTATION_AUDIT.md`。关键事实：

- 官方 `train_backbone()` 在 `pretrained=false` 时把 `model + criterion + distiller + adapter` 作为一个扁平参数列表交给 `get_optimizer`，实际只有 **一个 SGD parameter group**；源码中的 backbone/classifier/distiller/adapter 语义分组没有被 optimizer 使用。
- 每 batch 顺序为 `zero_grad → forward → distill_bidirectional → backward → clip_grad_norm_(flat_params, 1.0) → optimizer.step()`。
- LEBT 没有独立的 backbone optimizer step。`P_A/P_D` 只改变 A/D adapter 的残差运输和蒸馏损失；能到达 backbone 的 LEBT 梯度只来自 `L_new2old` 与 `L_pair` 的第二半，不能人为造一个 `Δθ_transport` 参数组。
- APG 的 `P` 是 64-D 特征空间 metric，不是参数空间投影；`route_gradient` 只把特征梯度乘 `P.T`，不直接改 classifier/adapter/distiller 参数梯度。
- 融合类 `bicyc_lebt_apg.Appr` 的 MRO 为 `LEBT_APG → LEBT → APG → 官方`；`pre_train_process` 先走 LEBT hook、再走 APG hook、最后 LEBT build；`train_backbone` 走 APG 的循环，`distill_bidirectional` 解析到 LEBT 的 routed 实现。

特征张量上的实现为：

\[
\Delta\theta_{\rm fused}=P_{\rm APG}\Delta\theta_{\rm plastic}+\Delta\theta_{\rm transport}
\]

- `transport_aware`（C3）：`features_cls = P(features)`，`features_kd = features`；backbone 特征梯度为 `P^T g_plastic + g_transport`。
- `naive`（C5）：两条特征路径都 route，且 adapter 运输也 route；backbone 特征梯度为 `P^T(g_plastic+g_transport)`。
- `isotropic`（C4）：`P_iso = scale·I`，`scale=sqrt(||P||_F^2/S)`。

没有为了套公式而制造不存在的梯度组；没有把 `P_APG P_LEBT` 作为主假设；没有引入 Fisher/U_F。

## 2. 等价性、单元测试与代码版本

四类检查全部通过，详见 `UNIT_TEST_REPORT.md`。

| 检查 | 结果 |
|---|---|
| Test 1：C1（LEBT）vs C1off（融合包装 + APG off），2-task，seed 1993 | 三个共享 `acc_tag` cell 全部差 0.0；`A_inc 77.075`、`A_last 65.450`、`Forget 15.100`、`cur9 57.300` 完全一致 |
| Test 2：C2b1（APG β=1）vs C2base（融合包装 + LEBT off），2-task | 三个 cell 全部差 0.0；`P_fro`、`P_min/P_max`、`grad_cls_ratio`、`grad_distill_ratio` 也一致 |
| Test 3：transport gradient conservation | C3 `r_T=0.0`、`transport_err=0.0`、`cls_err=0.0`；C5 `r_T=0.4173`、combined error `4.77e-7` |
| Test 4：update/checkpoint repeatability | loss/model/optimizer/K/P/P_A/P_D 的 second-step vs restore-replay 差值全部 0.0 |
| Test 5：C5 2-task smoke | 完成，无运行时错误；`A_inc 76.720`、`A_last 64.750`、`Forget 12.300`、`cur9 53.100` |
| isotropic 剂量 | `P_fro=3.5160906315`，`iso_fro=3.5160908062`，Frobenius 匹配 |
| preflight | 官方 `bicyc.py`、`main_incremental.py`、`data_loader.py`、`utils.py`、`resnet18.py` hash 全 PASS；归档 `lamb=1.0, lambda_bi=1.0, lambda_cycle=2.0` 无 diff |

C1 在 R1-S3 worktree 上重跑，因为本地 `lebt_controller.py` 相对 R1-S server 副本有 diagnostics-only `probe()` 差异。重跑结果 `C1_s1993 A_inc=55.164 / A_last=41.380`，与历史 `p0_30_s1993 55.122 / 41.530` 只差 0.042 / 0.150；不把历史 p0 当作正式等价基线，正式表使用本轮 C1。

C0 复用 R1-S B0：两任务 smoke 的 `88.1` 首任务准确率、`65.0` 第二任务 `A_last` 与 R1-S B0 的前两行一致；正式表 C0 来自 `results/BTAPG_R1S`，没有把不同 code 版本的数字拼进同一列。

服务器代码 SHA256（`results/LEBT_APG_INTEGRATION/code_hashes/plugin_sha256.txt`）：

```
bicyc.py            55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2
bicyc_apg.py        ae59aa1293538eae8eb1523b86f0681f7dc0bd4dd4a680a0911fdd7fbc93ca5e
bicyc_lebt.py       23653af0025e522e06e6681c632e7f73c677183fa0859000cb0a109b45d0044b
bicyc_lebt_apg.py   3334b17bb521e531be3ddf09668e04f7ec720fb9b37b43056658c6771c5ae7d0
lebt_controller.py  f9e71265504a183e274bd80014a2b57e1f697e444f0fbf10b49861135c79be3e
apg_geometry.py     c6627586b5f086e49c161b15676b105259de9cd385f3657586501d298f16409d
main_incremental.py 6f84e83db726b18963d148fc3646bd9880b8fd5960c5da78e41f81cc6e1e048d
```

## 3. 正式矩阵结果

30 epoch/task，10 tasks，seed 1993/1994 均值（括号内为标准差）。C0 为 R1-S B0 复用；C5 为 2 seeds。

| ID | 方法 | A_inc | A_last | Forget ↓ | cur9 | task0 |
|---|---|---:|---:|---:|---:|---:|
| C0 | 官方 BiCyC | 52.760 (0.368) | 39.570 (0.630) | 15.255 (0.133) | 40.950 (1.850) | 44.750 (0.350) |
| C1 | LEBT | **55.056** (0.108) | **41.265** (0.115) | 20.284 (0.884) | **51.100** (3.000) | 39.400 (2.300) |
| C2b1 | APG-PLASTIC β=1 | 48.635 (0.482) | 35.060 (0.580) | **10.750** (0.094) | 28.300 (0.700) | 59.600 (1.100) |
| C2b3 | APG-PLASTIC β=3 | 48.546 (0.451) | 34.825 (0.535) | 10.895 (0.061) | 28.050 (0.650) | 59.350 (1.050) |
| C3b1 | LEBT + transport-aware β=1 | 51.635 (0.262) | 37.145 (0.155) | 17.456 (0.511) | 41.650 (1.350) | 44.700 (0.300) |
| C3b3 | LEBT + transport-aware β=3 | 51.555 (0.257) | 37.430 (0.020) | 17.089 (0.578) | 42.300 (0.200) | 44.450 (0.050) |
| C4b1 | LEBT + isotropic β=1 | 52.805 (0.073) | 38.160 (0.500) | 18.522 (0.089) | 43.800 (1.800) | 42.000 (0.600) |
| C4b3 | LEBT + isotropic β=3 | 52.719 (0.034) | 38.350 (0.270) | 18.116 (0.284) | 44.700 (1.900) | 42.100 (1.000) |
| C5b1 | LEBT + naive β=1 | 51.139 (0.431) | 36.060 (0.020) | 21.328 (1.306) | 46.700 (2.000) | 35.300 (1.500) |

逐 seed 原始结果在 `tables/lebt_apg_r1s3_metrics.csv`；均值和标准差在 `tables/formal_mean_std.csv`；原始日志在 `raw_logs/`。

### 3.1 关键配对差

| 对比 | ΔA_inc | ΔA_last | ΔForget | Δcur9 | Δtask0 |
|---|---:|---:|---:|---:|---:|
| C3b1 − C1 | −3.421 | −4.120 | **−2.828** | −9.450 | +5.300 |
| C3b3 − C1 | −3.501 | −3.835 | **−3.195** | −8.800 | +5.050 |
| C3b1 − C4b1 | −1.170 | −1.015 | −1.066 | −2.150 | +2.700 |
| C3b3 − C4b3 | −1.164 | −0.920 | −1.027 | −2.400 | +2.350 |
| C3b1 − C0 | −1.125 | −2.425 | **+2.201** | +0.700 | −0.050 |
| C3b3 − C0 | −1.205 | −2.140 | **+1.834** | +1.350 | −0.300 |
| C1 − C0 | +2.296 | +1.695 | +5.029 | +10.150 | −5.350 |
| C2b1 − C0 | −4.125 | −4.510 | −4.505 | −12.650 | +14.850 |
| C5b1 − C3b1 | −0.496 | −1.085 | +3.872 | +5.050 | −9.400 |

正负号按指标方向：`ΔForget` 为负表示遗忘更少（更好）；其余为正表示更高（更好）。

## 4. 机制分析

### 4.1 LEBT：可塑性收益是真实的，但稳定性代价也是真实的

C1 相对 C0 的 `A_inc +2.30`、`cur9 +10.15` 是明确的新任务收益；代价是 `Forgetting +5.03`、`task0 −5.35`。这与 R1-S 的方向一致：LEBT 的运输/蒸馏让新任务更容易进入表示系统，但没有区分“允许改变的表示方向”和“改变后会破坏旧判别结构的方向”。

### 4.2 APG 单独：稳定性强，但把新任务学习一起压掉

C2b1/C2b3 的 `Forgetting 10.75/10.90` 是全场最低，但 `A_inc 48.64/48.55`、`cur9 28.30/28.05` 也最低。β=1 与 β=3 的差异很小（`P_fro 2.47 vs 2.40`，CE ratio 0.304 vs 0.295），说明在 APG-only 路径上继续加大 β 基本只是加深抑制，不是新的机制。**这符合 R1-S 的判断：APG 的收益更像剂量效应，而不是判别结构保护。**

### 4.3 融合 C3：是折中，不是互补

C3 的遗忘确实比 C1 低 2.8–3.2 点，但 `A_inc` 低 3.4–3.5，`A_last` 低 3.8–4.1，`cur9` 低 8.8–9.5。逐 task 的 acquisition 差（`plots/acquisition_delta.png`）显示：从 task 2 起，C3 相对 C1 每个 task 都低 3–4.5 点，且没有随训练推进收敛。这不是“APG 保护了 LEBT 的新知识”，而是 **APG 把 LEBT 的新任务更新整体压低了**。

同时 C3 相对 C0 仍差：`A_inc −1.13`、`A_last −2.43`、`Forgetting +2.20`。C3 的 `task0 44.70` 与 C0 的 44.75 几乎相同，说明它保住了最早任务；但后续任务 acquisition 和最终整体性能仍不如基线。**“task0 保住”不等于“双向突破”。**

### 4.4 C3 vs C4：谱几何没有独立贡献，差异可由实际剂量解释

| 对比 | C3 CE ratio | C4 CE ratio | C3 KD ratio | C4 KD ratio | C3 P 谱 | C4 P 谱 |
|---|---:|---:|---:|---:|---|---|
| β=1 | 0.2958 | 0.3069 | 1.000 | 1.000 | `P_min≈0.0024, P_max≈0.576` | `P=0.298–0.316 I` |
| β=3 | 0.2894 | 0.2984 | 1.000 | 1.000 | `P_min≈0.0015, P_max≈0.544` | `P=0.294–0.304 I` |

Frobenius 剂量是匹配的（`P_fro` 都在 2.37–2.53），但 **实际 CE 梯度衰减并不匹配**：C3 的 CE ratio 比 C4 低约 1–4 个百分点，也就是 C3 实际施加了更强的抑制。结果正好是：C3 的 `Forgetting` 略好 0.9–1.1 点，`A_inc/A_last/cur9` 略差 0.9–2.4 点。**这是剂量的交换，不是各向异性方向的独立贡献。**

C4 的 `P` 是各向同性 `0.30 I`，没有任何谱方向信息，却在 `A_inc`、`A_last`、`cur9` 上全部优于 C3。**因此本轮没有证据支持“APG 的活动协方差谱方向提供了超出等剂量各向同性约束的价值”。** 这也复现了 R1-S 的结论：APG 的谱方向优势没有被 isotropic control 证明。

`plots/apg_grad_ratio.png` 直接显示了这个 dose 结构：C3 的 KD 柱为 1.0，CE 柱约 0.29；C4 的 CE 柱约 0.30；C5 的 KD 柱只有 0.18。

### 4.5 C5：不能把 APG 施加到 transport

C5 把 APG 同时施加到 CE 和 KD/transport，并把同一个 `P` 用在 adapter 运输上。结果是：

- KD ratio `0.183`（transport 梯度被压到 18%）；
- `Forgetting 21.33`，比 C3 的 17.46 更差；
- `task0 35.3`，比 C3 的 44.7 低 9.4；
- `A_inc 51.14` 与 C3 接近，但 `A_last 36.06` 更低。

这说明 **把 transport 也纳入 APG 的抑制范围不是“更安全”，而是直接破坏旧任务保留**；C3 的 `KD ratio=1.0` 是必要的。C5 的支持是“通道分离方向正确”，但它同时说明：**仅仅把 APG 从 transport 上拿开，并不足以让融合超过 C4 或 C0。**

### 4.6 状态与参数组审计

- C3 的 `P` 在训练中保持各向异性：`P_min≈0.0015–0.0054`、`P_max≈0.535–0.580`，约 100–400× 的动态范围；C4 的 `P_min=P_max≈0.30`。
- C3 的 `P_fro` 从 2.53 缓慢降到 2.37；C4 从 2.53 降到 2.39；两者在同一量级。
- C3 的 `grad_distill_ratio=1.000` 在所有 run 中成立，说明 LEBT 的 KD/transport 特征梯度没有被 APG 改写；C5 为 0.183。
- C3 的 LEBT `P_A_fro/P_D_fro` 约 4.89–5.07，C1 约 4.94–5.05；没有出现 transport 通道塌缩。C5 的 `P_A_fro` 约 5.07–5.15，运输仍在工作，但旧任务保留被 adapter 约束破坏。
- 参数组账本显示 backbone/classifier/distiller/adapter 的梯度与更新均非零；实际 optimizer 只有一个 SGD group，语义组只是审计分组，不是四个 optimizer group。没有发现双写、梯度清零、状态跨 run 泄漏或 APG 状态被每 task 重置的证据。
- 没有证据表明 C3 的 backbone 更新被 APG 执行两次；`optimizer.step()` 顺序与官方循环一致，clip 在 route 之后执行。

## 5. Gate 裁决

按任务书判据逐条对照：

| 判据 | C3b1 | C3b3 | 结论 |
|---|---|---|---|
| `A_inc` 不低于 C1（容差 1.0） | 51.64 vs 55.06，−3.42 | 51.56 vs 55.06，−3.50 | **不通过** |
| `A_last` 高于 C1 | 37.15 vs 41.27 | 37.43 vs 41.27 | **不通过** |
| `Forgetting` 明显优于 C1（≥1.0） | 17.46 vs 20.28，−2.83 | 17.09 vs 20.28，−3.20 | 通过 |
| `cur9` 不被大幅压低（≥ C1−1.0） | 41.65 vs 51.10，−9.45 | 42.30 vs 51.10，−8.80 | **不通过** |
| C3 优于对应 C4 | A_inc/A_last/cur9 均更低，仅 Forget 略好 | 同样 | **不通过** |
| C3 优于 C0 | A_inc −1.13，A_last −2.43，Forget +2.20 | A_inc −1.21，A_last −2.14，Forget +1.83 | **不通过** |

**Gate A：不成立。**
**Gate B：作为“LEBT+APG 可以形成稳定性—可塑性折中”的弱证据成立；C3 确实在 C1 基础上降低了遗忘。**
**Gate C：作为“当前融合候选/谱几何独立贡献”的裁决成立；没有双向改善，没有优于 isotropic，且 C3 未超过 C0。**

最终建议：**部分通过（工程/机制分解与可审计性通过；性能假设失败）**。不启动第三 seed，不启动 200 epoch；不把 C3 作为下一轮主方法；不基于当前结果宣称“找到了星形胶质细胞机制”。

## 6. 限制与需要保留的疑问

1. **只有两个 seed**：所有均值只能作为机制筛选，不能宣称统计显著或 SOTA。C3 的 1 点级差异在 2 seed 下不足以做方向性定论。
2. **C0 复用**：C0 来自 R1-S B0，不是本轮重跑；两任务 smoke 与 B0 前两行一致，但仍应视为“同一 archived 协议下的复用”，不是独立复现。
3. **C4 剂量匹配不完美**：Frobenius 匹配不等于实际梯度范数匹配；C3 的 CE ratio 比 C4 低 1–4 个百分点。因此“C4 更好”这一结论本身也带有剂量优势，不能反过来当作 C3 几何劣势的精确估计。下一轮必须做 **actual-gradient-ratio-matched** 的 C4。
4. **没有 full-run checkpoint 恢复**：Test 4 是 unit-level 的 state replay；正式 run 没有 `--save-models`，不能声称“完整训练中断恢复已通过”。checkpoint 代码路径已在单元测试覆盖，但 full-run 需要单独验证。
5. **C5 的 s1994 是单独启动的**：原 launcher 在 C5 s1993 完成后被停止以避免重复启动 seed 1994 的其它 arm；C5 s1994 用独立 launcher 在 GPU 5 完成，raw log 和 metrics 完整，但没有 `formal.log` 的 start/done 行。该 run 仍使用同一 archived 参数和同一代码 SHA。
6. **APG 诊断采样**：`P/K` 每 100 batch 记录一次，不是每 batch；谱状态曲线是采样轨迹，不是逐步精确轨迹。
7. **C3 的 `Δθ_transport` 是损失诱导的 backbone 梯度**，不是独立参数组；报告中的分解是特征张量上的真实 backward 分解，不应被读成“LEBT 有一个独立 optimizer”。

## 7. 下一轮最值得验证的机制问题

本轮最重要的负面信息不是“C3 分数不够高”，而是：**APG 的活动协方差谱方向没有表现出超越各向同性剂量的保护作用**。因此下一轮不应直接叠加 Fisher/U_F，而应先做三件事：

1. **剂量校准的 C4**：用实际 `grad_cls_ratio`（或实际 backbone 更新范数）匹配 C3，而不是只用 Frobenius；在 3–5 个剂量点上比较 C3/C4 的 Pareto 前沿。如果校准后 C4 仍然不差于 C3，谱几何假设应被正式关闭。
2. **方向审计**：把 `P` 的特征向量投影到旧类判别子空间（旧类均值差、Fisher 方向或 old-class linear probe），测量 `P` 的高增益方向是否真的落在旧判别结构上。当前 `P` 只由新任务活动协方差构造，没有使用旧类标签；这是它与“旧知识判别保护”之间最大的缺口。
3. **只约束 transport 的“有害分量”**：C5 证明 blanket transport suppression 有害；下一步应测试只对 `g_transport` 在旧类敏感方向上的分量施加约束，而不是对 A/D 全部更新施加 P。这个方向才可能把“通道分离”从工程分解变成真正的双向共可塑性机制。

如果上述 1/2 仍不能给出 C3 优于 C4 的证据，则不应进入 U_F/Fisher 阶段；如果 1/2 给出方向性证据，再让 U_F 作为“随任务演化的旧类判别保护结构”单独进入下一轮，而不是和本轮融合结果混在一起。

## 8. 产物索引

- `research/LEBT_APG_INTEGRATION/PROTOCOL.md` — 协议
- `research/LEBT_APG_INTEGRATION/IMPLEMENTATION_AUDIT.md` — 调用路径、参数组、更新方程、风险清单
- `research/LEBT_APG_INTEGRATION/BUGFIX_LOG.md` — B1–B6
- `research/LEBT_APG_INTEGRATION/UNIT_TEST_REPORT.md` — Test 1–5、checkpoint、isotropic dose
- `research/LEBT_APG_INTEGRATION/EXPERIMENT_MATRIX.md` — C0–C5 与启动命令
- `results/LEBT_APG_INTEGRATION/metrics/lebt_apg_r1s3_metrics.json` — 全部 run 的原始指标
- `results/LEBT_APG_INTEGRATION/tables/formal_mean_std.csv` — 均值/标准差
- `results/LEBT_APG_INTEGRATION/tables/lebt_apg_r1s3_metrics.csv` — 逐 run
- `results/LEBT_APG_INTEGRATION/tables/gate_summary.json` — Gate 机械判定
- `results/LEBT_APG_INTEGRATION/plots/` — per-task、task0 retention、acquisition delta、P_fro、per-group update、grad ratio
- `results/LEBT_APG_INTEGRATION/logs/` — smoke/formal 日志
- `results/LEBT_APG_INTEGRATION/raw_logs/` — 官方 logger 原始日志
- 服务器 `/data/hxz/official_repro/BiCyc_btapg_r1s/results/LEBT_APG_INTEGRATION/apg_diag/` — 15 MB APG 逐 batch 诊断（未复制到本地，避免仓库膨胀）
