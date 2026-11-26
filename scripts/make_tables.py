"""Generate the deliverable CSV tables from raw_log (single source of truth)."""
import csv
import glob
import json
import os

OUT = "ASTRO_MEM_SPECTRAL_GLIAL_20261126/tables"
os.makedirs(OUT, exist_ok=True)
ASTRO = "/data/hxz/official_repro/BiCyc/results_astro"
CF = "/data/hxz/official_repro/BiCyc/results_cf_lbi1"
BASE30 = "/data/hxz/official_repro/BiCyc/results_30ep"
BL = "/data/hxz/official_repro/BiCyc/results_baselines"
D1 = "/data/hxz/official_repro/BiCyc/results_d1"


def tag(d):
    g = sorted(glob.glob(d + "/raw_log-*.txt"))
    if not g:
        return {}
    out = {}
    for line in open(g[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def m(d):
    if len(d) != 55:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(10)]
    f = []
    for u in range(9):
        seq = [d[(t, u)] for t in range(u, 10)]
        f.append(max(seq) - d[(9, u)])
    return sum(rows) / 10, rows[-1], sum(f) / len(f), d[(9, 9)], d[(9, 0)]


ROWS = [
    ("200ep", "ours (LEBT plugin)", ASTRO + "/cifar100_icarl_bicyc_lebt_p0_200_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_p0_200_s1994"),
    ("200ep", "official BiCyC lbi=1", CF + "/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1993",
     CF + "/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1994"),
    ("30ep", "ours (LEBT plugin)", ASTRO + "/cifar100_icarl_bicyc_lebt_p0_30_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_p0_30_s1994"),
    ("30ep", "official BiCyC lbi=1", BASE30 + "/cifar100_icarl_bicyc_official_30ep_lbi1_s1993",
     BASE30 + "/cifar100_icarl_bicyc_official_30ep_lbi1_s1994"),
    ("30ep", "A1 (eligibility-capture)", ASTRO + "/cifar100_icarl_bicyc_lebt_a1_30_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_a1_30_s1994"),
    ("30ep", "A1hi (lambda 0.9, pool 8)", ASTRO + "/cifar100_icarl_bicyc_lebt_a1hi_30_s1993", None),
    ("30ep", "A2 (infinite pool)", ASTRO + "/cifar100_icarl_bicyc_lebt_a2_30_s1993", None),
    ("30ep", "C1 (theta 0.5, NULL arm)", ASTRO + "/cifar100_icarl_bicyc_lebt_c1_30_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_c1_30_s1994"),
    ("30ep", "C1b (theta 0.2)", ASTRO + "/cifar100_icarl_bicyc_lebt_c1b_30_s1993", None),
    ("30ep", "EWC (native arch)", BL + "/cifar100_icarl_ewc_compat_bl_ewc_30_s1993", None),
    ("30ep", "LwF (native arch)", BL + "/cifar100_icarl_lwf_compat_bl_lwf_30_s1993", None),
    ("200ep", "A1 (eligibility-capture)", ASTRO + "/cifar100_icarl_bicyc_lebt_a1_200_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_a1_200_s1994"),
    ("200ep", "NULL (lambda 0, same path)", ASTRO + "/cifar100_icarl_bicyc_lebt_null_200_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_null_200_s1994"),
    ("200ep", "C1b (theta 0.2)", ASTRO + "/cifar100_icarl_bicyc_lebt_c1b_200_s1993",
     ASTRO + "/cifar100_icarl_bicyc_lebt_c1b_200_s1994"),
    # post-fix runs live under results_d1/
    ("30ep", "D1 (shared=0, old-space mask)", D1 + "/cifar100_icarl_bicyc_lebt_d1_30_s1993", None),
    ("30ep", "NULL (post-fix, lambda=0)", D1 + "/cifar100_icarl_bicyc_lebt_null_30_s1993", None),
]

rows = []
for budget, name, r1, r2 in ROWS:
    vals = []
    for r in (r1, r2):
        if r:
            mm = m(tag(r))
            if mm:
                vals.append(mm)
    if not vals:
        rows.append(dict(budget=budget, method=name, status="incomplete",
                         A_inc="", A_last="", Forget="", cur9="", task0_end="", n_seeds=0))
        continue
    a = sum(v[0] for v in vals) / len(vals)
    b = sum(v[1] for v in vals) / len(vals)
    c = sum(v[2] for v in vals) / len(vals)
    d9 = sum(v[3] for v in vals) / len(vals)
    d0 = sum(v[4] for v in vals) / len(vals)
    rows.append(dict(budget=budget, method=name, status="done" if len(vals) == 2 else "1seed",
                     A_inc=round(a, 3), A_last=round(b, 3), Forget=round(c, 3),
                     cur9=round(d9, 2), task0_end=round(d0, 2), n_seeds=len(vals)))

path = os.path.join(OUT, "main_results.csv")
with open(path, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["budget", "method", "status", "A_inc", "A_last",
                                       "Forget", "cur9", "task0_end", "n_seeds"])
    w.writeheader()
    w.writerows(rows)
print(open(path, encoding="utf-8").read())
