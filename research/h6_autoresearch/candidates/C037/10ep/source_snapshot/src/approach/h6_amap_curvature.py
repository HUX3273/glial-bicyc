# -*- coding: utf-8 -*-
"""C037: curvature-only A-map optimizer continuity with fresh momentum.

Persistent diagonal second moment of the clipped pre-weight-decay adaptation
gradient crosses task boundaries; heavy-ball momentum always starts fresh at
each boundary.  A per-tensor-relative gain bounded in (0, 2] is applied to the
fresh momentum update:

    v_k   = rho * v_{k-1} + (1 - rho) * g_tilde_k^2
    n_k   = n_{k-1} + 1
    v_hat = v_k / (1 - rho^n_k)
    r     = sqrt(mean_j(v_hat_j))                    (per tensor)
    q     = 2 (r + eps) / (sqrt(v_hat) + r + 2 eps)
    p    <- p - eta * q * m

Uniform or zero second moments recover the parent SGD update exactly (q = 1).
This module only implements the optimizer and pure gain helper; the H6
integration lives in ``approach.bicyc_lebt``.
"""
from __future__ import annotations

import math

import torch

C037_STATE_VERSION = 1
C037_RHO = 0.99
C037_EPS = 1e-8
C037_NONUNIT_TOL = 1e-6


def relative_curvature_gain(v_hat: torch.Tensor, eps: float = C037_EPS) -> torch.Tensor:
    """Return the bounded per-coordinate relative curvature gain ``q``.

    INPUT: v_hat has any parameter shape, is float32, finite, and nonnegative.
    OUTPUT: q with the same shape/device/dtype, detached, 0 < q <= 2.
    """
    if v_hat.ndim < 0:                         # tensor rank check; scalar is allowed
        raise ValueError("invalid v_hat")
    if not bool(torch.isfinite(v_hat).all()):
        raise FloatingPointError("non-finite v_hat")
    if bool((v_hat < 0).any()):
        raise ValueError("negative v_hat")
    if float(eps) <= 0.0:
        raise ValueError("eps must be positive")
    work = v_hat.detach().float()
    r = work.mean().sqrt()                     # scalar; RMS over every coordinate
    q = (2.0 * (r + float(eps))) / (work.sqrt() + r + 2.0 * float(eps))
    if not bool(torch.isfinite(q).all()):
        raise FloatingPointError("non-finite relative curvature gain")
    if bool((q <= 0).any()) or bool((q > 2.0 + 1e-6).any()):
        raise FloatingPointError("relative curvature gain outside (0,2]")
    return q


class CurvatureContinuitySGD(torch.optim.Optimizer):
    """SGD with fresh heavy-ball momentum and persistent diagonal second moment.

    Only ``(v, n)`` entries are exported across adaptation boundaries; the
    momentum buffer and scheduler state always start fresh.
    """

    def __init__(
        self,
        params,
        lr: float,
        momentum: float = 0.9,
        weight_decay: float = 5e-4,
        rho: float = C037_RHO,
        eps: float = C037_EPS,
        curvature_state=None,
    ):
        if float(lr) < 0.0:
            raise ValueError("lr must be nonnegative")
        if not (0.0 <= float(momentum) < 1.0):
            raise ValueError("C037 requires heavy-ball momentum in [0,1)")
        if float(weight_decay) < 0.0:
            raise ValueError("weight_decay must be nonnegative")
        if not (0.0 <= float(rho) < 1.0):
            raise ValueError("rho must be in [0,1)")
        if float(eps) <= 0.0:
            raise ValueError("eps must be positive")

        param_list = list(params)
        if not param_list:
            raise ValueError("empty parameter list")
        defaults = dict(
            lr=float(lr),
            momentum=float(momentum),
            weight_decay=float(weight_decay),
            rho=float(rho),
            eps=float(eps),
        )
        super().__init__(param_list, defaults)

        self._param_keys = {p: f"p{i}" for i, p in enumerate(param_list)}
        self._devices = {p.device for p in param_list}
        if len(self._devices) != 1:
            raise ValueError("C037 adapter parameters must share one device")
        self._diag_device = param_list[0].device
        self._loaded_tensors = 0
        self._steps = 0

        # Detached scalar diagnostics; no .item() synchronization inside steps.
        self._q_min = torch.tensor(float("inf"), dtype=torch.float32, device=self._diag_device)
        self._q_max = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._q_sum = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._q_count = torch.tensor(0, dtype=torch.int64, device=self._diag_device)
        self._nonunit = torch.tensor(0, dtype=torch.int64, device=self._diag_device)
        self._log_gain_abs_sum = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._reference_sq = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)
        self._actual_sq = torch.tensor(0.0, dtype=torch.float32, device=self._diag_device)

        snapshot = curvature_state
        if snapshot is None:
            snapshot = {"format_version": C037_STATE_VERSION, "entries": {}}
        if not isinstance(snapshot, dict):
            raise ValueError("curvature_state must be a dictionary")
        if int(snapshot.get("format_version", -1)) != C037_STATE_VERSION:
            raise ValueError("unsupported C037 curvature-state version")
        entries = snapshot.get("entries", {})
        if not isinstance(entries, dict):
            raise ValueError("C037 entries must be a dictionary")
        expected_keys = set(self._param_keys.values())
        if any(str(key) not in expected_keys for key in entries):
            raise ValueError("unexpected parameter key in C037 state")

        for p in param_list:
            key = self._param_keys[p]
            if key not in entries:
                continue
            entry = entries[key]
            if not isinstance(entry, dict):
                raise ValueError("malformed C037 state entry")
            if tuple(entry.get("shape", ())) != tuple(p.shape):
                raise ValueError(f"C037 shape mismatch for {key}")
            n = int(entry.get("n", 0))
            if n < 1:
                raise ValueError("a persisted C037 entry requires n >= 1")
            v_saved = entry.get("v")
            if not isinstance(v_saved, torch.Tensor):
                raise ValueError("persisted v must be a tensor")
            if tuple(v_saved.shape) != tuple(p.shape):
                raise ValueError(f"C037 tensor shape mismatch for {key}")
            v = v_saved.detach().to(device=p.device, dtype=torch.float32).clone()
            if not bool(torch.isfinite(v).all()) or bool((v < 0).any()):
                raise ValueError("invalid persisted second moment")
            state = self.state[p]
            state["c037_v"] = v
            state["c037_n"] = n
            self._loaded_tensors += 1

    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()

        # PASS 1: collect and validate every active gradient before any mutation.
        active = []
        for group in self.param_groups:
            for p in group["params"]:
                grad = p.grad
                if grad is None:
                    continue
                if grad.is_sparse:
                    raise RuntimeError("C037 does not support sparse gradients")
                g_data = grad.detach()
                if not bool(torch.isfinite(g_data).all()):
                    raise FloatingPointError("non-finite adapter gradient")
                active.append((group, p, g_data))

        if not active:
            return loss

        # PASS 2: all operations below are detached and ordered exactly as written.
        for group, p, g_data in active:
            lr = float(group["lr"])
            mu = float(group["momentum"])
            wd = float(group["weight_decay"])
            rho = float(group["rho"])
            eps = float(group["eps"])
            state = self.state[p]

            # Existing SGD semantics: weight decay enters momentum, not second moment.
            if wd != 0.0:
                g_opt = g_data.add(p.detach(), alpha=wd)
            else:
                g_opt = g_data

            if "momentum_buffer" not in state:
                state["momentum_buffer"] = torch.zeros_like(p)
            m = state["momentum_buffer"]
            m.mul_(mu).add_(g_opt)              # first step m=g_opt; no imported momentum

            if "c037_v" not in state:
                state["c037_v"] = torch.zeros_like(p, dtype=torch.float32)
                state["c037_n"] = 0
            v = state["c037_v"]
            n = int(state["c037_n"])

            g_float = g_data.float()
            v.mul_(rho).addcmul_(g_float, g_float, value=1.0 - rho)
            n += 1
            state["c037_n"] = n
            bias_denominator = 1.0 - math.pow(rho, n)  # Python float64 scalar
            v_hat = v / float(bias_denominator)
            q = relative_curvature_gain(v_hat, eps=eps).to(dtype=m.dtype)

            reference_update = m * lr
            actual_update = reference_update * q
            if not bool(torch.isfinite(actual_update).all()):
                raise FloatingPointError("non-finite C037 parameter update")
            p.add_(actual_update, alpha=-1.0)   # p <- p - lr*q*m

            # Diagnostics describe this same update, not an extra forward/backward pass.
            q_float = q.detach().float()
            self._q_min = torch.minimum(self._q_min, q_float.min())
            self._q_max = torch.maximum(self._q_max, q_float.max())
            self._q_sum += q_float.sum()
            self._q_count += q_float.numel()
            self._nonunit += ((q_float - 1.0).abs() > C037_NONUNIT_TOL).sum()
            self._log_gain_abs_sum += q_float.clamp_min(1e-38).log().abs().sum()
            self._reference_sq += reference_update.detach().float().pow(2).sum()
            self._actual_sq += actual_update.detach().float().pow(2).sum()

        self._steps += 1                         # once per optimizer.step, not per parameter
        return loss

    def export_curvature_state(self):
        entries = {}
        for group in self.param_groups:
            for p in group["params"]:
                state = self.state[p]
                if "c037_v" not in state:
                    continue
                key = self._param_keys[p]
                v = state["c037_v"].detach().to("cpu", dtype=torch.float32).clone()
                n = int(state["c037_n"])
                if n < 1 or not bool(torch.isfinite(v).all()) or bool((v < 0).any()):
                    raise RuntimeError("invalid C037 state at export")
                entries[key] = {"shape": tuple(p.shape), "v": v, "n": n}
        return {"format_version": C037_STATE_VERSION, "entries": entries}

    def diagnostics(self):
        count = int(self._q_count.detach().cpu())
        if count == 0:
            return {
                "steps": int(self._steps),
                "loaded_tensors": int(self._loaded_tensors),
                "nonunit_elements": 0,
                "q_min": 1.0,
                "q_max": 1.0,
                "q_mean": 1.0,
                "log_gain_absmean": 0.0,
                "reference_update_norm": 0.0,
                "actual_update_norm": 0.0,
                "update_norm_ratio": 1.0,
            }
        reference_norm = float(self._reference_sq.detach().cpu().sqrt())
        actual_norm = float(self._actual_sq.detach().cpu().sqrt())
        if reference_norm > 0.0:
            ratio = actual_norm / reference_norm
        else:
            ratio = 1.0 if actual_norm == 0.0 else 0.0
        return {
            "steps": int(self._steps),
            "loaded_tensors": int(self._loaded_tensors),
            "nonunit_elements": int(self._nonunit.detach().cpu()),
            "q_min": float(self._q_min.detach().cpu()),
            "q_max": float(self._q_max.detach().cpu()),
            "q_mean": float((self._q_sum / count).detach().cpu()),
            "log_gain_absmean": float((self._log_gain_abs_sum / count).detach().cpu()),
            "reference_update_norm": reference_norm,
            "actual_update_norm": actual_norm,
            "update_norm_ratio": ratio,
        }
