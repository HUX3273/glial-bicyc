# FSCCL-61 运行时审计

## 结论

FSCCL-60 主实验的机制接线是真实存在的：训练入口 `--approach bicyc_lebt_apg` 的 MRO 依次经过 `bicyc_lebt_apg.Appr -> bicyc_lebt.Appr -> bicyc_apg.Appr`，`bicyc_apg.Appr.__init__` 读取 `GLIA_FSCCL60_ARM` 并实例化 `Glia60Controller`；`POLICIES60` 注册了 R41–R60。

但是，归档和日志不足以独立证明每次 run 实际实例化了哪个 policy 类，也没有机制触发计数。FSCCL-61 必须把“代码路径正确”升级为“运行时自证”。

## 运行时身份

| 项 | 值 |
|---|---|
| 工作树 | `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl60_dev` |
| HEAD | `cfe2593d61e6907792d17bacb5aaf75cc6b36f3f` |
| 状态 | detached HEAD；`git status --porcelain` 为空 |
| 入口 | `runners/run_t05_autoresearch.py` |
| approach | `bicyc_lebt_apg` |
| 控制器 | `approach.glia60.controller.Glia60Controller` |
| 策略注册表 | `approach.glia60.policies.POLICIES60`，20 个键 R41–R60 |

## 运行时证据

- `_queue/10ep_R42_s0.json` 含 `GLIA_FSCCL60_ARM=R42`。
- `diag/glia60_s0.jsonl` 首行 `{"event":"start","arm":"R42"}`。
- 首条动作 `distill_mult=0.6864, apg_blend=0.289445`，与旧动作中心 `[0.6864,0.25,1.0]` 一致，说明是 glia60 而非 glia20 的输出。
- MRO 静态检查确认 `bicyc_apg.Appr` 在 `bicyc_lebt_apg.Appr` 的继承链上。

## 缺口

- 日志无 `controller_class`、`policy_class`、`module_path`、`source_sha256`。
- 无 `requested_arm == instantiated_arm` 断言。
- 无 `act_count`、`observe_count`、`intervention_count`、机制钩子计数。
- 无 `runtime_identity.json`、`effective_config.json`、`config_hash.json`。
- `bicyc_lebt_apg` 同时存在 `GLIA_FSCCL_ARM`（glia20）和 `GLIA_FSCCL60_ARM`（glia60）入口，FSCCL-61 必须只允许一个。

## FSCCL-61 要求

每个 run 启动时写入并校验：

```json
{
  "requested_arm": "R61-Mxx",
  "instantiated_arm": "R61-Mxx",
  "controller_class": "Glia61Controller",
  "policy_class": "R61MxxPolicy",
  "module_path": "approach.glia61.policies",
  "runtime_commit": "<40-char sha>",
  "source_sha256": {"...": "..."},
  "effective_config": {"...": "..."},
  "config_hash": "<sha256>",
  "act_count": 0,
  "observe_count": 0,
  "intervention_count": 0,
  "mechanism_hook_counts": {}
}
```

运行结束时若 `intervention_count == 0` 或机制钩子计数为 0，该 run 标记为 `INVALID_NO_INTERVENTION`，不得作为正常实验结果。
