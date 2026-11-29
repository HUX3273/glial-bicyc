import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

out = os.path.join("research", "LEBT_APG_SEARCH", "plots")
os.makedirs(out, exist_ok=True)

c0 = [44.4, 24.9, 37.8, 32.8, 50.5, 34.2, 48.3, 40.3, 46.0, 42.8]
c1 = [37.1, 19.1, 33.0, 34.6, 50.6, 36.1, 51.1, 44.7, 53.4, 54.1]
c3 = [45.0, 14.4, 31.3, 27.6, 46.6, 32.6, 44.1, 40.9, 47.5, 43.0]
s05 = [38.7, 19.4, 33.8, 33.2, 50.0, 36.0, 50.4, 45.5, 51.8, 51.5]
x = np.arange(10)

fig, ax = plt.subplots(figsize=(8.4, 4.4))
for y, lab, style in [
    (c0, "Official BiCyC C0", dict(color="#222222", lw=2.2, marker="o")),
    (c1, "LEBT C1", dict(color="#1f77b4", lw=1.8, marker="s", ls="--")),
    (c3, "LEBT+APG full C3b1", dict(color="#d62728", lw=1.8, marker="^", ls=":")),
    (s05, "LEBT+APG blend0.25 S05", dict(color="#2ca02c", lw=2.4, marker="D")),
]:
    ax.plot(x, y, label=lab, markersize=5, **style)
ax.set_xticks(x)
ax.set_xlabel("Task index")
ax.set_ylabel("Final accuracy (%)")
ax.set_title("CIFAR-100 10x10, 30 epochs/task (seed 1993)")
ax.grid(alpha=0.25)
ax.legend(fontsize=8, loc="lower left")
fig.tight_layout()
fig.savefig(os.path.join(out, "r1s4_per_task_final.png"), dpi=180)

fig, ax = plt.subplots(figsize=(5.6, 3.9))
labels = ["A_inc", "A_last", "Forgetting"]
c0v = [52.760, 39.570, 15.255]
s05v = [54.724, 41.030, 20.122]
xx = np.arange(3)
ax.bar(xx - 0.18, c0v, 0.36, label="Official BiCyC C0", color="#555555")
ax.bar(xx + 0.18, s05v, 0.36, label="S05 blend0.25", color="#2ca02c")
for i, (a, b) in enumerate(zip(c0v, s05v)):
    ax.text(i - 0.18, a + 0.6, f"{a:.1f}", ha="center", fontsize=8)
    ax.text(i + 0.18, b + 0.6, f"{b:.1f}", ha="center", fontsize=8)
ax.set_xticks(xx); ax.set_xticklabels(labels)
ax.set_ylabel("Percent")
ax.set_title("S05 vs official BiCyC (10-task, 30ep, seed 1993)")
ax.legend(fontsize=8)
ax.grid(axis="y", alpha=0.25)
fig.tight_layout()
fig.savefig(os.path.join(out, "r1s4_s05_summary.png"), dpi=180)
print(out)
