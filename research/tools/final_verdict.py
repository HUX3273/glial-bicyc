"""Per-protocol verdict table for one candidate, straight from the registry.

This is the KEEP / FINAL_SUCCESS reading, so it deliberately refuses to do three things:
  * it does not average across protocols (each protocol is decided on its own row);
  * it does not substitute a baseline measured at a different budget or protocol;
  * it does not report a three-seed mean unless three seeds actually exist.

Everything it prints is recomputed from `EXPERIMENT_REGISTRY.csv`, whose metrics come from the single
canonical evaluator applied to each run's raw matrix. No number is typed by hand.

Usage (server or locally, wherever the registry and the run dirs are visible):
    python3 final_verdict.py --registry research/EXPERIMENT_REGISTRY.csv \
        --knobs "lebt_onset=count;lebt_onset_classes=20" --budget 200
"""
import argparse
import csv
import statistics as st
from collections import defaultdict

METRICS = ("A_last", "A_inc", "F_last")


def rows(path):
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["status"] != "COMPLETED" or not r["A_last"]:
            continue
        try:
            r["budget_ep"] = int(r["budget_ep"])
        except (TypeError, ValueError):
            continue
        out.append(r)
    return out


def fmt(x, signed=False):
    return ("%+.3f" if signed else "%.3f") % x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", required=True)
    ap.add_argument("--knobs", required=True, help="candidate_knobs signature, e.g. 'lebt_onset=count;...'")
    ap.add_argument("--budget", type=int, default=200)
    ap.add_argument("--protocols", nargs="*", default=["P0", "P3"])
    ap.add_argument("--baseline", default="aligned", choices=["aligned", "official"],
                    help="acceptance baseline. 'aligned' = the official BiCyc run whose "
                         "hyperparameters are matched to the candidate (B0-H6WEIGHT, lambda_bi 2.95); "
                         "this is the performance comparison object. 'official' = the paper-default "
                         "run (lambda_bi 5.0), kept only as a reference point")
    args = ap.parse_args()

    allrows = rows(args.registry)
    verdicts = {}

    def dedupe(rs, label):
        """One run per seed.

        The registry keeps every attempt (append-only), so a re-run of the same seed on a
        different commit appears twice.  A verdict must still use exactly one run per seed;
        the latest completed attempt is taken and the fact is printed rather than hidden.
        """
        by_seed = {}
        for r in rs:
            by_seed.setdefault(str(r["seed"]), []).append(r)
        out = []
        for seed, group in sorted(by_seed.items()):
            group.sort(key=lambda r: (r.get("completed_utc") or "", r.get("commit") or ""))
            if len(group) > 1:
                print("  note: %s has %d attempts for seed %s; using the latest (%s), "
                      "the others stay in the registry"
                      % (label, len(group), seed, group[-1]["experiment_id"][:36]))
            out.append(group[-1])
        return out


    for proto in args.protocols:
        cand = dedupe([r for r in allrows if r["protocol"] == proto
                       and r["arm_class"] == "candidate" and r["candidate_knobs"] == args.knobs
                       and r["budget_ep"] == args.budget], "candidate")
        base_cls = "aligned_control" if args.baseline == "aligned" else "official_baseline"
        base_label = "hyperparameter-matched official B0 (B0-H6WEIGHT)" if args.baseline == "aligned" \
            else "official B0 at paper defaults"
        base = dedupe([r for r in allrows if r["protocol"] == proto
                       and r["arm_class"] == base_cls and r["budget_ep"] == args.budget],
                      base_label)

        print("=" * 96)
        print("%s @ %dep   candidate: %s" % (proto, args.budget, args.knobs))
        ladder = sorted({r["budget_ep"] for r in allrows
                         if r["protocol"] == proto and r["arm_class"] == "candidate"
                         and r["candidate_knobs"] == args.knobs})
        print("ladder stages present: %s   (required 10, 30, 200)" % (ladder or "none"))
        if not cand:
            print("  no completed candidate run at this stage -> NOT DECIDABLE")
            verdicts[proto] = ("NOT_DECIDABLE", "no candidate run")
            continue

        seeds = sorted({str(r["seed"]) for r in cand})
        bmap = {str(r["seed"]): r for r in base}
        print("  candidate seeds: %s   baseline seeds at the same stage: %s"
              % (seeds, sorted(bmap)))
        print("  %-8s %10s %10s %10s" % ("seed", *METRICS))
        for r in sorted(cand, key=lambda x: str(x["seed"])):
            print("  %-8s %10s %10s %10s" % (str(r["seed"]),
                                             fmt(float(r["A_last"])), fmt(float(r["A_inc"])),
                                             fmt(float(r["F_last"]))))
        print("  %-8s %10s %10s %10s" % ("MEAN",
                                         fmt(st.mean(float(r["A_last"]) for r in cand)),
                                         fmt(st.mean(float(r["A_inc"]) for r in cand)),
                                         fmt(st.mean(float(r["F_last"]) for r in cand))))
        print("  %-8s %10s %10s %10s" % ("SD",
                                         fmt(st.stdev([float(r["A_last"]) for r in cand]) if len(cand) > 1 else 0),
                                         fmt(st.stdev([float(r["A_inc"]) for r in cand]) if len(cand) > 1 else 0),
                                         fmt(st.stdev([float(r["F_last"]) for r in cand]) if len(cand) > 1 else 0)))
        if not base:
            print("  no official baseline at this exact stage -> NOT DECIDABLE")
            verdicts[proto] = ("NOT_DECIDABLE", "no matched baseline")
            continue
        print("  acceptance baseline = %s" % base_label)
        print("  baseline mean (n=%d): %s %s %s"
              % (len(base), fmt(st.mean(float(r["A_last"]) for r in base)),
                 fmt(st.mean(float(r["A_inc"]) for r in base)),
                 fmt(st.mean(float(r["F_last"]) for r in base))))

        paired = [r for r in cand if str(r["seed"]) in bmap]
        if not paired:
            print("  no seed overlap with the baseline -> NOT DECIDABLE")
            verdicts[proto] = ("NOT_DECIDABLE", "no paired seed")
            continue
        print("  paired deltas (candidate - baseline):")
        print("  %-8s %10s %10s %10s" % ("seed", "dA_last", "dA_inc", "dF_last"))
        ds = defaultdict(list)
        for r in sorted(paired, key=lambda x: str(x["seed"])):
            b = bmap[str(r["seed"])]
            d = {m: float(r[m]) - float(b[m]) for m in METRICS}
            for m in METRICS:
                ds[m].append(d[m])
            print("  %-8s %10s %10s %10s" % (str(r["seed"]),
                                             fmt(d["A_last"], True), fmt(d["A_inc"], True),
                                             fmt(d["F_last"], True)))
        means = {m: st.mean(ds[m]) for m in METRICS}
        sds = {m: (st.stdev(ds[m]) if len(ds[m]) > 1 else 0.0) for m in METRICS}
        tcrit = 4.302652729749464 if len(ds["A_last"]) == 3 else None
        mde = {m: (tcrit * sds[m] / (len(ds[m]) ** 0.5) if tcrit else None) for m in METRICS}
        print("  %-8s %10s %10s %10s" % ("MEAN", fmt(means["A_last"], True),
                                         fmt(means["A_inc"], True), fmt(means["F_last"], True)))
        print("  %-8s %10s %10s %10s" % ("SD", fmt(sds["A_last"]), fmt(sds["A_inc"]),
                                         fmt(sds["F_last"])))
        if tcrit:
            print("  %-8s %10s %10s %10s   (paired t, df=%d)"
                  % ("MDE", fmt(mde["A_last"]), fmt(mde["A_inc"]), fmt(mde["F_last"]),
                     len(ds["A_last"]) - 1))
            def _ratio(m):
                if mde[m] <= 0.0:
                    return "n/a" if abs(means[m]) == 0.0 else "inf"
                return "%.2fx" % (abs(means[m]) / mde[m])
            print("  %-8s %10s %10s %10s   (>1 means the margin clears the 3-seed threshold)"
                  % ("ratio", _ratio("A_last"), _ratio("A_inc"), _ratio("F_last")))
        print("  P_w  candidate %s   baseline %s"
              % (fmt(st.mean(float(r["A_last"]) + float(r["F_last"]) for r in cand)),
                 fmt(st.mean(float(r["A_last"]) + float(r["F_last"]) for r in base))))

        ok = (means["A_last"] > 0) and (means["A_inc"] > 0) and (means["F_last"] < 0)
        seeds_ok = sum(1 for i in range(len(ds["A_last"]))
                       if ds["A_last"][i] > 0 and ds["A_inc"][i] > 0 and ds["F_last"][i] < 0)
        ladder_ok = all(b in ladder for b in (10, 30, args.budget))
        three = len(seeds) == 3

        if args.budget < 200:
            # A screening stage is not judged by the acceptance rule.  Constitution 4.1 asks for
            # no catastrophic degradation plus either a credible positive signal or everything
            # within noise with a mechanism reason to continue.  Applying the 200ep rule here
            # would fail every candidate whose forgetting only reverses at the formal budget.
            if tcrit:
                worse = {m: (-means[m] if m != "F_last" else means[m]) for m in METRICS}
                catastrophic = {m: v for m, v in worse.items()
                                if v > 2.0 * mde[m] and v > 0.5}
                positive = [m for m in METRICS if worse[m] < -1.0 * mde[m]]
            else:
                catastrophic, positive = {}, []
            if catastrophic:
                verdict = "SCREEN_FAIL"
                why = "metric worse than baseline beyond 2xMDE: %s" % catastrophic
            elif positive:
                verdict = "SCREEN_PASS"
                why = "no collapse; credible positive on %s" % ",".join(positive)
            else:
                verdict = "SCREEN_INCONCLUSIVE"
                why = "every metric within noise"
            print("  -> %s at a screening budget (%s)" % (verdict, why))
            print("     the acceptance rule is not applied here: that needs 200ep x 3 seeds")
            verdicts[proto] = (verdict, why)
            continue

        verdict = "PASS" if (ok and three and ladder_ok) else "NOT_YET"
        why = []
        if not three:
            why.append("%d/3 seeds" % len(seeds))
        if not ladder_ok:
            why.append("ladder incomplete %s" % ladder)
        if not ok:
            why.append("mean criterion not met on every metric")
        print("  -> %s  (all three metrics on the mean: %s; seeds passing all three: %d/%d)"
              % (verdict, "yes" if ok else "no", seeds_ok, len(ds["A_last"])))
        if why:
            print("     because: " + "; ".join(why))
        verdicts[proto] = (verdict, "; ".join(why))

    print("=" * 96)
    print("SUMMARY (each protocol decided on its own row, never averaged across protocols)")
    for proto, (v, why) in verdicts.items():
        print("  %-4s %-14s %s" % (proto, v, why))
    overall = "FINAL_SUCCESS" if all(v == "PASS" for v, _ in verdicts.values()) else "NOT_YET"
    print("  overall: %s" % overall)


if __name__ == "__main__":
    main()
