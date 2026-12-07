# FSCCL-61 Stage 2A — Brain 独立终审与 10ep 执行授权

日期：2026-12-07
状态：**Stage 2A PASS；仅授权新的 10ep 并行筛选**

## 1. 终审对象

- 仓库：`HUX3273/glial-bicyc`
- 分支：`fsccl61`
- 本文提交时的 branch HEAD 是本次授权唯一代码版本；Executor 必须 checkout 当前 branch HEAD，并把其精确 SHA 传给 launcher。
- 旧 R41–R60 → M01–M20 映射与旧 80-run 队列永久无效，不得复用。

## 2. Brain 独立核查结论

1. M01–M20 已分别有独立 learner、memory、online update、retrieval/action path；M01–M06 在 `mechanisms.py`，M07–M20 在 `mechanism_advanced.py`。
2. `build_policy61` 对 M01–M20 只调用权威独立 builder；未知 M99、非规范 arm 名称 fail-closed；M*-SHUF 仍必须使用真实 candidate action log。
3. 20 个 JSON config 已移除 R41–R60 `SOURCE_RULE`、旧 layer-action 标记和状态门控标记。config parser 只接受四个冻结键，拒绝缺失配置、未知键和 arm/机制 ID 不匹配。
4. Transition61 v3 保存完整 7D applied action、5D training proxy、32D state、per-layer sampled update summaries、per-class batch aggregates，以及可选同坐标的 J_f、total-loss feature gradient、KD feature gradient。
5. runtime identity manifest 覆盖独立机制模块、H6 action integration、LEBT路径和selector/transition audit代码；CPU no-training controller smoke 已逐一构造并调用 M01–M20。
6. M10/M11 的 feature-space proxy Jacobian 限定、M12 的 layer-conditioned global proxy 限定已单独记录；没有把它们冒称为完整参数空间 Jacobian或 per-layer held-out accuracy。
7. 机制不读取 task ID、task index、epoch、测试标签、旧样本或未来信息；任务边界不清空机制长期记忆。
8. `FROZEN_H6_EFF` 与 `selector61.py` 相对 Stage 1F基准未改变；H6_eff、10/30/200ep阈值均未修改。
9. Stage 2 launcher/worker 必须有明确授权、精确 commit、clean checkout、新的 `stage2_10ep_authoritative_*` run root；旧目录不能启动。
10. 对于真实执行 hooks 但合理输出中性动作的机制，允许形成 no-gain 结果；selector 仍要求相对 fixed-base 有真实行为差异，不会把 no-op 提升为 Keep。

## 3. 自动化验证

- GitHub Actions workflow：`fsccl61-cpu.yml`
- 最近一次覆盖全部代码与 launcher 的成功运行：Run #169，commit `be3b0ee9b23cc2aeec3fc07040df59c2d781b2e5`
- 结果：**60 passed, 14 subtests passed**；Python compileall 和 `bash -n launch.sh worker.sh` 均通过。
- 全部 20 个 builder、20 个 controller identity/action smoke、Transition61 v3、M07 propensity、M10–M12导数/分层路径、配置与launcher fail-closed均有CPU测试。
- 未运行 GPU 训练；CPU 测试不构成性能证据。

## 4. 唯一授权范围

**授权：10ep only**

- Candidate：M01–M20 × seed 0/1。
- Control：每个 candidate 对应 dose-matched state-shuffled × seed 0/1。
- 总计最多 80 个 run；GPU 1–7 并行，GPU 0 不使用。
- 每个 candidate 与 SHUF 必须使用同一机制 config、同一 seed、同一 H6_eff 中性点；SHUF source 必须是该 candidate 的真实 `actions.jsonl`。
- 使用原有 10ep 阈值和 selector；Keep=0 是合法结果。禁止 fallback、Top-K、人工挑选、调阈值或事后改配置。
- 新 run root 示例：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_20261207`。必须不存在，禁止使用旧 `stage2_10ep` 目录。
- H6_eff baseline：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json`。

Executor 只负责 checkout 本文对应的当前 `fsccl61` HEAD、配置机器路径、启动 launcher、监控运行、保留完整日志并报告结果。不得重新定义或映射机制，不得修改机制算法/筛选阈值；若遇到真实 bug，先停相关 run、保留现场并提交最小修复供 Brain 复核。

## 5. Launcher 环境变量

Executor 在 clean checkout 中显式设置：

```bash
export FSCCL61_STAGE2_AUTHORIZED=1
export FSCCL61_STAGE2_COMMIT="<copy the exact SHA from Brain's release message; do not derive it dynamically>"
export FSCCL61_STAGE2_REPO="/path/to/clean/glial-bicyc"
export FSCCL61_STAGE2_RUN_ROOT="/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_20261207"
export FSCCL61_STAGE2_BASELINE="/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json"
export FSCCL61_STAGE2_PYTHON="/home/hxz/miniconda3/envs/jittor_env/bin/python"
bash "$FSCCL61_STAGE2_REPO/fsccl61/stage2/launch.sh"
```

不要把 commit SHA 写成 `$(git rev-parse HEAD)`；必须逐字复制 Brain 在最终授权消息中给出的审核 SHA。Launcher 会自行核对 HEAD、clean worktree、baseline 和新 run root；任何不匹配都会退出。

## 6. 未授权事项

- 不授权 30ep；必须等 10ep 完整结果由 Brain 独立复核后再决定。
- 不授权 200ep；必须通过 30ep Keep 门后另行审核。
- 不允许更改 H6_eff、官方 baseline、selector 阈值或20项权威定义。
