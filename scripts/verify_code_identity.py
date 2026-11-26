"""Offline code-identity check: does this package ship the code that ran?

Two eras, two manifests (both captured on the server with
`find src -name '*.py' -not -path '*/__pycache__/*' | xargs md5sum`):

  evidence/code/server_src_md5_v2_results.txt  88 files, controller 3668a1e2
        -> produced the 30ep/200ep P0 + A/C tables (CODE_FIX_ROUTING.md explains
           the coordinate-system bug that was present in this version)
  evidence/code/server_src_md5.txt             89 files, controller 97e5c91c
        -> post-fix code; produced the D1 / fixed-null runs

Checks
  1. code_diff/*.py          == v3 manifest (post-fix code shipped)
  2. code_diff/before_fix/*  == v2 manifest (the version that produced the tables)
  3. the two manifests differ ONLY at the controller and the new routing test
  4. local src/              == v3 manifest, except the documented data_loader snapshot

Exit 0 = package is a faithful two-era snapshot.
"""
from __future__ import annotations

import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Works in three layouts: unzipped package (ASTRO_.../ inside a folder), inside the
# package itself, and the GitHub repo where the delivery sits at the repo root.
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence", "code"))), _CANDS[0])
M3 = os.path.join(DELIV, "evidence", "code", "server_src_md5.txt")
M2 = os.path.join(DELIV, "evidence", "code", "server_src_md5_v2_results.txt")

ALLOWED_DIFF = {
    "src/datasets/data_loader.py": (
        "code_diff/data_loader_cf.py",
        "local src keeps the upstream file (TrivialAugmentWide present, md5 f3d5806b) "
        "for baseline-lock verification; the server ran the crop+flip protocol patch "
        "(md5 20246166), shipped here as data_loader_cf.py",
    ),
}

SHIPPED = {
    "bicyc_lebt.py": "src/approach/bicyc_lebt.py",
    "lebt_controller.py": "src/approach/lebt_controller.py",
    "glial_mask.py": "src/approach/glial_mask.py",
    "bicyc.py": "src/approach/bicyc.py",
    "ewc_compat.py": "src/approach/ewc_compat.py",
    "lwf_compat.py": "src/approach/lwf_compat.py",
    "data_loader_cf.py": "src/datasets/data_loader.py",
    "test_glial_mask.py": "src/approach/test_glial_mask.py",
    "test_controller_routing.py": "src/approach/test_controller_routing.py",
    "run_official_bicyc.py": "src/run_official_bicyc.py",
}

ARCHIVED = {
    "before_fix/lebt_controller_3668a1e2.py": "src/approach/lebt_controller.py",
}


def md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path: str) -> dict[str, str]:
    out = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        h, p = line.split("  ", 1)
        out[p] = h
    return out


def main() -> int:
    v3, v2 = load(M3), load(M2)
    fails: list[str] = []
    print(f"v3 manifest: {len(v3)} files (post-fix)")
    print(f"v2 manifest: {len(v2)} files (produced the 30/200ep tables)")

    # ---- check 3 first: the two eras must differ only where documented -------
    only3 = sorted(set(v3) - set(v2))
    only2 = sorted(set(v2) - set(v3))
    changed = sorted(p for p in set(v3) & set(v2) if v3[p] != v2[p])
    expect_only3 = ["src/approach/test_controller_routing.py"]
    expect_changed = ["src/approach/lebt_controller.py"]
    print("\n[3] era diff")
    print(f"  added   : {only3}")
    print(f"  removed : {only2}")
    print(f"  changed : {changed}")
    if only3 != expect_only3 or only2 or changed != expect_changed:
        fails.append(f"unexpected era diff: added={only3} removed={only2} changed={changed}")
        print("  FAIL")
    else:
        print("  PASS (only the controller + its new test differ)")

    # ---- check 1: shipped post-fix copies ------------------------------------
    print("\n[1] shipped copies == v3 (post-fix)")
    for name, mpath in SHIPPED.items():
        local = os.path.join(DELIV, "code_diff", name)
        if not os.path.isfile(local):
            fails.append(f"missing shipped copy: code_diff/{name}")
            continue
        h = md5(local)
        want = v3.get(mpath)
        ok = h == want
        print(f"  {'PASS' if ok else 'FAIL'} {name:<26} {h[:8]} vs {str(want)[:8]}")
        if not ok:
            fails.append(f"code_diff/{name} md5 {h} != v3 {want}")

    # ---- check 2: archived pre-fix controller --------------------------------
    print("\n[2] archived pre-fix copy == v2 (produced the tables)")
    for rel, mpath in ARCHIVED.items():
        local = os.path.join(DELIV, "code_diff", rel)
        if not os.path.isfile(local):
            fails.append(f"missing archived copy: code_diff/{rel}")
            continue
        h = md5(local)
        want = v2.get(mpath)
        ok = h == want
        print(f"  {'PASS' if ok else 'FAIL'} {rel:<40} {h[:8]} vs {str(want)[:8]}")
        if not ok:
            fails.append(f"code_diff/{rel} md5 {h} != v2 {want}")

    # ---- check 4: local working tree vs v3 -----------------------------------
    if DELIV == ROOT:
        print("\n[4] local src/ vs v3 manifest: SKIPPED (running inside the package)")
    else:
        print("\n[4] local src/ vs v3 manifest")
        same = 0
        for p, want in sorted(v3.items()):
            lp = os.path.join(ROOT, p)
            if not os.path.isfile(lp):
                if p in ALLOWED_DIFF:
                    print(f"  SKIP {p} (absent locally, allowed)")
                    continue
                fails.append(f"local src file missing: {p}")
                print(f"  FAIL {p} missing locally")
                continue
            h = md5(lp)
            if h == want:
                same += 1
            elif p in ALLOWED_DIFF:
                shipped, why = ALLOWED_DIFF[p]
                print(f"  ALLOWED {p}: local {h[:8]} != deployed {want[:8]} -> {shipped}")
            else:
                fails.append(f"local {p} md5 {h} != deployed {want}")
                print(f"  FAIL {p}: local {h[:8]} != deployed {want[:8]}")
        print(f"  identical: {same}/{len(v3)}")

    print("\n[5] verdict")
    if fails:
        for f in fails:
            print("  -", f)
        print("CODE IDENTITY: FAIL")
        return 1
    print("CODE IDENTITY: PASS (both eras are byte-identical to the deployed trees)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
