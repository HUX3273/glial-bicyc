"""Stage 1B artifacts: identity, config precedence, immutable runs."""
from __future__ import annotations

import json
import os
import sys
import tempfile

REPO = os.environ.get("GLIA_FSCCL61_REPO", "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev")
sys.path.insert(0, REPO)

from src.approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, apply_policy61, config_hash, effective_config,
    parse_mechanism_config,
)
from src.approach.glia61.identity import (  # noqa: E402
    IdentityError, build_identity, check_identity, source_manifest,
    validate_activation,
)
from src.approach.glia61.policies import BasePolicy61  # noqa: E402

OUT = os.environ.get("GLIA_FSCCL61_ARTIFACT_DIR", "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b")


def write(name, payload):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    return p


def identity_result():
    manifest = source_manifest(REPO, ["src/approach/glia61/base.py",
                                      "src/approach/glia61/config.py",
                                      "src/approach/glia61/controller.py",
                                      "src/approach/glia61/identity.py",
                                      "src/approach/glia61/policies.py"])
    ident = build_identity(
        requested_arm="R61-TEST", instantiated_arm="R61-TEST",
        controller_class="Glia61Controller", policy_class="BasePolicy61",
        controller_module="src.approach.glia61.controller",
        policy_module="src.approach.glia61.policies",
        runtime_commit="a" * 40, manifest=manifest,
        effective_config=FROZEN_H6_EFF, config_hash=config_hash(FROZEN_H6_EFF))
    cases = []
    check_identity(ident, {})
    cases.append(("valid", "PASS", None))
    for field, value in (("requested_arm", "R61-M99"),
                         ("instantiated_arm", "R61-M99"),
                         ("controller_class", "Glia40Controller"),
                         ("policy_class", "OtherPolicy"),
                         ("runtime_commit", "b" * 40),
                         ("config_hash", "bad")):
        bad = dict(ident); bad[field] = value
        try:
            check_identity(bad, {field: ident[field]})
            cases.append((field, "FAIL_NOT_RAISED", None))
        except IdentityError as e:
            cases.append((field, "PASS", str(e)))
    # requested != instantiated must fail even when both are individually copied.
    bad = dict(ident); bad["requested_arm"] = "R61-M01"
    try:
        check_identity(bad, {})
        cases.append(("requested_vs_instantiated", "FAIL_NOT_RAISED", None))
    except IdentityError as e:
        cases.append(("requested_vs_instantiated", "PASS", str(e)))
    # activation counts: zero intervention is invalid for a normal mechanism run.
    try:
        validate_activation({"act_count": 1, "observe_count": 1,
                             "intervention_count": 0,
                             "mechanism_hook_counts": {"mass": 0}},
                            require_intervention=True, required_hooks=["mass"])
        cases.append(("zero_intervention_normal_run", "FAIL_NOT_RAISED", None))
    except IdentityError as e:
        cases.append(("zero_intervention_normal_run", "PASS", str(e)))
    # zero-intervention equivalence test is explicitly exempt.
    try:
        validate_activation({"act_count": 1, "observe_count": 1,
                             "intervention_count": 0,
                             "mechanism_hook_counts": {"zero_probe": 1}},
                            require_intervention=False, required_hooks=["zero_probe"])
        cases.append(("zero_intervention_exempt", "PASS", None))
    except IdentityError as e:
        cases.append(("zero_intervention_exempt", "FAIL", str(e)))
    all_pass = all(c[1] == "PASS" for c in cases)
    return {"cases": [{"case": c[0], "status": c[1], "detail": c[2]} for c in cases],
            "all_pass": all_pass, "source_sha256": manifest}


def config_result():
    cases = []
    cfg = effective_config({"GLIA_FSCCL61_MECHANISM": "x"})
    cases.append({"case": "frozen_base_preserved",
                  "status": "PASS" if cfg["GLIA_APG_BLEND"] == "0.10" and cfg["GLIA_LAMBDA_BI"] == "2.95" else "FAIL",
                  "apg_blend": cfg["GLIA_APG_BLEND"], "lambda_bi": cfg["GLIA_LAMBDA_BI"]})
    try:
        parse_mechanism_config(json.dumps({"GLIA_APG_BLEND": "0.5"}))
        cases.append({"case": "candidate_cannot_override_h6", "status": "FAIL_NOT_RAISED"})
    except ValueError as e:
        cases.append({"case": "candidate_cannot_override_h6", "status": "PASS", "detail": str(e)})
    try:
        parse_mechanism_config(json.dumps({"GLIA_FSCCL61_X": "1"}))
        cases.append({"case": "mechanism_scoped_key_allowed", "status": "PASS"})
    except Exception as e:
        cases.append({"case": "mechanism_scoped_key_allowed", "status": "FAIL", "detail": str(e)})
    # apply_policy61 must not be bypassed by a pre-set H6 env value.
    old = dict(os.environ)
    try:
        os.environ["GLIA_APG_BLEND"] = "0.99"
        os.environ["GLIA_FSCCL61_CONFIG_HASH"] = ""
        cfg2 = apply_policy61()
        cases.append({"case": "apply_policy_overwrites_stale_env",
                      "status": "PASS" if os.environ["GLIA_APG_BLEND"] == "0.10" else "FAIL",
                      "observed": os.environ["GLIA_APG_BLEND"]})
        cases.append({"case": "config_hash_present",
                      "status": "PASS" if len(os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "")) == 64 else "FAIL",
                      "config_hash": os.environ.get("GLIA_FSCCL61_CONFIG_HASH")})
    finally:
        os.environ.clear(); os.environ.update(old)
    return {"cases": cases, "all_pass": all(c["status"] == "PASS" for c in cases),
            "frozen_h6_eff": FROZEN_H6_EFF,
            "frozen_config_hash": config_hash(FROZEN_H6_EFF)}


def immutable_result():
    sys.path.insert(0, "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/pipeline")
    from run_manager import make_run_id, reserve_run_dir, run_stage
    with tempfile.TemporaryDirectory() as d:
        rid = make_run_id("R61-M01", 0, "a" * 40, "b" * 64, "t")
        p = reserve_run_dir(d, rid)
        second = None
        try:
            reserve_run_dir(d, rid)
        except FileExistsError as e:
            second = str(e)
        staged = run_stage(d, "R61-M02", 1, "a" * 40, "b" * 64, "t2",
                           {"env": {"seed": 1}, "status": "reserved"})
        staged_second = None
        try:
            run_stage(d, "R61-M02", 1, "a" * 40, "b" * 64, "t2", {"status": "again"})
        except FileExistsError as e:
            staged_second = str(e)
        return {"run_id": rid, "created": os.path.isdir(p),
                "second_reserve": "REJECTED" if second else "FAIL_NOT_REJECTED",
                "detail": second,
                "run_stage_created": os.path.isfile(os.path.join(staged, "run_record.json")),
                "run_stage_second": "REJECTED" if staged_second else "FAIL_NOT_REJECTED",
                "run_stage_detail": staged_second,
                "all_pass": bool(second) and bool(staged_second)
                and os.path.isdir(p) and os.path.isfile(os.path.join(staged, "run_record.json"))}


if __name__ == "__main__":
    out = {"identity": identity_result(), "config": config_result(),
           "immutable": immutable_result()}
    write("identity_test.json", out["identity"])
    write("effective_config_test.json", out["config"])
    write("immutable_run_test.json", out["immutable"])
    print(json.dumps({k: v.get("all_pass") for k, v in out.items()}, indent=1))
