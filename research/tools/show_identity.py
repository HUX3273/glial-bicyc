"""Print the identity fields that determine what a run actually executed.

Usage: python show_identity.py <run_dir> [<run_dir> ...]

Works with both the runner's runtime_identity.json and (when present) the later
identity_audit.json. This is the check that a reported number belongs to the arm it
claims: base config hash, protocol, seed, candidate knobs and commit.
"""
import json
import os
import sys

FIELDS = ("requested_arm", "instantiated_arm", "approach", "protocol", "num_tasks",
          "nc_first_task", "lossnorm", "apg_k_norm", "apg_refresh_mode", "apg_refresh_n",
          "lebt_onset", "lebt_onset_classes", "apg_old_k_cover", "lambda_bi",
          "iusm_enabled", "seed", "runtime_commit", "base_config_hash")

for d in sys.argv[1:]:
    d = d.rstrip("/")
    print("==", os.path.basename(d))
    for name in ("runtime_identity.json", "identity_audit.json"):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            print("   %-22s <absent>" % name)
            continue
        try:
            j = json.load(open(p))
        except Exception as exc:
            print("   %-22s unreadable: %r" % (name, exc))
            continue
        if name == "runtime_identity.json":
            print("   runtime_identity: " + " ".join(
                "%s=%s" % (k, j.get(k)) for k in FIELDS if j.get(k) is not None))
        else:
            print("   identity_audit  : candidates=%s base=%s audit_version=%s" % (
                j.get("candidate_keys"), str(j.get("frozen_base_hash"))[:16],
                j.get("audit_version")))
    # the policy dump is the approach's, but its 27 values still identify the frozen base
    p = os.path.join(d, "effective_config.json")
    if os.path.exists(p):
        try:
            eff = json.load(open(p))
            print("   effective_config: %d keys, GLIA_LEBT_START_TASK=%s GLIA_APG_START_TASK=%s GLIA_LAMBDA_BI=%s GLIA_LEBT_K=%s" % (
                len(eff), eff.get("GLIA_LEBT_START_TASK"), eff.get("GLIA_APG_START_TASK"),
                eff.get("GLIA_LAMBDA_BI"), eff.get("GLIA_LEBT_K")))
        except Exception as exc:
            print("   effective_config: unreadable %r" % (exc,))
