"""H6-EFF-PHASE20: P3 T=20 profile wrapper.

This module is a *profile* wrapper, not an H6 mathematics change.  It derives
the P3 profile from the frozen Stage-3 H6_eff dictionary, then lets the existing
``bicyc_lebt_apg.Appr.__init__`` call ``apply_policy61()`` with that profile.

Only the three pre-registered stage-boundary fields change:
  LEBT_START 5 -> 10
  APG_START  6 -> 12
  LAMBDA_SCALES 1.0x10 -> 1.0x20
"""
from __future__ import annotations

import os

from approach.glia61 import config as glia61_config
from approach.glia61.config import config_hash
from approach.bicyc_lebt_apg import Appr as H6Appr

PROFILE_NAME = "H6-EFF-PHASE20"


def build_profile() -> dict[str, str]:
    cfg = {k: str(v) for k, v in glia61_config.FROZEN_H6_EFF.items()}
    cfg["GLIA_LEBT_START_TASK"] = "10"
    cfg["GLIA_APG_START_TASK"] = "12"
    cfg["GLIA_LEBT_LAMBDA_TASK_SCALES"] = ",".join(["1.0"] * 20)
    return cfg


PHASE20_PROFILE = build_profile()
PHASE20_HASH = config_hash(PHASE20_PROFILE)
if PHASE20_HASH != "a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4":
    raise RuntimeError(f"unexpected H6-EFF-PHASE20 hash: {PHASE20_HASH}")


class Appr(H6Appr):
    """Existing H6 Appr with only the P3 phase20 config profile selected."""

    def __init__(self, *args, **kwargs):
        if os.environ.get("GLIA_FSCCL76_H6_PROFILE", "") != PROFILE_NAME:
            raise RuntimeError(
                "bicyc_h6_phase20 requires GLIA_FSCCL76_H6_PROFILE=" + PROFILE_NAME)
        if os.environ.get("GLIA_FSCCL61_ARM", "").strip():
            raise RuntimeError("H6-EFF-PHASE20 forbids GLIA_FSCCL61_ARM")
        if os.environ.get("GLIA_FSCCL61_MECHANISM_JSON", "").strip():
            raise RuntimeError("H6-EFF-PHASE20 forbids mechanism JSON overrides")
        is_tcr = os.environ.get("GLIA_H6_TCR", "0").strip() == "1"
        task_proj_env = os.environ.get("GLIA_APG_TASK_PROJ", "0").strip()
        if is_tcr:
            if task_proj_env not in ("1", "1.0"):
                raise RuntimeError("H6-TCR requires GLIA_APG_TASK_PROJ=1")
        elif task_proj_env not in ("", "0", "0.0"):
            raise RuntimeError(
                "baseline H6-EFF-PHASE20 requires GLIA_APG_TASK_PROJ unset or 0")

        # Make apply_policy61() write this profile.  This changes no H6 math;
        # it only selects the pre-registered P3 stage-boundary dictionary.
        glia61_config.FROZEN_H6_EFF = dict(PHASE20_PROFILE)
        os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
        super().__init__(*args, **kwargs)

        got = os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "")
        if got != PHASE20_HASH:
            raise RuntimeError(
                f"apply_policy61 did not write phase20 hash: {got} != {PHASE20_HASH}")
        if int(getattr(self, "lebt_start_task", -1)) != 10:
            raise RuntimeError("phase20 Appr did not read LEBT_START_TASK=10")
        early_apg = os.environ.get("GLIA_H6_EARLY_APG_START_TASK", "").strip()
        expected_apg_start = 1 if early_apg == "1" else 12
        if early_apg not in ("", "1"):
            raise RuntimeError("H6-EAPG only permits GLIA_H6_EARLY_APG_START_TASK=1")
        if int(getattr(self, "apg_start_task", -1)) != expected_apg_start:
            raise RuntimeError(
                f"phase20 Appr APG start={getattr(self, 'apg_start_task', -1)} "
                f"!= expected {expected_apg_start}")
        scales = list(getattr(self, "lebt_lambda_task_scales", []))
        if len(scales) != 20 or any(float(x) != 1.0 for x in scales):
            raise RuntimeError("phase20 Appr did not read 20×1.0 scales")
        actual_task_proj = float(getattr(self, "task_proj", -1))
        expected_task_proj = 1.0 if is_tcr else 0.0
        if actual_task_proj != expected_task_proj:
            raise RuntimeError(
                f"phase20 Appr task_proj={actual_task_proj} != {expected_task_proj}")
        self.fsccl76_profile = PROFILE_NAME
        self.fsccl76_profile_hash = PHASE20_HASH
