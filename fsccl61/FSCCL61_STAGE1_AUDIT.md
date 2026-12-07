# FSCCL-61 Stage 1 审计：运行代码、接线、配置与选择器

日期：2026-12-07（CST）
审计对象：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl60_dev`
审计目的：判断 FSCCL-60 的实际运行代码是否足以支持机制归因，并给出 FSCCL-61 启动前必须修复的基础设施清单。
审计结论：**不通过，暂不启动 R61-M01–M20 训练。**

## 1. 运行时身份

| 项 | 值 |
|---|---|
| 实际工作树 | `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl60_dev` |
| HEAD | `cfe2593d61e6907792d17bacb5aaf75cc6b36f3f` |
| HEAD 说明 | `fsccl60: add fixed-action control hook for base-axis audit` |
| 分支状态 | detached HEAD |
| `git status --porcelain` | 空（源码 clean） |
| 训练入口 | `runners/run_t05_autoresearch.py` |
| 主实验 approach | `bicyc_lebt_apg` |
| 机制模块 | `src/approach/glia60/controller.py`、`src/approach/glia60/policies.py` |
| 控制器 | `Glia60Controller`，内部调用 `build_policy60` |

### 1.1 机制接线是否真的到达 R41–R60

代码路径已经核实：

```text
bicyc_lebt_apg.Appr
  -> bicyc_lebt.Appr
  -> bicyc_apg.Appr
  -> bicyc.Appr
```

`bicyc_apg.Appr.__init__` 读取 `GLIA_FSCCL60_ARM`，并实例化：

```python
from approach.glia60.controller import Glia60Controller
self._glia40 = Glia60Controller(
    _arm60, seed=..., log_path=..., lr=..., eps=..., grad_every=...
)
```

`glia60.policies.POLICIES60` 恰有 20 个键：`R41`–`R60`。实际 10ep 运行目录的 `_queue/10ep_R42_s0.json` 写入了：

```json
{"GLIA_EVAL_PRIMARY":"official","GLIA_FSCCL60_ARM":"R42",
 "GLIA_FSCCL60_SEED":"0","GLIA_FSCCL60_LOG":".../glia60_s0.jsonl"}
```

对应 `glia60_s0.jsonl` 第一行是 `{"event":"start","arm":"R42",...}`，后续动作日志也带 `arm=R42`。因此：

- **主实验确实实例化了 glia60 控制器，并非“设置了 FSCCL-61、实际调用 glia20”。**
- `bicyc_lebt_apg.py` 里另有一条 `GLIA_FSCCL_ARM -> glia20` 的旧路径；当只设置 `GLIA_FSCCL60_ARM` 时它不会触发。但两条路径并存是 FSCCL-61 必须消除的歧义。
- 真正的缺口不是“完全没接线”，而是**没有运行时类名/模块/SHA 断言，也没有机制独立触发器计数**；仅凭 `event:start` 无法证明具体 policy 类被实例化。

### 1.2 关键文件 SHA256

| 文件 | SHA256 |
|---|---|
| `src/approach/bicyc_lebt_apg.py` | `3c0cde92cb9e4481af0013d6478cacf64ebc6ebb8c27145c891b8138bf766e38` |
| `src/approach/bicyc_apg.py` | `1119a49c0e121b2f51810078bedcd4a45bcf41355eb0a1daf02c2507551e38e3` |
| `src/approach/glia60/controller.py` | `126cd27ad3f36bea0a7622d06e369f775f2b689f017d9320021ee28bf883b104` |
| `src/approach/glia60/policies.py` | `229f245cd5f7b62b171971f746496f9369e3514ad9eecae605fccf8f3d6bcac1` |
| `src/approach/glia40/controller.py` | `c779d4bfd8ec4f045ea2cc9beb748db3bab6106e56b0ccc031d5c750e95f0c2e` |
| `src/approach/glia40/policies.py` | `a89192965ae2837f51eec0f4fd10b1de4567e9e38eeaa7fbc1b6fba634cb519f` |
| `src/approach/glia40/state.py` | `089017687dd865536a3fb6fe2e48832d0bcc2a002cb32b282bbe7bdf47964366` |
| `src/approach/ar_policy.py` | `bb40390469114dd51c87aa96633b600a47a87d89ce75f2ad8d6b2374d3f19140` |
| `src/approach/ar_policy_overrides.json` | `01347c451a272c9aae3e57b4cb2b7c9a4a63fc9f97ccc10a2fe3e6a3092b9f3e` |
| `runners/run_t05_autoresearch.py` | `47610e0c6f9f86c7eb9d178d82f153d10686b2e89a17da074a780b62e40716f3` |
| `runs_fsccl60/pipeline/pipeline_fsccl60.py` | `65bcc915e216e0bbb167f0ba68b4caa196d82ec27610fd043ad64bf134591b54` |

## 2. 有效配置与配置优先级

`run_t05_autoresearch.py` 的启动顺序是：

1. 删除进程内全部 `GLIA_*`；
2. 写入 `BASE_ENV`（旧 H6：task scales 0.339/1.0339、APG 0.25/0.75）；
3. 应用 `--env-json`；
4. 进入 `bicyc_lebt_apg.Appr.__init__` 后调用 `apply_policy()`；
5. `apply_policy()` 读取 `ar_policy_overrides.json`，把 H6_eff 配置写入环境；
6. `LEBTAppr`/`APGAppr` 随后读取环境。

当前有效 H6 配置（`apply_policy()` 后）：

```json
{
  "lebt_lambda_task_scales": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0",
  "lebt_start_task": "5",
  "apg_start_task": "6",
  "apg_blend": "0.1",
  "apg_old_proj": "0.5",
  "apg_old_mix": "0.75",
  "tctc_geom": "0.0"
}
```

配置哈希：`e767c63c2fbd08f745c42d393d2bef2a426370eddeb08554e91f09b755dea94e`

问题：

- **`apply_policy()` 无条件覆盖环境**。如果 FSCCL-61 候选通过 `--env-json` 声明自己的机制参数，而参数名与 `_ENV` 重叠，会被 `apply_policy()` 悄悄覆盖。任务书要求的优先级（冻结 H6 → 候选声明 → 默认）当前没有实现。
- `BASE_ENV` 和 `apply_policy()` 同时写同一批环境变量，实际生效值依赖调用顺序；没有 `requested_config.json` / `effective_config.json` / `config_hash.json`。
- `_meta/*.json` 只记录 argv，不记录进程最终环境，因此不能从归档反推有效配置。

## 3. 动作中心与 H6_eff 底座

- `src/approach/glia40/state.py:20`：`CENTER = [0.6864, 0.25, 1.0]`。
- `DoseBalancer` 默认以 `CENTER` 为中心，`Glia40Controller.last_action` 也以 `CENTER` 初始化。
- `glia60` 的 20 个 policy 继承 `BasePolicy40`，并使用 `CENTER` 作为中性动作。
- H6_eff 的真实底座是 `[1.0, 0.10, 1.0]`；动态臂通过 `bicyc_lebt.py` 的 `lam_bi *= distill_mult` 和 `bicyc_lebt_apg.py` 的 `blend = action["apg_blend"]` 直接覆盖底座。

因此，FSCCL-60 的候选在机制开始前就把 `lambda_bi` 从 2.95 乘到约 2.02、APG blend 从 0.10 提到 0.25。fixed-base 控制已经证明 R42 的 10ep 结果在固定回 `[1.0,0.10,1.0]` 后与 H6 逐字节相同（md5 `0755e472bdec5700c3412e2d35efad86`）。这不是机制证据，而是动作中心偏移。

FSCCL-61 必须：

- 定义 `BASE_ACTION = {"distill_mult":1.0,"apg_blend":0.10,"lr_mult":1.0}`；
- `DoseBalancer(center=BASE_ACTION)`，`last_action` 从 `BASE_ACTION` 初始化；
- 所有 policy 输出相对 `BASE_ACTION` 的增量；
- 单元测试断言 `neutral_action == BASE_ACTION`；
- 零干预时与 H6 bit-identical。

## 4. 选择器与基线

`pipeline_fsccl60.py` 存在明确的 relaxed fallback：

- 10ep：`keep = [x[1] for x in rows if x[2]][:6]`；若为空，取 `std>=0.002 and corr>=0.005` 的前 2 个，并写 `reasons["relaxed"]=True`。
- 30ep：`keep = [x[1] for x in rows if x[2]][:4]`；若为空，取 `worst>=-0.30` 的前 2 个，并写 `reasons["relaxed"]=True`。

这违反“Keep=0 合法、严禁 fallback”。

30ep 基线也混用了错误的对照：

- `pipeline_fsccl60.py` 的 `base30` 读取 `runs_fsccl40/30ep/summary.json`，那是原始 H6 基线（约 35.11），不是 H6_eff 的 34.50。
- 正确的 H6_eff 对照在 `runs_fsccl60/pipeline/30ep_h6_control/h6_eff_summary.json`。
- 运行中的旧进程还把 `base30` 的 fraction（0.345）当成 percent（34.9），导致 `worst_gap` 变成 +21～+22，候选全部 `pass=False`，随后 fallback 选了 R44/R42。源文件已有 `100.0` 修复，但运行进程没有热加载。

当前 `30ep_selection.json` 仍保留旧 fallback 的 `keep=['R44','R42']` 和 fraction 形式的 `baseline`；这只是历史归档，不应作为 FSCCL-61 的依据。

## 5. 缺失的运行时断言与计数器

当前 `Glia40Controller` 只有：

- `n_act`；
- `n_observe`；
- `close` 日志中的 `n_act/n_observe`。

没有：

- `act_count` / `observe_count` / `intervention_count` 的标准字段；
- 每个机制核心钩子的独立计数；
- `requested_arm == instantiated_arm` 断言；
- `runtime_module == expected_module` 断言；
- `runtime_commit == expected_commit` 断言；
- `all_effective_config == expected_config` 断言；
- `runtime_identity.json` / `effective_config.json` / `config_hash.json`；
- 机制未触发时的 fail-fast。

`glia60` 的 `event:start` 只写 `arm`、`state_dim`、`needs_grad`、`weighted_distill`，不写 controller 类、policy 类、模块路径、源码 SHA。仅凭日志无法独立证明实际加载了哪个类。

## 6. 归档与仓库边界

- GitHub `main` 的 `fsccl60/code` 快照缺少 `src/approach/glia60/` 和 `src/approach/bicyc_apg.py`，因此从该快照无法复核 R41–R60 的完整接线。这是**快照不完整**，不是运行时代码缺失。
- 服务器实际工作树是 detached HEAD `cfe2593`；GitHub 上没有对应的 `fsccl60` 分支/tag。需要把 `cfe2593` 作为可寻址的 branch/tag 推送，或在新仓库中保存完整代码树。
- `run_stage()` 在启动前对已存在的 `run_dir` 执行 `shutil.rmtree`。FSCCL-61 必须改为不可变 run ID，禁止覆盖历史 run。

## 7. 审计裁决

**FSCCL-60 的实际运行代码路径是真实的：R41–R60 通过 `bicyc_apg.Appr` 的 `GLIA_FSCCL60_ARM` 分支实例化了 `Glia60Controller`。**
但 FSCCL-60 仍然不能作为 20 种机制的有效比较，因为：

1. 动作中心是旧 H6，不是 H6_eff；
2. 选择器有 relaxed fallback；
3. 30ep 基线取错；
4. 没有运行时身份、机制触发计数和配置哈希；
5. 归档快照不完整。

因此 FSCCL-61 在启动任何机制训练前必须完成：

- [ ] 完整运行树与 `cfe2593` 的 branch/tag 固化；
- [ ] `BASE_ACTION` 与 `DoseBalancer` 重标定；
- [ ] `apply_policy()` 配置优先级修复与 `config_hash`；
- [ ] `Glia61Controller` 运行时身份断言；
- [ ] `act_count/observe_count/intervention_count` 与机制钩子计数；
- [ ] fail-closed 选择器（无 fallback）及单元测试；
- [ ] 30ep 使用 `h6_eff_summary.json` 的同协议基线；
- [ ] 10ep 对照：H6_eff、Fixed-base、State-shuffled；
- [ ] 不可变 run ID 与完整环境记录。

在这些项全部通过前，不启动 R61-M01–M20 的 10ep 训练。
