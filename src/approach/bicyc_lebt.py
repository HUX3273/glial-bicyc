"""LEBT plugin module for the OFFICIAL BiCyC Appr.

DEPLOYMENT: copy this file to `<BiCyC>/src/approach/bicyc_lebt.py` and run the
official main with `--approach bicyc_lebt`. No existing official file is modified.

WHY A SEPARATE MODULE (and not monkey-patching approach.bicyc.Appr):
    bicyc.py line 132 contains `super(Appr, self).__init__(...)` where `Appr`
    is the MODULE-GLOBAL class name. Replacing `approach.bicyc.Appr` at runtime
    breaks that self-reference and raises
    `TypeError: Appr.__init__() got an unexpected keyword argument 'exemplars_dataset'`.
    Providing a sibling module keeps the official globals intact.

WHY THIS FILE EXISTS
    The official baseline must run `BiCyc/src/main_incremental.py` byte-for-byte.
    Our mechanism is therefore injected as a SUBCLASS of the official
    `approach.bicyc.Appr`, installed at runtime by `patcher.install()`.
    Nothing under `third_party/BiCyc/` is modified.

HOOKS (exhaustive — this is the entire mechanism surface)
    1. __init__              calls super(), then builds LEBTController (state only)
    2. pre_train_process     calls super(), then rebuilds the spectral operator
    3. distill_bidirectional routes A/D through the spectral mask; ECAF layers 2-5
                             (class re-touch -> capture -> PSD opening + engram loss)
    4. adapt_distributions   routes the prototype transport through the same mask and
                             repeats the ECAF engram-geometry constraint
    5. eval                  primary readout (raw Mahalanobis + Ca gate); also
                             records the official readout for dual reporting
    6. create_distributions  R1 task-end settlement (no-op unless R1 arm is on) and
                             the per-task ECAF/fisher audit dump

    Everything else — train_loop, train_backbone, the body of
    create_distributions, norm_cov, _symmetrize, _safe_cholesky, _safe_mvn,
    get_adapter_optimizer, _build_mlp — is inherited from the official Appr.

TERMINOLOGY
    P_A / P_D : spectral masks for old->new / new->old transport
    CONS      : persistent 64x64 confirmation operator (R1 only)
    raw_gate  : our readout (raw Mahalanobis + Ca gate)
    official  : official readout (L2-normalised Mahalanobis + argmin)
"""
from __future__ import annotations
import contextlib
import hashlib   # used by the SHADOW=1 frozen-basis audit inside _adapt_routed
import math      # C10: tanh for the evidence-proportional statistics blend
import os

import numpy as np
import torch
import torch.nn.functional as F

from approach.bicyc import Appr as OfficialAppr
# `loss_ac` is a MODULE-LEVEL helper in the official file (bicyc.py:31). The old
# code inherited it from a global scope that no longer exists; importing it
# explicitly is the only reason this line is here (bug found 2026-11-26:
# NameError inside _adapt_routed crashed every lebt run at task 1).
from approach.bicyc import loss_ac
from approach.apg_geometry import route_gradient

from .lebt_controller import LEBTController, gauss_stats, relational_kl
from .h6_diag import H6Diagnostics


def ca_protect_gate(dists, ca_states, beta=0.08):
    """Ca-dependent protection factor on class distances.

    Verbatim from the original mask gate:
        gate = clamp(1 - beta * minmax(ca_states), 0.5, 1.0)
    A more consolidated class gets a smaller gate, so its distance is scaled up
    less, i.e. it is protected from being overridden by newer classes.
    """
    c_min, c_max = ca_states.min(), ca_states.max()
    span = (c_max - c_min) if (c_max - c_min) > 1e-8 else None
    norm_ca = ((ca_states - c_min) / span) if span is not None else torch.zeros_like(ca_states)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0).unsqueeze(0)


_H6PI_READOUT_MODES = frozenset({
    "raw", "official", "raw_logdet", "rawcov", "rawcov_logdet", "raw_selfnorm",
    "truecov_qda", "official_logdet", "official_selfnorm", "raw_gate", "off_gate",
})


def _h6pi_maha(x, mu, prec):
    """(N,S),(C,S),(C,S,S) -> (N,C) squared Mahalanobis distances (no autograd needed)."""
    out = torch.empty(x.shape[0], mu.shape[0], device=x.device, dtype=x.dtype)
    for c in range(mu.shape[0]):
        d = x - mu[c]
        out[:, c] = ((d @ prec[c]) * d).sum(-1)
    return out


class HarmonicBalance:
    """Self-calibrated distillation/classification gradient balance.

    The only online state is the ratio ``r = ||g_distill|| / ||g_cls||`` at
    the shared feature tensor.  The reference is the median ratio of the
    previous task, so the controller is scale-free across datasets, task
    lengths and training budgets.  A ratio at the reference leaves the
    distillation budget unchanged; a ratio below it means classification is
    already dominant (plasticity surplus), and a ratio above it means the
    distillation signal is taking over (stability risk).  Both directions
    reduce the budget, using the parameter-free harmonic map

        s(q) = q / (2 - q)   for q <= 1
        s(q) = 1 / q          for q > 1

    with q = r / r_ref.  s(0.5)=1/3, s(2)=0.5, s(1)=1.  No task index,
    future task, test label or dataset-specific constant enters the map.
    """

    def __init__(self):
        self.enabled = os.environ.get("GLIA_BH", "0") == "1"
        self.clip_lo = float(os.environ.get("GLIA_BH_MIN", "0.20"))
        self.clip_hi = float(os.environ.get("GLIA_BH_MAX", "1.10"))
        self.alpha = float(os.environ.get("GLIA_BH_EMA", "0.05"))
        self.law = os.environ.get("GLIA_BH_LAW", "harmonic")
        self.ref_mode = os.environ.get("GLIA_BH_REF", "prev")
        self.gain = float(os.environ.get("GLIA_BH_GAIN", "1.0"))
        self.base = float(os.environ.get("GLIA_BH_BASE", "1.0"))
        self.gate = float(os.environ.get("GLIA_BH_GATE", "0.95"))
        self.mid_boost = float(os.environ.get("GLIA_BH_MID_BOOST", "1.0339"))
        # ---- FRI: covariance-normalised old-prototype drift ---------------
        # FRI_t = mean_k ||mu_k(t)-mu_k(t-1)|| / sqrt(mean diag Sigma_k(t-1)).
        # This is a scale-free, label-free measurement of how far the *readout
        # objects* (old class Gaussians) moved while the current task was
        # learned.  It is computed after adapt_distributions, i.e. exactly at
        # the point where BiCyC re-anchors the old prototypes.
        self.fri_target = float(os.environ.get("GLIA_BH_FRI_TARGET", "0.80"))
        self.fri_rho = float(os.environ.get("GLIA_BH_FRI_RHO", "0.50"))
        self.fri_eta = float(os.environ.get("GLIA_BH_FRI_ETA", "0.60"))
        self.fri_mode = os.environ.get("GLIA_BH_FRI_MODE", "exp")
        self.fri_ema = float(os.environ.get("GLIA_BH_FRI_EMA", "0.50"))
        self.fri_init = float(os.environ.get("GLIA_BH_FRI_INIT", "1.0339"))
        self.fri_lo = float(os.environ.get("GLIA_BH_FRI_MIN", "0.25"))
        self.fri_hi = float(os.environ.get("GLIA_BH_FRI_MAX", "1.15"))
        self.budget_epochs = float(os.environ.get("GLIA_BH_BUDGET_EPOCHS", "30"))
        self.budget_alpha = float(os.environ.get("GLIA_BH_BUDGET_ALPHA", "0.0"))
        _bt = os.environ.get("GLIA_BH_BUDGET_TASKS", "5,9").replace("-", ",")
        _bt_parts = [int(x) for x in _bt.split(",") if x.strip()]
        self.budget_tasks = (min(_bt_parts), max(_bt_parts)) if _bt_parts else (5, 9)
        self._task_gain = 1.0
        self._fri_scale = self.fri_init
        self._fri_mult = 1.0
        self._fri_integral = 0.0
        self._drift = None
        self._drift_hist = []
        self._ref = None
        self._prev_median = None
        self._task_medians = []
        self._ema = None
        self._ratios = []
        self._scale = 1.0

    def _budget_gain(self, t):
        """Absolute plant-gain correction for long-budget training.

        The drift ratio is dimensionless, but the amount of distillation needed
        to hold an old prototype grows with the number of updates.  At 30ep
        this gain is exactly 1.0; at 200ep it is applied only to the first
        LEBT-active tasks, where early-task erosion is largest.
        """
        if self.budget_alpha <= 0.0:
            return 1.0
        lo, hi = self.budget_tasks
        if int(t) < lo or int(t) > hi:
            return 1.0
        ratio = max(1.0, self.budget_epochs / 30.0)
        return float(ratio ** self.budget_alpha)

    def begin_task(self, t):
        self._task_gain = self._budget_gain(int(t))
        if self._ratios:
            self._prev_median = float(np.median(self._ratios))
            self._task_medians.append(self._prev_median)
        self._ratios = []
        self._ema = None
        self._scale = 1.0
        if self.law == "fri":
            self._scale = self._fri_scale * self._task_gain
        elif self.law == "h6fri":
            self._scale = self._fri_mult * self._task_gain
        if not self._task_medians:
            self._ref = None
        elif self.ref_mode == "global":
            self._ref = float(np.median(self._task_medians))
        elif self.ref_mode == "first":
            self._ref = float(self._task_medians[0])
        else:
            self._ref = self._prev_median

    def _law(self, q):
        if self.law == "fri":
            return self._fri_scale * self._task_gain
        if self.law == "h6fri":
            return self._fri_mult * self._task_gain
        if self.law == "release_gate":
            if q >= self.gate:
                return self.mid_boost
            return q * q * q / max(2.0 - q, 1e-8)
        if self.law == "gate_release":
            if q >= self.gate:
                return self.mid_boost
            return q / max(2.0 - q, 1e-8)
        if self.law == "release3d":
            return 1.0 if q >= 0.9 else q * q * q / max(2.0 - q, 1e-8)
        if self.law == "prop":
            if q >= 1.0:
                return min(q, 1.06)
            return 1.0 if q >= 0.9 else q * q * q / max(2.0 - q, 1e-8)
        if self.law == "release2":
            return q * q / max(2.0 - q, 1e-8) if q <= 1.0 else 1.0
        if self.law == "release3":
            return q * q * q / max(2.0 - q, 1e-8) if q <= 1.0 else 1.0
        if self.law == "release":
            return q / max(2.0 - q, 1e-8) if q <= 1.0 else 1.0
        if self.law == "linear":
            return min(q, 1.0 / q)
        if self.law == "quadratic":
            return q * q if q <= 1.0 else 1.0 / q
        if self.law == "inverse":
            return 1.0 / q
        if self.law == "threshold":
            return 1.0 if 0.8 <= q <= 1.25 else 0.5
        if self.law == "none":
            return 1.0
        return q / max(2.0 - q, 1e-8) if q <= 1.0 else 1.0 / q

    def observe(self, g_cls, g_kd):
        if not self.enabled:
            return
        g_cls = float(g_cls)
        g_kd = float(g_kd)
        if not (np.isfinite(g_cls) and np.isfinite(g_kd)):
            return
        if g_cls <= 1e-12 or g_kd <= 1e-12:
            return
        r = g_kd / g_cls
        if not np.isfinite(r) or r <= 0.0:
            return
        self._ratios.append(r)
        if self._ema is None:
            self._ema = r
        else:
            self._ema = (1.0 - self.alpha) * self._ema + self.alpha * r
        if self._ref is None:
            if len(self._ratios) >= 10:
                self._ref = float(np.median(self._ratios))
            else:
                return
        q = max(self._ema, 1e-8) / max(self._ref, 1e-8)
        s = self.base * self._law(q)
        if self.gain != 1.0:
            s = s ** self.gain
        s = min(self.clip_hi, max(self.clip_lo, s))
        # A 10-batch smoothing keeps the control signal from following
        # batch-level noise while remaining inside one epoch.
        self._scale = 0.9 * self._scale + 0.1 * s

    def observe_param(self, metrics):
        """Use the classifier-vs-distillation parameter gradient norms.

        The classifier head receives only the CE gradient; the distiller and
        adapter receive only the KD gradient.  This is a cheap, architecture-
        local proxy for the feature-space ratio and needs no extra backward.
        """
        if not self.enabled or not metrics:
            return
        try:
            g_cls = float(metrics.get("classifier", {}).get("grad_norm_preclip", 0.0))
            g_d = float(metrics.get("distiller", {}).get("grad_norm_preclip", 0.0))
            g_a = float(metrics.get("adapter", {}).get("grad_norm_preclip", 0.0))
            g_kd = float((g_d * g_d + g_a * g_a) ** 0.5)
        except Exception:
            return
        self.observe(g_cls, g_kd)

    def observe_drift(self, old_mu, old_cov, new_mu, new_cov, task, apply=True):
        """Update the prototype-drift controller after task-end transport.

        No images, labels, task index or future-task information are used:
        only the old class Gaussians that BiCyC already stores and re-anchors.
        """
        if not self.enabled or old_mu is None or old_mu.numel() == 0:
            return
        try:
            with torch.no_grad():
                delta = (new_mu.float() - old_mu.float()).norm(dim=1)
                scale = torch.diagonal(old_cov.float(), dim1=1, dim2=2).mean(dim=1)
                scale = scale.clamp_min(1e-6).sqrt()
                per_class = (delta / scale).clamp(max=20.0)
                d = float(per_class.mean().item())
        except Exception as exc:
            print("[fri] drift computation failed:", repr(exc), flush=True)
            return
        if not np.isfinite(d):
            return
        self._drift_hist.append(d)
        self._drift = d if self._drift is None else (
            (1.0 - self.fri_ema) * self._drift + self.fri_ema * d)
        if self.law not in ("fri", "h6fri") or not apply:
            print("[fri] task=%d drift=%.4f (observed only)" % (int(task), d), flush=True)
            return
        err = d - self.fri_target
        short_budget = False
        if self.fri_mode == "off":
            factor = 1.0
        elif self.fri_mode in ("ratio", "ratio_cap"):
            # Budget-invariant coordinates: divide by the first observed
            # task's drift.  A 30ep and a 200ep run have very different absolute
            # prototype velocities, but nearly the same ratio trajectory.
            d1 = max(float(self._drift_hist[0]), 1e-6)
            err = (d / d1) - self.fri_rho
        elif self.fri_mode == "protect":
            # Budget-conditioned controller.  At 30ep the validated release
            # law is used (it preserves the H6 schedule and is the 30ep gate
            # winner).  At long budget the same drift signal becomes a
            # forgetting alarm: high relative drift increases distillation.
            d1 = max(float(self._drift_hist[0]), 1e-6)
            if self.budget_epochs <= 30.0:
                short_budget = True
                err = (d / d1) - self.fri_rho
                factor = float(np.exp(-self.fri_eta * err))
            elif len(self._drift_hist) < 2:
                factor = 1.0
            else:
                err = max(0.0, (d / d1) - self.fri_rho)
                factor = 1.0 + self.fri_eta * err
        elif self.fri_mode == "prop":
            factor = 1.0 - self.fri_eta * err
        elif self.fri_mode == "bang":
            factor = self.mid_boost if err > 0 else self.fri_lo
        elif self.fri_mode == "rank":
            # Release only when this task's drift is in the lower half of the
            # drift history; otherwise keep the conservative mid-task budget.
            med = float(np.median(self._drift_hist))
            factor = self.fri_lo if d <= med else self.mid_boost
        elif self.fri_mode == "integral":
            # Integral action: a sustained drift bias accumulates, while a
            # one-task fluctuation does not move the budget.
            self._fri_integral = getattr(self, "_fri_integral", 0.0) * 0.8 + err
            factor = float(np.exp(-self.fri_eta * self._fri_integral))
        else:
            factor = float(np.exp(-self.fri_eta * err))
        if short_budget:
            factor = float(np.clip(factor, 0.25, 1.15))
        else:
            factor = float(np.clip(factor, self.fri_lo, self.fri_hi))
        if self.fri_mode == "ratio_cap":
            # One-sided guard: FRI may tighten the H6 budget when drift is
            # above target, but never releases more distillation than H6.
            factor = min(1.0, factor)
        # Pure FRI is a random-walk budget; H6FRI keeps the H6 schedule and
        # uses FRI only as a multiplicative correction on top of it.
        _lo, _hi = (0.25, 1.15) if short_budget else (self.fri_lo, self.fri_hi)
        self._fri_scale = float(np.clip(self._fri_scale * factor, _lo, _hi))
        self._fri_mult = factor
        path = os.environ.get("GLIA_FRI_DIAG_PATH")
        if path:
            try:
                import json as _json
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(_json.dumps({
                        "task": int(task), "drift": d, "drift_ema": self._drift,
                        "factor": factor, "fri_scale": self._fri_scale,
                        "mode": self.fri_mode, "law": self.law,
                    }) + "\n")
            except Exception:
                pass
        print("[fri] task=%d drift=%.4f ema=%.4f factor=%.4f scale=%.4f"
              % (int(task), d, self._drift, factor, self._fri_scale), flush=True)

    @property
    def scale(self):
        return float(self._scale) if self.enabled else 1.0


class Appr(OfficialAppr):
    """Official BiCyC Appr + LEBT spectral routing (drop-in for --approach)."""

    # ---------------------------------------------------------------- hook 1
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        gv = os.environ.get("GLIA_VAR", "base")
        self.lebt_mode = (gv == "lebt")
        self.lebt_start_task = int(os.environ.get("GLIA_LEBT_START_TASK", "0") or 0)
        # H6-PI: protocol-invariant activation.  When > 0, LEBT routing is enabled by the
        # number of OLD classes already seen (task_offset[t]) instead of the task index.
        # Default 0 keeps the frozen H6 task-index rule bit-for-bit.
        self.lebt_min_old_classes = int(os.environ.get("GLIA_H6_LEBT_MIN_OLD_CLASSES", "0") or 0)
        # R1-S6 / TCTC Phase B (R056): task-conditioned distillation budget.
        # A comma-separated list of 10 multipliers, one per task.  Empty means the
        # historical global lambda_bi.  This is the minimal task-conditioned arm:
        # it changes only WHEN the transport objective is strong, not which
        # classes it sees, so it can be compared at a matched total budget.
        _lts = os.environ.get("GLIA_LEBT_LAMBDA_TASK_SCALES", "").strip()
        self.lebt_lambda_task_scales = (
            [float(x) for x in _lts.split(",") if x.strip()] if _lts else [])
        if self.lebt_lambda_task_scales and len(self.lebt_lambda_task_scales) < 10:
            raise ValueError(
                "GLIA_LEBT_LAMBDA_TASK_SCALES needs one multiplier per task "
                f"(got {len(self.lebt_lambda_task_scales)})")
        self.lebt_active = False
        # TCTC (R1-S6): task-conditioned transport compensation on the old-class
        # prototype geometry.  The adapter A is free to move features, but it may
        # not collapse the relative distances among the stored old-class means:
        # those distances are exactly what the Mahalanobis readout uses at test
        # time.  This is a *local* constraint on the transport map, not another
        # global distillation dose; it uses only stored means, no images/labels.
        self.tctc_geom = float(os.environ.get("GLIA_TCTC_GEOM", "0") or 0)
        self.tctc_geom_start = int(os.environ.get("GLIA_TCTC_GEOM_START", "0") or 0)
        self.tctc_geom_end = int(os.environ.get("GLIA_TCTC_GEOM_END", "999999") or 999999)
        self.class_ca_states = torch.zeros(100, device=self.device)
        # H6-PI D-family: opt-in primary readout.  "raw" (default) is the frozen H6
        # raw-feature Mahalanobis path; every other mode is evaluated for ALL tasks
        # (no task-index switch) through _h6pi_eval.
        self._h6pi_readout = os.environ.get("GLIA_H6_READOUT", "raw").strip().lower()
        if self._h6pi_readout not in _H6PI_READOUT_MODES:
            raise ValueError(f"GLIA_H6_READOUT must be one of {sorted(_H6PI_READOUT_MODES)}, "
                             f"got {self._h6pi_readout!r}")
        self._h6pi_readout_cache = None
        # H6-PI D-gate: reliability-tempered class gate.  S_c is the accumulated squared
        # displacement of class c's prototype across all transports it has undergone
        # (a stored learning-process statistic; no task index, no old data).
        self._h6pi_ca_gate = float(os.environ.get("GLIA_H6_CA_GATE", "0") or 0)
        # H6-PI C4: wire the *existing* class-wise Ca protection gate to a MEASURED
        # reliability statistic instead of the never-written `class_ca_states`.
        # g_c = clamp(1 - beta * S_c / tr(Sigma_c), 0.5, 1), S_c = accumulated squared
        # prototype displacement across transports (stored learning-process state).
        # Only affects the LEBT-active readout, so the pre-LEBT official readout and the
        # whole default path stay bit-for-bit identical when this is 0.
        self._h6_reliability_gate = float(os.environ.get("GLIA_H6_RELIABILITY_GATE", "0") or 0)
        self._h6_reliability_mode = (os.environ.get("GLIA_H6_RELIABILITY_MODE", "absolute") or "absolute").strip().lower()
        self._h6pi_acc_sq_disp = torch.zeros(0, device=self.device)
        # H6-PI C10: evidence-proportional statistics maintenance (biology layer,
        # see literature/notes/bio/SYNTHESIS_BIO.md).  Instead of gating the readout
        # (C5/C6, failed) or changing the transport map (C9, failed), the per-class
        # transported statistics are blended with the previously stored ones through an
        # ADDITIVE convex weight  a_c = alpha * tanh(z_c * e_c / theta) >= 0  where
        #   z_c  = exponentially-decayed integral of past per-boundary displacement
        #          ratios (the "multiday eligibility trace", B02/Dewa; slow state, B01),
        #   e_c  = THIS boundary's transport displacement ratio ||mu'-mu||^2 / tr(cov)
        #          (current-task evidence; ratio form per B04/Denizot),
        #   z_c * e_c = coincidence of the slow trace with fresh evidence (B08/Navarrete;
        #          B03's silent-retention vs structural-update split).
        # A class whose statistics have demonstrably NOT moved keeps its stored stats
        # (no noisy re-transport); a class with accumulated AND current evidence of
        # motion gets the full transport.  Training-path and readout untouched; default
        # off = bit-identical to frozen H6.
        self._h6_stat_blend = float(os.environ.get("GLIA_H6_STAT_BLEND", "0") or 0)
        self._h6_stat_slow_rho = float(os.environ.get("GLIA_H6_STAT_SLOW_RHO", "0.85") or 0.85)
        self._h6_stat_alpha = float(os.environ.get("GLIA_H6_STAT_ALPHA", "1.0") or 1.0)
        self._h6_stat_theta = float(os.environ.get("GLIA_H6_STAT_THETA", "0.2") or 0.2)
        self._h6_stat_slow = torch.zeros(0, device=self.device)
        self._lebt = None
        self._bh = HarmonicBalance()
        self._official_history = []          # secondary readout, for dual reporting
        if self.lebt_mode:
            self._lebt = LEBTController(
                self, S=self.S,
                k_act=int(os.environ.get("GLIA_LEBT_K", 8)),
                n_collect=int(os.environ.get("GLIA_LEBT_N", 512)),
                tau=float(os.environ.get("GLIA_LEBT_TAU", 0.5)),
                floor_A=float(os.environ.get("GLIA_H6_FLOOR_A", "") or os.environ.get("GLIA_LEBT_FLOOR_A", 0.15)),
                floor_D=float(os.environ.get("GLIA_H6_FLOOR_D", "") or os.environ.get("GLIA_LEBT_FLOOR_D", 0.15)),
                bridge_D=float(os.environ.get("GLIA_LEBT_BRIDGE_D", 0.55)),
                ca_width=float(os.environ.get("GLIA_LEBT_CA_WIDTH", 0.7)),
                ov_width=float(os.environ.get("GLIA_LEBT_OV_WIDTH", 1.0)),
                shared=os.environ.get("GLIA_LEBT_SHARED", "0") == "1",
                shuffle=os.environ.get("GLIA_LEBT_SHUFFLE", "0") == "1",
                seed=int(os.environ.get("GLIA_LEBT_SEED", 1993)),
                laa_arm=os.environ.get("GLIA_LEBT_LAA", "off"),
                laa_recruit_k=int(os.environ.get("GLIA_LAA_RECRUIT_K", 16)),
                laa_topm=int(os.environ.get("GLIA_LAA_TOPM", 16)),
                laa_ce_rel=float(os.environ.get("GLIA_LAA_CE_REL", 0.25)),
                laa_ce_hold=int(os.environ.get("GLIA_LAA_CE_HOLD", 3)),
                laa_ce_close=float(os.environ.get("GLIA_LAA_CE_CLOSE", 0.5)),
                laa_ewma=float(os.environ.get("GLIA_LAA_EWMA", 0.98)),
                laa_warmup=int(os.environ.get("GLIA_LAA_WARMUP", 20)),
                laa_prime_decay_b=float(os.environ.get("GLIA_LAA_PRIME_DECAY_B", 0.9996)),
                laa_cons_decay_b=float(os.environ.get("GLIA_LAA_CONS_DECAY_B", 0.9988)),
                laa_event_cap=int(os.environ.get("GLIA_LAA_EVENT_CAP", 50)),
                laa_b3_seed=int(os.environ.get("GLIA_LAA_B3_SEED", 1993)),
            )
        # H6-TC2: environment-gated, instrumentation-only recorder.  With
        # GLIA_H6_DIAG_DIR unset this object is disabled and every hook is a
        # no-op; it does not create files or alter the training path.
        self._h6_diag = H6Diagnostics.from_env(self)

    def _build_mlp(self):
        """Official MLP builder, plus an optional capture of the transport adapter.

        The capture window is opened only around adapt_distributions(), so the
        backbone-training A/D modules created by train_backbone() are never
        captured.  The MLP itself is constructed by the official parent method
        and returned unchanged.
        """
        module = super()._build_mlp()
        diag = getattr(self, "_h6_diag", None)
        if diag is not None:
            diag.observe_built_mlp(module)
        return module

    # ---------------------------------------------------------------- hook 2
    def pre_train_process(self, t, trn_loader):
        """Official hook, then rebuild the spectral operator for this task."""
        if getattr(self, "_bh", None) is not None:
            self._bh.begin_task(int(t))
        super().pre_train_process(t, trn_loader)
        if int(getattr(self, "lebt_min_old_classes", 0)) > 0:
            _n_old = int(self.task_offset[int(t)]) if len(self.task_offset) > int(t) else 0
            self.lebt_active = bool(self.lebt_mode and _n_old >= int(self.lebt_min_old_classes))
        else:
            self.lebt_active = bool(self.lebt_mode and int(t) >= int(self.lebt_start_task))
        if self.lebt_active:
            self._lebt.build(t, self, trn_loader)
        diag = getattr(self, "_h6_diag", None)
        if diag is not None:
            diag.on_task_start(int(t), self)

    # ---------------------------------------------------------------- hook 3
    def distill_bidirectional(self, t, base_loss, features, distiller, adapter, images):
        """Official loss; A/D routed through the spectral mask when LEBT is on."""
        diag = getattr(self, "_h6_diag", None)
        if diag is not None:
            diag.on_first_training_batch(int(t), self, features)
        if not self.lebt_active:
            # Task-conditioned budget must also cover the pre-LEBT tasks: Q03's
            # historical run passed lambda_bi=2.95 to the *official* path for
            # tasks 0-4, so "LEBT starts at 5" was not a clean late-start test.
            # Apply the per-task multiplier here too, and restore the global
            # value immediately so the active path still uses its own scaling.
            old_lam = float(self.lambda_bi)
            budget = 1.0
            if self.lebt_lambda_task_scales:
                budget *= float(self.lebt_lambda_task_scales[int(t)])
            budget *= self._bh.scale
            if budget != 1.0:
                self.lambda_bi = old_lam * budget
            try:
                return super().distill_bidirectional(
                    t, base_loss, features, distiller, adapter, images)
            finally:
                self.lambda_bi = old_lam
        return self._distill_routed(t, base_loss, features, distiller, adapter, images)

    # ---------------------------------------------------------------- hook 4
    def adapt_distributions(self, t, trn_loader, val_loader):
        """Official prototype transport; adapter routed through the mask.

        The pre/post old-prototype pair is the only extra state read by the
        FRI controller.  It is captured here because this is where BiCyC moves
        the old class Gaussians into the new feature space.
        """
        old_n = int(self.task_offset[int(t)])
        old_mu = self.means[:old_n].detach().clone() if old_n > 0 else None
        old_cov = self.covs[:old_n].detach().clone() if old_n > 0 else None
        diag = getattr(self, "_h6_diag", None)
        if diag is not None:
            diag.on_transport_pre(int(t), self)
            diag.begin_transport_adapter_capture(int(t))
        captured = None
        try:
            if not (self.lebt_active and self.adaptation_strategy != "none"):
                out = super().adapt_distributions(t, trn_loader, val_loader)
            else:
                out = self._adapt_routed(t, trn_loader, val_loader)
        finally:
            if diag is not None:
                captured = diag.end_transport_adapter_capture(int(t))
        if diag is not None:
            diag.on_transport_post(int(t), self, captured)
        if old_mu is not None and old_mu.shape[0] > 0:
            with torch.no_grad():
                _d2 = ((self.means[:old_n].detach().float() - old_mu.float()) ** 2).sum(1)
                if self._h6pi_acc_sq_disp.numel() < old_n:
                    self._h6pi_acc_sq_disp = torch.zeros(old_n, device=self.device)
                self._h6pi_acc_sq_disp[:old_n] += _d2.to(self.device)
        if old_mu is not None and old_mu.shape[0] > 0:
            self._bh.observe_drift(old_mu, old_cov,
                                   self.means[:old_n], self.covs[:old_n], t,
                                   apply=bool(self.lebt_active))
        return out

    # ---------------------------------------------------------------- hook 5
    def h6_primary_readout_context(self, outer_task, eval_task, split="test"):
        """Diagnostics-only context for the existing test-evaluation call.

        B0 and diagnostics-disabled H6 return an inert context.  This method
        never changes the evaluation result; it only labels the active tap.
        """
        diag = getattr(self, "_h6_diag", None)
        if diag is None or not bool(getattr(diag, "enabled", False)):
            return contextlib.nullcontext()
        return diag.primary_readout_context(outer_task, eval_task, split)

    def eval(self, t, val_loader):
        """Primary readout for LEBT; official readout otherwise.

        For LEBT, the official readout is ALSO computed and appended to
        `_official_history`, so both can be reported without redefining what
        `aia` / `last` have always meant.
        """
        _mode = getattr(self, "_h6pi_readout", "raw")
        if _mode == "official":
            return super().eval(t, val_loader)
        if _mode != "raw":
            return self._h6pi_eval(t, val_loader)
        if not self.lebt_active:
            return super().eval(t, val_loader)
        self._lebt.snapshot("eval_before")
        try:
            out = self._evaluate_raw_gate(t, val_loader)
        finally:
            self._lebt.snapshot("eval_after")
        try:
            _, _, acc_off = super().eval(t, val_loader)
            self._official_history.append({"task": int(t), "acc_official": float(acc_off)})
        except Exception:                     # reporting must never break training
            pass
        return out

    # ---------------------------------------------------------------- hook 6
    @torch.no_grad()
    def create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
        """Official prototype build; R1 settlement runs at this task boundary."""
        ctl = getattr(self, "_lebt", None)
        if (ctl is not None and ctl.r1_arm != "off" and ctl._r1_task == int(t)
                and ctl.r1_events_task):
            ctl._r1_settle(int(t))
        out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
        with torch.no_grad():
            _n = int(self.means.shape[0])
            if self._h6pi_acc_sq_disp.numel() < _n:
                self._h6pi_acc_sq_disp = torch.cat(
                    [self._h6pi_acc_sq_disp, torch.zeros(_n - self._h6pi_acc_sq_disp.numel(), device=self.device)])
            # C10: newly born classes carry no motion history yet -> slow trace 0.
            if self._h6_stat_slow.numel() < _n:
                self._h6_stat_slow = torch.cat(
                    [self._h6_stat_slow, torch.zeros(_n - self._h6_stat_slow.numel(), device=self.device)])
        # R3: a pair's relation is recorded ONCE, when the newer class of the pair first
        # enters long-term memory, and is never re-anchored afterwards (Brain §3.2).
        if ctl is not None and getattr(ctl, "ecafr3", False):
            try:
                ctl._ecafr3_shrink = float(self.shrink)
                info = ctl.update_pair_reference(self.means, self.covs, t,
                                                 self.task_offset[t])
                if info:
                    print("[ecafr3] J* updated: new_pairs=%d valid=%d J_new_mean=%s"
                          % (info["n_new_pairs"], info["n_valid_pairs"], info["J_new_mean"]),
                          flush=True)
            except Exception as exc:                     # never break a run on this
                print("[ecafr3] update_pair_reference failed:", repr(exc), flush=True)
        # ---- glial mask-response audit (Brain §6): one JSONL record per task ----
        if ctl is not None:
            path = os.environ.get("GLIA_DIAG_PATH")
            if path:
                try:
                    import json as _json
                    with open(path, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(ctl.glial_diag(t), ensure_ascii=False) + "\n")
                except Exception as exc:                     # never break training
                    print("[glial-diag] dump failed:", exc, flush=True)
            # ---- ECAF audit: fisher K / capture / operator trace per task ----
            epath = os.environ.get("GLIA_ECAF_DIAG_PATH")
            if epath and getattr(ctl, "ecaf", False):
                try:
                    import json as _json
                    with open(epath, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(ctl.ecaf_diag(t), ensure_ascii=False) + "\n")
                except Exception as exc:                     # never break training
                    print("[ecaf-diag] dump failed:", exc, flush=True)
            # ---- ECAF-R audit: relational KL / q / A-support / capture weights ----
            zpath = os.environ.get("GLIA_ECAFR3_DIAG_PATH")
            if zpath and getattr(ctl, "ecafr3", False):
                try:
                    import json as _json
                    with open(zpath, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(ctl.ecafr3_diag(t), ensure_ascii=False) + "\n")
                except Exception as exc:                     # never break training
                    print("[ecafr3-diag] dump failed:", exc, flush=True)
            qpath = os.environ.get("GLIA_ECAFR2_DIAG_PATH")
            if qpath:
                try:
                    import json as _json
                    with open(qpath, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(ctl.ecafr2_diag(t), ensure_ascii=False) + "\n")
                except Exception as exc:                     # never break training
                    print("[ecafr2-diag] dump failed:", exc, flush=True)
            rpath = os.environ.get("GLIA_ECAFR_DIAG_PATH")
            if rpath and getattr(ctl, "ecafr", False):
                try:
                    import json as _json
                    with open(rpath, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(ctl.ecafr_diag(t), ensure_ascii=False) + "\n")
                except Exception as exc:                     # never break training
                    print("[ecafr-diag] dump failed:", exc, flush=True)
        # R051/R054: small state dump for post-hoc class-geometry diagnosis.
        # Means/covariances are already the model's entire old-class memory; the
        # dump adds no training behaviour and is off unless explicitly requested.
        ddir = os.environ.get("GLIA_DUMP_STATE_DIR")
        if ddir:
            try:
                os.makedirs(ddir, exist_ok=True)
                np.savez(os.path.join(ddir, f"task{int(t)}_state.npz"),
                         means=self.means.detach().cpu().float().numpy(),
                         covs=self.covs.detach().cpu().float().numpy(),
                         covs_raw=self.covs_raw.detach().cpu().float().numpy(),
                         task_offset=np.asarray(self.task_offset, dtype=np.int64))
            except Exception as exc:
                print("[state-dump] failed:", repr(exc), flush=True)
        mdir = os.environ.get("GLIA_SAVE_MODEL_DIR")
        if mdir:
            try:
                os.makedirs(mdir, exist_ok=True)
                torch.save(self.model.state_dict(),
                           os.path.join(mdir, f"task{int(t)}_model.pth"))
            except Exception as exc:
                print("[model-save] failed:", repr(exc), flush=True)
        diag = getattr(self, "_h6_diag", None)
        if diag is not None:
            diag.on_task_end(int(t), self)
        return out

    # ------------------------------------------------------------------------
    # Routed implementations (verbatim from code_v1, only names changed)
    # ------------------------------------------------------------------------
    def _distill_routed(self, t, base_loss, features, distiller, adapter, images):
        """LEBT: glia-organised directional spectral transport + selective cycle."""
        ctl = self._lebt
        if t == 0 or ctl.P_A is None:
            # FSCCL-20: apply the controller budget even on the task-0 /
            # pre-router path, otherwise dynamic arms silently use lambda_bi
            # without their action.  H6 (no action) is unchanged.
            _old_lam = float(self.lambda_bi)
            _mult = (float(self._glia_action.get("distill_mult", 1.0))
                     if getattr(self, "_glia_action", None) else 1.0)
            if _mult != 1.0:
                self.lambda_bi = _old_lam * _mult
            try:
                return super().distill_bidirectional(
                    t, base_loss, features, distiller, adapter, images)
            finally:
                self.lambda_bi = _old_lam
        with torch.no_grad():
            z_old = self.old_model(images)
        ctl._laa_batch(t, base_loss, z_old)
        # ECAF layers 2-4: class-conditional re-touch of the old engrams, event-gated
        # capture, and the resulting PSD-bounded opening of the D router. Runs BEFORE
        # D_g is built so this batch already trains through the updated operator.
        ctl.ecaf_batch(t, base_loss, z_old)
        z_new = features
        ctl.glial_step(z_new)          # glial modulation of M_A (no-op when GLIA_GLIAL=off)
        D_g = ctl.wrap(distiller, "D")          # new -> old, routed in the OLD-space basis
        A_g = ctl.wrap(adapter, "A")            # old -> new, routed in the NEW-space basis
        z_old_hat = D_g(z_new)
        z_new_hat = A_g(z_old)
        # reference magnitude of the coordinate objective this round replaced
        if ctl.ecafr or ctl.ecafr2:
            ctl.probe("mse_D", float(F.mse_loss(z_old_hat.detach(), z_old)))
        # ECAF-R: the D router preserves the OLD CLASS POSTERIOR of the re-touched
        # samples, not the old feature coordinates.  Samples that re-touch no old
        # engram get q_i ~ 0 and are simply not pulled back (Brain §2 mechanism 1).
        st_old = getattr(ctl, "_ecafr_stats", None)
        # ECAF-R2: ONE explicit target mode. The round-5 code tested ecafr_drel first,
        # so enabling the additive switch while the KL switch was also on silently ran
        # the replacement objective (Brain §1).
        if ctl.ecafr3:
            _dmode = "add" if ctl.ecafr3_dadd else "mse"
        elif ctl.ecafr2:
            _dmode = ctl.ecafr2_dmode
        elif ctl.ecafr_dadd:
            _dmode = "add"
        elif ctl.ecafr_drel:
            _dmode = "kl"
        else:
            _dmode = "mse"
        if _dmode == "kl" and st_old:
            L_new2old, _st = relational_kl(z_old, z_old_hat, st_old, ctl.S, ctl.ecafr_klmax,
                                           tau=ctl.ecafr_tau_eff())
            ctl.record_relational("D", _st)
            if ctl.ecafr_probe_once("D"):
                try:
                    mse_ref = F.mse_loss(z_old_hat, z_old)
                    gp = [q for q in distiller.parameters() if q.requires_grad]
                    g1 = torch.autograd.grad(L_new2old, gp, retain_graph=True, allow_unused=True)
                    g2 = torch.autograd.grad(mse_ref, gp, retain_graph=True, allow_unused=True)
                    n1 = float(sum(float(x.pow(2).sum()) for x in g1 if x is not None)) ** 0.5
                    n2 = float(sum(float(x.pow(2).sum()) for x in g2 if x is not None)) ** 0.5
                    ctl.probe("gnorm_kl", n1); ctl.probe("gnorm_mseD", n2)
                    print(f"[ecafr-probe-D] |g_kl|={n1:.4g} |g_mse|={n2:.4g} "
                          f"kl/mse={n1 / max(n2, 1e-9):.3g} mse_ref={float(mse_ref):.4g}", flush=True)
                except Exception as exc:
                    print("[ecafr-probe-D] failed:", repr(exc), flush=True)
        elif _dmode == "add" and st_old:
            _kl, _st = relational_kl(z_old, z_old_hat, st_old, ctl.S, ctl.ecafr_klmax,
                                     tau=ctl.ecafr_tau_eff())
            ctl.record_relational("D", _st)
            L_new2old = F.mse_loss(z_old_hat, z_old) + ctl.ecafr_relw * _kl
            ctl.probe("kl_add", float(_kl.detach()))
            ctl.probe("mse_add", float(F.mse_loss(z_old_hat, z_old).detach()))
        else:
            _w = None
            if getattr(self, "_glia40", None) is not None:
                _w = self._glia40.sample_distill_weights(
                    z_old, z_old_hat, z_new, z_new_hat)
            if _w is None:
                L_new2old = F.mse_loss(z_old_hat, z_old)
            else:
                L_new2old = (((z_old_hat - z_old) ** 2).mean(1) * _w).mean()
        L_old2new = F.mse_loss(z_new_hat, z_new.detach())
        if getattr(self, "_glia40", None) is not None:
            _w2 = self._glia40.sample_distill_weights(
                z_new.detach(), z_new_hat, z_old, z_old_hat)
            if _w2 is not None:
                L_old2new = (((z_new_hat - z_new.detach()) ** 2).mean(1) * _w2).mean()
        # TCTC local transport constraint: preserve the old-class prototype
        # metric up to a global scale.  A global MSE can be small while two old
        # classes are transported on top of each other; this term makes that
        # collapse visible and penalises it exactly where the readout uses it.
        L_tctc_geom = None
        if (self.tctc_geom > 0.0 and int(t) >= self.tctc_geom_start
                and int(t) <= self.tctc_geom_end and self.means.shape[0] >= 2):
            _m0 = self.means.detach().float()
            _m1 = A_g(_m0)
            _d0 = torch.cdist(_m0, _m0)
            _d1 = torch.cdist(_m1, _m1)
            _iu = torch.triu_indices(_m0.shape[0], _m0.shape[0], offset=1,
                                     device=_m0.device)
            _v0 = _d0[_iu[0], _iu[1]]
            _v1 = _d1[_iu[0], _iu[1]]
            L_tctc_geom = F.mse_loss(
                _v1 / _v1.mean().clamp_min(1e-6),
                _v0 / _v0.mean().clamp_min(1e-6))
            ctl.probe("tctc_geom", float(L_tctc_geom.detach()))
        if ctl.ecafr or ctl.ecafr2:
            ctl.probe("mse_A", float(L_old2new.detach()))
        r_new = A_g(z_old_hat.detach()) - z_new.detach()        # cycle residual, NEW space
        r_old = D_g(z_new_hat.detach()) - z_old.detach()        # cycle residual, OLD space
        L_cycle_new = (((r_new @ ctl.U_new) ** 2) * ctl.W_cyc_new).mean()
        if ctl.ecafr_crel and st_old:
            # same relational object on the old-space cycle: D(A(z_o)) must keep the
            # posterior of z_o; the inner map is detached exactly as in the official
            # cycle, so this term trains D against a fixed target produced by A.
            L_cycle_old, _st2 = relational_kl(z_old, D_g(z_new_hat.detach()), st_old,
                                              ctl.S, ctl.ecafr_klmax,
                                              tau=ctl.ecafr_tau_eff())
            ctl.record_relational("C", _st2)
        else:
            L_cycle_old = (((r_old @ ctl.U_old) ** 2) * ctl.W_cyc).mean()
        L_pair = torch.zeros((), device=self.device)
        if self.pair_preserve and self.lambda_pair > 0:
            L_pair = self._pairwise_geom_loss(z_new.detach(), z_new_hat) \
                   + self._pairwise_geom_loss(z_old.detach(), z_old_hat)
        # ECAF layer 5: capture-weighted between-class angular geometry of the OLD
        # prototypes under the A router (adapter parameters only; no new parameters).
        L_engram = ctl.ecaf_engram_loss(A_g)
        lam_bi = float(self.lambda_bi)
        if getattr(self, "_glia_action", None):
            # FSCCL-20: task-agnostic state-conditioned budget.  The H6
            # task-indexed scale list is bypassed for dynamic arms.
            lam_bi *= float(self._glia_action["distill_mult"])
        elif self.lebt_lambda_task_scales:
            lam_bi *= float(self.lebt_lambda_task_scales[int(t)])
        lam_bi *= self._bh.scale
        kd = lam_bi * (L_new2old + L_old2new) \
           + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
           + self.lambda_pair * L_pair
        if L_tctc_geom is not None:
            kd = kd + self.tctc_geom * L_tctc_geom
        if L_engram is not None:
            kd = kd + ctl.ecaf_leng * L_engram
        ctl.log_cycle(r_new, r_old)
        return base_loss + kd, kd

    def _adapt_routed(self, t, trn_loader, val_loader):
        """Official adapt_distributions with the adapter routed through A_g (old -> new)."""
        ctl = self._lebt
        trn_loader = torch.utils.data.DataLoader(
            trn_loader.dataset, batch_size=trn_loader.batch_size,
            num_workers=trn_loader.num_workers, shuffle=True, drop_last=True)
        self.model.eval()
        adapter = self._build_mlp().to(self.device, non_blocking=True)
        if self.adapter_module is not None:
            try:
                adapter.load_state_dict(self.adapter_module.state_dict(), strict=True)
                print("[LEBT adapt_distributions] Warm-start adapter from backbone training.")
            except Exception as e:
                print(f"[LEBT adapt_distributions] Warm-start failed: {e}")
        optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
        old_means = self.means.clone()
        old_covs = self.covs.clone()
        old_means = self.means.clone()
        old_covs = self.covs.clone()
        old_covs_raw = self.covs_raw.clone()
        # C10: pad the slow-state trace to cover every old class; report the blend
        # operating range once per boundary so a smoke run can verify the switch.
        _n_old = int(old_means.shape[0])
        if self._h6_stat_slow.numel() < _n_old:
            self._h6_stat_slow = torch.cat([
                self._h6_stat_slow,
                torch.zeros(_n_old - self._h6_stat_slow.numel(), device=self.device)])
        _c10_on = float(getattr(self, "_h6_stat_blend", 0.0)) > 0
        _c10_ac = []                       # per-class blend weights this boundary
        _c10_ec = []                       # per-class current displacement ratios
        _c10_zc = []                       # per-class slow-trace values (pre-update)
        if _c10_on:
            print(f"[H6-PI C10] stat-blend active: rho={self._h6_stat_slow_rho} "
                  f"alpha={self._h6_stat_alpha} theta={self._h6_stat_theta} "
                  f"n_old={_n_old}", flush=True)
        sh = None
        if ctl.shadow_enabled:
            if ctl.shadow.get("uref_md5") is None:
                Mref = 0.5 * (old_covs.mean(0) + old_covs.mean(0).t())
                Mref = Mref / torch.diagonal(Mref).sum().clamp_min(1e-8)
                _, Uref = torch.linalg.eigh(Mref)
                ctl.shadow["uref"] = Uref.detach()
                ctl.shadow["uref_md5"] = hashlib.md5(
                    Uref.detach().cpu().float().contiguous().numpy().tobytes()).hexdigest()
                print(f"[shadow] frozen shared basis U_ref md5={ctl.shadow['uref_md5']}")
            sh = {"task": int(t), "n_old": int(old_means.shape[0]),
                  "uref_md5": ctl.shadow["uref_md5"], "r_epoch": [], "classes": []}
            ctl._sh_acc = torch.zeros(old_means.shape[0], device=self.device)
            ctl._sh_cnt = 0
        # H6-PI C1: optional removal of the spectral route from the prototype-transport
        # path only.  "routed" (default) is the frozen H6 behaviour; "unrouted" trains and
        # applies the transport adapter as the plain MLP (no P_A), which isolates the
        # effect of LEBT routing on Gaussian transport.
        _transport_routing = os.environ.get("GLIA_H6_TRANSPORT_ROUTING", "routed").strip().lower()
        if _transport_routing not in ("routed", "unrouted"):
            raise ValueError(f"GLIA_H6_TRANSPORT_ROUTING must be routed|unrouted, got {_transport_routing!r}")
        # C9 smoke gate: the routing choice must be observable in the run log so a
        # 1-epoch smoke run can prove the switch actually took effect (B2 lesson).
        print(f"[H6-PI C9] transport routing = {_transport_routing} "
              f"(A_g = {'routed wrap u+(A(u)-u)@P_A' if _transport_routing == 'routed' else 'plain adapter'})",
              flush=True)
        A_g = ctl.wrap(adapter, "A") if _transport_routing == "routed" else adapter
        # ---- ECAF-R: engram-supported A training (Brain §2 mechanism 2) ----------
        # The adapter is otherwise supervised only on CURRENT-task features and then
        # extrapolated to every old class Gaussian (the support mismatch Brain §1.3
        # names).  We add exemplar-free samples from the stored old Gaussians and ask
        # the FROZEN D router to still read the right class out of A's output.
        st_old = None
        d_routed = None
        _need_support = ((ctl.ecafr and ctl.ecafr_aeng)
                         or (ctl.ecafr2 and ctl.ecafr2_dist)
                         or (ctl.ecafr3 and ctl.ecafr3_pair))
        if _need_support:
            try:
                st_old = gauss_stats(old_means, old_covs)
            except Exception as exc:
                print("[ecafr] adapt stats failed:", repr(exc), flush=True)
                st_old = None
            Dnet = getattr(self, "distiller_module", None)
            P_D_now = ctl.P_D
            if Dnet is not None and st_old is not None and P_D_now is not None:
                # FREEZE THE PARAMETERS, NOT THE INPUT JACOBIAN (Brain §1, round 5 bug).
                # The previous `with torch.no_grad(): d = D(u)` killed dD/du, leaving
                # d/du [u + (D(u)-u)P] = I - P -- and with P ~ I on the open modes of the
                # D router that is ~0 exactly where the old-class structure lives, so the
                # A path was optimised in the complement of the subspace it had to keep.
                Dnet.eval()
                for _p in Dnet.parameters():
                    _p.requires_grad_(False)
                def d_routed(u, _D=Dnet, _P=P_D_now):
                    return u + (_D(u) - u) @ _P
            else:
                st_old = None
                print("[ecafr] no frozen distiller / P_D -> A support disabled", flush=True)
        # H6-PI C2: local residual correction of the transported means.  The routed
        # transport map A_g is fitted on the current task support; its systematic
        # residual there, r(x) = z_new(x) - A_g(z_old(x)), is measured once and
        # transferred to each old class c as a similarity-weighted average in the
        # OLD space (stored prototypes only; no old data, no task index).
        _res_mode = os.environ.get("GLIA_H6_TRANSPORT_RESIDUAL", "off").strip().lower()
        if _res_mode not in ("off", "kernel", "knn"):
            raise ValueError(f"GLIA_H6_TRANSPORT_RESIDUAL must be off|kernel|knn, got {_res_mode!r}")
        # The residual is measured on the features the adapter training loop already
        # produces, cached during its LAST epoch.  Re-iterating trn_loader here would
        # consume global RNG state (the shuffling sampler) and silently decorrelate the
        # run from the H6 baseline it has to be paired against.
        _res_cache = None
        # H6-PI C11: PREDICTIVE covariance transport.  The MSE-trained transport map
        # A_g regresses to the conditional mean, so transporting samples through it
        # systematically SHRINKS the class covariance (measured: trace ratio decays
        # 1.000 -> 0.65 over a class lifetime, and per-boundary displacement ratios
        # explode when a class' stored covariance collapses).  Repair: measure the
        # transport residual covariance Sigma_res = Cov(z_new - A_g(z_old)) on the
        # current-task support and add it to EVERY old class uniformly (frame-coherent:
        # same additive term for all classes -> cross-class geometry untouched, unlike
        # C10's class-selective blend which was catastrophic).  gamma=1 is the
        # principled value: Var(z_new) = Var(A_g(z_old)) + Var(residual) under the
        # MSE orthogonality, so the stored Gaussian becomes the predictive
        # distribution instead of the contracted conditional-mean cloud.
        _pred_on = (os.environ.get("GLIA_H6_STAT_PREDICTIVE", "0") or "0").strip().lower() not in ("", "0", "off", "false")
        _pred_gamma = float(os.environ.get("GLIA_H6_STAT_PRED_GAMMA", "1.0") or 1.0)
        _pred_res_cov = None
        _n_adapt_epochs = self.nepochs // 2
        for epoch in range(_n_adapt_epochs):
            adapter.train()
            _last = bool((_res_mode != "off" or _pred_on) and epoch == _n_adapt_epochs - 1)
            if _last:
                _res_cache = ([], [])
            for images, _ in trn_loader:
                images = images.to(self.device, non_blocking=True)
                optimizer.zero_grad()
                with torch.no_grad():
                    z_new = self.model(images)
                    z_old = self.old_model(images)
                if _last:
                    _res_cache[0].append(z_old.detach().float())
                    _res_cache[1].append(z_new.detach().float())
                if sh is not None:
                    ctl._sh_acc += self._reactivation(z_new, old_means)
                    ctl._sh_cnt += 1
                z_old_to_new = A_g(z_old)
                # R1-S3 C5 diagnostic only: undifferentiated APG on the adapter
                # transport update as well.  C3/C4 leave this attribute unset and
                # therefore keep the original LEBT adapter update bit-for-bit.
                _p_adapter = getattr(ctl, "apg_adapter_operator", None)
                if _p_adapter is not None:
                    _p_t = torch.as_tensor(_p_adapter, device=z_old_to_new.device,
                                           dtype=z_old_to_new.dtype)
                    z_old_to_new = route_gradient(z_old_to_new, _p_t)
                loss = F.mse_loss(z_old_to_new, z_new)
                if ctl.ecafr or ctl.ecafr2:
                    ctl.probe("mse_old2new", float(loss.detach()))
                if self.alpha > 0:
                    ac, _ = loss_ac(z_old_to_new, self.beta)
                    loss = loss + self.alpha * ac
                # ECAF layer 5 in the ADAPTATION loop as well: this is where the old
                # prototypes are actually re-mapped, so a geometry constraint living
                # only in backbone training would be discarded by the fresh adapter.
                L_engram = ctl.ecaf_engram_loss(A_g)
                if L_engram is not None:
                    loss = loss + ctl.ecaf_leng * L_engram
                if ctl.ecafr3 and ctl.ecafr3_pair and ctl.ecafr3_step():
                    # Relation homeostasis goes on A's OWN output: no d_routed anywhere
                    # (round-6 lesson: routing the target through the frozen D made the
                    # objective blind to what the readout consumes).
                    L_edge = ctl.ecafr3_relation_loss(A_g, old_means, old_covs)
                    if L_edge is not None:
                        if ctl.ecafr_probe_once("A3"):
                            try:
                                gp = [q for q in adapter.parameters() if q.requires_grad]
                                g1 = torch.autograd.grad(loss, gp, retain_graph=True,
                                                         allow_unused=True)
                                g2 = torch.autograd.grad(ctl.ecafr3_edge * L_edge, gp,
                                                         retain_graph=True, allow_unused=True)
                                n1 = float(sum(float(x.pow(2).sum()) for x in g1 if x is not None)) ** 0.5
                                n2 = float(sum(float(x.pow(2).sum()) for x in g2 if x is not None)) ** 0.5
                                ctl.probe("r3_g_pair", n1); ctl.probe("r3_g_edge", n2)
                                print(f"[ecafr3-probe] |g_pair|={n1:.4g} |g_edge|={n2:.4g} "
                                      f"ratio={n2 / max(n1, 1e-9):.3g}", flush=True)
                            except Exception as exc:
                                print("[ecafr3-probe] failed:", repr(exc), flush=True)
                        loss = loss + ctl.ecafr3_edge * L_edge
                if st_old is not None and ctl.ecafr2 and ctl.ecafr2_dist:
                    L_sup = ctl.ecafr2_distribution_loss(A_g, d_routed, st_old,
                                                         ctl.ecafr2_capture_weight())
                    if L_sup is not None:
                        if ctl.ecafr_probe_once("A2"):
                            # One-shot gradient balance: a small loss value does not bound
                            # its gradient, and clip_grad_norm makes the DIRECTION the
                            # quantity that wins. Same probe that diagnosed round 5.
                            try:
                                gp = [q for q in adapter.parameters() if q.requires_grad]
                                g1 = torch.autograd.grad(loss, gp, retain_graph=True,
                                                         allow_unused=True)
                                g2 = torch.autograd.grad(ctl.ecafr2_leng * L_sup, gp,
                                                         retain_graph=True, allow_unused=True)
                                n1 = float(sum(float(x.pow(2).sum()) for x in g1 if x is not None)) ** 0.5
                                n2 = float(sum(float(x.pow(2).sum()) for x in g2 if x is not None)) ** 0.5
                                ctl.probe("g_pair", n1); ctl.probe("g_dist", n2)
                                print(f"[ecafr2-probe] |g_pair|={n1:.4g} |g_dist|={n2:.4g} "
                                      f"ratio={n2 / max(n1, 1e-9):.3g}", flush=True)
                            except Exception as exc:
                                print("[ecafr2-probe] failed:", repr(exc), flush=True)
                        loss = loss + ctl.ecafr2_leng * L_sup
                elif st_old is not None:
                    L_sup = ctl.ecafr_engram_loss(A_g, d_routed, st_old, ctl.ecafr_weight())
                    if L_sup is not None:
                        ctl.probe("leng", ctl.ecafr_leng * float(L_sup.detach()))
                        if ctl.ecafr_probe_once("A"):
                            # gradient-scale audit: a small loss value does not bound its
                            # gradient, and clip_grad_norm(1.0) makes the UPDATE direction
                            # the property that matters, not the loss magnitude.
                            try:
                                gp = [q for q in adapter.parameters() if q.requires_grad]
                                g1 = torch.autograd.grad(loss, gp, retain_graph=True,
                                                         allow_unused=True)
                                g2 = torch.autograd.grad(ctl.ecafr_leng * L_sup, gp,
                                                         retain_graph=True, allow_unused=True)
                                n1 = float(sum(float(x.pow(2).sum()) for x in g1 if x is not None)) ** 0.5
                                n2 = float(sum(float(x.pow(2).sum()) for x in g2 if x is not None)) ** 0.5
                                ctl.probe("gnorm_mse", n1); ctl.probe("gnorm_eng", n2)
                                print(f"[ecafr-probe-A] |g_mse|={n1:.4g} |g_eng|={n2:.4g} "
                                      f"eng/mse={n2 / max(n1, 1e-9):.3g}", flush=True)
                            except Exception as exc:
                                print("[ecafr-probe-A] failed:", repr(exc), flush=True)
                        loss = loss + ctl.ecafr_leng * L_sup
                        ctl.record_relational("A", {"kl": float(L_sup.detach()),
                                                    "q": 0.0, "clamped": 0.0, "n": 1})
                loss.backward()
                torch.nn.utils.clip_grad_norm_(adapter.parameters(), 1.0)
                optimizer.step()
            lr_scheduler.step()
            if sh is not None:
                sh["r_epoch"].append((ctl._sh_acc / max(1, ctl._sh_cnt)).detach().cpu().tolist())
                ctl._sh_acc = torch.zeros_like(ctl._sh_acc)
                ctl._sh_cnt = 0
            if epoch % 10 == 9:
                print(f"[LEBT adapt_distributions] epoch {epoch:03d}")
        adapter.eval()
        # H6-PI C2 (see the pre-loop comment): apply the measured residual correction.
        _res_mode = os.environ.get("GLIA_H6_TRANSPORT_RESIDUAL", "off").strip().lower()
        if _res_mode not in ("off", "kernel", "knn"):
            raise ValueError(f"GLIA_H6_TRANSPORT_RESIDUAL must be off|kernel|knn, got {_res_mode!r}")
        _res_delta = None
        # C11: measure the transport residual covariance ONCE on the last-epoch cache.
        if _pred_on and old_means.shape[0] > 0 and _res_cache is not None and _res_cache[0]:
            with torch.no_grad():
                _Zo = torch.cat(_res_cache[0])
                _Zn = torch.cat(_res_cache[1])
                _R = _Zn - A_g(_Zo)                              # (N, S) transport residual
                _pred_res_cov = torch.cov(_R.t())                # (S, S) Sigma_res
            _tr_res = float(torch.diagonal(_pred_res_cov).sum())
            _tr_old_m = float(torch.diagonal(
                self.covs[: old_means.shape[0]], dim1=1, dim2=2).sum(-1).mean())
            print(f"[H6-PI C11] predictive transport: gamma={_pred_gamma} "
                  f"tr(Sigma_res)/mean-tr(old cov)={_tr_res / max(_tr_old_m, 1e-12):.4f} "
                  f"(residual measured on {int(_Zo.shape[0])} current-task pairs)", flush=True)
        if _res_mode != "off" and old_means.shape[0] > 0 and _res_cache is not None and _res_cache[0]:
            self.model.eval()
            with torch.no_grad():
                Z_old = torch.cat(_res_cache[0])
                Z_new = torch.cat(_res_cache[1])
                R = Z_new - A_g(Z_old)                               # (N, S) transport residual
                D2 = torch.cdist(Z_old, old_means.float()) ** 2      # (N, C_old) old-space distances
                if _res_mode == "kernel":
                    dmin = D2.min(dim=1).values
                    sigma2 = 0.5 * dmin.median().clamp_min(1e-8)
                    W = torch.exp(-D2 / (2.0 * sigma2))
                    _res_delta = (W.t() @ R) / (W.sum(0).unsqueeze(1) + 1e-8)
                else:
                    k = min(int(os.environ.get("GLIA_H6_TRANSPORT_RESIDUAL_K", "32") or 32), Z_old.shape[0])
                    idx = D2.topk(k, dim=0, largest=False).indices    # (k, C_old)
                    _res_delta = R[idx].mean(0)                        # (C_old, S)
            print(f"[H6-PI C2] residual correction ({_res_mode}) for {old_means.shape[0]} old classes; "
                  f"mean |delta| = {float(_res_delta.norm(dim=1).mean()):.4f}", flush=True)
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = A_g(self.means)
                if _res_delta is not None:
                    self.means[: old_means.shape[0]] = self.means[: old_means.shape[0]] + _res_delta
                # C10 in the mean branch: identical evidence-proportional blend for the
                # mean-only strategy (inactive in frozen-H6 runs, kept for consistency).
                if _c10_on and _n_old > 0:
                    _tr_o = torch.diagonal(old_covs[:_n_old], dim1=1, dim2=2).sum(-1).clamp_min(1e-12)
                    _e = ((self.means[:_n_old] - old_means[:_n_old]).pow(2).sum(-1) / _tr_o).clamp_min(0)
                    _z_prev = self._h6_stat_slow[:_n_old]
                    _a = (self._h6_stat_alpha * torch.tanh(_z_prev * _e / max(self._h6_stat_theta, 1e-12))).clamp_min(0).unsqueeze(1)
                    self.means[:_n_old] = (1.0 - _a) * old_means[:_n_old] + _a * self.means[:_n_old]
                    self._h6_stat_slow[:_n_old] = (self._h6_stat_slow_rho * _z_prev
                                                   + (1.0 - self._h6_stat_slow_rho) * _e)
                    _c10_ac.extend(_a.squeeze(1).tolist())
            if self.adaptation_strategy in ("full", "diag"):
                for c in range(self.means.size(0)):
                    dist = self._safe_mvn(old_means[c], old_covs[c])
                    samples = dist.sample((self.N,))
                    samples_new = A_g(samples)
                    if _res_delta is not None and c < _res_delta.shape[0]:
                        samples_new = samples_new + _res_delta[c].unsqueeze(0)
                    mu_new = samples_new.mean(0)
                    cov_raw_new = torch.cov(samples_new.t())
                    # C11: uniform predictive inflation (frame-coherent, all old classes).
                    if _pred_on and _pred_res_cov is not None:
                        cov_raw_new = cov_raw_new + _pred_gamma * _pred_res_cov
                    cov_new = self.shrink_cov(cov_raw_new, self.shrink)
                    if self.adaptation_strategy == "diag":
                        cov_new = torch.diag(torch.diag(cov_new))
                    if _c10_on and c < _n_old:
                        # C10: evidence-proportional statistics maintenance.  e_c is the
                        # THIS-boundary transport displacement ratio (dimensionless),
                        # z_c the decayed integral of past such ratios.  Their product
                        # gates the convex blend ADDITIVELY into the stored statistics;
                        # a_c in [0, alpha] with no asymmetric clip.
                        _tr_oc = torch.diagonal(old_covs[c]).sum().clamp_min(1e-12)
                        _e_c = float(((mu_new - old_means[c]).pow(2).sum() / _tr_oc).clamp_min(0))
                        _z_prev = float(self._h6_stat_slow[c])
                        _a_c = min(max(self._h6_stat_alpha * math.tanh(
                            _z_prev * _e_c / max(self._h6_stat_theta, 1e-12)), 0.0), 1.0)
                        self.means[c] = (1.0 - _a_c) * old_means[c] + _a_c * mu_new
                        self.covs[c] = (1.0 - _a_c) * old_covs[c] + _a_c * cov_new
                        self.covs_raw[c] = (1.0 - _a_c) * old_covs_raw[c] + _a_c * cov_raw_new
                        self._h6_stat_slow[c] = (self._h6_stat_slow_rho * _z_prev
                                                 + (1.0 - self._h6_stat_slow_rho) * _e_c)
                        _c10_ac.append(_a_c)
                        _c10_ec.append(_e_c)
                        _c10_zc.append(_z_prev)
                    else:
                        self.means[c] = mu_new
                        self.covs[c] = cov_new
                        if True:      # unconditional since round 7 (Brain §7D)
                            # ECAF-R coordinate consistency (Brain §1.4): covs_raw must be
                            # transported together with means/covs, otherwise Fisher's S_w
                            # (from covs_raw) and S_b (from means) live in different
                            # feature spaces from the first adaptation onwards.
                            self.covs_raw[c] = cov_raw_new
                    if sh is not None:
                        Uref = ctl.shadow["uref"]
                        tr_o = float(torch.diagonal(old_covs[c]).sum())
                        tr_n = float(torch.diagonal(cov_new).sum())
                        disp = mu_new - old_means[c]
                        half = samples_new.shape[0] // 2
                        cov_h1 = torch.cov(samples_new[:half].t())
                        cov_h2 = torch.cov(samples_new[half:].t())
                        mu_h1 = samples_new[:half].mean(0)
                        mu_h2 = samples_new[half:].mean(0)
                        es = torch.diagonal(Uref.t() @ old_covs[c] @ Uref).clamp_min(0)
                        et = torch.diagonal(Uref.t() @ cov_new @ Uref).clamp_min(0)
                        birth = sum(1 for off in self.task_offset if off <= c) - 1
                        sh["classes"].append({
                            "class": int(c), "birth": int(birth),
                            "r_mean": round(float(np.mean([re[c] for re in sh["r_epoch"]])), 5),
                            "rho": round(tr_n / max(tr_o, 1e-12), 5),
                            "log_rho": round(float(np.log(max(tr_n, 1e-12) / max(tr_o, 1e-12))), 5),
                            "rho_h1": round(float(torch.diagonal(cov_h1).sum() / max(tr_o, 1e-12)), 5),
                            "rho_h2": round(float(torch.diagonal(cov_h2).sum() / max(tr_o, 1e-12)), 5),
                            "delta_raw": round(float(disp.norm()), 5),
                            "delta_rel": round(float(disp.norm() / max(float(old_means[c].norm()), 1e-8)), 5),
                            "delta_cos": round(float(F.cosine_similarity(disp, old_means[c], dim=0)), 5),
                            "delta_h1": round(float((mu_h1 - old_means[c]).norm()), 5),
                            "delta_h2": round(float((mu_h2 - old_means[c]).norm()), 5),
                            "mu_src_norm": round(float(old_means[c].norm()), 5),
                            "mu_tgt_norm": round(float(mu_new.norm()), 5),
                            "tr_src": round(tr_o, 5), "tr_tgt": round(tr_n, 5),
                            "mode_src": [round(float(x), 5) for x in es.flip(0)[:16]],
                            "mode_tgt": [round(float(x), 5) for x in et.flip(0)[:16]],
                            "mu_src": [round(float(x), 5) for x in old_means[c]],
                            "mu_tgt": [round(float(x), 5) for x in mu_new],
                        })
            if ctl.ecafr or ctl.ecafr2 or ctl.ecafr3 or os.environ.get("GLIA_ECAFR_PROBE") == "1":
                try:
                    acc_tr = self._transport_separability(A_g, old_means, old_covs)
                    if acc_tr is not None:
                        ctl.probe("transport_sep", acc_tr)
                        print(f"[ecafr] transported old-class separability = {acc_tr:.3f}",
                              flush=True)
                    ov = self._transport_overlap(A_g, old_means, old_covs)
                    for k in ("sep_all", "hit_old", "proto_shift"):
                        if k in ov:
                            ctl.probe("x_" + k, ov[k])
                    if ov:
                        print(f"[ecafr] old-vs-new: sep_all={ov['sep_all']:.3f} "
                              f"hit_old={ov['hit_old']:.3f} "
                              f"proto_shift={ov['proto_shift']:.3f} sd", flush=True)
                except Exception as exc:
                    print("[ecafr] separability probe failed:", repr(exc), flush=True)
            if old_means.shape[0] > 0:
                # audit line for the coordinate fix: covs_raw now follows the
                # transported prototypes, so Fisher's S_w and S_b share a frame.
                print(f"[ecafr] covs_raw transported with means/covs "
                      f"({old_means.shape[0]} old classes)", flush=True)
            # C10 smoke/observability gate: the blend-weight distribution must show a
            # WORKING RANGE (some classes near 0 = silent retention, some near alpha =
            # full maintenance); all-zero or all-saturated means theta is mis-scaled.
            if _c10_on and _c10_ac:
                _ac = torch.tensor(_c10_ac)
                _ec = torch.tensor(_c10_ec)
                _zc = torch.tensor(_c10_zc)
                print(f"[H6-PI C10] boundary t={t}: "
                      f"e_c med={float(_ec.median()):.4g} q90={float(_ec.quantile(0.9)):.4g} max={float(_ec.max()):.4g} | "
                      f"z med={float(_zc.median()):.4g} q90={float(_zc.quantile(0.9)):.4g} max={float(_zc.max()):.4g} | "
                      f"a_c mean={float(_ac.mean()):.4f} median={float(_ac.median()):.4f} max={float(_ac.max()):.4f} "
                      f"frac>0.5alpha={float((_ac > 0.5 * self._h6_stat_alpha).float().mean()):.3f} "
                      f"frac<0.05={float((_ac < 0.05).float().mean()):.3f} "
                      f"(n={len(_c10_ac)})", flush=True)
            # Diagnostic: per spectral mode, how far A_g displaces old means (new-space basis)
            if ctl.P_A is not None and old_means.shape[0] > 0:
                disp = A_g(old_means) - old_means
                ctl.transport_drift = ((disp @ ctl.U_new) ** 2).mean(0).sqrt().detach()
            if sh is not None:
                ctl.shadow["tasks"].append(sh)

    @torch.no_grad()
    def _transport_overlap(self, A_g, means, covs, n_per=8):
        """Does the transported old memory still win against the NEW classes?

        `_transport_separability` only asks whether old samples land nearest to their
        OWN old prototype (old-vs-old).  Retention, however, is decided by the Bayes
        classifier over old AND new prototypes, so the informative quantity is the
        nearest prototype over ALL of them.  Also reports how far A displaces each old
        prototype, in units of the class' own feature scale.
        """
        C = int(means.shape[0])
        if C < 2:
            return {}
        S = int(means.shape[1])
        Cn = int(self.means.shape[0])
        eye = torch.eye(S, device=means.device)
        base = 0.5 * (covs.float() + covs.float().transpose(1, 2))
        dg = torch.diagonal(base, dim1=1, dim2=2).mean().clamp_min(1e-8)
        chol = torch.linalg.cholesky(base + (1e-4 * float(dg) + 1e-8) * eye)
        nc = 0.5 * (self.covs.float() + self.covs.float().transpose(1, 2))
        nd = torch.diagonal(nc, dim1=1, dim2=2).mean().clamp_min(1e-8)
        prec = torch.linalg.inv(nc + (1e-4 * float(nd) + 1e-8) * eye)
        g = torch.Generator(device=means.device).manual_seed(7)
        eps = torch.randn(C, n_per, S, generator=g, device=means.device)
        zs = means.unsqueeze(1) + eps @ chol.transpose(1, 2)
        ys = A_g(zs.reshape(-1, S))
        diff = ys.unsqueeze(1) - self.means.unsqueeze(0)
        tmp = torch.einsum("bcs,cst->bct", diff, prec)
        pred = (tmp * diff).sum(-1).argmin(1)
        true = torch.arange(C, device=means.device).repeat_interleave(n_per)
        sep_all = float((pred == true).float().mean())
        hit_old = float((pred < C).float().mean())          # never taken by a new class
        # displacement in class-standard-deviation units
        sd = (torch.diagonal(base, dim1=1, dim2=2).mean(-1) / float(S)).sqrt().clamp_min(1e-8)
        shift = (A_g(means) - means).norm(dim=-1) / sd
        return {"sep_all": sep_all, "hit_old": hit_old,
                "proto_shift": float(shift.median()), "n_new": Cn}

    @torch.no_grad()
    def _transport_separability(self, A_g, means, covs, n_per=8):
        """Fraction of OLD-class Gaussian samples that land nearest to their own
        TRANSPORTED prototype after A.  This is the direct answer to Brain's question
        "A 路搬运后的旧类别分布是否仍然可分" -- if it collapses, the transport, not the
        classifier, destroyed the old classes.
        """
        C = int(means.shape[0])
        if C < 2:
            return None
        S = int(means.shape[1])
        eye = torch.eye(S, device=means.device)
        base = 0.5 * (covs.float() + covs.float().transpose(1, 2))
        dg = torch.diagonal(base, dim1=1, dim2=2).mean().clamp_min(1e-8)
        cj = base + (1e-4 * float(dg) + 1e-8) * eye
        chol = torch.linalg.cholesky(cj)
        # classify with the TRANSPORTED covariance (that is the classifier geometry),
        # not the old-space one: samples and prototypes both live in the new space now.
        nc = 0.5 * (self.covs.float() + self.covs.float().transpose(1, 2))
        nd = torch.diagonal(nc, dim1=1, dim2=2).mean().clamp_min(1e-8)
        prec = torch.linalg.inv(nc + (1e-4 * float(nd) + 1e-8) * eye)
        g = torch.Generator(device=means.device).manual_seed(7)
        eps = torch.randn(C, n_per, S, generator=g, device=means.device)
        zs = means.unsqueeze(1) + eps @ chol.transpose(1, 2)
        ys = A_g(zs.reshape(-1, S))
        diff = ys.unsqueeze(1) - self.means.unsqueeze(0)
        tmp = torch.einsum("bcs,cst->bct", diff, prec)
        d2 = (tmp * diff).sum(-1)
        pred = d2.argmin(1)
        true = torch.arange(C, device=means.device).repeat_interleave(n_per)
        return float((pred == true).float().mean())

    @torch.no_grad()

    def _reactivation(self, z_new, means, inv_covs=None):
        """Ca signal = pattern-completion strength (cosine) of new features to old engrams."""
        z = torch.nn.functional.normalize(z_new.detach(), p=2, dim=1)
        m = torch.nn.functional.normalize(means, p=2, dim=1)
        sim = (z @ m.t()).clamp_min(0)                       # (B, C)
        return sim.max(0).values                             # (C,) reactivation strength

    @torch.no_grad()
    def _h6pi_readout_scores(self, features):
        """Opt-in alternative primary scores (negative distance, higher is better)."""
        mode = self._h6pi_readout
        mu = self.means.detach().float()
        n = mu.shape[0]
        key = (int(self.task_offset[-1]), mode)
        cache = self._h6pi_readout_cache
        if cache is None or cache[0] != key:
            covs = self.covs.detach().float()
            S = covs.shape[-1]
            eye = torch.eye(S, device=covs.device, dtype=covs.dtype)
            P_o = self.covs_inverted.detach().float()
            shrunk = torch.stack([0.5 * (c + c.t()) + 3.0 * torch.diagonal(c).mean() * eye + 1e-8 * eye
                                  for c in covs])
            P_r = torch.linalg.inv(shrunk)
            d_mean = torch.diagonal(covs, dim1=1, dim2=2).mean(-1).clamp_min(1e-8)
            reg = 0.5 * (covs + covs.transpose(1, 2)) + (1e-6 * d_mean).view(-1, 1, 1) * eye
            P_t = torch.linalg.inv(reg)
            cache = (key, {
                "P_o": P_o, "P_r": P_r, "P_t": P_t,
                "logdet_o": -torch.logdet(P_o), "logdet_r": -torch.logdet(P_r),
                "logdet_t": torch.logdet(reg),
                "tr_o": torch.stack([(P_o[c] * covs[c]).sum() for c in range(n)]).clamp_min(1e-12),
                "sq_over_trace": self._h6pi_acc_sq_disp[:n].detach().float()
                                 / torch.diagonal(covs, dim1=1, dim2=2).sum(-1).clamp_min(1e-12),
            })
            self._h6pi_readout_cache = cache
        c = cache[1]
        x = features.detach().float()
        if mode in ("official", "official_logdet", "official_selfnorm", "off_gate"):
            d = _h6pi_maha(F.normalize(x, p=2, dim=-1), F.normalize(mu, p=2, dim=-1), c["P_o"])
        elif mode in ("rawcov", "rawcov_logdet"):
            d = _h6pi_maha(x, mu, c["P_r"])
        elif mode == "truecov_qda":
            d = _h6pi_maha(x, mu, c["P_t"])
        else:
            d = _h6pi_maha(x, mu, c["P_o"])
        if mode in ("raw_logdet", "official_logdet"):
            d = d + c["logdet_o"].unsqueeze(0)
        elif mode == "rawcov_logdet":
            d = d + c["logdet_r"].unsqueeze(0)
        elif mode == "truecov_qda":
            d = d + c["logdet_t"].unsqueeze(0)
        if mode in ("raw_selfnorm", "official_selfnorm"):
            d = d / c["tr_o"].unsqueeze(0)
        if mode in ("raw_gate", "off_gate"):
            gate = (1.0 - float(self._h6pi_ca_gate) * c["sq_over_trace"]).clamp(min=0.5, max=1.0)
            d = d * gate.unsqueeze(0)
        return -d

    @torch.no_grad()
    def _h6pi_eval(self, t, val_loader):
        """Task-agnostic / task-aware accuracy under the opt-in primary readout."""
        from torchmetrics import Accuracy as _AccND
        self.model.eval()
        n = self.means.shape[0]
        tag_acc = _AccND("multiclass", num_classes=n)
        taw_acc = _AccND("multiclass", num_classes=self.classes_in_tasks[t])
        offset = self.task_offset[t]
        for images, target in val_loader:
            images = images.to(self.device, non_blocking=True)
            features = self.model(images)
            logits = self._h6pi_readout_scores(features)
            tag_preds = torch.argmax(logits, dim=1)
            taw_preds = torch.argmax(logits[:, offset:offset + self.classes_in_tasks[t]], dim=1) + offset
            tag_acc.update(tag_preds.cpu(), target)
            taw_acc.update(taw_preds.cpu(), target)
        return 0, float(taw_acc.compute()), float(tag_acc.compute())

    def _evaluate_raw_gate(self, t, val_loader):
        """PRIMARY readout: raw-feature Mahalanobis + Ca protect gate.

        Naming fix: historically `_eval_asg_nodamp` (came from the asg ablation
        series) but it is NOT an ablation for LEBT/B0P3 -- it is the primary
        readout. Differs from official: no L2 normalization, extra Ca gate.
        """
        from torchmetrics import Accuracy as _AccND
        self.model.eval()
        tag_acc = _AccND("multiclass", num_classes=self.means.shape[0])
        taw_acc = _AccND("multiclass", num_classes=self.classes_in_tasks[t])
        offset = self.task_offset[t]
        n = self.means.shape[0]
        diag = getattr(self, "_h6_diag", None)
        primary_context = None
        if diag is not None and bool(getattr(diag, "enabled", False)):
            primary_context = diag.get_primary_context()
        capture_classwise = bool(primary_context is not None)
        if capture_classwise:
            class_counts = torch.zeros(int(n), dtype=torch.long)
            class_correct = torch.zeros(int(n), dtype=torch.long)
        beta_record = float(__import__('os').environ.get("GLIA_ASG_PROT", 0.08))
        hybrid_tasks_record = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
        hybrid_weight_record = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0") or 1.0)
        for images, target in val_loader:
            images = images.to(self.device, non_blocking=True)
            features = self.model(images)
            diff = features.unsqueeze(1) - self.means.unsqueeze(0)
            res = diff.unsqueeze(2) @ self.covs_inverted.unsqueeze(0)
            res = res @ diff.unsqueeze(3)
            dist = res.squeeze(2).squeeze(2).clamp_min(0)
            beta = float(__import__('os').environ.get("GLIA_ASG_PROT", 0.08))
            if float(getattr(self, "_h6_reliability_gate", 0.0)) > 0 and self._h6pi_acc_sq_disp.numel() >= n:
                _tr = torch.diagonal(self.covs[:n], dim1=1, dim2=2).sum(-1).clamp_min(1e-12)
                _ratio = (self._h6pi_acc_sq_disp[:n] / _tr).clamp_min(0.0)
                # H6-PI C6: the absolute form (mode=absolute) multiplies every class by
                # g<=1, i.e. it is a *global* boost of old-class confidence.  That is why
                # it helps T20 but collapses the newest classes on permuted T10 orders.
                # The mean-preserving forms centre the statistic on a reference computed
                # from the same boundary, so the correction redistributes confidence
                # instead of shifting it: no protocol information, no task index.
                _gmode = getattr(self, "_h6_reliability_mode", "absolute")
                if _gmode == "absolute":
                    _delta = _ratio
                    _clip = (0.5, 1.0)
                else:
                    if _gmode == "curtask":
                        _off = self.task_offset[int(t)]
                        _hi = int(self.task_offset[int(t) + 1]) if int(t) + 1 < len(self.task_offset) else n
                        _ref = _ratio[_off:min(_hi, n)].mean()
                    elif _gmode == "median":
                        _ref = _ratio.median()
                    else:                       # "demean"
                        _ref = _ratio.mean()
                    _delta = _ratio - _ref
                    _clip = (0.5, 2.0)
                gate = (1.0 - self._h6_reliability_gate * _delta).clamp(
                    min=_clip[0], max=_clip[1]).unsqueeze(0)
            else:
                gate = ca_protect_gate(dist, self.class_ca_states[:n], beta)
            logits = -(dist * gate)
            # Hybrid readout (eval-only): the official BiCyC normalized
            # Mahalanobis is markedly better on the earliest classes, while
            # raw+Ca is better on later classes.  Blend per class so the
            # early-task decision boundary is the official one without giving
            # up the raw readout's late-task gains.
            _hyb_tasks = int(os.environ.get("GLIA_EVAL_HYBRID_EARLY_TASKS", "0") or 0)
            if _hyb_tasks > 0:
                _n_early = int(self.task_offset[min(_hyb_tasks, len(self.task_offset)) - 1])
                _n_early = min(_n_early, n)
                if _n_early > 0:
                    _feat_n = F.normalize(features, p=2, dim=-1)
                    _mean_n = F.normalize(self.means[:n], p=2, dim=-1)
                    _diff_n = _feat_n.unsqueeze(1) - _mean_n.unsqueeze(0)
                    _res_n = _diff_n.unsqueeze(2) @ self.covs_inverted.unsqueeze(0)
                    _res_n = _res_n @ _diff_n.unsqueeze(3)
                    _dist_n = _res_n.squeeze(2).squeeze(2).clamp_min(0)
                    _w = float(os.environ.get("GLIA_EVAL_HYBRID_WEIGHT", "1.0") or 1.0)
                    _raw = (dist * gate)[:, :_n_early]
                    logits[:, :_n_early] = -((1.0 - _w) * _raw + _w * _dist_n[:, :_n_early])
            tag_preds = torch.argmax(logits, dim=1)
            taw_preds = torch.argmax(logits[:, offset:offset + self.classes_in_tasks[t]], dim=1) + offset
            tag_acc.update(tag_preds.cpu(), target)
            taw_acc.update(taw_preds.cpu(), target)
            if capture_classwise:
                target_cpu = target.detach().cpu().long().reshape(-1)
                pred_cpu = tag_preds.detach().cpu().long().reshape(-1)
                if target_cpu.numel() != pred_cpu.numel():
                    raise RuntimeError("H6 primary readout prediction/target size mismatch")
                if target_cpu.numel() and (int(target_cpu.min()) < 0 or int(target_cpu.max()) >= int(n)):
                    raise RuntimeError("H6 primary readout target outside readout class range")
                class_counts += torch.bincount(target_cpu, minlength=int(n))
                class_correct += torch.bincount(
                    target_cpu[pred_cpu.eq(target_cpu)], minlength=int(n))
        if capture_classwise:
            diag.record_primary_readout(
                class_counts.tolist(), class_correct.tolist(),
                metadata={
                    "lebt_active": True,
                    "score": "raw_mahalanobis_times_ca_gate",
                    "ca_protection_beta": beta_record,
                    "hybrid_early_tasks": hybrid_tasks_record,
                    "hybrid_early_weight": hybrid_weight_record,
                    "hybrid_applied": bool(hybrid_tasks_record > 0),
                })
        return 0, float(taw_acc.compute()), float(tag_acc.compute())