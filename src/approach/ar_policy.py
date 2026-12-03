"""Autoresearch trial policy for the T05 (LEBT+APG) track.

Each round edits ``POLICY`` only.  The policy is applied to the process
environment before ``bicyc_lebt.Appr.__init__`` reads its knobs, so the trial
is reproducible from the Git commit alone.  Defaults are byte-equivalent to
``runners/run_t05_autoresearch.py``'s BASE_ENV.
"""
from __future__ import annotations

import json
import os
import pathlib

POLICY = {
    # tasks 0-4 / 5-9 multipliers on lambda_bi
    "lebt_lambda_task_scales": (
        "0.339,0.339,0.339,0.339,0.339,"
        "1.0339,1.0339,1.0339,1.0339,1.0339"
    ),
    "lebt_start_task": 5,
    "lebt_floor_a": 0.15,
    "lebt_floor_d": 0.15,
    "lebt_bridge_d": 0.55,
    "lebt_ca_width": 0.7,
    "lebt_ov_width": 1.0,
    "apg_start_task": 5,
    "apg_blend": 0.25,
    "apg_old_proj": 0.75,
    "apg_old_mix": 0.75,
    "apg_old_k": 16,
    "apg_topk": 0,
    "apg_free_gain": 0.5,
    "apg_refresh": 10,
    "tctc_geom": 0.0,
    "tctc_geom_start": 5,
    "tctc_geom_end": 9,
    # Eval-only hybrid: use the official L2-normalized readout for the
    # first N tasks, raw+Ca readout for the rest.
    "eval_hybrid_early_tasks": 0,
    "eval_hybrid_weight": 1.0,
}

_override_path = pathlib.Path(__file__).with_name("ar_policy_overrides.json")
if _override_path.exists():
    POLICY.update(json.loads(_override_path.read_text(encoding="utf-8")))

_ENV = {
    "lebt_lambda_task_scales": "GLIA_LEBT_LAMBDA_TASK_SCALES",
    "lebt_start_task": "GLIA_LEBT_START_TASK",
    "lebt_floor_a": "GLIA_LEBT_FLOOR_A",
    "lebt_floor_d": "GLIA_LEBT_FLOOR_D",
    "lebt_bridge_d": "GLIA_LEBT_BRIDGE_D",
    "lebt_ca_width": "GLIA_LEBT_CA_WIDTH",
    "lebt_ov_width": "GLIA_LEBT_OV_WIDTH",
    "apg_start_task": "GLIA_APG_START_TASK",
    "apg_blend": "GLIA_APG_BLEND",
    "apg_old_proj": "GLIA_APG_OLD_PROJ",
    "apg_old_mix": "GLIA_APG_OLD_MIX",
    "apg_old_k": "GLIA_APG_OLD_K",
    "apg_topk": "GLIA_APG_TOPK",
    "apg_free_gain": "GLIA_APG_FREE_GAIN",
    "apg_refresh": "GLIA_APG_REFRESH",
    "tctc_geom": "GLIA_TCTC_GEOM",
    "tctc_geom_start": "GLIA_TCTC_GEOM_START",
    "tctc_geom_end": "GLIA_TCTC_GEOM_END",
    "eval_hybrid_early_tasks": "GLIA_EVAL_HYBRID_EARLY_TASKS",
    "eval_hybrid_weight": "GLIA_EVAL_HYBRID_WEIGHT",
}


def apply_policy() -> None:
    for key, env_name in _ENV.items():
        value = POLICY[key]
        if isinstance(value, (tuple, list)):
            value = ",".join(str(x) for x in value)
        os.environ[env_name] = str(value)
