"""Compact per-task summary of an ECAF audit log (GLIA_ECAF_DIAG_PATH jsonl).

    python scripts/ecaf_diag_summary.py <delivery>/evidence/ecaf/diag/<run>.jsonl

Prints one row per task so the three layers can be checked without reading JSON:
  K_F   Fisher subspace dimension chosen by the 90% cumulative rule
  K90   K90 of the covariance-energy profile (what P0B3 would have protected)
  modes number of covariance modes with ca>0.5 (the per-mode proxy, diagnostics only)
  M_D   diagonal sum of the D mask in the covariance basis
  base  trace of P_D^0  (K_F + (S-K_F)*floor when the operator is Fisher-based)
  now   trace of P_D at task end (base + capture)
  a_max/max capture state at task end,  nu>0.5 = fraction of batches with an event
"""
from __future__ import annotations

import json
import sys


def main(path: str) -> None:
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    hdr = ("task", "K_F", "K90", "modes", "M_D_sum", "base", "now", "gain",
           "a_mean", "a_max", "nu>0.5", "engram")
    print("%4s %5s %5s %6s %9s %7s %7s %7s %8s %8s %8s %9s" % hdr)
    for r in rows:
        f = r.get("fisher", {}) or {}
        m = r.get("mask", {}) or {}
        pb = r.get("P_D_base", {}) or {}
        pn = r.get("P_D_now", {}) or {}
        cap = r.get("capture", {}) or {}
        sur = r.get("surprise", {}) or {}
        eng = r.get("engram", {}) or {}
        print("%4d %5s %5s %6s %9s %7s %7s %7s %8s %8s %8s %9s" % (
            r.get("task", -1),
            f.get("K", "-"), f.get("K90_cov_energy", "-"),
            m.get("n_ca_gt_half", "-"),
            m.get("M_D_diag_sum", "-"),
            pb.get("trace", "-"), pn.get("trace", "-"),
            r.get("P_D_gain", "-"),
            cap.get("mean", "-"), cap.get("max", "-"),
            sur.get("frac_gt_half", "-"), eng.get("mean", "-")))


if __name__ == "__main__":
    main(sys.argv[1])
