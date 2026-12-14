"""Print how final_table.py labels the arms found in each run root.

Usage: python check_labels.py <gate0_dir> <root> [<root> ...]

Guards against the arm-collision defect (every H6 run reports arm="H6-RESET"): if two
variants collapse onto one label, the formal table would silently mix them.
"""
import importlib.util
import os
import sys

gate = sys.argv[1]
sys.path.insert(0, gate)
spec = importlib.util.spec_from_file_location("ft", os.path.join(gate, "final_table.py"))
ft = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ft)

for root in sys.argv[2:]:
    runs = ft.collect([root])
    print("==", os.path.basename(root.rstrip("/")))
    for proto, arms in sorted(runs.items()):
        for arm, seeds in sorted(arms.items()):
            print("   %-3s %-42s seeds %s" % (proto, arm, sorted(seeds)))
