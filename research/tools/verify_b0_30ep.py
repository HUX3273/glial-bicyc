#!/usr/bin/env python3
"""Verify an existing official BiCyc 30ep run directory before reuse as baseline."""
import glob, hashlib, json, os, sys


def check(run_dir):
    info = {"run_dir": run_dir}
    cand = glob.glob(os.path.join(run_dir, "cifar100*"))
    base = cand[0] if cand and os.path.isdir(cand[0]) else run_dir
    args = glob.glob(os.path.join(base, "args-*.txt"))
    if args:
        d = json.load(open(args[0]))
        info.update({k: d.get(k) for k in
                     ("approach", "num_tasks", "nc_first_task", "nepochs", "seed",
                      "lamb", "lambda_bi", "lambda_cycle", "lambda_pair", "batch_size",
                      "classifier", "distillation", "S")})
    tags = glob.glob(os.path.join(base, "results", "acc_tag-*.txt"))
    if tags:
        p = tags[0]
        raw = open(p, "rb").read()
        rows = [len(l.split()) for l in raw.decode().splitlines() if l.strip()]
        info["acc_tag"] = p
        info["acc_tag_sha256"] = hashlib.sha256(raw).hexdigest()
        info["acc_tag_rows"] = len(rows)
        info["acc_tag_last_row_len"] = rows[-1] if rows else None
    else:
        info["acc_tag"] = "MISSING"
    return info


def main():
    out = {}
    for p in sorted(glob.glob(sys.argv[1])):
        out[os.path.basename(p)] = check(p)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
