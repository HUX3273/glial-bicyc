# Checkpoint 审计：官方 `--save-models` 存的是"孤儿网络"

日期：2026-11-26。触发：Brain 要求 200ep 阶段"保存每个 task 的 checkpoint，支持独立评估器复核"。

## 1. 结论

**官方 `--save-models` 在本代码库里存下的不是训练中的网络。**
`main_incremental.py:323` 保存的是 `net.state_dict()`，其中 `net` 是主流程构造的 `LLL_Net`；
而 `approach/bicyc.py:188` 在 `Appr.__init__` 里把 `self.model` **替换**成
`resnet18(num_features=self.S, is_224=use_224)`（自带 `heads` / `task_offset` 的完整模型）。
训练、评估、蒸馏全部走 `self.model`，主流程的 `net` 从此**再没跑过一次 forward**。

因此 `models/task{t}.ckpt` 是一个**未训练的 LLL_Net**。

## 2. 证据（两条独立）

1. **BN 统计量全零**：`task0.ckpt` 有 20 个带 `running_mean` 的 BN 层，
   **非零的 0 个**。任何跑过哪怕一个 batch 的网络都不可能如此。
1b. **头维度对不上**：checkpoint 的 `heads.0.weight` 是 `[10, 512]`，
   但 bicyc 实际训练的 `approach/models/resnet18.py` 有 `bottleneck = Conv2d(512, S=64, 1)`，
   特征维度是 **64**。也就是说 checkpoint 里的头根本接不到训练模型的输出上。
2. **独立复评 = 随机**：用 `scripts/reeval_checkpoint.py` 重建同结构 LLL_Net，
   `load_state_dict` 报 `missing=0 unexpected=0`（结构完全匹配），
   在 CIFAR-100 测试集上 task0 得 **10.10%**（10 类随机 = 10%），
   而同一次训练的 `raw_log` 记录 task0 = **94.00%**。

```
[ckpt] loaded .../models/task0.ckpt
[ckpt] missing=0 unexpected=0
  task 0: 10.1000  (n=1000)
A_last (independent) = 10.1000
```

原始输出：`evidence/ckpt_audit/reeval_task0.stdout`。

## 3. 影响

| 结论 | 状态 |
|---|---|
| 本轮 200ep 两个 run 的 `models/task*.ckpt` | **不可用于复核**（孤儿网络） |
| 历史 run（未开 `--save-models`） | 本来就没有 checkpoint |
| "双评估器审计"在本轮 | **仍不可执行**，但现在知道了结构性原因：不是忘了存，而是官方入口存错对象 |
| 主表数字 | **不受影响**：`raw_log` 来自 `appr.eval`（用的是 `self.model`），且与 stdout 双源一致（3e-6） |

## 4. 修复方案（下一版插件，v4）

在插件里覆写 `post_train_process(t, trn_loader)`，调用 `super()` 后：

```python
ckpt_dir = os.environ.get("GLIA_CKPT_DIR")
if ckpt_dir:
    torch.save({"model": self.model.state_dict(),
                "task": t,
                "controller": ctl.state_dict() if hasattr(ctl, "state_dict") else None},
               os.path.join(ckpt_dir, f"task{t}.pt"))
```

要点：

- 存 `self.model`（真正被训练的对象），不是主流程的 `net`；
- 同时存控制器状态（`P_A/P_D/M_A/M_D/U_old/U_new`），否则复评时路由无法重建；
- 路径由 `GLIA_CKPT_DIR` 指定，不设则完全不写盘（不影响现有行为）。

`scripts/reeval_checkpoint.py` 已经能在**正确**的 checkpoint 上工作
（结构、标签 `class_order` 映射、BN eval 模式均已验证）；
接上 v4 的 checkpoint 后即可做真正的双评估器对照。

## 5. 为什么没有当场改代码

200ep 的两个 run 于 13:03 启动，进程已把 v3 代码读入内存。此时改 `bicyc_lebt.py` 会让
"交付代码 == 跑数代码"不再成立（而这正是本包的硬约束）。因此：

- 本轮 200ep 结果按 v3 记录，checkpoint 标记为不可用；
- v4（含 `GLIA_CKPT_DIR` 钩子）在 200ep 结束后落地并单独登记 md5；
- 双评估器审计顺延到 v4 的首个 run。
