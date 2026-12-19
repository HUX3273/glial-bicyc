#!/usr/bin/env python3
"""R356 Stage 1A: first-onset temporal diagnosis from R355/B0 matrices."""
import glob, json, os
import numpy as np

BASE = "/data/hxz/fsccl74_h6_autoresearch"
R355 = os.path.join(BASE, "r355_runs", "canonical_cells_full.json")
OUT = os.path.join(BASE, "r356_forensics")
os.makedirs(OUT, exist_ok=True)


def main():
    d = json.load(open(R355))
    cells = {(c["role"], c["protocol"]): c for c in d if "A_last" in c}
    res = {}
    for proto in ("P0", "P3"):
        cand = np.array(cells[("candidate", proto)]["matrix"])
        b0 = np.array(cells[("B0", proto)]["matrix"])
        K = cand.shape[0]
        accs = glob.glob(os.path.join(BASE, "runs", "R351_QMC_OFF_s0",
                                      f"H6-RESET_s0_*_R351_QMC_OFF_{proto}_s0", "**", "acc_tag-*.txt"),
                         recursive=True)
        accs.sort(key=os.path.getmtime)
        ctrl = np.loadtxt(accs[-1]) * 100.0
        eq = [bool(np.allclose(cand[r], ctrl[r])) for r in range(K)]
        first_div = next((r for r in range(K) if not eq[r]), None)
        r5, r6 = 4, 5
        ch_c = cand[r6, :5] - cand[r5, :5]
        ch_b = b0[r6, :5] - b0[r5, :5]
        res[proto] = {
            "pre_onset_rows_identical_to_R351_control": eq[:5],
            "first_divergence_row_idx": first_div,
            "first_divergence_task_1based": first_div + 1 if first_div is not None else None,
            "row5_to_row6_cand_change": ch_c.tolist(),
            "row5_to_row6_b0_change": ch_b.tolist(),
            "did_old_tasks": (ch_c - ch_b).tolist(),
            "new_task6_cand": float(cand[r6, 5]), "new_task6_b0": float(b0[r6, 5]),
            "new_task6_diff": float(cand[r6, 5] - b0[r6, 5]),
            "row6_cand_minus_b0_tasks1_6": (cand[r6, :6] - b0[r6, :6]).tolist(),
        }
    json.dump(res, open(os.path.join(OUT, "onset_diagnosis.json"), "w"), indent=1, sort_keys=True)
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
