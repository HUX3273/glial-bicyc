# 10 · iCaRL（CVPR 2017）— Incremental Classifier and Representation Learning

- 作者：Sylvestre-Alvise Rebuffi, Alexander Kolesnikov, Georg Sperl, Christoph H. Lampert（Oxford / IST Austria）。CVPR 2017。代码：官方 `srebuffi/iCaRL` @ `7a3d254`。
- 阅读覆盖（**部分精读**）：Abstract、Introduction（类增量学习的三条判据）、§2.1–§2.2（架构、训练/分类总览、最近 exemplar 均值分类及其动机）、Alg. 1–3 与损失函数式。§2.3（herding 选择细节）、§3 相关工作、§4 实验、§5 结论**未逐句阅读**；表格数值未核对。

## 1. 回答了什么问题

类增量学习要求：(i) 从类别随时间出现的数据流中训练；(ii) 任何时刻都能对已见所有类给出有竞争力的多类分类器；(iii) 计算与内存随已见类数有界或缓慢增长。已有方法要么只能处理固定表征，要么需要全部数据同时可用。问题：**能否在深度网络里同时学习分类器与表征，并满足上述三条？**

## 2. 给出的答案

三个组件：(1) **最近 exemplar 均值分类（NME）** y* = argmin_y ‖φ(x) − μ_y‖，μ_y 为该类 exemplar 特征均值（特征 L2 归一化）；(2) **herding** 优先选择能最好逼近类均值的 exemplar；(3) **表征学习**：分类损失 + 知识蒸馏（旧模型在新数据上的 sigmoid 输出作为软目标）+ exemplar 重放。总 exemplar 数固定为 K，每类 K/t。

## 3. 方法设计经验

- **NME 的关键论证**：线性分类器的权重 w_y 与特征提取器 φ 解耦——φ 一变，所有 w_y 都必须跟着更新，否则输出失控（灾难性遗忘）；而基于原型的分类器"原型随表征自动变化"，因此对表征变化鲁棒。**这是"用原型/生成式读出而非判别式头"的原始动机，H6 的 Mahalanobis 原型读出属于同一脉络。**
- 网络的 sigmoid 输出只用于表征学习，不用于最终分类。
- 内存预算 K 固定，类数增加时每类 exemplar 数下降。

## 4. 架构设计思路

CNN 特征提取器 φ + 随类数增长的 sigmoid 输出层；分类用 NME；每阶段用"新类数据 + 旧类 exemplar"训练，蒸馏旧模型输出。

## 5. 与 H6 的关系

- H6/BiCyc 的"每类一个高斯原型 + Mahalanobis 读出"继承了 iCaRL 的原型读出思想；iCaRL 的论证也解释了为什么 H6 不训练跨任务线性头。
- 局限：iCaRL 依赖 exemplar；H6 无样例，只能靠"搬运"更新原型——这正是 iCaRL 想避免的"φ 变而原型未变"问题。
- 不能声称新颖。
