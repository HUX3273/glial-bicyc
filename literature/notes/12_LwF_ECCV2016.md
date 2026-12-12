# 12 · LwF（ECCV 2016）— Learning without Forgetting

- 作者：Zhizhong Li, Derek Hoiem（University of Illinois）。ECCV 2016；阅读版本为作者公开版 arXiv:1606.09282v3（13 页）。代码：`lizhitwo/LearningWithoutForgetting` @ `795176d`（Torch 实现，作者账号，README 引用本文；按官方处理）。
- 阅读覆盖（**部分精读**）：Abstract、Introduction、Related Work 开头、§3 方法全文（损失、warm-up、与联合训练的关系、效率、实现细节）。§4 实验与 §5 结论**未逐句阅读**。

## 1. 回答了什么问题

给已有 CNN 增加新能力（新的分类任务），但旧任务的训练数据不可用（隐私/存储/成本）。特征提取、微调、联合训练各有硬伤。问题：**只用新任务数据训练，能否既学好新任务又保住旧能力？**

## 2. 给出的答案

- 记下旧网络在新任务图像上的输出 Y_o（"recorded responses"）；为新类随机初始化新头 θ_n；先冻结 θ_s, θ_o 把 θ_n 训到收敛（warm-up），再联合优化：
  θ* = argmin λ_o·L_old(Y_o, Ŷ_o) + L_new(Y_n, Ŷ_n) + R(θ_s,θ_o,θ_n)。
- L_old 为知识蒸馏损失（温度 T=2 的修正交叉熵）；L_new 为多项逻辑损失；λ_o=1（调 λ_o 可画出"旧任务–新任务"性能折线）。
- 作者的两点关键观察：(1) "the similarity measure is not crucial"——用 KD 损失只略好于其他合理损失，**重要的是让旧任务输出接近原网络**；(2) "the images for the new task may provide a poor sampling of the original task domain"，但在新任务样本上保持输出仍是有效策略，并且**意外地起到正则化作用、提升新任务性能**。联合训练是其上界。

## 3. 方法设计经验

1. 蒸馏项的"形式"（logits/特征/温度）不如"是否存在约束"重要。
2. 约束强度 λ_o 是稳定性–可塑性的显式旋钮。
3. 局限自述：新任务图像是旧任务域的**差采样**——这正是 H6/BiCyc 的蒸馏项 D(z_new)≈z_old 与 adapter 支持域外推问题的原始表述。

## 4. 架构设计思路

共享特征层 θ_s + 旧任务头 θ_o + 新任务头 θ_n；每新增任务只增加一个输出层；旧头保留并继续被蒸馏约束。

## 5. 与 H6 的关系

- BiCyc 的 L_new2old = MSE(D(z_new), z_old) 是 LwF 的**特征级**版本；LwF 的"差采样"自述是 Brain 的 H-TC2（支持域外推）在文献中的最早表述，可作为论文动机的经典引用。
- 不能声称新颖；本篇仅部分精读。
