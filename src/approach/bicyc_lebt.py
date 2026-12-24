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
import hashlib   # used by the SHADOW=1 frozen-basis audit inside _adapt_routed
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

from approach.bicyc import Appr as OfficialAppr
# `loss_ac` is a MODULE-LEVEL helper in the official file (bicyc.py:31). The old
# code inherited it from a global scope that no longer exists; importing it
# explicitly is the only reason this line is here (bug found 2026-11-26:
# NameError inside _adapt_routed crashed every lebt run at task 1).
from approach.bicyc import loss_ac
from approach.pgq_state import cloud_shape_stats
from approach import r346_capsule
from approach import h6_margin
from approach import h6_support_probes
from approach import h6_adapter_metric
from approach import h6_affine_support
from approach import r358_diag
from approach import r359_state
from approach.apg_geometry import route_gradient

from .lebt_controller import LEBTController, gauss_stats, relational_kl
from .dose_schedule import frac_dose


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
        # C18: onset rule.  "fixed" reproduces the frozen absolute index
        # (t >= GLIA_LEBT_START_TASK).  "ready" removes the index entirely and
        # activates as soon as the transport is mathematically defined, i.e. as
        # soon as at least two old class engrams exist.  The readiness statistic
        # is model state, not task identity: it is defined for any task count,
        # any class split and any order.
        self.lebt_onset = str(os.environ.get("GLIA_LEBT_ONSET", "fixed") or "fixed")
        # C26: which half of LEBT is allowed to act.  "full" reproduces the frozen
        # behaviour.  "readout" keeps the statistical transport of the stored old
        # Gaussians and the transported readout, but leaves the training-time
        # distillation routing on the official path.  The measured trade-off (R68/R88)
        # is that the transport buys a {-2.5 pp} forgetting reduction at a {+2.0 pp}
        # peak cost, and the peak cost is produced by constraining feature learning
        # during the task; the retention benefit is produced by moving the stored
        # statistics.  Splitting the two tests whether the cost can be dropped while
        # the benefit is kept - a single change to one branch of one mechanism.
        self.lebt_scope = str(os.environ.get("GLIA_LEBT_SCOPE", "full") or "full")
        # C21: onset at a fixed number of PROTECTED CLASSES rather than a fixed task
        # index.  The frozen index happens to protect 50 classes in P0 (10 classes per
        # task, onset at t=5) and only 25 in P3 (5 per task), so the quantity the
        # transport actually depends on - how many old classes it must estimate from -
        # is set by the protocol rather than chosen.  n_old >= 50 reproduces P0 exactly
        # and is well defined for any class split.
        self.lebt_onset_classes = int(os.environ.get("GLIA_LEBT_ONSET_CLASSES", "50") or 50)
        # Anchor of the energy rule: tr(mean_i Sigma_i) measured at the verified P0
        # reference onset (task 5, 50 classes, 5.505 per class -> 275.25).  Set to this
        # value, the reference cell is reproduced exactly.
        self.lebt_onset_energy = float(os.environ.get("GLIA_LEBT_ONSET_ENERGY", "275.25") or 275.25)
        # C30: dose schedule driven by the KNOWN FRACTION of the label space.
        # Every measurement so far puts H6's cost on the tasks learned late in the chain:
        # their peak accuracy is 2-4 pp below the official baseline (per-task table, R121),
        # because the distillation constraint acts on an ever-growing set of old classes
        # while the new task's own plasticity budget stays fixed.  The natural index-free
        # correction is a dose that decays with the fraction of the label space already
        # stored:  f = n_old / (n_old + n_new)  with both counts observable at train time.
        # f is protocol-agnostic by construction (it is a property of the class split, not
        # of K), and kappa = 0 returns the previous arithmetic bit-for-bit.
        #   inv : gain = 1 / (1 + kappa f)
        #   pow : gain = (1 - f) ** kappa
        self.lebt_frac_mode = str(os.environ.get("GLIA_LEBT_FRAC_MODE", "off") or "off")
        self.lebt_frac_kappa = float(os.environ.get("GLIA_LEBT_FRAC_KAPPA", "0") or 0.0)
        if self.lebt_frac_mode not in ("off", "inv", "pow", "cube"):
            raise ValueError(f"GLIA_LEBT_FRAC_MODE must be off|inv|pow|cube, got {self.lebt_frac_mode!r}")
        self._lebt_ready_log = []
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
        # ---- C13: dimensionless bidirectional objective --------------------
        # The raw-feature MSE family scales as the squared feature RMS, which
        # grows monotonically along a task chain (measured 6x over T20, 3.4x
        # over T10).  Dividing the KD term by the current batch's feature
        # second moment removes that unit drift, so lambda_bi means the same
        # relative constraint strength at every task position and protocol.
        self.lossnorm = os.environ.get("GLIA_LOSSNORM", "off").strip() == "c13"
        self._ln_eps = float(os.environ.get("GLIA_LOSSNORM_EPS", "1e-6") or 1e-6)
        self._ln_acc = {"n": 0, "ce": 0.0, "kd": 0.0, "s2": 0.0}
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
        # CYCLE-03 / C004: persistent per-class hop/sample counters for the
        # covariance shrink operator.  Inert unless a h6 variant with
        # use_cov_shrinkage is active; legacy never reads these buffers.
        self._h6_class_hops = torch.zeros(200, dtype=torch.float32)
        self._h6_class_samples = torch.full((200,), float(getattr(self, "N", 512)))
        self._lebt = None
        self._bh = HarmonicBalance()
        self._official_history = []          # secondary readout, for dual reporting
        if self.lebt_mode:
            self._lebt = LEBTController(
                self, S=self.S,
                k_act=int(os.environ.get("GLIA_LEBT_K", 8)),
                n_collect=int(os.environ.get("GLIA_LEBT_N", 512)),
                tau=float(os.environ.get("GLIA_LEBT_TAU", 0.5)),
                floor_A=float(os.environ.get("GLIA_LEBT_FLOOR_A", 0.15)),
                floor_D=float(os.environ.get("GLIA_LEBT_FLOOR_D", 0.15)),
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

    # ---------------------------------------------------------------- hook 2
    def pre_train_process(self, t, trn_loader):
        """Official hook, then rebuild the spectral operator for this task."""
        if getattr(self, "_bh", None) is not None:
            self._bh.begin_task(int(t))
        super().pre_train_process(t, trn_loader)
        # --- C25: always measure the amount of old knowledge -------------------
        # The statistic is the total scatter of the stored old-class Gaussians,
        # tr(mean_i Sigma_i).  It is computed unconditionally (cheap: one trace per
        # task) and logged for every task, so the activation rule is auditable and
        # calibratable even on tasks where it does not fire.  It uses only the
        # model's own stored statistics: no task index, no task count, no future
        # task information, and it is defined for any class split.
        n_old_e = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
        old_energy = 0.0
        if n_old_e >= 2:
            covs = getattr(self, "covs_raw", None)
            if covs is None:
                covs = getattr(self, "covs", None)
            if covs is not None:
                try:
                    old_energy = float(torch.diagonal(covs[:n_old_e].mean(0).detach()).sum())
                except Exception:                 # diagnostics must never break training
                    old_energy = 0.0
        self._old_energy = old_energy
        if self.lebt_onset == "energy":
            self.lebt_active = bool(self.lebt_mode and old_energy >= float(self.lebt_onset_energy))
            self._lebt_ready_log.append({"task": int(t), "n_old_engrams": n_old_e,
                                         "old_energy": old_energy,
                                         "need": float(self.lebt_onset_energy),
                                         "active": bool(self.lebt_active)})
        elif self.lebt_onset in ("ready", "count"):
            n_old_engrams = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
            need = 2 if self.lebt_onset == "ready" else int(self.lebt_onset_classes)
            self.lebt_active = bool(self.lebt_mode and n_old_engrams >= need)
            self._lebt_ready_log.append({"task": int(t), "n_old_engrams": n_old_engrams,
                                         "need": need, "active": bool(self.lebt_active)})
        else:
            self.lebt_active = bool(self.lebt_mode and int(t) >= int(self.lebt_start_task))
        if self.lebt_active:
            self._lebt.build(t, self, trn_loader)

    # ---------------------------------------------------------------- hook 3
    def _task_scale(self, t):
        """Per-task distillation multiplier, index-safe beyond the list length.

        The frozen H6 list has exactly 10 entries.  A protocol with more tasks
        (e.g. T20) must not crash, and the value beyond the list is the neutral
        1.0, so a longer sequence simply falls back to the global lambda_bi.
        """
        scales = self.lebt_lambda_task_scales
        if not scales:
            return 1.0
        i = int(t)
        return float(scales[i]) if 0 <= i < len(scales) else 1.0

    def _frac_gain(self):
        """C30: dose multiplier from the fraction of the label space already stored.

        Uses only what the model can observe at training time: the number of old class
        Gaussians it already holds and the size of the current task's label set.  No task
        index, no task count, no future information - so the same rule means the same thing
        under any class split.  kappa = 0 (or mode "off") returns 1.0 exactly, which keeps
        the reference arithmetic bit-identical.  The arithmetic lives in
        ``approach.dose_schedule`` so it can be tested without torch.
        """
        means = getattr(self, "means", None)
        n_old = int(means.shape[0]) if means is not None else 0
        counts = getattr(self, "classes_in_tasks", None) or []
        n_new = int(counts[-1]) if counts else 0
        return frac_dose(self.lebt_frac_mode, self.lebt_frac_kappa, n_old, n_new)

    def _ln_scale(self, features):
        """C13 unit: mean feature second moment of the current batch.

        Pure function of the current model state; no labels, no task id, no
        future information.  Dividing the raw-feature MSE family by it makes
        the distillation objective dimensionless, so lambda_bi expresses the
        same *relative* constraint strength at every task position and under
        every protocol length.
        """
        return features.detach().pow(2).mean().clamp_min(self._ln_eps)

    def distill_bidirectional(self, t, base_loss, features, distiller, adapter, images):
        """Official loss; A/D routed through the spectral mask when LEBT is on.

        C13 (``GLIA_LOSSNORM=c13``) makes the whole KD term dimensionless by
        dividing it by the current batch's feature second moment.  When the
        switch is off this method is a pass-through and the arithmetic is
        bit-identical to the previous implementation.
        """
        # CYCLE-01 / C005: scale-normalised lambda_bi.  Hooks return None in
        # legacy mode, so the frozen lambda_bi is used bit-for-bit.  The
        # effective value depends only on the observed new/old class counts.
        _h6_lam = None
        if getattr(self, "_h6_hooks", None) is not None:
            _n_old = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
            _counts = getattr(self, "classes_in_tasks", None) or []
            _n_new = int(_counts[-1]) if _counts else 0
            _h6_lam = self._h6_hooks.effective_lambda_bi(_n_new, _n_old)
        if _h6_lam is not None:
            _saved_lam = float(self.lambda_bi)
            self.lambda_bi = float(_h6_lam)
            try:
                return self._distill_bidirectional_raw(
                    t, base_loss, features, distiller, adapter, images)
            finally:
                self.lambda_bi = _saved_lam
        total, kd = self._distill_bidirectional_raw(
            t, base_loss, features, distiller, adapter, images)
        if not self.lossnorm or t == 0:
            return total, kd
        inv = 1.0 / self._ln_scale(features)
        kd = kd * inv
        total = base_loss + kd
        try:
            with torch.no_grad():
                acc = self._ln_acc
                acc["n"] += 1
                acc["ce"] += float(base_loss.detach())
                acc["kd"] += float(kd.detach())
                acc["s2"] += float(self._ln_scale(features))
        except Exception:                       # diagnostics must never break training
            pass
        return total, kd

    def _distill_bidirectional_raw(self, t, base_loss, features, distiller, adapter, images):
        if not self.lebt_active or self.lebt_scope == "readout":
            # Task-conditioned budget must also cover the pre-LEBT tasks: Q03's
            # historical run passed lambda_bi=2.95 to the *official* path for
            # tasks 0-4, so "LEBT starts at 5" was not a clean late-start test.
            # Apply the per-task multiplier here too, and restore the global
            # value immediately so the active path still uses its own scaling.
            old_lam = float(self.lambda_bi)
            budget = 1.0
            if self.lebt_lambda_task_scales:
                budget *= self._task_scale(t)
            budget *= self._bh.scale
            budget *= self._frac_gain()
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
        r359_state.capture_pre(self, t, trn_loader, val_loader)
        old_mu = self.means[:old_n].detach().clone() if old_n > 0 else None
        old_cov = self.covs[:old_n].detach().clone() if old_n > 0 else None
        _pgq = getattr(self, "_pgq", None)
        if _pgq is not None:
            # Before router onset H6 uses the unwrapped official adapter path;
            # PGQ/QMC-GC must still persist the cloud there, so an H6-local
            # copy of the official state write is used (B0 is untouched).
            if not (self.lebt_active and self.adaptation_strategy != "none"):
                out = self._adapt_unrouted_quadrature(t, trn_loader, val_loader)
            else:
                out = self._adapt_routed(t, trn_loader, val_loader)
        elif not (self.lebt_active and self.adaptation_strategy != "none"):
            out = super().adapt_distributions(t, trn_loader, val_loader)
        else:
            out = self._adapt_routed(t, trn_loader, val_loader)
        r359_state.capture_mid(self, t, old_n)
        if old_mu is not None and old_mu.shape[0] > 0:
            self._bh.observe_drift(old_mu, old_cov,
                                   self.means[:old_n], self.covs[:old_n], t,
                                   apply=bool(self.lebt_active))
        return out

    def _h6_affine_support_teacher(self, trn_loader, old_means):
        """Fit an exemplar-free affine teacher for H6-AR's old class centres.

        The teacher is estimated from current-task ``old_model -> model`` pairs.
        It is used only as a weak extrapolation anchor while fitting A; it never
        changes the stored Gaussian state or the official evaluation path.
        """
        if (str(os.environ.get("GLIA_H6_VARIANT", "legacy")).strip() != "H6-AR"
                or old_means is None or old_means.ndim != 2 or old_means.shape[0] == 0):
            return None
        dataset = trn_loader.dataset
        n_pairs = int(len(dataset))
        if n_pairs < 2:
            return None
        pair_loader = torch.utils.data.DataLoader(
            dataset,
            batch_size=trn_loader.batch_size,
            num_workers=trn_loader.num_workers,
            shuffle=False,
            drop_last=False,
        )
        source, target = [], []
        with torch.no_grad():
            for images, _ in pair_loader:
                images = images.to(self.device, non_blocking=True)
                source.append(self.old_model(images).detach().float().cpu())
                target.append(self.model(images).detach().float().cpu())
        if not source:
            return None
        weight, bias = h6_affine_support.fit_ridge_affine(
            torch.cat(source, dim=0), torch.cat(target, dim=0))
        weight = weight.to(device=self.device, dtype=old_means.dtype)
        bias = bias.to(device=self.device, dtype=old_means.dtype)
        loss_weight = h6_affine_support.support_observation_weight(
            int(old_means.shape[0]), n_pairs)
        print(f"[h6-affine-support] pairs={n_pairs} centres={old_means.shape[0]} "
              f"weight={loss_weight:.6g}", flush=True)
        return weight, bias, loss_weight

    # ---------------------------------------------------- R341 PGQ (unrouted)
    # NOTE: no @torch.no_grad() here: the adapter training loop must retain
    # gradients. The quadrature state write below has its own no_grad block.
    def _adapt_unrouted_quadrature(self, t, trn_loader, val_loader):
        """H6-local copy of official adapt_distributions with PGQ/QMC-GC state.

        Used only before router onset (tasks < GLIA_LEBT_START_TASK) for the
        R341 variants.  The adapter training loop, warm start, optimizer, loss,
        clipping and covariance processing are copied verbatim from
        approach.bicyc.Appr.adapt_distributions; only the source of the mapped
        samples for the old-class moment write changes (quadrature cloud vs
        _safe_mvn Monte-Carlo draw).  B0 and legacy H6 never call this method.
        """
        _pgq = getattr(self, "_pgq", None)
        if _pgq is None:
            raise RuntimeError("_adapt_unrouted_quadrature requires an active PGQ state")
        _cap = r346_capsule.begin_capture(self, int(t))
        self._r346_capsule_stage = _cap
        trn_loader = torch.utils.data.DataLoader(
            trn_loader.dataset,
            batch_size=trn_loader.batch_size,
            num_workers=trn_loader.num_workers,
            shuffle=True,
            drop_last=True,
        )
        self.model.eval()
        adapter = self._build_mlp().to(self.device, non_blocking=True)
        if self.adapter_module is not None:
            try:
                adapter.load_state_dict(self.adapter_module.state_dict(), strict=True)
                print("[adapt_distributions] Warm-start adapter from backbone training.")
            except Exception as e:
                print(f"[adapt_distributions] Warm-start failed: {e}")
        optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
        old_means = self.means.clone()
        old_covs = self.covs.clone()
        _affine_support = self._h6_affine_support_teacher(trn_loader, old_means)
        if _cap is not None:
            _cap["tensors"]["old_means"] = old_means.detach().to("cpu", dtype=torch.float32).clone()
            _cap["tensors"]["old_covs"] = old_covs.detach().to("cpu", dtype=torch.float32).clone()
        # ---- R351 margin (default-off) ----
        _margin = None
        if h6_margin.enabled():
            _run_seed = int(os.environ.get("GLIA_H6_RUN_SEED", "0") or 0)
            _margin = h6_margin.MarginHelper(self, t, trn_loader, adapter, _run_seed)
            print(f"[r351-margin] task {t} arm={_margin.arm} {_margin.telemetry}", flush=True)
        # ---- R353 ASP (default-off) ----
        _asp = None
        _asp_gen = None
        if h6_support_probes.enabled():
            _run_seed = int(os.environ.get("GLIA_H6_RUN_SEED", "0") or 0)
            _asp = h6_support_probes.build_probe_support(
                self, t, trn_loader, old_means, self.device, run_seed=_run_seed)
            _asp_gen = h6_support_probes.make_generator(_run_seed, t)
        diag_pairs_old = None
        diag_pairs_new = None
        if r358_diag.enabled():
            diag_pairs_old = []
            diag_pairs_new = []
        for epoch in range(self.nepochs // 2):
            adapter.train()
            for images, targets in trn_loader:
                images = images.to(self.device, non_blocking=True)
                optimizer.zero_grad()
                with torch.no_grad():
                    z_new = self.model(images)
                    z_old = self.old_model(images)
                if r358_diag.enabled() and epoch == 0 and not diag_pairs_old:
                    diag_pairs_old.append(z_old.detach().to("cpu").clone())
                    diag_pairs_new.append(z_new.detach().to("cpu").clone())
                if _cap is not None and epoch == 0:
                    r346_capsule.capture_pair(_cap, z_old, z_new, targets)
                z_old_to_new = adapter(z_old)
                loss_cur = F.mse_loss(z_old_to_new, z_new)
                if _asp is not None:
                    _u_p, _v_p = _asp.sample(images.size(0), _asp_gen)
                    loss_probe = F.mse_loss(adapter(_u_p), _v_p)
                    loss = (1.0 - _asp.rho) * loss_cur + _asp.rho * loss_probe
                else:
                    loss = loss_cur
                if _affine_support is not None:
                    _w_aff, _b_aff, _support_weight = _affine_support
                    loss = loss + _support_weight * h6_affine_support.support_anchor_loss(
                        adapter, old_means, _w_aff, _b_aff)
                if self.alpha > 0:
                    ac, _ = loss_ac(z_old_to_new, self.beta)
                    loss = loss + self.alpha * ac
                if _margin is not None:
                    L_m, _mt = _margin.margin_loss(adapter)
                    loss = loss + h6_margin.LAMBDA_MARGIN * L_m
                loss.backward()
                torch.nn.utils.clip_grad_norm_(adapter.parameters(), 1.0)
                optimizer.step()
            lr_scheduler.step()
            if epoch % 10 == 9:
                print(f"[adapt_distributions] epoch {epoch:03d}")
        if _cap is not None:
            _cap["tensors"]["adapter_state"] = {
                k: v.detach().to("cpu", dtype=torch.float32).clone()
                for k, v in adapter.state_dict().items()}
            _ctl = getattr(self, "_lebt", None)
            if _ctl is not None:
                for _name in ("P_A", "U_new", "P_D", "U_old"):
                    _v = getattr(_ctl, _name, None)
                    if _v is not None:
                        _cap["tensors"][_name] = _v.detach().to("cpu", dtype=torch.float32).clone()
                _cap["meta"]["router_version"] = str(getattr(_ctl, "version", ""))
            _cap["tensors"]["wrapped_probe"] = torch.linspace(
                -1.0, 1.0, self.S * 8, dtype=torch.float32).reshape(8, self.S)
        adapter.eval()
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = adapter(self.means)
            if self.adaptation_strategy in ("full", "diag"):
                _t0 = time.time()
                _shapes = []
                _jit = 0
                _fb = 0
                for c in range(self.means.size(0)):
                    samples_new, _pmeta = _pgq.map_class(
                        c, old_means[c], old_covs[c], adapter, self.device)
                    _shapes.append(cloud_shape_stats(samples_new))
                    _jit += int(float(_pmeta.get("jitter", 0.0)) > 0.0)
                    _fb += int(bool(_pmeta.get("fallback")))
                    mu_new = samples_new.mean(0)
                    cov_new = torch.cov(samples_new.T)
                    cov_new = self.shrink_cov(cov_new, self.shrink)
                    if self.adaptation_strategy == "diag":
                        cov_new = torch.diag(torch.diag(cov_new))
                    self.means[c] = mu_new
                    self.covs[c] = cov_new
                    # Official unwrapped path does not refresh covs_raw; keep
                    # that exact semantics here (no new state-write behaviour).
                _pgq.record_task(int(t), "adapt", {
                    "n_old": int(self.means.size(0)),
                    "n_seen": int(self.means.size(0)),
                    "transport_wall_sec": float(time.time() - _t0),
                    "mapped_jitter_count": _jit,
                    "mapped_fallback_count": _fb,
                    "mapped_skew_absmean_mean": float(np.mean([x["skew_absmean"] for x in _shapes])),
                    "mapped_skew_absmax_max": float(np.max([x["skew_absmax"] for x in _shapes])),
                    "mapped_kurt_absmean_mean": float(np.mean([x["kurt_absmean"] for x in _shapes])),
                    "mapped_kurt_absmax_max": float(np.max([x["kurt_absmax"] for x in _shapes])),
                })
        if r358_diag.enabled() and diag_pairs_old:
            r358_diag.boundary_report(self, t, adapter, getattr(self, "_lebt", None),
                                      diag_pairs_old[0], diag_pairs_new[0], _asp)
        return None

    # ---------------------------------------------------------------- hook 5
    def eval(self, t, val_loader):
        """Primary readout for LEBT; official readout otherwise.

        For LEBT, the official readout is ALSO computed and appended to
        `_official_history`, so both can be reported without redefining what
        `aia` / `last` have always meant.
        """
        r359_state.capture_post(self, t, val_loader)
        if not self.lebt_active or self.lebt_scope == "train":
            # C27: "train" keeps the routed distillation and the statistical transport
            # but reads out with the official classifier, completing the 3-way
            # decomposition of which path carries the peak cost and which carries the
            # retention benefit:
            #   full    : loss routed, adapt routed, eval routed
            #   readout : loss official, adapt routed, eval routed   (C26)
            #   train   : loss routed,   adapt routed, eval official (C27)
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
        _c035_n_seen = int(self.means.shape[0])
        _c035_n_new = int(num_classes_in_t)
        self._c035_assign_birth_ca(_c035_n_seen, _c035_n_new)
        # ---- R341 PGQ/QMC-GC: initialise class-quadrature state at birth ----
        # Only active for --h6-variant PGQ / QMC-GC.  The inherited official
        # create_distributions has already appended this task's new means/covs;
        # the cloud is generated from that Gaussian with the same shared Z in
        # both modes (identity at task 0), and never enters any loss/gradient.
        _pgq = getattr(self, "_pgq", None)
        if _pgq is not None:
            n_seen = int(self.means.shape[0])
            n_new = int(num_classes_in_t)
            _t0 = time.time()
            _metas = []
            for c in range(max(0, n_seen - n_new), n_seen):
                _metas.append(_pgq.on_birth(c, self.means[c], self.covs[c], int(t)))
            _pgq.record_task(int(t), "birth", {
                "n_seen": n_seen, "n_new": n_new, "n_old": n_seen - n_new,
                "birth_wall_sec": float(time.time() - _t0),
                "birth_jitter_count": sum(1 for m in _metas if m.get("jitter", 0.0) > 0.0),
                "birth_fallback_count": sum(1 for m in _metas if m.get("fallback")),
                "birth_mean_err_max": max([float(m["mean_err_norm"]) for m in _metas] or [0.0]),
                "birth_cov_fro_err_max": max([float(m["cov_fro_err"]) for m in _metas] or [0.0]),
            })
        # ---- C13 diagnostic: per-task mean KD/CE ratio and feature unit ----
        # This is the direct test of the measured 6x unit drift: if C13 works,
        # the ratio must stop growing with task position.
        if self.lossnorm and self._ln_acc["n"] > 0:
            path = os.environ.get("GLIA_LN_DIAG_PATH", "").strip()
            if path:
                import json as _json
                n = float(self._ln_acc["n"])
                rec = {
                    "task": int(t),
                    "epochs": int(n),
                    "s2_mean": self._ln_acc["s2"] / n,
                    "ce_mean": self._ln_acc["ce"] / n,
                    "kd_mean": self._ln_acc["kd"] / n,
                    "kd_over_ce": (self._ln_acc["kd"] / max(self._ln_acc["ce"], 1e-12)),
                }
                try:
                    with open(path, "a", encoding="utf-8") as fh:
                        fh.write(_json.dumps(rec, ensure_ascii=False) + "\n")
                except Exception as exc:
                    print("[ln-diag] dump failed:", exc, flush=True)
        self._ln_acc = {"n": 0, "ce": 0.0, "kd": 0.0, "s2": 0.0}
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
        self._c035_emit_ca_diagnostics(
            t, _c035_n_seen, _c035_n_new
        )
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
            _metric_D = getattr(ctl, "_transport_metric", None)
            _post_D = getattr(ctl, "_posterior_transport", None)
            if _w is None and _metric_D is not None:
                # C018: D-direction distillation error measured in the readout's
                # predictive-Fisher metric (trace-normalised PSD, eigenvalues in
                # (0, 2]) instead of the isotropic Euclidean MSE.
                _eD = z_old_hat - z_old
                _MD = _metric_D.to(device=_eD.device, dtype=_eD.dtype)
                L_new2old = ((_eD @ _MD) * _eD).mean()
            elif _w is None and _post_D is not None:
                # C020: decision-space transport.  The D-direction target is the
                # official readout's posterior over the stored old classes, not
                # the old feature coordinates: KL( pi_old(z_old) || pi_old(D(z_new)) ).
                # Features free to move in directions that do not change the old
                # Bayes decisions; old decisions pinned to their pre-task value.
                L_new2old, _pst = ctl.posterior_transport_loss(z_old, z_old_hat)
                ctl.probe("c020_kl", _pst["kl"])
                ctl.probe("c020_kl_clamped", _pst["clamped"])
                ctl.probe("c020_mse_ref", float(F.mse_loss(z_old_hat, z_old).detach()))
                if "scale" in _pst:
                    ctl.probe("c020_scale", _pst["scale"])
                    ctl.probe("c020_dose", _pst["dose"])
            elif _w is None and getattr(ctl, "_angular_transport", False):
                # C022: the D-direction anchor measured on L2-normalised features,
                # i.e. in the geometry the official Bayes readout consumes.  Same
                # coordinates, same mask, same weight; only the radial component
                # (discarded by the readout) leaves the anchor.
                # C023: same geometry, rescaled to the running loss units of the
                # coordinate MSE (dose-matched), separating geometry from dose.
                L_new2old, _angst = ctl.angular_transport_loss(z_old, z_old_hat)
                ctl.probe("c022_ang", _angst["ang"])
                ctl.probe("c022_ang_raw", _angst["ang_raw"])
                ctl.probe("c022_mse_ref", _angst["mse_ref"])
                if "scale" in _angst:
                    ctl.probe("c022_scale", _angst["scale"])
            elif _w is None:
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
        _h6 = getattr(self, "_h6_hooks", None)
        _angular_on = (_h6 is not None and getattr(_h6, "cfg", None) is not None
                       and (bool(_h6.cfg.use_angular_scc) or _h6.cfg.lambda_proto_sep > 0.0))
        if _angular_on:
            # CYCLE-03 / C004: replace the Euclidean pair-preserve term with an
            # angle-structure consistency term on the old prototypes, computed on the
            # same batch and weighted by lambda_pair to keep the budget matched.
            # prev = stored old means; curr = their image under the A adapter.
            # Legacy: _angular_on False -> verbatim pair-preserve math below.
            try:
                with torch.no_grad():
                    _m_prev = self.means.detach().float()
                _m_curr = A_g(_m_prev)
                _ang = _h6.angular_scc(z_old, z_new, _m_prev, _m_curr)
                if _ang is not None:
                    L_pair = _ang
            except Exception as _h6e:              # diagnostics must never break a run
                print(f"[h6-scc] task {t} skipped: {_h6e!r}", flush=True)
        elif self.pair_preserve and self.lambda_pair > 0:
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
            lam_bi *= self._task_scale(t)
        lam_bi *= self._bh.scale
        lam_bi *= self._frac_gain()
        kd = lam_bi * (L_new2old + L_old2new) \
           + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
           + self.lambda_pair * L_pair
        if L_tctc_geom is not None:
            kd = kd + self.tctc_geom * L_tctc_geom
        if L_engram is not None:
            kd = kd + ctl.ecaf_leng * L_engram
        ctl.log_cycle(r_new, r_old)
        return base_loss + kd, kd

    def _c035_ca_enabled(self) -> bool:
        hooks = getattr(self, "_h6_hooks", None)
        cfg = getattr(hooks, "cfg", None)
        if cfg is None:
            return False
        return bool(getattr(cfg, "use_reactivation_ca_readout", False))

    def _c035_begin_reactivation(self, n_old: int) -> None:
        if not self._c035_ca_enabled():
            return

        n_old = int(n_old)
        if n_old < 0:
            raise ValueError("n_old must be non-negative")

        self._c035_ca_sum = torch.zeros(
            n_old, dtype=torch.float64, device=self.device
        )
        self._c035_ca_batches = 0
        self._c035_ca_old_updates = 0
        self._c035_ca_ready_n_old = None
        self._c035_ca_birth_assignments = 0
        self._c035_ca_birth_prior = 0.0

    def _c035_accumulate_reactivation(self, z_new: torch.Tensor,
                                      old_means: torch.Tensor) -> None:
        if not self._c035_ca_enabled():
            return

        if not hasattr(self, "_c035_ca_sum") or not hasattr(self, "_c035_ca_batches"):
            raise RuntimeError("C035 begin must precede reactivation accumulation")
        if z_new.ndim != 2 or old_means.ndim != 2:
            raise ValueError("z_new and old_means must both be rank-2")
        if z_new.shape[0] <= 0:
            raise ValueError("reactivation requires a non-empty current batch")
        if z_new.shape[1] != old_means.shape[1]:
            raise ValueError("feature dimensions differ between z_new and old_means")
        if old_means.shape[0] != self._c035_ca_sum.shape[0]:
            raise ValueError("old class count changed within a C035 boundary")
        if z_new.device != old_means.device or z_new.device != self._c035_ca_sum.device:
            raise ValueError("C035 reactivation tensors must share one device")
        if not bool(torch.isfinite(z_new).all()):
            raise FloatingPointError("non-finite current features for C035")
        if not bool(torch.isfinite(old_means).all()):
            raise FloatingPointError("non-finite old means for C035")

        if old_means.shape[0] == 0:
            self._c035_ca_batches = int(self._c035_ca_batches) + 1
            return

        with torch.no_grad():
            reactivation = self._reactivation(z_new.detach(), old_means.detach())

        if reactivation.shape != self._c035_ca_sum.shape:
            raise RuntimeError("native reactivation returned an unexpected shape")
        if not bool(torch.isfinite(reactivation).all()):
            raise FloatingPointError("non-finite native reactivation")
        if reactivation.numel() > 0:
            if float(reactivation.min()) < -1e-6 or float(reactivation.max()) > 1.0 + 1e-6:
                raise FloatingPointError("native reactivation escaped [0,1]")

        self._c035_ca_sum = self._c035_ca_sum + reactivation.detach().to(torch.float64)
        self._c035_ca_batches = int(self._c035_ca_batches) + 1

    def _c035_finish_reactivation(self) -> None:
        if not self._c035_ca_enabled():
            return
        if not hasattr(self, "_c035_ca_sum") or not hasattr(self, "_c035_ca_batches"):
            raise RuntimeError("C035 begin must precede finalization")

        n_old = int(self._c035_ca_sum.shape[0])
        if n_old == 0:
            self._c035_ca_old_updates = 0
            self._c035_ca_ready_n_old = 0
            return
        if int(self._c035_ca_batches) <= 0:
            raise RuntimeError("enabled routed C035 boundary observed zero batches")
        if self.class_ca_states.shape[0] < n_old:
            raise RuntimeError("class_ca_states is smaller than the old population")

        ca_old = self._c035_ca_sum / float(self._c035_ca_batches)
        ca_old = ca_old.to(device=self.class_ca_states.device,
                           dtype=self.class_ca_states.dtype)

        if ca_old.shape != (n_old,):
            raise RuntimeError("final C035 Ca shape mismatch")
        if not bool(torch.isfinite(ca_old).all()):
            raise FloatingPointError("non-finite finalized C035 Ca")
        if float(ca_old.min()) < -1e-6 or float(ca_old.max()) > 1.0 + 1e-6:
            raise FloatingPointError("finalized C035 Ca escaped [0,1]")
        ca_old = ca_old.detach().clamp(0.0, 1.0)

        with torch.no_grad():
            self.class_ca_states[:n_old].copy_(ca_old)

        self._c035_ca_old_updates = n_old
        self._c035_ca_ready_n_old = n_old

    def _c035_assign_birth_ca(self, n_seen: int, n_new: int) -> None:
        if not self._c035_ca_enabled():
            return

        n_seen = int(n_seen)
        n_new = int(n_new)
        n_old = n_seen - n_new
        if n_seen < 0 or n_new < 0 or n_old < 0:
            raise ValueError("invalid C035 seen/new class counts")
        if self.class_ca_states.shape[0] < n_seen:
            raise RuntimeError("class_ca_states is smaller than n_seen")

        gate_consumed = bool(self.lebt_active and self.lebt_scope != "train")
        if gate_consumed and n_old > 0:
            if getattr(self, "_c035_ca_ready_n_old", None) != n_old:
                raise RuntimeError("C035 gated readout lacks current old-class reactivation")

        if n_old > 0:
            old_ca = self.class_ca_states[:n_old].detach()
            if not bool(torch.isfinite(old_ca).all()):
                raise FloatingPointError("non-finite old Ca at class birth")
            birth_prior = torch.median(old_ca)
        else:
            birth_prior = torch.zeros(
                (), dtype=self.class_ca_states.dtype,
                device=self.class_ca_states.device,
            )

        if not bool(torch.isfinite(birth_prior)):
            raise FloatingPointError("non-finite C035 birth prior")

        if n_new > 0:
            with torch.no_grad():
                self.class_ca_states[n_old:n_seen].fill_(birth_prior)

        self._c035_ca_birth_assignments = n_new
        self._c035_ca_birth_prior = float(birth_prior.detach())

    def _c035_ca_diagnostics(self, n_seen: int, n_new: int) -> dict:
        import math

        n_seen = int(n_seen)
        n_new = int(n_new)
        n_old = n_seen - n_new

        if n_seen > 0:
            ca = self.class_ca_states[:n_seen].detach().float()
            if not bool(torch.isfinite(ca).all()):
                raise FloatingPointError("non-finite Ca in C035 diagnostics")
            ca_min = float(ca.min())
            ca_max = float(ca.max())
            ca_mean = float(ca.mean())
            ca_std = float(ca.std(unbiased=False))

            dummy_dists = torch.zeros(
                (1, n_seen), dtype=ca.dtype, device=ca.device
            )
            beta = float(os.environ.get("GLIA_ASG_PROT", 0.08))
            gate = ca_protect_gate(dummy_dists, ca, beta).squeeze(0)
            nonunit = int((gate.abs() - 1.0).abs().gt(1e-7).sum())
            gate_min = float(gate.min())
            gate_max = float(gate.max())
            gate_mean = float(gate.mean())
        else:
            ca_min = 0.0
            ca_max = 0.0
            ca_mean = 0.0
            ca_std = 0.0
            nonunit = 0
            gate_min = 1.0
            gate_max = 1.0
            gate_mean = 1.0

        gate_consumed = bool(self.lebt_active and self.lebt_scope != "train")
        ready = (not gate_consumed) or n_old == 0 or (
            getattr(self, "_c035_ca_ready_n_old", None) == n_old
        )

        record = {
            "c035_reactivation_ca_old_updates": int(
                getattr(self, "_c035_ca_old_updates", 0)
            ),
            "c035_reactivation_ca_batches": int(
                getattr(self, "_c035_ca_batches", 0)
            ),
            "c035_reactivation_ca_birth_assignments": int(
                getattr(self, "_c035_ca_birth_assignments", 0)
            ),
            "c035_reactivation_ca_birth_prior": float(
                getattr(self, "_c035_ca_birth_prior", 0.0)
            ),
            "c035_reactivation_ca_mean": ca_mean,
            "c035_reactivation_ca_std": ca_std,
            "c035_reactivation_ca_min": ca_min,
            "c035_reactivation_ca_max": ca_max,
            "c035_reactivation_ca_span": ca_max - ca_min,
            "c035_reactivation_ca_nonunit_classes": nonunit,
            "c035_reactivation_ca_gate_min": gate_min,
            "c035_reactivation_ca_gate_max": gate_max,
            "c035_reactivation_ca_gate_mean": gate_mean,
            "c035_reactivation_ca_ready": bool(ready),
        }
        for key, value in record.items():
            if isinstance(value, float) and not math.isfinite(value):
                raise FloatingPointError("non-finite C035 diagnostic: " + key)
        return record

    def _c035_emit_ca_diagnostics(self, t: int, n_seen: int, n_new: int) -> None:
        if not self._c035_ca_enabled():
            return

        record = self._c035_ca_diagnostics(n_seen, n_new)
        if int(record["c035_reactivation_ca_nonunit_classes"]) <= 0:
            return

        path = str(os.environ.get("GLIA_DIAG_PATH", "") or "").strip()
        if not path:
            return

        import json

        record["event"] = "c035_reactivation_ca"
        record["task"] = int(t)
        record["n_seen"] = int(n_seen)
        record["n_new"] = int(n_new)

        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    def _adapt_routed(self, t, trn_loader, val_loader):
        """Official adapt_distributions with the adapter routed through A_g (old -> new)."""
        _pgq = getattr(self, "_pgq", None)
        _cap = r346_capsule.begin_capture(self, int(t))
        self._r346_capsule_stage = _cap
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
        if _cap is not None:
            _cap["tensors"]["old_means"] = old_means.detach().to("cpu", dtype=torch.float32).clone()
            _cap["tensors"]["old_covs"] = old_covs.detach().to("cpu", dtype=torch.float32).clone()
        _affine_support = self._h6_affine_support_teacher(trn_loader, old_means)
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
        A_g = ctl.wrap(adapter, "A")
        # ---- R351 margin (default-off) ----
        _margin = None
        if h6_margin.enabled():
            _run_seed = int(os.environ.get("GLIA_H6_RUN_SEED", "0") or 0)
            _margin = h6_margin.MarginHelper(self, t, trn_loader, A_g, _run_seed)
            print(f"[r351-margin] task {t} arm={_margin.arm} {_margin.telemetry}", flush=True)
        # ---- R353 ASP (default-off) ----
        _asp = None
        _asp_gen = None
        if h6_support_probes.enabled():
            _run_seed = int(os.environ.get("GLIA_H6_RUN_SEED", "0") or 0)
            _asp = h6_support_probes.build_probe_support(
                self, t, trn_loader, old_means, self.device, run_seed=_run_seed)
            _asp_gen = h6_support_probes.make_generator(_run_seed, t)
        # ---- R355 RMAR (default-off) ----
        _rmar_qbar = None
        if h6_adapter_metric.enabled():
            _rmar_qbar, _ = h6_adapter_metric.build_precision_bank(
                self, t, trn_loader, val_loader)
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
        diag_pairs_old = None
        diag_pairs_new = None
        if r358_diag.enabled():
            diag_pairs_old = []
            diag_pairs_new = []
        _c035_on = self._c035_ca_enabled()
        if _c035_on:
            self._c035_begin_reactivation(int(old_means.shape[0]))
        for epoch in range(self.nepochs // 2):
            adapter.train()
            for images, targets in trn_loader:
                images = images.to(self.device, non_blocking=True)
                optimizer.zero_grad()
                with torch.no_grad():
                    z_new = self.model(images)
                    z_old = self.old_model(images)
                if _c035_on and int(old_means.shape[0]) > 0:
                    self._c035_accumulate_reactivation(z_new, old_means)
                if r358_diag.enabled() and epoch == 0 and not diag_pairs_old:
                    diag_pairs_old.append(z_old.detach().to("cpu").clone())
                    diag_pairs_new.append(z_new.detach().to("cpu").clone())
                if _cap is not None and epoch == 0:
                    r346_capsule.capture_pair(_cap, z_old, z_new, targets)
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
                if _rmar_qbar is not None:
                    loss_cur = h6_adapter_metric.rmar_loss(
                        z_old_to_new, z_new, targets, _rmar_qbar,
                        self.task_offset[t], self.is_normalization)
                else:
                    loss_cur = F.mse_loss(z_old_to_new, z_new)
                if _asp is not None:
                    _u_p, _v_p = _asp.sample(images.size(0), _asp_gen)
                    loss_probe = F.mse_loss(A_g(_u_p), _v_p)
                    loss = (1.0 - _asp.rho) * loss_cur + _asp.rho * loss_probe
                else:
                    loss = loss_cur
                if _affine_support is not None:
                    _w_aff, _b_aff, _support_weight = _affine_support
                    loss = loss + _support_weight * h6_affine_support.support_anchor_loss(
                        A_g, old_means, _w_aff, _b_aff)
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
                if _margin is not None:
                    L_m, _mt = _margin.margin_loss(A_g)
                    loss = loss + h6_margin.LAMBDA_MARGIN * L_m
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
        if _cap is not None:
            _cap["tensors"]["adapter_state"] = {
                k: v.detach().to("cpu", dtype=torch.float32).clone()
                for k, v in adapter.state_dict().items()}
            _ctl = getattr(self, "_lebt", None)
            if _ctl is not None:
                for _name in ("P_A", "U_new", "P_D", "U_old"):
                    _v = getattr(_ctl, _name, None)
                    if _v is not None:
                        _cap["tensors"][_name] = _v.detach().to("cpu", dtype=torch.float32).clone()
                _cap["meta"]["router_version"] = str(getattr(_ctl, "version", ""))
            _cap["tensors"]["wrapped_probe"] = torch.linspace(
                -1.0, 1.0, self.S * 8, dtype=torch.float32).reshape(8, self.S)
        if _c035_on:
            self._c035_finish_reactivation()
        adapter.eval()
        # CYCLE-01 / Module 6 telemetry: record covariance conditioning at the
        # adaptation point.  Hooks are inert in legacy mode (log_task returns
        # None and writes nothing), so the frozen path is untouched.
        if getattr(self, "_h6_hooks", None) is not None and self._h6_hooks.telemetry is not None:
            try:
                _hops = torch.full((int(old_covs.shape[0]),), float(int(t)),
                                   device=old_covs.device)
                _samples = torch.full((int(old_covs.shape[0]),), float(self.N),
                                      device=old_covs.device)
                _eye = torch.eye(old_covs.shape[-1], device=old_covs.device,
                                 dtype=old_covs.dtype)
                _shrunk = self._h6_hooks.shrink_covs(old_covs, _eye, _hops, _samples)
                self._h6_hooks.log_task(
                    task_id=int(t),
                    num_seen_classes=int(old_means.shape[0]),
                    features=old_means,
                    covs=(_shrunk if _shrunk is not None else old_covs),
                    linear_A=getattr(self, "distiller_module", None),
                    linear_D=None)
            except Exception as _cov_e:  # diagnostics never break training
                print(f"[h6-telemetry] adapt task {t} skipped: {_cov_e!r}", flush=True)
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = A_g(self.means)
            if self.adaptation_strategy in ("full", "diag"):
                _t0 = time.time() if _pgq is not None else 0.0
                _pgq_shapes, _pgq_jit, _pgq_fb = [], 0, 0
                for c in range(self.means.size(0)):
                    if _pgq is not None:
                        # R341: PGQ persistent cloud or matched QMC-GC
                        # regeneration.  Existing covariance processing below
                        # is untouched; the cloud never enters any training loss.
                        samples_new, _pmeta = _pgq.map_class(
                            c, old_means[c], old_covs[c], A_g, self.device)
                        _pgq_shapes.append(cloud_shape_stats(samples_new))
                        _pgq_jit += int(float(_pmeta.get("jitter", 0.0)) > 0.0)
                        _pgq_fb += int(bool(_pmeta.get("fallback")))
                    else:
                        dist = self._safe_mvn(old_means[c], old_covs[c])
                        samples = dist.sample((self.N,))
                        samples_new = A_g(samples)
                    mu_new = samples_new.mean(0)
                    cov_raw_new = torch.cov(samples_new.t())
                    cov_new = self.shrink_cov(cov_raw_new, self.shrink)
                    if self.adaptation_strategy == "diag":
                        cov_new = torch.diag(torch.diag(cov_new))
                    # CYCLE-03 / C004: hop/sample-aware covariance shrinkage on the
                    # REAL state write.  cov_new is already transported by A_g via
                    # sampling, so the transform here is the identity: the operator
                    # shrinks the re-estimated covariance toward its isotropic shell
                    # with strength growing with the class's hop count.  Legacy:
                    # shrink_covs returns None -> cov_new is untouched, bit-identical.
                    _shrunk_cov = None
                    _h6 = getattr(self, "_h6_hooks", None)
                    _cov_shrink_on = (_h6 is not None and getattr(_h6, "cfg", None) is not None
                                      and bool(_h6.cfg.use_cov_shrinkage))
                    if _cov_shrink_on:
                        try:
                            _one = cov_new.detach().float().unsqueeze(0)
                            _eye1 = torch.eye(cov_new.shape[-1], device=cov_new.device,
                                              dtype=torch.float32).unsqueeze(0)
                            _hop1 = torch.tensor([self._h6_class_hops[c]], dtype=torch.float32)
                            _samp1 = torch.tensor([self._h6_class_samples[c]], dtype=torch.float32)
                            _out = _h6.shrink_covs(_one, _eye1, _hop1, _samp1)
                            if _out is not None:
                                # keep the original dtype/device of the frozen path
                                _shrunk_cov = _out[0].to(cov_new.dtype)
                        except Exception as _h6e:           # never break training
                            _shrunk_cov = None
                    if _shrunk_cov is not None:
                        cov_new = _shrunk_cov
                    self.means[c] = mu_new
                    self.covs[c] = cov_new
                    # hop counter is a general per-class age signal (used by C004's
                    # shrink and C006's Bayes temperature).  Maintain it for every
                    # enabled h6 variant; legacy has no hooks and skips this entirely.
                    if _h6 is not None and getattr(_h6, "enabled", False):
                        self._h6_class_hops[c] += 1.0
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
            if _pgq is not None:
                _pgq.record_task(int(t), "adapt", {
                    "n_old": int(self.means.size(0)),
                    "n_seen": int(self.means.size(0)),
                    "transport_wall_sec": float(time.time() - _t0),
                    "mapped_jitter_count": _pgq_jit,
                    "mapped_fallback_count": _pgq_fb,
                    "mapped_skew_absmean_mean": float(np.mean([x["skew_absmean"] for x in _pgq_shapes])),
                    "mapped_skew_absmax_max": float(np.max([x["skew_absmax"] for x in _pgq_shapes])),
                    "mapped_kurt_absmean_mean": float(np.mean([x["kurt_absmean"] for x in _pgq_shapes])),
                    "mapped_kurt_absmax_max": float(np.max([x["kurt_absmax"] for x in _pgq_shapes])),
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
            # Diagnostic: per spectral mode, how far A_g displaces old means (new-space basis)
            if ctl.P_A is not None and old_means.shape[0] > 0:
                disp = A_g(old_means) - old_means
                ctl.transport_drift = ((disp @ ctl.U_new) ** 2).mean(0).sqrt().detach()
            if sh is not None:
                ctl.shadow["tasks"].append(sh)

        if r358_diag.enabled() and diag_pairs_old:
            r358_diag.boundary_report(self, t, adapter, ctl,
                                      diag_pairs_old[0], diag_pairs_new[0], _asp)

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
        for images, target in val_loader:
            images = images.to(self.device, non_blocking=True)
            features = self.model(images)
            diff = features.unsqueeze(1) - self.means.unsqueeze(0)
            res = diff.unsqueeze(2) @ self.covs_inverted.unsqueeze(0)
            res = res @ diff.unsqueeze(3)
            dist = res.squeeze(2).squeeze(2).clamp_min(0)
            beta = float(__import__('os').environ.get("GLIA_ASG_PROT", 0.08))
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
        return 0, float(taw_acc.compute()), float(tag_acc.compute())
