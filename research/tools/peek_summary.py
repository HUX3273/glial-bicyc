"""Print one summary file's identity and metrics, whatever its schema.

Usage: python peek_summary.py <path-to-summary-or-b0_summary.json>
"""
import json
import sys

p = sys.argv[1]
d = json.load(open(p))
print("path    :", p)
print("keys    :", len(d), sorted(d.keys()))
for k in ("arm", "protocol", "seed", "nepochs", "approach", "A_last", "A_inc", "F_last",
          "Forget", "metric_definition_version", "base_config_hash", "run_config_hash"):
    if k in d:
        v = d[k]
        if isinstance(v, str) and len(v) > 24:
            v = v[:24] + "..."
        print("  %-26s %s" % (k, v))
m = d.get("matrix")
print("  matrix present:", m is not None,
      ("shape %dx%d" % (len(m), len(m[0]))) if m else "")
