"""Strict hyperparameter-alignment audit, resolved-namespace version.

Every PyCIL run dumps its FULL resolved argparse namespace to args-*.txt, i.e. the
effective training configuration including all defaults. This tool compares those,
grouped by (protocol, seed), so three arms on the same protocol are compared field
by field rather than through their explicit command lines (which differ trivially
because one launcher passes flags the other leaves at default).

Output classes:
  IDENTICAL            same value in every arm of the group
  TREATMENT            differs and is a declared part of the arm's definition
  UNEXPLAINED          differs and is NOT declared -> breaks comparability
"""
import glob
import json
import os
import sys

TREATMENT = {
    "approach",          # bicyc vs bicyc_lebt_apg
    "lambda_bi",         # 5.0 official vs 2.95 H6 / aligned control
    "lamb",              # inert once lambda_bi is supplied; audited separately
    "exp_name",          # run label
    "results_path",      # output dir
    "gpu",               # scheduler placement
    "log",               # logging backend
    # APG block only exists for the LEBT/APG approach
    "apg_mode", "apg_beta", "apg_seed", "apg_stage", "apg_horizon_tasks", "apg_diag_path",
}

ARM_ORDER = ["Official-B0", "B0-H6WEIGHT", "H6-RESET"]


def load_args(d):
    hits = sorted(glob.glob(os.path.join(d, "**", "args-*.txt"), recursive=True))
    for h in hits:
        try:
            j = json.load(open(h))
            if isinstance(j, dict):
                return j, os.path.basename(h)
        except Exception:
            continue
    p = os.path.join(d, "argv.json")
    if os.path.exists(p):
        try:
            j = json.load(open(p))
            argv = j.get("argv") if isinstance(j, dict) else j
            out, i = {}, 0
            while i < len(argv):
                a = argv[i]
                if a.startswith("--"):
                    if i + 1 < len(argv) and not str(argv[i + 1]).startswith("--"):
                        out[a[2:].replace("-", "_")] = argv[i + 1]
                        i += 2
                    else:
                        out[a[2:].replace("-", "_")] = True
                        i += 1
                else:
                    i += 1
            return out, "argv.json"
        except Exception:
            pass
    return None, None


def norm(v):
    """Normalise for comparison: numbers to float, 1-element lists unwrapped."""
    if isinstance(v, list) and len(v) == 1:
        return norm(v[0])
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 12)
    if isinstance(v, str):
        try:
            return round(float(v), 12)
        except ValueError:
            return v.strip()
    return v


def summary_of(d):
    for name in ("summary.json", "b0_summary.json"):
        p = os.path.join(d, name)
        if os.path.exists(p):
            try:
                return json.load(open(p))
            except Exception:
                pass
    return {}


def arm_of(d, s):
    a = (s or {}).get("arm")
    if a in ("Official-B0", "B0-H6WEIGHT"):
        return a
    n = os.path.basename(d.rstrip("/"))
    if "B0-H6WEIGHT" in n:
        return "B0-H6WEIGHT"
    if n.startswith("Official-B0"):
        return "Official-B0"
    return "H6-RESET"


def collect(roots):
    rows = []
    for root in roots:
        for d in sorted(glob.glob(os.path.join(root, "*"))):
            if not os.path.isdir(d) or "_aborted" in d:
                continue
            args, src = load_args(d)
            s = summary_of(d)
            if not args and not s:
                continue
            proto = s.get("protocol") or args.get("_protocol")
            seed = s.get("seed")
            if seed is None and "seed" in (args or {}):
                seed = args["seed"]
            rows.append({"dir": d, "arm": arm_of(d, s), "args": args or {},
                         "src": src, "proto": proto, "seed": seed, "sum": s})
    return rows


def main():
    roots = [a for a in sys.argv[1:] if not a.endswith(".json")]
    out = next((a for a in sys.argv[1:] if a.endswith(".json")), None)

    rows = collect(roots)
    print("runs: %d" % len(rows))
    groups = {}
    for r in rows:
        if r["proto"] is None:
            continue
        groups.setdefault((r["proto"], r["seed"]), []).append(r)

    for key in sorted(groups, key=lambda k: (str(k[0]), str(k[1]))):
        g = groups[key]
        arms = {r["arm"]: r for r in g}
        label = "%s seed=%s" % (key[0], key[1])
        print("\n=== %s   arms=%s" % (label, sorted(arms)))
        if len(arms) < 2:
            print("  single arm - nothing to compare")
            continue
        keys = set()
        for r in g:
            keys |= set(r["args"])
        ident, treat, unexp, missing = [], [], [], []
        for k in sorted(keys):
            vals = {a: norm(arms[a]["args"].get(k, "<ABSENT>")) for a in sorted(arms)}
            uniq = {repr(v) for v in vals.values()}
            if "<ABSENT>" in vals.values():
                missing.append((k, vals))
            elif len(uniq) == 1:
                ident.append(k)
            elif k in TREATMENT:
                treat.append((k, vals))
            else:
                unexp.append((k, vals))
        print("  identical: %d fields" % len(ident))
        for k, vals in treat:
            print("  TREATMENT %-20s %s" % (k, " | ".join("%s=%r" % (a, vals[a]) for a in sorted(vals))))
        for k, vals in unexp:
            print("  *** UNEXPLAINED %-16s %s" % (k, " | ".join("%s=%r" % (a, vals[a]) for a in sorted(vals))))
        for k, vals in missing:
            print("  absent-in-some %-16s %s" % (k, " | ".join("%s=%r" % (a, vals[a]) for a in sorted(vals))))
        if not unexp:
            print("  VERDICT: aligned on every shared field (%d identical, %d treatment, %d absent-in-some)"
                  % (len(ident), len(treat), len(missing)))
        else:
            print("  VERDICT: %d UNEXPLAINED difference(s) -> NOT aligned" % len(unexp))

    if out:
        json.dump([{k: v for k, v in r.items() if k != "args"} | {"args": r["args"]} for r in rows],
                  open(out, "w"), indent=1, default=str)
        print("\nwrote", out)


if __name__ == "__main__":
    main()
