"""Print one protocol block from a final_table.json output compactly.

Usage: python show_table_block.py <table.json> <PROTOCOL>
"""
import json
import sys

d = json.load(open(sys.argv[1]))["table"][sys.argv[2]]
n = len(d.get("seeds", []))
print("protocol", sys.argv[2], "seeds", d.get("seeds"), "three_metric_pass", d.get("three_metric_pass"))
for arm in ("cand", "base"):
    for k, v in d.get("arms", {}).get(arm, {}).items():
        print("  %-4s %-7s %s mean %.3f sd %.3f"
              % (arm, k, ["%.2f" % x for x in v["per_seed"]], v["mean"], v["sd"]))
print("paired deltas (cand - base):")
for k, v in d.get("paired", {}).items():
    print("  %-7s %s mean %+.3f sd %.3f mde %s fav %s sig %s"
          % (k, ["%+.2f" % x for x in v["per_seed"]], v["mean"], v["sd"],
             v.get("mde_n%d" % n), v["favourable"], v["significant"]))
