"""Current-objective-aligned SGD momentum transport for H6 A-map adapters.

Only momentum buffers cross an adaptation boundary.  Fresh optimizer parameter
 groups and scheduler state are never overwritten.  The first current-pair
gradient decides whether the inherited velocity is locally descent-aligned;
conflicting velocity is discarded exactly on that first update.
"""
from __future__ import annotations

import math

import torch


class BoundaryMomentumTransport:
    """Gate one fresh adapter optimizer with a previous terminal SGD velocity."""

    def __init__(self, optimizer, saved_state, route):
        self.optimizer = optimizer
        self.saved_state = saved_state
        self.route = str(route)
        self.params = [p for group in optimizer.param_groups for p in group["params"]]
        self.initial = [p.detach().clone() for p in self.params]
        self._gate_done = False
        self.record = {
            "route": self.route,
            "executed": 0,
            "reason": "not_executed",
            "previous_available": 0,
            "alignment_dot": 0.0,
            "alignment_cos": 0.0,
            "gradient_norm": 0.0,
            "saved_momentum_norm": 0.0,
            "gain": 0.0,
            "installed_norm": 0.0,
            "installed_buffers": 0,
            "aligned_momentum_applied": 0,
        }

    @staticmethod
    def capture_state(optimizer):
        """Capture finite momentum buffers on CPU, retaining parameter layout."""
        groups = []
        count = 0
        norm_sq = 0.0
        for group in optimizer.param_groups:
            entries = []
            for param in group["params"]:
                buffer = optimizer.state.get(param, {}).get("momentum_buffer")
                if not torch.is_tensor(buffer) or not bool(torch.isfinite(buffer).all()):
                    entries.append(None)
                    continue
                value = buffer.detach().to(device="cpu", dtype=torch.float32).clone()
                entries.append({"shape": tuple(param.shape), "value": value})
                count += 1
                norm_sq += float(value.pow(2).sum())
            groups.append(entries)
        return {
            "groups": groups,
            "buffers": int(count),
            "momentum_norm": float(norm_sq ** 0.5),
        }

    def _compatible_buffers(self):
        saved = self.saved_state
        if not isinstance(saved, dict) or not isinstance(saved.get("groups"), list):
            return None
        groups = saved["groups"]
        if len(groups) != len(self.optimizer.param_groups):
            return None
        buffers = []
        for entries, group in zip(groups, self.optimizer.param_groups):
            if not isinstance(entries, list) or len(entries) != len(group["params"]):
                return None
            for entry, param in zip(entries, group["params"]):
                if entry is None:
                    buffers.append(None)
                    continue
                if not isinstance(entry, dict) or tuple(entry.get("shape", ())) != tuple(param.shape):
                    return None
                value = entry.get("value")
                if not torch.is_tensor(value) or tuple(value.shape) != tuple(param.shape):
                    return None
                if not bool(torch.isfinite(value).all()):
                    return None
                buffers.append(value)
        return buffers

    def gate(self, current_gradients):
        """Install ``clip(cos(g, v), 0, 1) * v`` before the first real step.

        ``current_gradients`` must be obtained with ``torch.autograd.grad`` from
        the current-pair MSE only.  No ``.grad`` field is read or modified here.
        """
        if self._gate_done:
            raise RuntimeError("C020 momentum gate may execute only once per adaptation")
        self._gate_done = True
        self.record["executed"] = 1
        grads = list(current_gradients)
        if len(grads) != len(self.params):
            self.record["reason"] = "gradient_layout_mismatch"
            return self.record
        buffers = self._compatible_buffers()
        if buffers is None:
            self.record["reason"] = ("no_previous_boundary" if self.saved_state is None
                                     else "incompatible_previous_state")
            return self.record
        self.record["previous_available"] = 1

        dot = 0.0
        grad_norm_sq = 0.0
        saved_norm_sq = 0.0
        for grad, value in zip(grads, buffers):
            if grad is not None:
                if not torch.is_tensor(grad) or not bool(torch.isfinite(grad).all()):
                    self.record["reason"] = "nonfinite_current_gradient"
                    return self.record
                grad_norm_sq += float(grad.detach().float().pow(2).sum())
            if value is not None:
                saved_norm_sq += float(value.float().pow(2).sum())
            if grad is not None and value is not None:
                aligned_value = value.to(device=grad.device, dtype=grad.dtype)
                dot += float((grad.detach().float() * aligned_value.float()).sum())
        grad_norm = grad_norm_sq ** 0.5
        saved_norm = saved_norm_sq ** 0.5
        self.record["alignment_dot"] = float(dot)
        self.record["gradient_norm"] = float(grad_norm)
        self.record["saved_momentum_norm"] = float(saved_norm)
        if grad_norm <= 0.0 or saved_norm <= 0.0:
            self.record["reason"] = "degenerate_zero_norm"
            return self.record

        cosine = dot / (grad_norm * saved_norm + 1e-12)
        gain = min(1.0, max(0.0, cosine))
        self.record["alignment_cos"] = float(cosine)
        self.record["gain"] = float(gain)
        if gain <= 0.0:
            self.record["reason"] = "conflicting_objective"
            return self.record

        installed = 0
        for param, value in zip(self.params, buffers):
            if value is None:
                continue
            self.optimizer.state[param]["momentum_buffer"] = (
                gain * value.to(device=param.device, dtype=param.dtype))
            installed += 1
        self.record["installed_buffers"] = int(installed)
        self.record["installed_norm"] = float(gain * saved_norm)
        self.record["reason"] = "aligned"
        return self.record

    def finish(self, optimizer, optimizer_steps, last_current_pair_loss):
        """Return serialized effect evidence and the next boundary's saved state."""
        if optimizer is not self.optimizer:
            raise ValueError("C020 finish received a different optimizer")
        if not self._gate_done:
            raise RuntimeError("C020 momentum gate did not execute before finish")
        norm_sq = 0.0
        for param, initial in zip(self.params, self.initial):
            norm_sq += float((param.detach().float() - initial.float()).pow(2).sum())
        next_state = self.capture_state(optimizer)
        applied = int(float(self.record["installed_norm"]) > 0.0 and int(optimizer_steps) > 0)
        self.record.update({
            "optimizer_steps": int(optimizer_steps),
            "last_current_pair_loss": float(last_current_pair_loss),
            "a_parameter_update_norm": float(norm_sq ** 0.5),
            "captured_buffers": int(next_state["buffers"]),
            "captured_momentum_norm": float(next_state["momentum_norm"]),
            "aligned_momentum_applied": applied,
        })
        numeric = [v for v in self.record.values() if isinstance(v, float)]
        if not all(math.isfinite(v) for v in numeric):
            raise RuntimeError("C020 produced non-finite momentum telemetry")
        return dict(self.record), next_state
