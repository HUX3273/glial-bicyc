"""Runtime identity, source manifest and activation counters for FSCCL-61."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from collections import Counter
from typing import Dict, Iterable, Mapping, Optional


class IdentityError(RuntimeError):
    pass


def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def git_head(repo: str) -> str:
    out = subprocess.check_output(
        ["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
    if len(out) != 40:
        raise IdentityError(f"bad git HEAD: {out!r}")
    return out


def source_manifest(repo: str, relative_paths: Iterable[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for rel in relative_paths:
        p = os.path.join(repo, rel)
        if not os.path.isfile(p):
            raise IdentityError(f"source file missing: {rel}")
        out[rel] = sha256_file(p)
    return out


def build_identity(
    *,
    requested_arm: str,
    instantiated_arm: str,
    controller_class: str,
    policy_class: str,
    controller_module: str,
    policy_module: str,
    runtime_commit: str,
    manifest: Mapping[str, str],
    effective_config: Mapping[str, str],
    config_hash: str,
) -> Dict:
    return {
        "requested_arm": str(requested_arm),
        "instantiated_arm": str(instantiated_arm),
        "controller_class": str(controller_class),
        "policy_class": str(policy_class),
        "controller_module": str(controller_module),
        "policy_module": str(policy_module),
        "runtime_commit": str(runtime_commit),
        "source_sha256": dict(manifest),
        "effective_config": dict(effective_config),
        "config_hash": str(config_hash),
        "act_count": 0,
        "observe_count": 0,
        "transition_count": 0,
        "intervention_count": 0,
        "mechanism_hook_counts": {},
    }


def check_identity(identity: Mapping, expected: Mapping) -> None:
    for field in ("requested_arm", "instantiated_arm", "controller_class",
                  "policy_class", "controller_module", "policy_module",
                  "runtime_commit", "config_hash"):
        if field in expected and str(identity.get(field)) != str(expected[field]):
            raise IdentityError(
                f"{field} mismatch: got {identity.get(field)!r}, "
                f"expected {expected[field]!r}")
    if identity.get("requested_arm") != identity.get("instantiated_arm"):
        raise IdentityError(
            "requested_arm != instantiated_arm: "
            f"{identity.get('requested_arm')!r} vs "
            f"{identity.get('instantiated_arm')!r}")
    if not identity.get("source_sha256"):
        raise IdentityError("empty source_sha256")


def write_json_atomic(path: str, payload: Mapping) -> None:
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, sort_keys=True, default=str)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def update_identity_counts(path: str, *, act_count: int, observe_count: int,
                           intervention_count: int,
                           hook_counts: Mapping[str, int],
                           transition_count: int = 0) -> None:
    if not path or not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        rec = json.load(f)
    rec.update({
        "act_count": int(act_count),
        "observe_count": int(observe_count),
        "transition_count": int(transition_count),
        "intervention_count": int(intervention_count),
        "mechanism_hook_counts": dict(hook_counts),
    })
    write_json_atomic(path, rec)


def validate_activation(snapshot: Mapping, require_intervention: bool = True,
                        required_hooks: Optional[Iterable[str]] = None) -> None:
    if int(snapshot.get("act_count", 0)) <= 0:
        raise IdentityError("act_count == 0")
    if int(snapshot.get("observe_count", 0)) <= 0:
        raise IdentityError("observe_count == 0")
    hooks = snapshot.get("mechanism_hook_counts") or {}
    if require_intervention and int(snapshot.get("intervention_count", 0)) <= 0:
        if not any(int(v) > 0 for v in hooks.values()):
            raise IdentityError("no applied intervention and no mechanism hook")
    for name in (required_hooks or ()):
        if int(hooks.get(name, 0)) <= 0:
            raise IdentityError(f"mechanism hook never fired: {name}")
