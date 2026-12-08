"""FSCCL-61 controller: H6_eff base action + runtime self-audit."""
from __future__ import annotations

import json
import os
from collections import Counter
from typing import Dict

import numpy as np

from ..glia40.controller import Glia40Controller
from .base import ACTION_KEYS, BASE_ACTION, BASE_ACTION_VEC, action_delta
from .action_schema import (SCALAR_KEYS, LAYER_KEY, LAYER_BASE, is_neutral_full,
                            action_to_full_vec, schema_fingerprint,
                            project_layer_scales)
from .transition import (Transition61, STATE_SCHEMA,
                         STATE_SCHEMA_FINGERPRINT)
from .signals import (class_batch_summaries, layer_gradient_summaries,
                      functional_margin_jacobian_sketch, signed_hash_sketch)
from .m07_contract import M07_POLICY, m07_realised_layer_dose
from .config import effective_config, config_hash, parse_mechanism_config
from .identity import (IdentityError, build_identity, check_identity, git_head,
                       source_manifest, update_identity_counts,
                       write_json_atomic)
from .policies import build_policy61

_MANIFEST_FILES = (
    "src/approach/glia61/base.py",
    "src/approach/glia61/action_schema.py",
    "src/approach/glia61/config.py",
    "src/approach/glia61/controller.py",
    "src/approach/glia61/identity.py",
    "src/approach/glia61/mechanisms.py",
    "src/approach/glia61/mechanism_base.py",
    "src/approach/glia61/mechanism_advanced.py",
    "src/approach/glia61/policies.py",
    "src/approach/glia61/trace.py",
    "src/approach/glia61/transition.py",
    "src/approach/glia61/m07_contract.py",
    "src/approach/glia61/signals.py",
    "src/approach/bicyc_apg.py",
    "src/approach/bicyc_lebt.py",
    "src/approach/bicyc_lebt_apg.py",
    "src/approach/glia40/controller.py",
    "src/approach/glia40/state.py",
    "src/approach/ar_policy.py",
    "fsccl61/pipeline/aggregate61.py",
    "fsccl61/pipeline/transition_audit.py",
    "fsccl61/pipeline/selector61.py",
    "fsccl61/pipeline/behavior_audit.py",
    "fsccl61/pipeline/run_manager.py",
)


class Glia61Controller(Glia40Controller):
    def __init__(self, arm: str, seed: int = 0, log_path: str = "",
                 lr: float = 0.02, eps: float = 0.0, grad_every: int = 4):
        arm = str(arm).upper()
        if not arm.startswith("R61-"):
            raise IdentityError(f"FSCCL-61 arm must start with R61-, got {arm!r}")
        super().__init__(
            arm=arm,
            seed=seed,
            log_path=log_path,
            lr=lr,
            eps=eps,
            grad_every=grad_every,
            policy_builder=build_policy61,
            action_center=BASE_ACTION_VEC,
        )
        self.requested_arm = os.environ.get("GLIA_FSCCL61_ARM", arm).strip().upper()
        if self.requested_arm != self.arm:
            raise IdentityError(
                f"requested_arm != instantiated_arm: {self.requested_arm!r} vs {self.arm!r}")
        self.act_count = 0
        self.observe_count = 0
        self.intervention_count = 0
        self.hook_counts: Counter = Counter()
        # Stage 1D: every act writes one line to the real action log.  The
        # behaviour audit and the state-shuffled replay bank are built from
        # this file only; there is no synthetic substitute.
        self.action_log_path = os.environ.get("GLIA_FSCCL61_ACTION_LOG", "").strip()
        self.action_log_count = 0
        self._task_idx = -1
        if self.action_log_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.action_log_path)),
                        exist_ok=True)
        self.run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
        self.transition_log_path = os.environ.get(
            "GLIA_FSCCL61_TRANSITION_LOG", "").strip()
        if not self.transition_log_path and self.run_dir:
            self.transition_log_path = os.path.join(self.run_dir, "transitions61.jsonl")
        if self.transition_log_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.transition_log_path)),
                        exist_ok=True)
        self.transition_count = 0
        self._last_transition = None
        self._pre_step_layer_samples = {}
        self._pending_layer_update_signals = {}
        self.identity_path = (
            os.path.join(self.run_dir, "runtime_identity.json") if self.run_dir else "")
        self.repo = os.environ.get("GLIA_FSCCL61_REPO", os.getcwd()).strip()
        self.runtime_commit = os.environ.get("GLIA_FSCCL61_RUNTIME_COMMIT", "").strip()
        if not self.runtime_commit:
            self.runtime_commit = git_head(self.repo)
        manifest = source_manifest(self.repo, _MANIFEST_FILES)
        # Identity must attest the complete applied configuration, not only
        # the frozen H6_eff base. Reconstruct it from the same validated
        # mechanism JSON consumed by apply_policy61(), then cross-check the
        # serialized config/hash written by the runner.
        mechanism_cfg = parse_mechanism_config()
        cfg = effective_config(mechanism_cfg)
        computed_hash = config_hash(cfg)
        declared_hash = os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "").strip()
        if declared_hash and declared_hash != computed_hash:
            raise IdentityError(
                "GLIA_FSCCL61_CONFIG_HASH does not match the complete effective config")
        declared_cfg = os.environ.get("GLIA_FSCCL61_EFFECTIVE_CONFIG", "").strip()
        if declared_cfg:
            try:
                parsed_declared_cfg = json.loads(declared_cfg)
            except json.JSONDecodeError as exc:
                raise IdentityError("GLIA_FSCCL61_EFFECTIVE_CONFIG is invalid JSON") from exc
            if parsed_declared_cfg != cfg:
                raise IdentityError(
                    "GLIA_FSCCL61_EFFECTIVE_CONFIG does not match validated runtime config")
        h = declared_hash or computed_hash
        self.identity = build_identity(
            requested_arm=self.requested_arm,
            instantiated_arm=self.arm,
            controller_class=self.__class__.__name__,
            policy_class=self.policy.__class__.__name__,
            controller_module=self.__class__.__module__,
            policy_module=self.policy.__class__.__module__,
            runtime_commit=self.runtime_commit,
            manifest=manifest,
            effective_config=cfg,
            config_hash=h,
        )
        # Stage 2: research mechanisms live in glia61.mechanisms, while the
        # audit controls stay in glia61.policies.  Both modules are explicit
        # allow-listed identities; an unknown module is still a hard failure.
        policy_module = self.policy.__class__.__module__
        if policy_module not in ("approach.glia61.policies",
                                 "approach.glia61.mechanisms",
                                 "approach.glia61.mechanism_advanced"):
            raise IdentityError(f"unexpected policy module: {policy_module!r}")
        check_identity(self.identity, {
            "requested_arm": self.requested_arm,
            "instantiated_arm": self.arm,
            "controller_class": "Glia61Controller",
            "policy_class": self.policy.__class__.__name__,
            "controller_module": "approach.glia61.controller",
            "policy_module": policy_module,
            "runtime_commit": self.runtime_commit,
            "config_hash": h,
        })
        if self.identity_path:
            write_json_atomic(self.identity_path, self.identity)
        self.logger.log({
            "event": "identity",
            "requested_arm": self.requested_arm,
            "instantiated_arm": self.arm,
            "controller_class": self.__class__.__name__,
            "policy_class": self.policy.__class__.__name__,
            "controller_module": self.__class__.__module__,
            "policy_module": self.policy.__class__.__module__,
            "runtime_commit": self.runtime_commit,
            "config_hash": h,
        })

    def act(self, appr, P_np: np.ndarray) -> Dict[str, float]:
        action = super().act(appr, P_np)
        replay_applied = bool(getattr(self.policy, "replay_applied_actions", False))
        if (isinstance(action, dict) and action.get(LAYER_KEY) is not None
                and not replay_applied):
            action = dict(action)
            action[LAYER_KEY] = project_layer_scales(action[LAYER_KEY])
            # Transition61 and action.jsonl must contain the action that the
            # optimizer will actually consume, not the pre-projection request.
            self.last_action_dict = dict(action)
        self.act_count += 1
        for name in getattr(self.policy, "last_hooks", []) or []:
            self.hook_counts[str(name)] += 1
        # Stage 1E: neutrality is decided over the FULL 7-component schema,
        # not just the three scalars.  A layer_scales-only intervention must
        # count as a real intervention, otherwise M12-style mechanisms that
        # only reshape the per-layer gradient allocation would be invisible.
        full_vec = action_to_full_vec(action, "controller.act")
        not_neutral = not is_neutral_full(full_vec)
        if not_neutral:
            self.intervention_count += 1
            self.logger.log({
                "event": "intervention",
                "n": self.act_count,
                "action": action,
                "delta": action_delta(action),
                "layer_scales": action.get(LAYER_KEY, list(LAYER_BASE)),
                "full_vec": full_vec,
                "schema": schema_fingerprint(),
            })
        self._write_action_log(action, neutral=not not_neutral)
        return action

    def _write_action_log(self, action: Dict[str, float], neutral: bool) -> None:
        """One line per act; the only source for the behaviour audit.

        Stage 1E: the FULL 7-component action is always written.  If a
        mechanism does not use layer_scales, the explicit neutral allocation
        [1,1,1,1] is recorded -- the dimension is never silently omitted.
        """
        if not self.action_log_path:
            return
        self.action_log_count += 1
        full_vec = action_to_full_vec(action, "controller._write_action_log")
        record = {
            "n": self.action_log_count,
            "task": int(self._task_idx),
            "action": {key: float(action.get(key, BASE_ACTION[key]))
                       for key in SCALAR_KEYS},
            "layer_scales": [float(x) for x in full_vec[3:]],
            "neutral": bool(neutral),
            "schema": schema_fingerprint(),
        }
        with open(self.action_log_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    def on_task_boundary(self, appr, task_for_log_only: int = -1) -> None:
        self._task_idx = int(task_for_log_only)
        super().on_task_boundary(appr, task_for_log_only)

    def prepare_gradients(self, appr, cls_loss, kd_loss, flat_params,
                          batch_idx: int, features=None) -> None:
        """Prevent sampled activation gradients leaking into later batches."""
        self.layer_probe.store.clear()
        self._pending_feature_gradient_sketch = None
        self._pending_kd_feature_gradient_sketch = None
        self.pending_conflict = {
            "grad_conflict_cos": 0.0, "grad_conflict_proj": 0.0,
            "g_new_norm": 0.0, "g_old_norm": 0.0,
            "layer_conflict_mean": 0.0, "layer_conflict_max": 0.0,
            "layer_conflict_var": 0.0, "layer_norm_ratio": 1.0,
        }
        super().prepare_gradients(appr, cls_loss, kd_loss, flat_params, batch_idx,
                                  features=features)
        if any(v is not None and len(v) > 0 for v in self.layer_probe.store.values()):
            self.hook_counts["layer_gradient_probe"] += 1
        if (self.needs_grad and int(batch_idx) % self.grad_every == 0
                and features is not None):
            import torch
            try:
                total_feature_loss = cls_loss + kd_loss if kd_loss is not None else cls_loss
                grad_total = torch.autograd.grad(
                    total_feature_loss, features, retain_graph=True, allow_unused=True
                )[0]
                if grad_total is not None:
                    pooled = grad_total.detach().reshape(
                        -1, int(grad_total.shape[-1])).mean(dim=0)
                    if int(pooled.numel()) == 64:
                        self._pending_feature_gradient_sketch = signed_hash_sketch(
                            pooled.float().cpu().numpy().astype(np.float64), 64
                        )
                        self.hook_counts["functional_feature_gradient"] += 1
            except Exception:
                self._pending_feature_gradient_sketch = None
            if kd_loss is not None and getattr(kd_loss, "requires_grad", False):
                try:
                    grad_kd = torch.autograd.grad(
                        kd_loss, features, retain_graph=True, allow_unused=True
                    )[0]
                    if grad_kd is not None:
                        pooled_kd = grad_kd.detach().reshape(
                            -1, int(grad_kd.shape[-1])).mean(dim=0)
                        if int(pooled_kd.numel()) == 64:
                            self._pending_kd_feature_gradient_sketch = signed_hash_sketch(
                                pooled_kd.float().cpu().numpy().astype(np.float64), 64
                            )
                            self.hook_counts["functional_kd_feature_gradient"] += 1
                except Exception:
                    self._pending_kd_feature_gradient_sketch = None

    def before_optimizer_step(self, appr, samples_per_parameter: int = 32) -> None:
        """Snapshot deterministic parameter coordinates after action scaling.

        Four device-to-host transfers are used (one per ResNet stage), rather
        than synchronising once per parameter tensor.  This hook is read-only:
        it does not touch gradients, optimizer state, or RNG.
        """
        import torch
        self._pre_step_layer_samples = {}
        prefixes = ("layer1", "layer2", "layer3", "layer4")
        named = dict(appr.model.named_parameters())
        for layer in prefixes:
            entries, chunks = [], []
            for name, param in named.items():
                if not param.requires_grad or not name.startswith(layer + "."):
                    continue
                n = int(param.numel())
                if n <= 0:
                    continue
                take = min(max(1, int(samples_per_parameter)), n)
                idx = np.linspace(0, n - 1, num=take, dtype=np.int64)
                tidx = torch.as_tensor(idx, dtype=torch.long, device=param.device)
                chunks.append(param.detach().reshape(-1).index_select(0, tidx))
                entries.append((name, idx))
            if chunks:
                before = torch.cat(chunks).detach().float().cpu().numpy().astype(np.float64)
                self._pre_step_layer_samples[layer] = (entries, before)

    def after_optimizer_step(self, appr) -> None:
        """Measure realised sampled parameter deltas after optimizer.step()."""
        import torch
        params = dict(appr.model.named_parameters())
        out = {}
        for layer in ("layer1", "layer2", "layer3", "layer4"):
            saved = self._pre_step_layer_samples.get(layer)
            chunks = []
            if saved is not None:
                entries, before = saved
                for name, idx in entries:
                    param = params.get(name)
                    if param is None:
                        continue
                    tidx = torch.as_tensor(idx, dtype=torch.long, device=param.device)
                    chunks.append(param.detach().reshape(-1).index_select(0, tidx))
            if chunks:
                after = torch.cat(chunks).detach().float().cpu().numpy().astype(np.float64)
                delta = after - before
            else:
                delta = np.zeros(0, dtype=np.float64)
            out[layer] = {
                "sampled_parameter_update_count": int(delta.size),
                "sampled_parameter_update_norm": float(np.linalg.norm(delta)),
                "sampled_parameter_update_rms": (
                    float(np.sqrt(np.mean(delta ** 2))) if delta.size else 0.0
                ),
                "parameter_update_sketch": (
                    signed_hash_sketch(delta, 16).tolist() if delta.size else None
                ),
                "parameter_update_observed": bool(delta.size),
            }
        self._pending_layer_update_signals = out
        if any(v.get("parameter_update_observed", False) for v in out.values()):
            self.hook_counts["sampled_parameter_update"] = (
                int(self.hook_counts.get("sampled_parameter_update", 0)) + 1
            )
        self._pre_step_layer_samples = {}

    def _make_transition(self, *, state, action, reward, next_state,
                         outcome, arm, info):
        """Build the FSCCL-61 experience after the H6 optimizer step."""
        full_action = action_to_full_vec(self.last_action_dict,
                                         "Glia61Controller.transition")
        outcome_full = np.asarray(outcome, dtype=np.float64).reshape(5).copy()
        layer_regularizer = float(np.mean((np.asarray(full_action[3:], dtype=np.float64)
                                           - 1.0) ** 2))
        outcome_full[3] += layer_regularizer
        reward_full = float(np.clip(float(reward) - 0.02 * layer_regularizer,
                                    -1.0, 1.0))
        outcome_full[4] = reward_full
        transition_info = dict(info or {})
        transition_info["layer_action_regularizer"] = layer_regularizer
        intervention = getattr(self.policy, "last_intervention_record", None)
        if intervention is not None:
            intervention_record = dict(intervention)
            if intervention_record.get("policy") == M07_POLICY:
                # Bind the intervention record to the canonical action that
                # the optimizer actually consumed, not the pre-projection request.
                intervention_record["realised_dose"] = m07_realised_layer_dose(
                    full_action, int(intervention_record["dimension"]))
            transition_info["mechanism_intervention"] = intervention_record
        transition_info.update({
            "outcome_kind": "training_batch_proxy",
            "state_schema": STATE_SCHEMA,
            "state_schema_fingerprint": STATE_SCHEMA_FINGERPRINT,
            "action_schema": schema_fingerprint(),
            "class_signal_source": "current_training_batch_only",
            "jacobian_semantics": "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
            "feature_gradient_semantics": "current_batch_total_loss_gradient_wrt_feature_mean_v1",
            "kd_feature_gradient_semantics": "current_batch_kd_gradient_wrt_feature_mean_v1",
            "current_margin_proxy_jacobian_sketch": (
                None if getattr(self, "_pending_margin_proxy_jacobian", None) is None
                else self._pending_margin_proxy_jacobian.tolist()
            ),
        })
        tr = Transition61(
            state=state,
            action=full_action,
            reward=reward_full,
            next_state=next_state,
            outcome=outcome_full,
            arm=arm,
            info=transition_info,
            layer_signals={
                layer: {
                    **getattr(self, "_pending_layer_signals", {}).get(layer, {}),
                    **getattr(self, "_pending_layer_update_signals", {}).get(layer, {}),
                }
                for layer in ("layer1", "layer2", "layer3", "layer4")
            },
            class_signals=getattr(self, "_pending_class_signals", {}),
            gradient_sketch=getattr(self, "_pending_gradient_sketch", None),
            jacobian_sketch=getattr(self, "_pending_margin_proxy_jacobian", None),
            feature_gradient_sketch=getattr(
                self, "_pending_feature_gradient_sketch", None),
            kd_feature_gradient_sketch=getattr(
                self, "_pending_kd_feature_gradient_sketch", None),
        )
        self._last_transition = tr
        return tr

    def observe(self, appr, **kwargs) -> None:
        # Global dataset labels are supplied separately from task-local labels
        # used by the current classifier loss.  They are transiently reduced
        # to per-class statistics; no label sequence or sample is retained.
        targets_global = kwargs.pop("targets_global", None)
        self._pending_class_signals = class_batch_summaries(
            kwargs.get("logits"), kwargs.get("targets"), targets_global,
            kwargs.get("features"),
        )
        self._pending_layer_signals, self._pending_gradient_sketch = \
            layer_gradient_summaries(self.layer_probe.store,
                                     self.layer_probe._registered)
        means = getattr(appr, "means", None)
        self._pending_margin_proxy_jacobian = functional_margin_jacobian_sketch(
            kwargs.get("features"), means,
        )
        if self._pending_margin_proxy_jacobian is not None:
            self.hook_counts["functional_margin_jacobian"] += 1
        super().observe(appr, **kwargs)
        self.observe_count += 1
        tr = self._last_transition
        if tr is not None and self.transition_log_path:
            with open(self.transition_log_path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(tr.to_record(), sort_keys=True,
                                         separators=(",", ":")) + "\n")
            self.transition_count += 1

    def flush_identity(self) -> dict:
        snapshot = {
            "act_count": self.act_count,
            "observe_count": self.observe_count,
            "transition_count": self.transition_count,
            "intervention_count": self.intervention_count,
            "mechanism_hook_counts": dict(self.hook_counts),
        }
        if self.identity_path:
            update_identity_counts(
                self.identity_path,
                act_count=self.act_count,
                observe_count=self.observe_count,
                transition_count=self.transition_count,
                intervention_count=self.intervention_count,
                hook_counts=dict(self.hook_counts),
            )
        self.logger.log({"event": "counters", **snapshot})
        return snapshot

    def close(self) -> None:
        zero_mode = os.environ.get("GLIA_FSCCL61_ZERO_INTERVENTION", "0") == "1"
        snapshot = self.flush_identity()
        if getattr(self.policy, "mechanism_id", "") == "M07" and self.run_dir:
            diagnostics = self.policy.diagnostics()
            diagnostics.update({
                "arm": self.arm,
                "policy_class": self.policy.__class__.__name__,
                "runtime_commit": self.runtime_commit,
                "config_hash": self.identity.get("config_hash"),
                "act_count": int(self.act_count),
                "observe_count": int(self.observe_count),
                "transition_count": int(self.transition_count),
            })
            write_json_atomic(
                os.path.join(self.run_dir, "m07_diagnostics.json"), diagnostics)
            accounting = diagnostics.get("credit_accounting", {})
            if (not accounting.get("accounting_valid")
                    or int(accounting.get("queued_actions", -1)) != self.act_count
                    or int(accounting.get("credited_actions", -1))
                       + int(accounting.get("right_censored_actions", -1))
                       != self.act_count):
                raise IdentityError(
                    "INVALID_M07_CREDIT_ACCOUNTING: "
                    + json.dumps(accounting, sort_keys=True))
        if self.transition_log_path and self.transition_count != self.observe_count:
            raise IdentityError(
                "INVALID_TRANSITION_LOG_COUNT: "
                f"{self.transition_count} logged vs {self.observe_count} observed"
            )
        if self.action_log_path and self.action_log_count != self.act_count:
            raise IdentityError(
                "INVALID_ACTION_LOG_COUNT: "
                f"{self.action_log_count} logged vs {self.act_count} acts"
            )
        if self.act_count != self.observe_count:
            raise IdentityError(
                "INVALID_ACT_OBSERVE_COUNT: "
                f"{self.act_count} acts vs {self.observe_count} observations"
            )
        if not zero_mode:
            # A mechanism may correctly choose the neutral action when no
            # historical hazard is retrieved.  That is a valid negative
            # candidate, not a corrupt run.  Require real policy hooks here;
            # the selector's fixed-base behavior audit decides whether the
            # mechanism actually changed the applied update.
            if not any(int(v) > 0 for v in self.hook_counts.values()):
                raise IdentityError("INVALID_NO_MECHANISM_HOOK: no policy hook fired")
            for name in getattr(self.policy, "required_hooks", ()) or ():
                if self.hook_counts.get(name, 0) <= 0:
                    raise IdentityError(f"INVALID_NO_MECHANISM_HOOK: required hook {name} never fired")
        self.logger.log({"event": "close_audit", **snapshot, "zero_mode": zero_mode,
                         "action_log": self.action_log_path,
                         "action_log_count": self.action_log_count})
        super().close()
