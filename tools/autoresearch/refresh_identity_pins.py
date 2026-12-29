#!/usr/bin/env python3
"""Operator CLI: check / refresh identity_pins.json against pinned files.

Usage:
  python tools/autoresearch/refresh_identity_pins.py --check --root <repo_root>
  python tools/autoresearch/refresh_identity_pins.py --apply --root <repo_root>
"""
import argparse
import json
import pathlib
import sys

TOOLS = pathlib.Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import pin_consistency as PC  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    pins_p = root / PC.PINS_REL
    pins = json.loads(pins_p.read_text(encoding="utf-8"))
    ok, bad = PC.check_tree_pins(root)
    print(json.dumps({"ok": ok, "mismatches": bad}, ensure_ascii=False, indent=1))
    if ok:
        return 0
    if args.apply:
        refreshed, changed = PC.refresh_pins_obj(
            pins, lambda rel: (root / rel).read_bytes() if (root / rel).is_file() else None,
            note="operator refresh via refresh_identity_pins.py")
        pins_p.write_text(json.dumps(refreshed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("refreshed:", changed)
        return 0
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
