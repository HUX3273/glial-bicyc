"""FSCCL-61 frozen H6_eff configuration and precedence.

Priority (task book 1.4):
  1. frozen H6_eff base
  2. candidate mechanism parameters (only GLIA_FSCCL61_* keys)
  3. generic defaults

The mechanism cannot overwrite H6's LEBT/APG keys.  It may only add
FSCCL-61-scoped parameters, which the mechanism policy reads itself.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, Mapping

# The exact H6_eff base.  Values are strings because they are written to the
# process environment before the H6 Appr constructors read them.
FROZEN_H6_EFF: Dict[str, str] = {
    "GLIA_VAR": "lebt",
    "GLIA_GLIAL": "off",
    "GLIA_LEBT_SHARED": "0",
    "GLIA_LAMBDA_BI": "2.95",
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0",
    "GLIA_LEBT_K": "8",
    "GLIA_LEBT_N": "512",
    "GLIA_LEBT_TAU": "0.5",
    "GLIA_LEBT_FLOOR_A": "0.15",
    "GLIA_LEBT_FLOOR_D": "0.15",
    "GLIA_LEBT_BRIDGE_D": "0.55",
    "GLIA_LEBT_CA_WIDTH": "0.7",
    "GLIA_LEBT_OV_WIDTH": "1.0",
    "GLIA_LEBT_SHUFFLE": "0",
    "GLIA_LEBT_SEED": "1993",
    "GLIA_LEBT_LAA": "off",
    "GLIA_TCTC_GEOM": "0.0",
    "GLIA_APG_START_TASK": "6",
    "GLIA_APG_BLEND": "0.10",
    "GLIA_APG_OLD_PROJ": "0.5",
    "GLIA_APG_OLD_MIX": "0.75",
    "GLIA_APG_OLD_K": "16",
    "GLIA_APG_TOPK": "0",
    "GLIA_APG_FREE_GAIN": "0.5",
    "GLIA_APG_REFRESH": "10",
    "GLIA_EVAL_PRIMARY": "official",
}


def parse_mechanism_config(raw: str | None = None) -> Dict[str, str]:
    text = raw if raw is not None else os.environ.get("GLIA_FSCCL61_MECHANISM_JSON", "")
    if not text.strip():
        arm = os.environ.get("GLIA_FSCCL61_ARM", "").strip().upper()
        if arm.startswith("R61-M"):
            raise ValueError(f"mechanism config is required for candidate arm {arm}")
        return {}
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("GLIA_FSCCL61_MECHANISM_JSON must be a JSON object")
    out: Dict[str, str] = {}
    required = {
        "GLIA_FSCCL61_MECHANISM_ID",
        "GLIA_FSCCL61_LR",
        "GLIA_FSCCL61_EPS",
        "GLIA_FSCCL61_GRAD_EVERY",
    }
    allowed = required | {"GLIA_FSCCL61_STATE_CONDITIONED"}
    for k, v in obj.items():
        key = str(k)
        if key not in allowed:
            raise ValueError(
                f"unsupported FSCCL-61 mechanism config key {key!r}; "
                "legacy SOURCE_RULE/action-center fields are forbidden")
        out[key] = str(v)
    if out:
        missing = required - set(out)
        if missing:
            raise ValueError(f"incomplete mechanism config; missing {sorted(missing)}")
        mid = out["GLIA_FSCCL61_MECHANISM_ID"].strip().upper()
        if mid not in {"M%02d" % i for i in range(1, 21)}:
            raise ValueError(f"unknown mechanism ID in config: {mid!r}")
        lr = float(out["GLIA_FSCCL61_LR"])
        eps = float(out["GLIA_FSCCL61_EPS"])
        grad_every = int(out["GLIA_FSCCL61_GRAD_EVERY"])
        state_conditioned = out.get("GLIA_FSCCL61_STATE_CONDITIONED", "0")
        if state_conditioned not in {"0", "1"}:
            raise ValueError("STATE_CONDITIONED must be '0' or '1'")
        if state_conditioned == "1" and mid not in {"M07", "M20"}:
            raise ValueError("STATE_CONDITIONED=1 is only valid for explicitly contextual M07/M20")
        if mid in {"M07", "M20"} and state_conditioned != "1":
            raise ValueError(f"{mid} requires explicit STATE_CONDITIONED=1 attestation")
        if not (0.0 < lr <= 0.1 and 0.0 <= eps <= 1.0 and 1 <= grad_every <= 100):
            raise ValueError("mechanism LR/EPS/GRAD_EVERY outside audited bounds")
        arm = os.environ.get("GLIA_FSCCL61_ARM", "").strip().upper()
        if arm.startswith("R61-M") and arm[4:7] != mid:
            raise ValueError(
                f"mechanism config ID {mid} does not match requested arm {arm}")
    return out


def effective_config(mechanism: Mapping[str, str] | None = None) -> Dict[str, str]:
    cfg = dict(FROZEN_H6_EFF)
    cfg.update(dict(mechanism or {}))
    return cfg


def config_hash(cfg: Mapping[str, str]) -> str:
    payload = json.dumps(dict(cfg), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def apply_policy61() -> Dict[str, str]:
    """Apply frozen base + mechanism params, then record the effective config.

    This is called from ``bicyc_lebt_apg.Appr.__init__`` when
    ``GLIA_FSCCL61_ARM`` is set.  It must not call the legacy
    ``apply_policy()``, which would overwrite the frozen base.
    """
    mechanism = parse_mechanism_config()
    cfg = effective_config(mechanism)
    for k, v in cfg.items():
        os.environ[k] = str(v)
    h = config_hash(cfg)
    os.environ["GLIA_FSCCL61_CONFIG_HASH"] = h
    os.environ["GLIA_FSCCL61_EFFECTIVE_CONFIG"] = json.dumps(cfg, sort_keys=True)

    run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
    if run_dir:
        os.makedirs(run_dir, exist_ok=True)
        _write(os.path.join(run_dir, "requested_config.json"), mechanism)
        _write(os.path.join(run_dir, "effective_config.json"), cfg)
        _write(os.path.join(run_dir, "config_hash.json"),
               {"config_hash": h, "effective_config": cfg})
    return cfg


def _write(path: str, payload) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)
