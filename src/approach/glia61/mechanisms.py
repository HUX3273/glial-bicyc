"""Deprecated FSCCL-60 adapter quarantine.

R41-R60 were incorrectly mapped onto the authoritative FSCCL-61 M01-M20
hypotheses in an earlier Stage 2 attempt. That batch was invalidated as
INVALID_STAGE2_MAPPING. This module intentionally exposes no adapter classes
or builder so no caller can bypass policies.build_policy61's fail-closed
registry and accidentally execute the retired mapping.

Authoritative M01-M20 specifications:
  fsccl61/stage2/AUTHORITATIVE_MECHANISMS.md
  fsccl61/stage2/MECHANISM_COMPUTATIONAL_PATHS.md

New mechanisms must be implemented as independent learners, memories,
retrievers, and action policies. They must not import R41-R60 as their
mechanism core.
"""

class InvalidLegacyMechanismMapping(RuntimeError):
    pass


def build_mechanism61(arm: str, *args, **kwargs):
    raise InvalidLegacyMechanismMapping(
        f"{arm!r}: retired R41-R60 adapter mapping is INVALID_STAGE2_MAPPING; "
        "implement the authoritative M01-M20 mechanism independently"
    )
