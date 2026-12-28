# -*- coding: utf-8 -*-
"""C086 DRF — drift-triggered APG operator refresh.

Scientific object
-----------------
APG keeps a PSD activity covariance ``K`` (EMA of event-gated batch feature
covariances) and derives the plastic-channel routing operator::

    P = (I + beta K)^(-1/2) + free_gain * F(K),
    F = (I - Q_c) (I - U_topk U_topk^T) (I - Q_c)

which is applied to the feature tensor before the CE / anti-collapse loss:
``features_cls = route_gradient(features, P)`` (identity forward, gradient
right-multiplied by ``P``).  The operator is rebuilt from the current ``K`` on
a fixed batch-step cadence (``refresh = GLIA_APG_REFRESH = 10`` batches,
frozen H6 value).

Within a task the backbone keeps training, so the 64-D feature frame drifts.
Between two fixed-cadence rebuilds the shield direction ``U_topk`` and the
metric ``(I + beta K)^(-1/2)`` describe an older iterate, not the batch whose
CE gradient is being routed.  On P3 the chain has 19 boundaries and 15
LEBT-routed boundaries (vs 5 on P0), so the frame motion accumulates along the
chain.  The repository carries a ``DriftAdaptiveRefresher`` class
(``h6_invariant_ops.py``) and a ``use_drift_refresh`` config field, but
``refresh_due`` has no caller in ``src/`` and every candidate in the current
lineage sets ``use_drift_refresh=False``: the drift-triggered refresh was
never wired into the training loop.

Mechanism
---------
Measure the **frame motion itself** on a fixed probe set (the first
``P`` training images of the task): at the end of each batch, evaluate the
post-step backbone on the same probe images (eval mode, no grad, no BN
running-stat update, no RNG) and compare the unit-normalised probe features
with the probe features stored at the last operator rebuild::

    u_now   = normalize(f_theta(x_probe))
    u_anchor = normalize(f_theta_ref(x_probe))       (same probe inputs)
    d_b     = mean_i || u_now[i] - u_anchor[i] ||    in [0, 2]  (chord distance)

Because both vectors are evaluated on the *same inputs*, ``d_b`` isolates
weight-space frame motion from batch-to-batch sample variance.  Accumulate
``cum <- cum + d_b``; after at least ``drf_min_steps`` batches since the last
rebuild, rebuild the operator as soon as ``cum >= drf_chord_threshold``
(``drf_max_steps`` is a safety upper bound).  The anchor is reset whenever the
operator is rebuilt — either by the parent fixed cadence or by the drift
trigger — so the drift clock always measures staleness since the last rebuild.
The fixed cadence inside ``APG.form`` is left untouched: DRF can only add
rebuilds when the frame moves fast, never remove the parent rebuilds.

Properties:
  * same-input probe => d_b measures frame motion, not sample variance;
  * when the frame is stationary (d_b = 0) no drift rebuild fires and the
    parent fixed-cadence trajectory is recovered exactly;
  * the trigger depends only on the current model and a fixed probe drawn
    from the current task's own training stream (no task index, class count,
    protocol literal, label, future information or stored old-class
    statistics);
  * the APG state ``K``, the operator formula, the support prior (C014/C015),
    the routing equation, the loss, the LEBT routers and the readout are all
    unchanged.

Telemetry counters emitted per task as an ``h6_c086_drf`` record:
``drf_active``, ``drf_steps``, ``drf_events`` (extra rebuilds triggered by
drift), ``drf_last_drift``, ``drf_cum_drift_max``, ``drf_anchor_updates``,
``drf_probe_size``, ``drf_chord_threshold``, ``drf_min_steps``,
``drf_max_steps``.
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_DRF"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the drift-refresh flag and env allows."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_drift_refresh", False))


def _unit(x: torch.Tensor) -> torch.Tensor:
    x = x.detach().float().reshape(-1, x.shape[-1])
    return x / x.norm(dim=-1, keepdim=True).clamp_min(1e-8)


class DriftRefreshController:
    """Accumulate same-probe frame-motion chord drift since the last rebuild.

    ``step(z_now, refreshed=False)`` returns True when the accumulated drift
    reached the threshold (or the max-step bound elapsed) and the operator
    should be rebuilt; the caller then calls ``APG.refresh_operator()``.  The
    anchor is reset when ``refreshed=True`` (parent fixed cadence rebuilt the
    operator) or when the controller itself fires.
    """

    def __init__(self, dim, threshold=0.12, min_steps=5, max_steps=120):
        self.dim = int(dim)
        self.threshold = float(threshold)
        self.min_steps = max(1, int(min_steps))
        self.max_steps = max(self.min_steps, int(max_steps))
        self.anchor = None
        self.cum_drift = 0.0
        self.steps_since_refresh = 0
        self.steps = 0
        self.events = 0
        self.anchor_updates = 0
        self.last_drift = 0.0
        self.cum_drift_max = 0.0

    @torch.no_grad()
    def step(self, z_now, refreshed: bool = False) -> bool:
        z = _unit(torch.as_tensor(z_now))
        if z.shape[0] == 0:
            return False
        self.steps += 1
        if self.anchor is None or tuple(self.anchor.shape) != tuple(z.shape):
            self.anchor = z.clone()
            self.anchor_updates += 1
            self.cum_drift = 0.0
            self.steps_since_refresh = 0
            self.last_drift = 0.0
            return False
        if bool(refreshed):
            # the parent fixed cadence rebuilt the operator this step: the
            # staleness clock restarts from the current frame
            self.anchor = z.clone()
            self.anchor_updates += 1
            self.cum_drift = 0.0
            self.steps_since_refresh = 0
            self.last_drift = 0.0
            return False
        d = float((z - self.anchor).norm(dim=-1).mean())
        self.last_drift = d
        self.cum_drift += d
        self.steps_since_refresh += 1
        self.cum_drift_max = max(self.cum_drift_max, self.cum_drift)
        if self.steps_since_refresh < self.min_steps:
            return False
        if self.cum_drift >= self.threshold or self.steps_since_refresh >= self.max_steps:
            self.anchor = z.clone()
            self.anchor_updates += 1
            self.cum_drift = 0.0
            self.steps_since_refresh = 0
            self.events += 1
            return True
        return False

    def stats(self) -> dict:
        return {
            "drf_active": 1,
            "drf_steps": int(self.steps),
            "drf_events": int(self.events),
            "drf_last_drift": float(self.last_drift),
            "drf_cum_drift_max": float(self.cum_drift_max),
            "drf_anchor_updates": int(self.anchor_updates),
            "drf_chord_threshold": float(self.threshold),
            "drf_min_steps": int(self.min_steps),
            "drf_max_steps": int(self.max_steps),
        }
