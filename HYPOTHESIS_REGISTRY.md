# HYPOTHESIS_REGISTRY — 假设与证据状态

三轴分离：**生物映射 / 计算机制 / 持续学习性能**。状态：supported / refuted / untested。

| ID | 假设 | 生物 | 计算 | 性能 | 状态 | 证据 |
|---|---|---|---|---|---|---|
| H-01 | P0B3 的"双向谱路由"是双向的 | — | — | — | **refuted** | `shared=1 ⇒ M_D = M_A.clone()`；梯度级 Δ∇L = 0 |
| H-02 | CONS 捕获能影响蒸馏梯度 | — | — | — | **refuted（现行配置）** | `b_causal`：shared=1 时 ΔM_D=Δ∇L=0；shared=0 时 Δ∇L=0.0113 |
| H-03 | Ca gate 提供类级保护 | — | — | — | **refuted** | `class_ca_states` 不更新 ⇒ gate ≡ 1 |
| H-04 | K90 是记忆容量 | — | — | — | **refuted** | 同剂量 K 差 3×（16.2 vs 50.1） |
| H-05 | 谱域可当作生物微域 | — | — | — | **refuted** | 基对齐 `align=0.325`（n=18） |
| H-06 | 掩码可被外部状态有效调制（A） | BAE/STC (C1) | 可区分（硬容量、顺序效应） | **refuted** | 30ep 双 seed / 200ep 双 seed | 30ep：A1 +0.079 < 空转 +0.124；**200ep：A1 相对空转 +0.016/−0.520（A_last 更差）** |
| H-07 | 谱集合再激活可改善保留（C） | LAA (C1) | 不可约化（离散身份） | **untestable_as_implemented** | θ 在 30ep/200ep 均无法稳定匹配（`C_n_match=0` at θ=0.2 in 200ep） |
| H-08 | 调制剂量越大效果越好 | — | — | **refuted** | 7.5→17.5→64 方向 ⇒ A_last +0.270→−0.190→−0.130 |
| H-09 | LEBT 插件在短预算有正收益 | — | 谱路由 + cycle | **supported** | 30ep：+2.199/+1.630（双 seed） |
| H-10 | LEBT 插件在 200ep 仍有正收益 | — | — | **refuted** | 200ep：−0.436/−1.115（双 seed） |
| H-11 | 预算是 LEBT 效果的调节变量 | — | — | **supported** | 30ep +2.2 → 200ep −0.44，同代码同数据同 seed |
| H-12 | LEBT 的机制是"可塑性↑、稳定性↓" | — | — | **supported** | 当前任务 +9.15/+4.20；Forget +4.64/+3.62；task0 −6.05/−20.45 |
| H-13 | 最老任务的损失随预算放大 | — | — | **supported** | task0 差：30ep −6.05 → 200ep −20.45 |
| H-14 | 进入 `glial_step` 路径本身会改变结果 | — | **旧解释（浮点重算）已撤回；真因是坐标系覆盖** | **supported（解释已改）** | 修复前 Δ≡0 仍改变结果（30ep 均值 +0.124/+0.190；200ep +0.279/+1.82、−0.026/+0.19），但根因是 `shared=1` 时 `P_D.copy_(P_A)` 把 U_new 基矩阵写进 U_old 基（`CODE_FIX_ROUTING.md`）。修复后 `GLIA=A, λA=0` 与 `GLIA=off` 在 2-task 冒烟上 **3/3 逐位相同（max\|diff\|=0）** |
| H-15 | 空转偏移会改善保留 | — | 掩码微扰 | **retracted** | 观测只在**修复前**的 bug 路径上成立（200ep null−P0：task0 +4.70/+2.80、Forget −1.88/−0.53）。修复后空转偏移=0，该"改善"不存在；它是 D 路由被覆盖的副产物，不能当作机制证据 |
| H-16 | 掩码平滑可能是低成本正收益方向 | — | — | **retracted** | 唯一动机是 H-15（bug 路径的观测），动机不成立；未实现，也不再建议 |
| H-17 | 插件 base ≡ 官方 | — | — | — | **supported** | 10/10 逐位相同（4task/30ep） |
| H-18 | 插件 off ≡ 改造前插件 | — | — | — | **supported** | 3 task 6/6 逐位相同（`max|diff|=0.0`） |
| H-19 | `shared=1` 时 D 路由被新空间矩阵覆盖（坐标系错误） | — | 源码 + 合成测试 | **supported** | `lebt_controller.py:734` 原为 `P_D.copy_(P_A)`；P_A∈U_new、P_D∈U_old。修复后 T3：P_D 由 U_old 重建 err=0，且与"新基矩阵"差 0.265、与 P_A 差 0.294 |
| H-20 | 修复后零调制是真正的 no-op | — | 逐位冒烟 | **supported** | `GLIA=A, λA=0` vs `GLIA=off`：2 task 3/3 评估点 `max|diff|=0.0`；`off_new` vs `off_old` 同样 3/3 为 0 |

| H-21 | 旧记忆的重要性可用"类间判别结构"替代"类内协方差能量" | Dewa 2025 / Williamson（C2 级类比） | Fisher 子空间算子 | **supported（有因果效应）** | 同剂量方差 top-K 对照：task0 +3.10 / cur9 −9.90 / A_last −1.26（`ECAF_RESULTS §3`） |
| H-22 | 判别结构保护的净收益为正（30ep） | — | — | **refuted** | 双 seed A_last −1.52、A_inc −0.96、cur9 −6.85（保留 +0.35） |
| H-23 | 类别级再激活 × 事件捕获能选择性恢复可塑性 | BAE 两阶段（C1） | PSD 有界 D 算子 | **refuted（本实现/本方向）** | 有界 EMA：捕获 0.006、增益 0.013（=0）；饱和 α=1：增益 1.2–1.7，cur9 再 −1.50 |
| H-24 | engram 拓扑损失能防止 A 路 OOD 搬运破坏旧类几何 | — | 类别夹角约束 | **untestable_as_implemented** | A 路 mask 本轮未动 ⇒ 约束对象未被扰动；`fe−f` = −0.01 |
| H-25 | D 路运输是标量旋钮（越多越可塑） | — | — | **refuted** | `floor_D`↑ ⇒ cur9↑；沿旧判别方向↑ ⇒ cur9↓（方向决定符号） |

| H-26 | `covs_raw` 不随 A 路搬运会造成统计量坐标不一致 | — | 源码 + 实测 | **supported（但影响小）** | 修复后 A_last 41.51 / task0 42.50，对基线在噪声内（task0 +1.30） |
| H-27 | 旧记忆保留可用"类别后验关系"替代"特征坐标对齐" | — | KL 目标 | **refuted** | 替换 D 路 MSE：A_last 28.53 / task0 13.20；KL 量级仅为被替换项的 1/25 |
| H-28 | A 路可用冻结 D 的 argmax 监督做支持域训练 | — | 高斯采样 + NLL | **refuted（本信号）** | λ=0.5：task0 → 0；λ=0.05：无效应（task0 −0.30 / cur9 +0.60） |
| H-29 | 关系项作为**加性正则**是安全的 | — | MSE + 1.0×KL | **supported** | A_last 41.47（−0.40）、task0 43.00（+1.80）、cur9 50.30（−1.40） |
| H-30 | BiCyC 的保留依赖新旧特征空间的坐标连续性（不只是判别关系） | — | — | **supported** | 任一侧的坐标 MSE 被替换 → 退回非持续学习（cur9 升、task0 归零） |

| H-31 | 冻结 D 时 `no_grad` 切断了输入 Jacobian，A 在 Fisher 子空间拿不到梯度 | Brain §1 | 两条 d_routed 的对角 Jacobian | **supported（已修）** | 旧写法在完全开放模态上 `\|g\|=0.0e+00`，新写法 `0.17`；`D∘A_c` 逐位对照见 §8b |
| H-32 | 用旧类条件分布的 W2 保真替代类别 NLL 能修复 A 路 | — | `ecafr2_a` | **refuted** | A_last 32.87（基线 41.87）、task0 10.60；比第 5 轮 NLL 版好 8.7 A_last，仍不合格 |
| H-33 | 修复 Jacobian 后 A 路失败可归因于"权重太大" | — | 损失/梯度量级 | **refuted** | `dist` 单调下降 29%、`cov_ratio` 0.63→0.72，目标在动；且 `cov_ratio` 远未到 1 ⇒ 不是"优化到位后就会好" |
| H-34 | 失败是"旧原型被新类吃掉" | — | `x_hit_old` | **refuted** | 18/18 个点为 1.000，旧-新边界完好 |
| H-35 | 遗忘的近端原因是旧类**彼此**的间距塌陷 | — | `x_sep_all` vs A_t | **supported（跨臂同一关系）** | 18 点合并 `A_t ≈ 25.0+38.6·sep_all`，`r=0.957`；两臂残差均值 ±1.66 |
| H-36 | 以 `D(A(z))` 为对象的分布目标能约束读出用的 `A` | — | 单测 §8b | **refuted（存在反例族）** | `L_dist(c=0)=L_dist(c=9)=0.688622`，`max\|Δ\|=0`，而原型位移 20.27 |

| H-37 | 直接保持旧类两两 Mahalanobis 关系能阻止 `sep_all` 下滑 | Brain §1.2 的相关性（r=0.957） | 持久 `J*` + `L_edge` | **refuted（30ep）** | pair 臂 `sep_all` 仍 0.975→0.464；A_last −0.28（噪声内） |
| H-38 | 关系量应选仿射不变的形式（而非 W2） | 读出对共同仿射不变 | `pairwise_mahalanobis_relation` | **supported（数学）** | 共同仿射下 `J` 不变（rel err 2.3e-4），共同缩放损失 0.0025 ≈ identity 0.0036；秩 1 投影 11.47 |
| H-39 | 成对捕获（ensemble capture）能提供增量 | — | `pair_capture` 加权 | **refuted 且惰性** | `A_max ≤ 1.8e-3`、`n_A>0.1 = 0`；cap 与 pair 的 `sep_all` 0.451 vs 0.464 |
| H-40 | R5 的 D 加性 KL 项是安全的 | R5 按 `A_last` 判定 | `r3_full` | **refuted（按 sep_all）** | 加性项在时 `sep_all` t9 从 0.464 掉到 0.378，为四个臂最差 |
| H-41 | 捕获写 `P_D` 的门控漏洞会污染 R2 结论 | Brain §2 | 实测 tr(P_D) 增量 | **supported-but-negligible** | `a_max=0.0172` 时增益 +0.105（1.0%）；R2 的失败量级是 −9 A_last |


| H-42 | T05 在 30ep crop+flip 下的性能优势能否迁移到官方 200ep + TrivialAugmentWide + 10% validation 全预算协议 | T05 30ep 三 seed相对 C0 通过门槛，但协议不同 | R1-FULL：官方 BiCyC 与 T05 同数据、同预算、同 seed 配对比较 | **pending / untested** | 以 5 个配对 seed 的 A_inc、A_last、Forget、逐任务矩阵裁决；当前无全预算结果 |

## 三轴自查

- 未用性能反推生物正确（H-06/H-07 生物侧均为 C1 级文献，但性能侧 refuted/untestable）。
- 未用生物类比代替计算（H-07 计算上不可约化，但实现上无法激活，标 untestable）。
- 未保留"性能好但可约化"的叙事（H-06 已在两种预算上否决）。
