# FSCCL-76 · H6 Generalization Audit · Stage 0

**状态：** `BLOCKED_BEFORE_TRAINING`  
**日期：** 2026-12-10  
**分支：** `fsccl76-h6-generalization-audit`  
**HEAD：** `e7b2946509eefe699e0246096dbd840a49a40476`

## 文件

- `FSCCL76_STAGE0_AUDIT.md` — 完整静态审计、阻断项与裁决请求。
- `PREREGISTRATION.md` — 预注册协议矩阵、指标与 Gate。
- `protocol/PROTOCOL_MANIFEST.json` — 机器可读协议清单与身份。
- `protocol/CLASS_ORDER_MANIFEST.json` — P0/P1/P2/P3 类别顺序与 SHA256。
- `protocol/CONFIG_IDENTITY.json` — H6_eff 与 taskbook/H6-legacy 的差异证据。
- `protocol/P0_CANONICAL_T10.json`、`P1_PERMUTATION_A_T10.json`、`P2_PERMUTATION_B_T10.json`、`P3_CANONICAL_T20.json` — 逐协议类别顺序。
- `SOURCE_MANIFEST.sha256` — 关键源码与证据文件哈希。
- `build_stage0.py` — 生成上述协议 JSON 的可复现脚本（不参与训练）。

## 当前结论

Stage 0 不能 PASS。必须先由 Brain 裁决：

1. H6 身份：`H6_eff`（建议）或 `H6-legacy`；
2. P3 T=20 的 10 类隐藏路径：`task_proj=0` 硬断言（建议）、授权改代码、或放弃 P3；
3. P0 协议名：实际 `official_loader_v1`（crop/flip+TAW，建议）或纯 crop+flip（需全部重跑）。

未启动任何 smoke、30ep 或 200ep；未修改 H6 数学定义；未覆盖 FSCCL-74/75 历史证据。
