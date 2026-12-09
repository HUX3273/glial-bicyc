#!/usr/bin/env python3
"""Unattended FSCCL-60 stage controller.

Order:
  1. wait for the 15 Gate-0 200ep runs;
  2. Gate-0 paired summary;
  3. 10ep x 2 seeds for R41-R60 + H6/R00S controls;
  4. select at most 6 -> 30ep x 3 seeds;
  5. select at most 4 -> 200ep x 3 seeds;
  6. write stage summaries and final plot.

It never adds a mechanism that is not in the R41-R60 registry and never
changes the H6 training budget.  A failed run is retried once; a failed
Gate-0 baseline stops the pipeline rather than producing an incomparable
result.
"""
from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

ROOT = Path("/data/hxz/official_repro/BiCyc_official30_v1")
REPO = ROOT / "autoresearch" / "fsccl60_dev"
RUNNER = REPO / "runners" / "run_t05_autoresearch.py"
PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
DATA = str(ROOT / "data" / "cifar100")
LD = "/home/hxz/miniconda3/envs/jittor_env/lib"
GATE0 = ROOT / "runs_fsccl60" / "gate0"
OUT = ROOT / "runs_fsccl60" / "pipeline"
GPUS = [1, 2, 3, 4, 5, 6]
ARMS = [f"R{i}" for i in range(41, 61)]
T = 10


def jwrite(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def jread(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def log(msg: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(OUT / "pipeline.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def acc_file(run_dir: Path):
    fs = sorted(glob.glob(str(run_dir / "**" / "results" / "acc_tag-*.txt"), recursive=True))
    return Path(fs[0]) if fs else None


def metrics(run_dir: Path):
    f = acc_file(run_dir)
    if f is None:
        return None
    M = np.loadtxt(f)
    if M.ndim == 1:
        M = M.reshape(1, -1)
    if M.shape[0] < T or M.shape[1] < T:
        return None
    final = M[T - 1, :T].astype(float) * 100.0
    diag = np.diag(M)[:T].astype(float) * 100.0
    forget = diag - final
    return {
        "acc_tag": str(f),
        "final": final.tolist(),
        "diag": diag.tolist(),
        "forget_task": forget.tolist(),
        "A_inc": float(diag.mean()),
        "A_last": float(final.mean()),
        "Forget": float(forget.mean()),
    }


def action_stats(run_dir: Path, arm: str):
    fs = sorted(glob.glob(str(run_dir / "**" / "diag" / "glia*.jsonl"), recursive=True))
    fs += sorted(glob.glob(str(run_dir / "**" / "glia60_*.jsonl"), recursive=True))
    fs = sorted(set(fs))
    acts, states = [], []
    for f in fs:
        try:
            for line in open(f, encoding="utf-8"):
                rec = json.loads(line)
                if rec.get("event") != "step":
                    continue
                a = rec.get("action", {})
                acts.append([a.get("distill_mult", 0.0), a.get("apg_blend", 0.0), a.get("lr_mult", 0.0)])
                s = rec.get("state", {})
                states.append([s.get("old_margin", 0.0), s.get("acc", 0.0), s.get("grad_conflict_cos", 0.0)])
        except Exception:
            continue
    if len(acts) < 8:
        return {"n": len(acts), "std": [0.0, 0.0, 0.0], "corr": 0.0}
    A = np.asarray(acts, dtype=np.float64)
    S = np.asarray(states, dtype=np.float64)
    corr = 0.0
    try:
        for j in range(3):
            for k in range(3):
                if A[:, j].std() > 1e-9 and S[:, k].std() > 1e-9:
                    corr = max(corr, abs(float(np.corrcoef(A[:, j], S[:, k])[0, 1])))
    except Exception:
        corr = 0.0
    return {"n": len(acts), "std": A.std(0).tolist(), "corr": corr}


def collect_stage(stage_dir: Path, arms, seeds):
    out = {"stage_dir": str(stage_dir), "arms": {}}
    for arm in arms:
        rec = {"seeds": {}, "mean": None, "action": None}
        per = []
        for s in seeds:
            m = metrics(stage_dir / arm / f"s{s}")
            if m is None:
                continue
            m["action"] = action_stats(stage_dir / arm / f"s{s}", arm)
            rec["seeds"][str(s)] = m
            per.append(m)
        if per:
            rec["mean_final"] = np.mean([x["final"] for x in per], axis=0).tolist()
            rec["mean_diag"] = np.mean([x["diag"] for x in per], axis=0).tolist()
            rec["mean_forget"] = np.mean([x["forget_task"] for x in per], axis=0).tolist()
            rec["A_inc"] = float(np.mean([x["A_inc"] for x in per]))
            rec["A_last"] = float(np.mean([x["A_last"] for x in per]))
            rec["Forget"] = float(np.mean([x["Forget"] for x in per]))
            rec["action"] = {
                "std_mean": float(np.mean([np.mean(x["action"]["std"]) for x in per])),
                "corr_mean": float(np.mean([x["action"]["corr"] for x in per])),
                "n": int(sum(x["action"]["n"] for x in per)),
            }
        out["arms"][arm] = rec
    return out


def run_stage(name: str, tasks, nepochs: int, seeds, max_par: int = 6):
    stage = OUT / name
    stage.mkdir(parents=True, exist_ok=True)
    qdir = stage / "_queue"
    qdir.mkdir(exist_ok=True)
    status_path = stage / "queue_status.json"
    status = {"started": time.time(), "done": [], "failed": [], "running": {}, "attempts": {}}
    running = {}
    free = list(GPUS)
    tasks = list(tasks)
    attempts = {}

    def write():
        status["running"] = {
            str(pid): {"arm": v["arm"], "seed": v["seed"], "gpu": v["gpu"],
                       "start": v["start"], "run_dir": v["run_dir"]}
            for pid, v in running.items()
        }
        jwrite(status_path, status)

    def launch(arm: str, seed: int, gpu: int):
        run_dir = stage / arm / f"s{seed}"
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "diag").mkdir(parents=True, exist_ok=True)
        env = {"GLIA_EVAL_PRIMARY": "official"}
        if arm in ARMS:
            env["GLIA_FSCCL60_ARM"] = arm
            env["GLIA_FSCCL60_SEED"] = str(seed)
            env["GLIA_FSCCL60_LOG"] = str(run_dir / "diag" / f"glia60_s{seed}.jsonl")
            approach = "bicyc_lebt_apg"
        elif arm == "R00S":
            env["GLIA_FSCCL40_ARM"] = "R00S"
            env["GLIA_FSCCL40_SEED"] = str(seed)
            env["GLIA_FSCCL40_LOG"] = str(run_dir / "diag" / f"glia40_s{seed}.jsonl")
            approach = "bicyc_lebt_apg"
        else:  # H6 control
            approach = "bicyc_lebt_apg"
        env_path = qdir / f"{name}_{arm}_s{seed}.json"
        jwrite(env_path, env)
        tag = f"fsccl60_{name}_{arm}_s{seed}"
        cmd = [
            PYTHON, str(RUNNER), "--seed", str(seed), "--gpu", str(gpu),
            "--nepochs", str(nepochs), "--data-root", DATA, "--repo", str(REPO),
            "--results-path", str(run_dir), "--tag", tag,
            "--env-json", str(env_path), "--approach", approach,
            "--lamb", "1.0", "--lambda-bi", "2.95",
        ]
        logf = open(qdir / f"{arm}_s{seed}.launch.log", "ab")
        ce = os.environ.copy()
        ce["LD_LIBRARY_PATH"] = LD
        p = subprocess.Popen(cmd, cwd=str(REPO), env=ce, stdout=logf, stderr=subprocess.STDOUT)
        running[p.pid] = {"arm": arm, "seed": seed, "gpu": gpu, "proc": p,
                          "log": logf, "start": time.time(), "run_dir": str(run_dir)}
        attempts[(arm, seed)] = attempts.get((arm, seed), 0) + 1
        log(f"{name}: launch {arm} s{seed} gpu{gpu} pid={p.pid}")

    while tasks or running:
        while tasks and free and len(running) < max_par:
            arm, seed = tasks.pop(0)
            launch(arm, seed, free.pop(0))
        write()
        time.sleep(30)
        for pid, info in list(running.items()):
            rc = info["proc"].poll()
            if rc is None:
                continue
            info["log"].close()
            free.append(info["gpu"])
            el = time.time() - info["start"]
            rec = {"arm": info["arm"], "seed": info["seed"], "gpu": info["gpu"],
                   "returncode": rc, "elapsed_s": round(el, 1), "run_dir": info["run_dir"]}
            key = (info["arm"], info["seed"])
            if rc == 0:
                status["done"].append(rec)
                log(f"{name}: done {info['arm']} s{info['seed']} {el/60:.1f}min")
            else:
                status["failed"].append(rec)
                log(f"{name}: FAIL {info['arm']} s{info['seed']} rc={rc}")
                if attempts.get(key, 0) < 2:
                    tasks.append(key)
            del running[pid]
            write()
    status["finished"] = time.time()
    jwrite(status_path, status)
    log(f"{name}: queue finished done={len(status['done'])} failed={len(status['failed'])}")
    return status


def select_10ep(summary):
    h6 = summary["arms"].get("H6", {})
    r00s = summary["arms"].get("R00S", {})
    if not h6 or not h6.get("A_last"):
        return [], {"reason": "missing H6 10ep baseline"}
    rows, reasons = [], {}
    for arm in ARMS:
        r = summary["arms"].get(arm, {})
        if not r or r.get("A_last") is None:
            reasons[arm] = "missing"
            continue
        std = float(r.get("action", {}).get("std_mean", 0.0))
        corr = float(r.get("action", {}).get("corr_mean", 0.0))
        seeds = r.get("seeds", {})
        deltas = []
        for s in ("0", "1"):
            if s in seeds and s in h6.get("seeds", {}):
                deltas.append(np.mean(np.array(seeds[s]["final"]) - np.array(h6["seeds"][s]["final"])))
        direction = (len(deltas) == 2 and (min(deltas) > -0.15) and max(deltas) > 0.0)
        cond = (
            r["A_inc"] >= h6["A_inc"] - 0.20
            and r["Forget"] <= h6["Forget"] + 0.30
            and (r["A_last"] >= h6["A_last"] - 0.10 or min(r["mean_final"]) > min(h6["mean_final"]) + 0.05)
            and std >= 0.003
            and corr >= 0.01
            and direction
        )
        score = r["A_last"] + 0.4 * r["A_inc"] - 0.3 * r["Forget"] + 0.2 * min(r["mean_final"])
        rows.append((score, arm, cond, r, std, corr, deltas))
    rows.sort(reverse=True)
    keep = [x[1] for x in rows if x[2]][:6]
    if not keep:
        # Do not fabricate a pass: take the best two only if they are close and
        # genuinely dynamic, and mark them as relaxed.
        keep = [x[1] for x in rows if x[4] >= 0.002 and x[5] >= 0.005][:2]
        reasons["relaxed"] = True
    for score, arm, cond, r, std, corr, deltas in rows:
        reasons[arm] = {
            "score": round(float(score), 4), "pass": bool(cond),
            "A_inc": round(r["A_inc"], 3), "A_last": round(r["A_last"], 3),
            "Forget": round(r["Forget"], 3), "action_std": round(std, 5),
            "state_action_corr": round(corr, 4), "seed_deltas": [round(float(x), 3) for x in deltas],
        }
    return keep, reasons


def select_30ep(summary, base):
    rows, reasons = [], {}
    for arm, r in summary["arms"].items():
        if arm not in ARMS or not r.get("A_last"):
            continue
        deltas = []
        bseeds = base.get("seeds", {})
        for s in ("0", "1", "2"):
            if s in r.get("seeds", {}) and s in bseeds:
                deltas.append(np.mean(np.array(r["seeds"][s]["final"]) - np.array(bseeds[s]["final"])))
        worst = float(np.min(np.array(r["mean_final"]) - np.array(base["mean_final"])))
        cond = (
            r["A_inc"] >= base["A_inc"] - 0.20
            and r["A_last"] >= base["A_last"] - 0.15
            and r["Forget"] <= base["Forget"] + 0.20
            and worst >= -0.15
            and (not deltas or np.mean(deltas) > -0.10)
        )
        score = r["A_last"] + 0.3 * r["A_inc"] - 0.3 * r["Forget"] + 0.3 * worst
        rows.append((score, arm, cond, r, worst, deltas))
        reasons[arm] = {"score": round(float(score), 4), "pass": bool(cond),
                        "A_inc": round(r["A_inc"], 3), "A_last": round(r["A_last"], 3),
                        "Forget": round(r["Forget"], 3), "worst_gap_vs_H6": round(worst, 3),
                        "seed_deltas": [round(float(x), 3) for x in deltas]}
    rows.sort(reverse=True)
    keep = [x[1] for x in rows if x[2]][:4]
    if not keep:
        keep = [x[1] for x in rows if x[4] >= -0.30][:2]
        reasons["relaxed"] = True
    return keep, reasons


def gate0_report():
    st = jread(GATE0 / "queue_status.json")
    done_recs = st.get("done", [])
    done_dirs = {r.get("run_dir") for r in done_recs}
    final_failed = [r for r in st.get("failed", []) if r.get("run_dir") not in done_dirs]
    done = len(done_dirs)
    failed = len(final_failed)
    if failed:
        jwrite(OUT / "GATE0_STOP.json", {"done": done, "failed": failed,
                                         "failed_records": final_failed})
        log(f"Gate0 has {failed} final failures; stopping before 10ep")
        return False
    if done < 15:
        return False
    subprocess.run([PYTHON, str(GATE0 / "collect_gate0.py")], cwd=str(GATE0), check=False)
    summary = jread(GATE0 / "summary_gate0.json")
    lines = ["# FSCCL-60 Gate 0 结果", "",
             "| 组 | seeds | A_inc | A_last | Forget | 任务>B0 | 最差任务 gap |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for v, r in summary.get("variants", {}).items():
        lines.append(f"| {v} | {len(r.get('seeds',[]))} | {r['A_inc']:.2f} | {r['A_last']:.2f} | "
                     f"{r['Forget']:.2f} | {r.get('tasks_above_B0_mean','-')} | {r.get('worst_gap_vs_B0',0):+.2f} |")
    lines += ["", "任务级最终值按 `acc_tag` 最后一行；配对 seed 对 B0。", ""]
    (OUT / "GATE0_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    log("Gate0 report written")
    return True


def write_final_report(s10, keep10, s30, keep30, s200, b0, acceptance, base30):
    b0f = np.array(b0["arms"]["B0"]["mean_final"])
    lines = ["# FSCCL-60 最终结果", "",
             "协议：CIFAR-100 BiCyc train-val，10 个任务；10ep/2 seeds -> 30ep/3 seeds -> 200ep/3 seeds。",
             "200ep 的任务级最终值取 `acc_tag` 最后一行；配对基线为 Gate 0 的 B0（官方 5/5 配置，seeds 0/1/2）。", "",
             "## 10ep 晋级", "",
             "| 机制 | A_inc | A_last | Forget | 动作 std | 状态-动作 corr | 晋级 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for a in sorted([x for x in s10["arms"] if x.startswith("R")]):
        r = s10["arms"][a]
        if not r.get("A_last"):
            continue
        lines.append(f"| {a} | {r['A_inc']:.2f} | {r['A_last']:.2f} | {r['Forget']:.2f} | "
                     f"{r['action']['std_mean']:.4f} | {r['action']['corr_mean']:.3f} | {'YES' if a in keep10 else 'no'} |")
    lines += ["", "## 30ep Keep", "",
              "| 机制 | A_inc | A_last | Forget | 最差任务 vs B0 | 进入 200ep |",
              "|---|---:|---:|---:|---:|---:|"]
    for a in keep30:
        r = s30["arms"][a]
        lines.append(f"| {a} | {r['A_inc']:.2f} | {r['A_last']:.2f} | {r['Forget']:.2f} | "
                     f"{min(np.array(r['mean_final'])-np.array(base30['mean_final'])):+.2f} | YES |")
    lines += ["", "## 200ep 验收（相对同 seed B0）", "",
              "| 机制 | 任务均值 > B0 | 每任务 2/3 seed > B0 | A_last | 结论 |",
              "|---|---:|---:|---:|---|"]
    for a, x in sorted(acceptance.items(), key=lambda kv: -kv[1]["mean_above_b0"]):
        r = s200["arms"][a]
        lines.append(f"| {a} | {x['mean_above_b0']}/10 | {'YES' if x['all_tasks_2of3'] else 'no'} | "
                     f"{r['A_last']:.2f} | {'PASS' if x['mean_above_b0']==10 and x['all_tasks_2of3'] else 'not pass'} |")
    lines += ["", "## 结论", "",
              "本轮结论以 200ep 配对 B0 为准；10ep/30ep 只用于筛选，不作为最终性能声明。",
              "若没有任何机制同时满足 10/10 任务均值与每任务 2/3 seed 门槛，则本轮不宣称超过 Official。", ""]
    (OUT / "FINAL_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            st = jread(GATE0 / "queue_status.json")
        except Exception:
            time.sleep(300)
            continue
        done_dirs = {r.get("run_dir") for r in st.get("done", [])}
        failed_dirs = {r.get("run_dir") for r in st.get("failed", []) if r.get("run_dir") not in done_dirs}
        n = len(done_dirs | failed_dirs)
        log(f"waiting Gate0: {n}/15 unique done+failed (done={len(done_dirs)}, failed={len(failed_dirs)})")
        if n >= 15:
            break
        time.sleep(300)
    if not gate0_report():
        return 1

    # 10ep: H6 and R00S controls + 20 mechanisms, two seeds.
    tasks = [("H6", s) for s in (0, 1)] + [("R00S", s) for s in (0, 1)]
    tasks += [(a, s) for s in (0, 1) for a in ARMS]
    run_stage("10ep", tasks, 10, (0, 1))
    s10 = collect_stage(OUT / "10ep", ["H6", "R00S"] + ARMS, (0, 1))
    jwrite(OUT / "10ep_summary.json", s10)
    keep10, why10 = select_10ep(s10)
    jwrite(OUT / "10ep_selection.json", {"keep": keep10, "reasons": why10})
    log(f"10ep keep: {keep10}")
    if not keep10:
        (OUT / "PIPELINE_STOP.md").write_text("10ep: no dynamic candidate passed.\n", encoding="utf-8")
        return 0

    # 30ep: up to six mechanisms, three seeds.
    tasks = [(a, s) for s in (0, 1, 2) for a in keep10]
    run_stage("30ep", tasks, 30, (0, 1, 2))
    s30 = collect_stage(OUT / "30ep", keep10, (0, 1, 2))
    b30 = jread(ROOT / "runs_fsccl40" / "30ep" / "summary.json")
    base30 = {
        # FSCCL-40 summary stores fractions, while this pipeline stores percent.
        "A_inc": 100.0 * float(b30["h6_mean_A_inc"]),
        "A_last": 100.0 * float(b30["h6_mean_A_last"]),
        "Forget": 100.0 * float(b30["h6_mean_Forget"]),
        "mean_final": [100.0 * float(x) for x in b30["h6_mean_final"]],
        "seeds": {},
    }
    # 30ep H6 seed matrices from the existing baseline for paired seed gaps.
    try:
        h6dir = ROOT / "runs_fsccl40" / "30ep" / "H6"
        for s in (0, 1, 2):
            m = metrics(h6dir / f"s{s}")
            if m:
                base30["seeds"][str(s)] = m
    except Exception:
        pass
    jwrite(OUT / "30ep_summary.json", s30)
    keep30, why30 = select_30ep(s30, base30)
    jwrite(OUT / "30ep_selection.json", {"keep": keep30, "reasons": why30, "baseline": base30})
    log(f"30ep keep: {keep30}")
    if not keep30:
        (OUT / "PIPELINE_STOP.md").write_text("30ep: no candidate met Keep.\n", encoding="utf-8")
        return 0

    # 200ep: up to four mechanisms, three seeds.
    tasks = [(a, s) for s in (0, 1, 2) for a in keep30]
    run_stage("200ep", tasks, 200, (0, 1, 2))
    s200 = collect_stage(OUT / "200ep", keep30, (0, 1, 2))
    jwrite(OUT / "200ep_summary.json", s200)
    b0 = collect_stage(GATE0, ["B0"], (0, 1, 2))
    jwrite(OUT / "gate0_b0_reference.json", b0)
    b0f = np.array(b0["arms"]["B0"]["mean_final"])
    acceptance = {}
    for arm, r in s200["arms"].items():
        if not r.get("seeds"):
            continue
        seed_pass = []
        for t in range(T):
            n = 0
            for sk, rec in r["seeds"].items():
                if sk in b0["arms"]["B0"]["seeds"]:
                    n += int(rec["final"][t] > b0["arms"]["B0"]["seeds"][sk]["final"][t])
            seed_pass.append(n)
        mean_final = np.array(r["mean_final"])
        acceptance[arm] = {
            "mean_above_b0": int((mean_final > b0f).sum()),
            "seed_pass_vs_b0": seed_pass,
            "all_tasks_2of3": bool(all(x >= 2 for x in seed_pass)),
            "mean_gap_vs_b0": (mean_final - b0f).round(3).tolist(),
        }
    jwrite(OUT / "pipeline_summary.json", {
        "gate0": jread(GATE0 / "summary_gate0.json"),
        "10ep": s10, "10ep_keep": keep10,
        "30ep": s30, "30ep_keep": keep30, "30ep_baseline": base30,
        "200ep": s200, "b0": b0, "200ep_acceptance": acceptance,
    })
    write_final_report(s10, keep10, s30, keep30, s200, b0, acceptance, base30)
    log("all stages finished; plotting")
    subprocess.run([PYTHON, str(OUT / "plot_fsccl60.py")], cwd=str(OUT), check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

