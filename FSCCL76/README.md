# FSCCL-76 · H6 Generalization Audit

**状态：** `STAGE2R-R1_PASS`（30ep 证据完整重算 18/18 通过、P0 历史身份 8/8 通过、只读性覆盖 125 个被读文件；200ep 未启动）  
**日期：** 2026-12-10  
**分支：** `fsccl76-h6-generalization-audit`  
**Stage 2 验证执行 HEAD：** `ee9a32b`（运行代码，30ep 结果未改）  
**Stage 0 基线 HEAD：** `e7b2946509eefe699e0246096dbd840a49a40476`  
**当前文档提交：** 仓库 HEAD（本 README 所在提交）

## 文件

- `FSCCL76_TASK_BOOK_V1.1.md` — Brain 裁决后的正式任务书。
- `STAGE0R_AUDIT.md` — H6 身份再审计、P3 phase20 映射、P0 loader 确认。
- `STAGE2_VALIDATION_30EP.md` — P1/P2/P3 30ep 配对验证结果与运行期审计（本轮零改动）。
- `STAGE2R_FORGETTING_AND_P0_AUDIT.md` — **本轮**：F9/F10/F19/F20 全量重算、逐任务配对遗忘、P3 预算差距、P0 复用身份审计。
- `stage2r_forgetting_audit.py`、`test_stage2r_forgetting_audit.py` — 离线审计脚本与 28 个 CPU 单测（不参与训练）。
- `stage2r_forgetting_audit.json` — 完整审计结果（逐 run、逐任务、逐 seed 证据与 SHA、125 个只读输入清单）。
- `stage2r_r1_vs_r0_diff.json` — Stage 2R-R1 相对 R0 的数值差异记录（`n_diffs=0`）。
- `FSCCL76_STAGE0_AUDIT.md` — 历史 Stage 0 阻断审计（保留原貌，供追溯）。
- `PREREGISTRATION.md` — v1.1 预注册协议矩阵、指标与 Gate。
- `protocol/PROTOCOL_MANIFEST.json` — 机器可读协议清单与身份。
- `protocol/CLASS_ORDER_MANIFEST.json` — P0/P1/P2/P3 类别顺序与 SHA256。
- `protocol/CONFIG_IDENTITY_V1.1.json` — 正式 H6_eff 与 H6-EFF-PHASE20 配置身份。
- `protocol/H6_EFF_PROFILE.json`、`H6_PHASE20_PROFILE.json` — 两个完整 profile。
- `protocol/H6_CONFIG_SEED_AUDIT.json` — Stage 3 三 seed 配置逐字段比较。
- `protocol/P0_CANONICAL_T10.json`、`P1_PERMUTATION_A_T10.json`、`P2_PERMUTATION_B_T10.json`、`P3_CANONICAL_T20.json` — 逐协议类别顺序。
- `build_stage0.py`、`build_stage0r.py` — 生成协议/身份 JSON 的可复现脚本（不参与训练）。
- `audit.py`、`run_protocol.py`、`test_audit.py` — FSCCL-76 runner 与运行期审计。

## 当前结论

Brain 三项裁决已落实：

1. H6 身份冻结为 FSCCL-74 Stage 3 `H6_eff`，commit `e7b2946`，base hash `2d93f81d...`。
2. P3 使用 `H6-EFF-PHASE20`（LEBT 10 / APG 12 / scales 1.0×20），`GLIA_APG_TASK_PROJ` 必须为 0，启动前 / policy 后 / 运行期三重检查。
3. P0 正式命名 `official_loader_v1`，B0/H6 共用实际 loader，不改纯 crop+flip。

Stage 2（30ep）：18/18 run 完成、0 failed；配置身份、T=10/T=20 索引、task boundary 与 P3 projection 禁用审计全部通过。

Stage 2R（离线审计）：

- 18/18 run 的 `A_last / A_inc / F9 / F10 / F19 / F20` 全部从原始 `acc_tag` 重算，与 summary 差值 0.00e+00 pp。
- 30ep 遗忘代价为 +0.567 / +0.796 / +2.204 pp，**高度集中在 task 0**（+9.13 / +6.57 / +14.07），中段 task 3–4 反而优于 B0。
- P3 10ep→30ep 的遗忘差距只缩小约 0.2 pp，不构成收敛。
- P0 历史结果：Official B0 seeds 0–4、H6-RESET seeds 0–2 共 8 个 seed 全部 `REUSE_VERIFIED`；H6 seed 3/4 未运行。
- 发现历史 `Forget` 口径差异：Official B0 用 F9，H6-RESET 用 F10；本报告起统一按 F9 对照。

Stage 2R-R1（审计完整性加固，Brain 复核后修订）：

- 只读性快照从 118 个文件扩到 125 个，补齐 Official `phase_summary.json`、两处 CIFAR 数据文件、H6 冻结 profile 与 `fsccl74/run_iusm.py`。
- P0 改为 fail-closed：必需证据缺失一律 `MISSING_SOURCE_EVIDENCE`，不再静默跳过；H6 的 `args-*.txt` 缺失不再视为通过。
- H6 数据身份按本 run 元数据追溯（runner 默认常量 → `/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100`），与 B0 数据根不同目录，两处分别实算 MD5 均匹配。
- 重跑后科学指标逐字段 diff = 0，8/8 P0 仍 `REUSE_VERIFIED`；单测 28/28。

结论口径：30ep 上 H6 为“塑性显著为正、稳定性为负、代价集中于首任务”，**不构成泛化 Gate 通过**，也不构成修改 H6 的依据。200ep 未启动、未授权。

未修改 H6 数学定义；未修改官方 BiCyc/loader/类别排列；未覆盖 FSCCL-74/75 历史证据；未改写 Stage 2 报告。
