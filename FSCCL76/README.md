# FSCCL-76 · H6 Generalization Audit · Stage 0R

**状态：** `STAGE2_30EP_VALIDATION_PASS`（18/18，0 failed；200ep 未启动）  
**日期：** 2026-12-10  
**分支：** `fsccl76-h6-generalization-audit`  
**Stage 2 验证执行 HEAD：** `ee9a32b`（运行代码）  
**当前文档提交：** 仓库 HEAD（本 README 所在提交）
**Stage 0 基线 HEAD：** `e7b2946509eefe699e0246096dbd840a49a40476`

## 文件

- `FSCCL76_TASK_BOOK_V1.1.md` — Brain 裁决后的正式任务书。
- `STAGE0R_AUDIT.md` — H6 身份再审计、P3 phase20 映射、P0 loader 确认。
- `STAGE2_VALIDATION_30EP.md` — P1/P2/P3 30ep 配对验证结果与运行期审计。
- `FSCCL76_STAGE0_AUDIT.md` — 历史 Stage 0 阻断审计（保留原貌，供追溯）。
- `PREREGISTRATION.md` — v1.1 预注册协议矩阵、指标与 Gate。
- `protocol/PROTOCOL_MANIFEST.json` — 机器可读协议清单与身份。
- `protocol/CLASS_ORDER_MANIFEST.json` — P0/P1/P2/P3 类别顺序与 SHA256。
- `protocol/CONFIG_IDENTITY_V1.1.json` — 正式 H6_eff 与 H6-EFF-PHASE20 配置身份。
- `protocol/H6_EFF_PROFILE.json`、`H6_PHASE20_PROFILE.json` — 两个完整 profile。
- `protocol/H6_CONFIG_SEED_AUDIT.json` — Stage 3 三 seed 配置逐字段比较。
- `protocol/P0_CANONICAL_T10.json`、`P1_PERMUTATION_A_T10.json`、`P2_PERMUTATION_B_T10.json`、`P3_CANONICAL_T20.json` — 逐协议类别顺序。
- `build_stage0.py`、`build_stage0r.py` — 生成协议/身份 JSON 的可复现脚本（不参与训练）。
- `FSCCL76/audit.py`、`FSCCL76/run_protocol.py`、`FSCCL76/test_audit.py` — FSCCL-76 runner 与审计。

## 当前结论

Brain 三项裁决已落实：

1. H6 身份冻结为 FSCCL-74 Stage 3 `H6_eff`，commit `e7b2946`，base hash `2d93f81d...`。
2. P3 使用 `H6-EFF-PHASE20`（LEBT 10 / APG 12 / scales 1.0×20），`GLIA_APG_TASK_PROJ` 必须为 0，启动前/ policy 后/运行期三重检查。
3. P0 正式命名 `official_loader_v1`，B0/H6 共用实际 loader，不改纯 crop+flip。

授权范围：Stage 0R、P3 10ep smoke、P1/P2/P3 30ep validation。完成并交 Brain 复核前，不得启动 200ep。

Stage 2 结果：30ep 18/18 runs 完成，0 failed；配置身份、T=10/T=20 索引、task boundary 与 P3 projection 禁用审计全部通过。H6 在三个协议上均提高 A_last/A_inc，但遗忘指标均高于 B0，属于塑性增益与稳定性代价并存，不能表述为无条件泛化优势。200ep 仍未启动。

未修改 H6 数学定义；未覆盖 FSCCL-74/75 历史证据；未重新生成 P1/P2 类别排列。
