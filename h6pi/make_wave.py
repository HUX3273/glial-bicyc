#!/usr/bin/env python3
"""Generate a wave JSON for one screening round (P0+P3 x seeds, optional same-commit H6 controls).

    python h6pi/make_wave.py --round R01 --tag R01 --profile GLIA_H6_TRANSPORT_ROUTING=unrouted \
        --seeds 0,1,2 --gpus 1,2,3,4,5,6 --out /tmp/wave_R01.json [--controls] [--nepochs 30]

Jobs are spread round-robin over the given GPUs; long jobs (>=100 epochs) never
go to GPU 0 (the scheduler enforces this as well).
"""
from __future__ import annotations

import argparse
import json
import pathlib


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--profile", action="append", default=[])
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--protocols", default="P0,P3")
    ap.add_argument("--gpus", default="1,2,3,4,5,6")
    ap.add_argument("--nepochs", type=int, default=30)
    ap.add_argument("--controls", action="store_true")
    ap.add_argument("--snap", action="store_true")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    protos = [x for x in args.protocols.split(",") if x.strip()]
    gpus = [int(x) for x in args.gpus.split(",") if x.strip()]
    jobs = []
    k = 0
    for proto in protos:
        for seed in seeds:
            jobs.append({"name": f"{args.round}_{proto}_cand_s{seed}", "protocol": proto, "method": "H6",
                         "approach": "bicyc_pi_h6", "snap": bool(args.snap), "profile": list(args.profile),
                         "seed": seed, "nepochs": args.nepochs, "tag": args.tag, "gpu": gpus[k % len(gpus)]})
            k += 1
            if args.controls:
                jobs.append({"name": f"{args.round}_{proto}_ctrl_s{seed}", "protocol": proto, "method": "H6",
                             "approach": "bicyc_pi_h6", "snap": False, "profile": [],
                             "seed": seed, "nepochs": args.nepochs, "tag": args.tag + "_ctrl",
                             "gpu": gpus[k % len(gpus)]})
                k += 1
    pathlib.Path(args.out).write_text(json.dumps(jobs, indent=1))
    print(f"wrote {len(jobs)} jobs to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
