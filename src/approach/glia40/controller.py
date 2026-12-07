"""FSCCL-40 controller and real H6 runtime hooks."""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .policies import BasePolicy40, build_policy40
from .state import (
    CENTER, STATE_DIM, DoseBalancer, FunctionalSignature, SignalLogger,
    StateObserver, Transition40,
)


def _to_numpy(x):
    if hasattr(x, "detach"):
        x = x.detach().cpu().numpy()
    return np.asarray(x, dtype=np.float64)


def _safe(x, default: float = 0.0) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else float(default)
    except Exception:
        return float(default)


class LayerwiseGradientProbe:
    """Real per-layer hooks on ResNet stages; no global-norm substitute."""

    def __init__(self):
        self.handles = []
        self.tag = ""
        self.store: Dict[Tuple[str, str], np.ndarray] = {}
        self.layer_names = ["layer1", "layer2", "layer3", "layer4"]
        self._registered = []

    def attach(self, model) -> None:
        for name in self.layer_names:
            module = getattr(model, name, None)
            if module is None:
                continue
            self._registered.append(name)
            self.handles.append(module.register_forward_hook(self._make_hook(name)))

    def _make_hook(self, name: str):
        def _hook(module, inputs, output):
            tensor = output[0] if isinstance(output, (tuple, list)) else output
            # Prototype construction runs under torch.no_grad(); activations
            # there do not require grad, so skip hook registration.
            if not hasattr(tensor, "register_hook") or not tensor.requires_grad:
                return

            def _grad_hook(grad):
                if self.tag:
                    try:
                        self.store[(name, self.tag)] = (
                            grad.detach().float().reshape(-1).cpu().numpy().copy()
                        )
                    except Exception:
                        pass
                return grad

            tensor.register_hook(_grad_hook)
        return _hook

    def stats(self) -> Dict[str, float]:
        cos, proj, norms = [], [], []
        for name in self._registered:
            a = self.store.get((name, "new"))
            b = self.store.get((name, "old"))
            if a is None or b is None:
                continue
            na = float(np.linalg.norm(a))
            nb = float(np.linalg.norm(b))
            dot = float(np.dot(a, b))
            cos.append(dot / max(na * nb, 1e-12))
            proj.append(min(0.0, dot / max(nb * nb, 1e-12)))
            norms.append(na / max(nb, 1e-12))
        if not cos:
            return {"layer_conflict_mean": 0.0, "layer_conflict_max": 0.0,
                    "layer_conflict_var": 0.0, "layer_norm_ratio": 1.0}
        c = np.asarray(cos, dtype=np.float64)
        return {
            "layer_conflict_mean": float(c.mean()),
            "layer_conflict_max": float(c.max()),
            "layer_conflict_var": float(c.var()),
            "layer_norm_ratio": float(np.mean(norms)) if norms else 1.0,
            "n_layers": float(len(c)),
        }

    def close(self) -> None:
        for h in self.handles:
            try:
                h.remove()
            except Exception:
                pass
        self.handles = []


class Glia40Controller:
    def __init__(self, arm: str, seed: int = 0, log_path: str = "",
                 lr: float = 0.02, eps: float = 0.35, grad_every: int = 4,
                 policy_builder=None, action_center=None):
        self.arm = str(arm).upper()
        builder = policy_builder or build_policy40
        self.policy: BasePolicy40 = builder(self.arm, seed=seed, lr=lr, eps=eps)
        self.observer = StateObserver()
        self.sentinel = FunctionalSignature()
        self.action_center = (
            CENTER.copy() if action_center is None
            else np.asarray(action_center, dtype=np.float64).reshape(3).copy()
        )
        self.dose = DoseBalancer(center=self.action_center)
        self.logger = SignalLogger(log_path)
        self.grad_every = max(1, int(grad_every))
        self.layer_probe = LayerwiseGradientProbe()
        self.last_state = np.zeros(STATE_DIM, dtype=np.float64)
        self._prev_param_vec = None
        self.last_action = self.action_center.copy()
        self.last_action_dict: Dict[str, float] = {
            "distill_mult": self.action_center[0],
            "apg_blend": self.action_center[1],
            "lr_mult": self.action_center[2],
        }
        self.prev_feat: Optional[np.ndarray] = None
        self.prev_loss: Optional[float] = None
        self.prev_acc: Optional[float] = None
        self.prev_margin: Optional[float] = None
        self.pending_conflict = {
            "grad_conflict_cos": 0.0, "grad_conflict_proj": 0.0,
            "g_new_norm": 0.0, "g_old_norm": 0.0,
            "layer_conflict_mean": 0.0, "layer_conflict_max": 0.0,
            "layer_conflict_var": 0.0, "layer_norm_ratio": 1.0,
        }
        self.n_act = 0
        self.n_observe = 0
        self._old_n = 0
        self._task_index_for_log_only = -1
        self.logger.log({"event": "start", "arm": self.arm,
                         "state_dim": STATE_DIM, "needs_grad": self.policy.needs_grad,
                         "weighted_distill": self.policy.weighted_distill})

    # ------------------------------------------------------------- hooks
    def attach_layer_hooks(self, model) -> None:
        self.layer_probe.attach(model)

    @property
    def needs_grad(self) -> bool:
        return bool(self.policy.needs_grad)

    @property
    def weighted_distill(self) -> bool:
        return bool(self.policy.weighted_distill)

    # ------------------------------------------------------------- action
    def act(self, appr, P_np: np.ndarray) -> Dict[str, float]:
        state = self.observer.last_vector.copy()
        replay_applied = bool(getattr(self.policy, "replay_applied_actions", False))
        action = self.policy.act(state)
        if replay_applied:
            # The source bank is the candidate's FINAL applied action log.
            # Re-running DoseBalancer or layer normalisation would transform
            # that bank (DoseBalancer is sequence/order dependent), violating
            # the state-shuffled control's same-multiset contract.
            action = dict(action)
            if os.environ.get("GLIA_FSCCL60_FIXED_ACTION", "").strip():
                raise RuntimeError(
                    "fixed-action override is forbidden during exact action replay")
            self.dose.record_applied_action(action)
        else:
            action = self.dose.balance(action)
            # FSCCL-60 audit control: fixed action in the current base coordinates.
            # Unset by default; used only to verify that the neutral action equals
            # the H6_eff base action before any mechanism comparison.
            _fixed = os.environ.get("GLIA_FSCCL60_FIXED_ACTION", "").strip()
            if _fixed:
                _parts = [float(x) for x in _fixed.split(",") if x.strip()]
                if len(_parts) == 3:
                    action = dict(action)
                    action["distill_mult"], action["apg_blend"], action["lr_mult"] = _parts
            # Preserve optional per-layer allocation; normalise its mean to one so
            # it cannot become an extra global learning-rate budget.
            scales = action.get("layer_scales") if isinstance(action, dict) else None
            if scales is not None:
                try:
                    s = np.asarray(scales, dtype=np.float64).reshape(-1)
                    if s.size == 4 and np.all(np.isfinite(s)):
                        s = np.clip(s, 0.50, 1.50)
                        s = s / max(float(s.mean()), 1e-8)
                        action["layer_scales"] = [float(x) for x in s]
                except Exception:
                    action.pop("layer_scales", None)
        self.last_state = state.copy()
        self.last_action = np.array([
            action["distill_mult"], action["apg_blend"], action["lr_mult"],
        ], dtype=np.float64)
        self.last_action_dict = dict(action)
        self.n_act += 1
        return action

    # --------------------------------------------------------- gradients
    @staticmethod
    def _flatten_grads(grads, params) -> np.ndarray:
        out = []
        for g, p in zip(grads, params):
            if g is None:
                out.append(np.zeros(int(p.numel()), dtype=np.float64))
            else:
                out.append(g.detach().float().reshape(-1).cpu().numpy().astype(np.float64))
        return np.concatenate(out) if out else np.zeros(0, dtype=np.float64)

    def prepare_gradients(self, appr, cls_loss, kd_loss, flat_params,
                          batch_idx: int, features=None) -> None:
        if not self.needs_grad or int(batch_idx) % self.grad_every != 0:
            return
        params = [p for p in flat_params if p.requires_grad]
        if not params:
            return
        import torch
        g_new = g_old = None
        try:
            self.layer_probe.tag = "new"
            g_new = torch.autograd.grad(
                cls_loss, params, retain_graph=True, allow_unused=True)
        except Exception:
            g_new = None
        try:
            if kd_loss is not None and getattr(kd_loss, "requires_grad", False):
                self.layer_probe.tag = "old"
                g_old = torch.autograd.grad(
                    kd_loss, params, retain_graph=True, allow_unused=True)
        except Exception:
            g_old = None
        finally:
            self.layer_probe.tag = ""
        if g_new is None:
            return
        vn = self._flatten_grads(g_new, params)
        vo = (self._flatten_grads(g_old, params) if g_old is not None
              else np.zeros_like(vn))
        gn = float(np.linalg.norm(vn))
        go = float(np.linalg.norm(vo))
        dot = float(np.dot(vn, vo))
        cos = dot / max(gn * go, 1e-12)
        proj = min(0.0, dot / max(go * go, 1e-12))
        rec = {
            "grad_conflict_cos": float(cos),
            "grad_conflict_proj": float(proj),
            "g_new_norm": gn,
            "g_old_norm": go,
        }
        rec.update(self.layer_probe.stats())
        self.pending_conflict = rec

    def apply_layer_scales(self, appr, action: Dict[str, float]) -> None:
        scales = action.get("layer_scales") if isinstance(action, dict) else None
        if not scales:
            return
        try:
            s = np.asarray(scales, dtype=np.float64).reshape(-1)
        except Exception:
            return
        if s.size != 4:
            return
        names = ["layer1.", "layer2.", "layer3.", "layer4."]
        for name, p in appr.model.named_parameters():
            if p.grad is None:
                continue
            for i, prefix in enumerate(names):
                if name.startswith(prefix):
                    p.grad.mul_(float(s[i]))
                    break

    def before_optimizer_step(self, appr) -> None:
        """Optional read-only hook; legacy GLIA-40 controllers do nothing."""
        return None

    def after_optimizer_step(self, appr) -> None:
        """Optional read-only hook; legacy GLIA-40 controllers do nothing."""
        return None

    def _make_transition(self, *, state, action, reward, next_state,
                         outcome, arm, info):
        """Factory hook; legacy controllers retain the original Transition40."""
        return Transition40(
            state=state, action=action, reward=reward, next_state=next_state,
            outcome=outcome, arm=arm, info=info,
        )

    # --------------------------------------------------------- observation
    @staticmethod
    def _feature_mean(features) -> Optional[np.ndarray]:
        if features is None:
            return None
        try:
            return features.detach().float().mean(0).cpu().numpy().astype(np.float64)
        except Exception:
            return None

    @staticmethod
    def _proto_stats(feature_mean: Optional[np.ndarray], means) -> Tuple[float, float]:
        if feature_mean is None or means is None:
            return 0.0, 0.0
        try:
            m = means.detach().float().cpu().numpy().astype(np.float64)
        except Exception:
            try:
                m = np.asarray(means, dtype=np.float64)
            except Exception:
                return 0.0, 0.0
        if m.ndim != 2 or m.shape[0] == 0 or m.shape[1] != feature_mean.shape[0]:
            return 0.0, 0.0
        denom = np.linalg.norm(m, axis=1) * max(float(np.linalg.norm(feature_mean)), 1e-8)
        cos = m @ feature_mean / np.maximum(denom, 1e-8)
        return float(np.max(cos)), float(np.min(np.linalg.norm(m - feature_mean, axis=1)))

    @staticmethod
    def _batch_means(features, targets) -> Optional[np.ndarray]:
        if features is None or targets is None:
            return None
        try:
            f = features.detach().float()
            t = targets.detach().reshape(-1)
            vals = []
            for c in torch_unique(t):
                sel = t == c
                if int(sel.sum()) >= 2:
                    vals.append(f[sel].mean(0).cpu().numpy().astype(np.float64))
            return np.stack(vals, 0) if vals else None
        except Exception:
            return None

    @staticmethod
    def _batch_acc(logits, targets) -> float:
        if logits is None or targets is None:
            return 0.0
        try:
            return float((logits.detach().argmax(1) == targets).float().mean())
        except Exception:
            return 0.0

    @staticmethod
    def _grad_norm(appr, param_groups) -> float:
        m = getattr(appr, "_apg_group_metrics", None)
        if m:
            v = m.get("all", {}).get("grad_norm_preclip")
            if v is not None:
                return _safe(v)
        sq = 0.0
        for group in param_groups:
            for p in group.get("params", []):
                if p.grad is not None:
                    sq += float(p.grad.detach().pow(2).sum())
        return float(sq ** 0.5)

    @staticmethod
    def _update_norm(appr) -> float:
        m = getattr(appr, "_apg_group_metrics", None)
        if m:
            v = m.get("all", {}).get("update_norm")
            if v is not None:
                return _safe(v)
        return 0.0

    @staticmethod
    def _param_norm(appr) -> float:
        sq = 0.0
        for p in appr.model.parameters():
            sq += float(p.detach().pow(2).sum())
        return float(sq ** 0.5)

    def observe(self, appr, *, loss, kd, logits, targets, features,
                P_np: np.ndarray, param_groups, flat_params=None,
                targets_global=None) -> None:
        fmean = self._feature_mean(features)
        means = getattr(appr, "means", None)
        proto_cos, proto_dist = self._proto_stats(fmean, means)
        acc = self._batch_acc(logits, targets)
        batch_means = self._batch_means(features, targets)
        if fmean is not None and self.sentinel.means is not None:
            dist = self.sentinel.margin(fmean.reshape(1, -1))
            base = max(float(self.sentinel.margin_base), 1e-6)
            old_margin = float(np.exp(-dist / base))
        else:
            old_margin = 0.0
        rel_cos, rel_dist = self.sentinel.relation(fmean)
        if fmean is None or self.prev_feat is None:
            feat_drift = 0.0
        else:
            feat_drift = float(np.linalg.norm(fmean - self.prev_feat)
                               / max(float(np.linalg.norm(self.prev_feat)), 1e-8))
        if fmean is not None:
            self.prev_feat = fmean.copy()
        p = np.asarray(P_np, dtype=np.float64) if P_np is not None else np.eye(64)
        p_fro = float(np.linalg.norm(p, ord="fro")) if p.ndim == 2 else 0.0
        p_trace = float(np.trace(p)) if p.ndim == 2 else 0.0
        grad_norm = self._grad_norm(appr, param_groups)
        # Exact realised update norm for this batch.  The APG profile metric is
        # only populated on profile batches, so it cannot serve as a dense
        # state input for R32/R34.
        cur_params = None
        if flat_params:
            cur_params = [p.detach().float().reshape(-1).cpu().numpy().copy()
                          for p in flat_params if p.requires_grad]
        update_norm = 0.0
        if cur_params and self._prev_param_vec is not None and len(cur_params) == len(self._prev_param_vec):
            sq = 0.0
            for p, p0 in zip(cur_params, self._prev_param_vec):
                if p.shape == p0.shape:
                    sq += float(np.sum((p - p0) ** 2))
            update_norm = float(np.sqrt(sq))
        if cur_params:
            self._prev_param_vec = cur_params
        param_norm = self._param_norm(appr)
        loss_ema_before = self.prev_loss if self.prev_loss is not None else float(loss)
        acc_ema_before = self.prev_acc if self.prev_acc is not None else acc
        margin_before = self.prev_margin if self.prev_margin is not None else old_margin
        raw = {
            "loss": _safe(loss), "kd": _safe(kd), "acc": acc,
            "grad_norm": grad_norm, "update_norm": update_norm, "param_norm": param_norm,
            "feat_norm": 0.0 if fmean is None else float(np.linalg.norm(fmean)),
            "feat_drift": feat_drift, "proto_cos": proto_cos, "proto_dist": proto_dist,
            "p_fro": p_fro, "p_trace": p_trace,
            "grad_conflict_cos": self.pending_conflict.get("grad_conflict_cos", 0.0),
            "grad_conflict_proj": self.pending_conflict.get("grad_conflict_proj", 0.0),
            "g_new_norm": self.pending_conflict.get("g_new_norm", 0.0),
            "g_old_norm": self.pending_conflict.get("g_old_norm", 0.0),
            "old_margin": old_margin,
            "proto_relation_cos": rel_cos, "proto_relation_dist": rel_dist,
            "layer_conflict_mean": self.pending_conflict.get("layer_conflict_mean", 0.0),
            "layer_conflict_max": self.pending_conflict.get("layer_conflict_max", 0.0),
            "layer_conflict_var": self.pending_conflict.get("layer_conflict_var", 0.0),
            "prev_distill": float(self.last_action[0]),
            "prev_blend": float(self.last_action[1]),
            "prev_lr": float(self.last_action[2]),
            "loss_ema_before": loss_ema_before,
            "acc_ema_before": acc_ema_before,
            "margin_before": margin_before,
        }
        state = self.observer.build(raw)
        reward, comps = self.observer.outcome(raw, {
            "distill_mult": float(self.last_action[0]),
            "apg_blend": float(self.last_action[1]),
            "lr_mult": float(self.last_action[2]),
        })
        tr = self._make_transition(
            state=self.last_state.copy(),
            action=self.last_action.copy(),
            reward=float(reward),
            next_state=state.copy(),
            outcome=comps,
            arm=self.arm,
            info={
                "loss": _safe(loss), "kd": _safe(kd), "acc": acc,
                "old_margin": old_margin, "proto_cos": proto_cos,
                "proto_dist": proto_dist, "grad_conflict_cos": raw["grad_conflict_cos"],
                "layer_conflict_mean": raw["layer_conflict_mean"],
                "stable": False,
            },
        )
        self.policy.observe(tr)
        self.last_state = state.copy()
        self.prev_loss, self.prev_acc, self.prev_margin = float(loss), acc, old_margin
        self.n_observe += 1
        if self.n_observe % 20 == 0 or self.n_observe <= 5:
            self.logger.log({
                "event": "step", "arm": self.arm, "n": self.n_observe,
                "reward": float(reward), "outcome": comps.tolist(),
                "action": {
                    "distill_mult": float(self.last_action[0]),
                    "apg_blend": float(self.last_action[1]),
                    "lr_mult": float(self.last_action[2]),
                    "layer_scales": self.last_action_dict.get("layer_scales"),
                },
                "dose": self.dose.stats(),
                "state": {k: _safe(v) for k, v in raw.items()},
                "memory": len(self.policy.memory.slow),
                "sentinel": {
                    "old_n": int(0 if self.sentinel.means is None else self.sentinel.means.shape[0]),
                    "margin": float(old_margin),
                },
            })

    # ---------------------------------------------------------- boundaries
    def on_task_boundary(self, appr, task_for_log_only: int = -1) -> None:
        self._task_index_for_log_only = int(task_for_log_only)
        self.observer.on_task_boundary()
        self.policy.on_task_boundary()
        self.prev_feat = None
        self.prev_loss = None
        self.prev_acc = None
        self.prev_margin = None
        try:
            t = int(task_for_log_only)
            old_n = int(appr.task_offset[t]) if t >= 0 else 0
        except Exception:
            old_n = 0
        self._old_n = old_n
        means = getattr(appr, "means", None)
        covs = getattr(appr, "covs", None)
        if old_n > 0 and means is not None:
            self.sentinel.capture(means[:old_n], None if covs is None else covs[:old_n])
        else:
            self.sentinel.capture(None, None)
        self.logger.log({"event": "task_boundary", "task_log_only": int(task_for_log_only),
                         "old_n": int(old_n),
                         "slow_state_norm": float(np.linalg.norm(self.observer.slow))
                         if self.observer.slow is not None else 0.0})

    def on_adaptation(self, before_means, before_covs, after_means, after_covs) -> None:
        """Called after H6 prototype transport; no old images are used."""
        try:
            b = _to_numpy(before_means)
            a = _to_numpy(after_means)
        except Exception:
            return
        if b.ndim != 2 or a.ndim != 2 or b.shape != a.shape or b.shape[0] == 0:
            return
        if self.arm == "R38":
            self.sentinel.transport_from(b, a)
        else:
            self.sentinel.capture(a, after_covs)
        self.logger.log({"event": "transport", "arm": self.arm,
                         "n": int(b.shape[0]),
                         "before_norm": float(np.linalg.norm(b)),
                         "after_norm": float(np.linalg.norm(a))})

    # ------------------------------------------------------ R35 weights
    def sample_distill_weights(self, z_old, z_old_hat, z_new, z_new_hat):
        if not self.weighted_distill:
            return None
        try:
            import torch
            err = ((z_old_hat.detach().float() - z_old.detach().float()) ** 2).mean(1)
            if self.sentinel.means is not None:
                m = torch.as_tensor(self.sentinel.means, dtype=z_old.dtype,
                                    device=z_old.device)
                d = torch.cdist(z_old.detach().float(), m).min(1).values
                err = err * (1.0 + d / max(float(d.mean()), 1e-6))
            w = err / err.mean().clamp_min(1e-8)
            w = w.clamp(0.25, 4.0)
            w = w / w.mean().clamp_min(1e-8)
            return w
        except Exception:
            return None

    def close(self) -> None:
        self.layer_probe.close()
        self.logger.log({"event": "close", "arm": self.arm,
                         "n_act": self.n_act, "n_observe": self.n_observe,
                         "dose": self.dose.stats()})
        self.logger.close()


def torch_unique(x):
    try:
        import torch
        return torch.unique(x)
    except Exception:
        return []
