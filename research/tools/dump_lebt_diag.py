"""Dump the per-task LEBT geometry record for one or more run directories.

Usage: python dump_lebt_diag.py <lebt_sN.jsonl> [<lebt_sN.jsonl> ...]

Prints one line per task so the activation onset and the geometry trajectory can
be compared between a reference run and a candidate run.
"""
import json
import os
import sys

FIELDS = ("lebt_n_old", "lebt_old_energy_total", "lebt_old_sig_trace_per_class",
          "lebt_old_snr_between_over_within", "lebt_rank_k")

for path in sys.argv[1:]:
    print("==", os.path.basename(os.path.dirname(os.path.dirname(path))))
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        vals = []
        for f in FIELDS:
            v = d.get(f)
            if isinstance(v, float):
                v = round(v, 4)
            vals.append("%s=%s" % (f.replace("lebt_", ""), v))
        n_old = d.get("lebt_n_old")
        fired = "ACTIVE" if isinstance(n_old, int) and n_old > 1 else "-"
        print("  task %-2s %-6s %s" % (d.get("task"), fired, " ".join(vals)))
