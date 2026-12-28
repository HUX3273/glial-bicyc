"""LEBT x APG functional-channel fusion (R1-S3).

This module is a *new* sibling plugin.  It does not modify either parent
implementation (``bicyc_lebt`` or ``bicyc_apg``).

Functional definition
---------------------
The audit of the real code shows that LEBT does not own a separate optimizer
step.  Its ``P_A/P_D`` routers act on the A/D adapters and on the bidirectional
distillation loss; only the terms that depend on the new-task feature
``z_new`` inject gradient into the backbone.  APG's ``route_gradient`` acts at
the same 64-D feature tensor.  Since backward is linear, the two channels can
be separated *at the feature tensor* without inventing a new parameter group:

    transport-aware (C3)
        features_cls = P(features)      # CE + anti-collapse: plastic channel
        features_kd  = features         # LEBT A/D + prototype transport: untouched
        => g_backbone = P^T g_plastic + g_transport

    naive (C5)
        features_cls = P(features)
        features_kd  = P(features)
        => g_backbone = P^T (g_plastic + g_transport)

``P`` is APG's activity-geometry operator.  This is the real-code realisation
of ``Delta theta_fused = P_APG Delta theta_plastic + Delta theta_transport``;
it is not a claim that LEBT has an independent parameter update.

The APG base modes are reused verbatim: ``plastic`` -> transport-aware and
``all`` -> naive.  Isotropic / shuffled controls are also available through
the same class for C4 diagnostics.
"""
from __future__ import annotations

import os

import numpy as np
import torch

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.dose_schedule import frac_dose
from approach.bicyc_apg import Appr as APGAppr, _FUSION_MODES
from approach.ar_policy import apply_policy
from approach.h6_invariant_ops import (
    H6InvariantHooks, amap_separability_loss, apg_support_confidence,
    apg_pold_protection_weights,
)
from approach.pgq_state import validate_quadrature_config
from approach import r359_state
from approach import h6_c074_ttfc


_FUSION_TO_BASE = {
    "lebt_apg_transport_aware": "plastic",
    "lebt_apg_naive": "all",
}


class Appr(LEBTAppr, APGAppr):
    """Official BiCyC + LEBT transport + APG plastic-channel routing."""

    def __init__(self, *args, apg_mode: str = "lebt_apg_transport_aware", **kwargs):
        if os.environ.get("GLIA_FSCCL61_ARM", "").strip():
            from approach.glia61.config import apply_policy61
            apply_policy61()
        elif os.environ.get("GLIA_FSCCL61_PURE_BASE", "0") == "1":
            # Audit-only: pure H6_eff without instantiating a controller.
            from approach.glia61.config import apply_policy61
            apply_policy61()
        else:
            apply_policy()
        raw = str(apg_mode).lower()
        # C019 (CYCLE-10): identity APG plastic channel.  The frozen H6 runner
        # passes --apg-mode lebt_apg_transport_aware; for the single-factor
        # candidate C019 the APG base mode is forced to the structural "off"
        # path (direct super().train_backbone), so no feature-gradient routing
        # operator is applied.  LEBT routing is untouched.
        _c019_variant = os.environ.get("GLIA_H6_VARIANT", "legacy").strip() == "C019"
        if _c019_variant:
            raw = "off"
        if raw in _FUSION_TO_BASE:
            base_mode = _FUSION_TO_BASE[raw]
            self.fusion_arm = raw
        else:
            base_mode = raw
            self.fusion_arm = {
                "off": "lebt_apg_off",
                "plastic": "lebt_apg_plastic",
                "all": "lebt_apg_all",
                "shuffled": "lebt_apg_shuffled",
                "isotropic": "lebt_apg_isotropic",
            }.get(raw, raw)

        super().__init__(*args, apg_mode=base_mode, **kwargs)

        if raw in _FUSION_TO_BASE and not self.lebt_mode:
            raise RuntimeError(
                f"{raw} requires GLIA_VAR=lebt; got "
                f"{os.environ.get('GLIA_VAR', 'base')!r}"
            )

        # R1-S4 search knobs, all default-off.
        #   GLIA_APG_BLEND:  P_eff = (1-b) I + b P_APG
        #   GLIA_APG_OLD_PROJ / _MIX:  mix APG with an old-class
        #       between-class projection  I - lambda Q Q^T
        self.apg_blend = float(os.environ.get("GLIA_APG_BLEND", "1.0"))
        # C31: fraction-decayed transport strength (see _apg_frac_gain).
        self.apg_frac_mode = str(os.environ.get("GLIA_APG_FRAC_MODE", "off") or "off")
        self.apg_frac_kappa = float(os.environ.get("GLIA_APG_FRAC_KAPPA", "0") or 0.0)
        if self.apg_frac_mode not in ("off", "inv", "pow", "cube"):
            raise ValueError(
                f"GLIA_APG_FRAC_MODE must be off|inv|pow|cube, got {self.apg_frac_mode!r}")
        self.apg_old_proj = float(os.environ.get("GLIA_APG_OLD_PROJ", "0.0"))
        self.apg_old_mix = float(os.environ.get("GLIA_APG_OLD_MIX", "0.5"))
        self.apg_old_k = int(os.environ.get("GLIA_APG_OLD_K", "16"))
        # C22: the old-class projection rank is frozen at 16 while the number of old
        # classes (and therefore the achievable discriminative rank min(n_old, S))
        # grows along the chain, so the fraction of the old class geometry that the
        # readout correction can represent decays from 16/50 to 16/64.  This option
        # keeps a fixed COVERAGE of the achievable rank instead, never below the
        # frozen 16, so it is the identity at every onset where the frozen anchor
        # was measured (n_old <= 50) and only grows at the long-chain end.
        self.apg_old_k_cover = float(os.environ.get("GLIA_APG_OLD_K_COVER", "0.0") or 0.0)
        # TCTC (R1-S6): task-conditioned old-class projection.  Instead of one
        # global Q built from all 100 old means, keep a small between-class basis
        # per old task and reallocate the projection budget to the tasks whose
        # stored class means are closest to the incoming task's class means.
        # Risk is computed from training data of the incoming task and stored
        # old means only: no test labels and no future-forgetting information.
        self.task_proj = float(os.environ.get("GLIA_APG_TASK_PROJ", "0") or 0)
        self.task_k = int(os.environ.get("GLIA_APG_TASK_K", "8") or 8)
        self.task_temp = float(os.environ.get("GLIA_APG_TASK_TEMP", "0.1") or 0.1)
        self.task_mix = float(os.environ.get("GLIA_APG_TASK_MIX", "0.5") or 0.5)
        self.task_proj_base = float(os.environ.get("GLIA_APG_TASK_BASE", "0.75") or 0.75)
        self._task_q = []
        self._task_lambda = []
        self._task_risk = []
        self._task_p = None
        if not (0.0 <= self.apg_blend <= 1.0):
            raise ValueError(f"GLIA_APG_BLEND must be in [0,1], got {self.apg_blend}")
        if not (0.0 <= self.apg_old_proj <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_PROJ must be in [0,1], got {self.apg_old_proj}")
        if not (0.0 <= self.apg_old_mix <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_MIX must be in [0,1], got {self.apg_old_mix}")
        self._apg_old_q = None
        self._h6_apg_support_conf = None
        self._h6_apg_pold_weights = None
        self._h6_apg_support_install_events = 0
        self._h6_apg_support_install_attempts = 0
        # FSCCL-20: optional bounded state-conditioned controller.  When the
        # env var is unset the H6 path is unchanged.
        self._glia = None
        self._glia_action = None
        _arm61 = os.environ.get("GLIA_FSCCL61_ARM", "").strip()
        _arm = os.environ.get("GLIA_FSCCL_ARM", "").strip()
        if _arm61 and _arm:
            raise ValueError(
                "FSCCL-61 forbids GLIA_FSCCL_ARM/glia20 and "
                f"GLIA_FSCCL61_ARM in the same run: {_arm!r} vs {_arm61!r}")
        if _arm and not _arm61:
            from approach.glia20.controller import GliaController
            self._glia = GliaController(
                _arm,
                seed=int(os.environ.get("GLIA_FSCCL_SEED", "0") or 0),
                log_path=os.environ.get("GLIA_FSCCL_LOG", ""),
                lr=float(os.environ.get("GLIA_FSCCL_LR", "0.02") or 0.02),
                eps=float(os.environ.get("GLIA_FSCCL_EPS", "0.35") or 0.35),
            )

        # CYCLE-01: one opt-in facade for the six native operator groups.
        # 'legacy' -> cfg None -> every hook inert, zero new allocation, so this
        # constructor's behaviour is bit-identical to the pre-wiring tree.
        _variant = str(os.environ.get("GLIA_H6_VARIANT", "legacy") or "legacy").strip()
        if _variant in ("", "legacy"):
            self._h6_cfg = None
            self._h6_hooks = H6InvariantHooks(None)
        else:
            from approach.glia61.config import candidate_h6_config
            self._h6_cfg = candidate_h6_config(_variant)
            self._h6_hooks = H6InvariantHooks(self._h6_cfg)
        self._rgc_tracker = None
        self._rgc_active_snapshot = None
        self._rgc_batch_counter = 0
        self._rgc_task = -1
        self._rgc_bound_batches = 0
        self._rgc_parent_only_batches = 0
        self._rgc_version_mismatches = 0
        _rgc_enabled = (bool(getattr(self._h6_cfg, "use_rgc_apg_version_bound", False))
                        or _variant == "RGC-APG")
        if _rgc_enabled:
            from approach.h6_rgc_apg import RGCTracker
            self._rgc_tracker = RGCTracker(dim=int(self.S), window=10)
            if self.fusion_arm != "lebt_apg_transport_aware" or not bool(self.lebt_mode):
                raise RuntimeError(
                    "RGC-APG requires --apg-mode lebt_apg_transport_aware with GLIA_VAR=lebt")
        if _c019_variant:
            # Fail-closed evidence that the config and the runtime agree.
            if not bool(getattr(self._h6_cfg, "disable_apg_routing", False)):
                raise RuntimeError(
                    "C019 requested but disable_apg_routing is inactive in the candidate config")
            if str(getattr(self, "apg_mode", "")) != "off":
                raise RuntimeError(
                    f"C019 requires the APG plastic channel to be off, got {self.apg_mode!r}")
            if not bool(getattr(self, "lebt_mode", False)):
                raise RuntimeError("C019 requires the LEBT transport to remain active")
            self.fusion_arm = "lebt_apg_c019_apg_off"

        # ---- R341 PGQ / QMC-GC --------------------------------------------
        # The quadrature state is a H6-internal transport-state change only.
        # It is created for the two registered variants and is strictly off for
        # every legacy/candidate path (zero new allocations on those paths).
        self._pgq = None
        self._pgq_stage_eval_active = False
        self._pgq_eval_calls = {}
        _mode = (getattr(self._h6_cfg, "quadrature_state_mode", "off")
                 if self._h6_cfg is not None else "off")
        _vcfg = validate_quadrature_config(
            _variant, _mode, self.N, self.S, self.adaptation_strategy,
            os.environ.get("GLIA_H6_RUN_SEED", ""), os.environ.get("GLIA_IUSM", "0"))
        if _vcfg is not None:
            from approach.pgq_state import QuadratureState
            self._pgq = QuadratureState(
                mode=_vcfg["mode"], N=_vcfg["N"], S=_vcfg["S"],
                run_seed=_vcfg["run_seed"], device=self.device,
                diag_path=os.environ.get("GLIA_PGQ_DIAG_PATH", ""),
                eval_diag_path=os.environ.get("GLIA_PGQ_EVAL_DIAG_PATH", ""))

    def pre_train_process(self, t, trn_loader):
        """Rebuild LEBT/APG state, then snapshot the old-class subspace."""
        if getattr(self, "_pgq", None) is not None:
            self._pgq_stage_eval_active = False
        super().pre_train_process(t, trn_loader)
        if getattr(self, "_rgc_tracker", None) is not None:
            self._rgc_tracker.reset_task()
            self._rgc_active_snapshot = None
            self._rgc_task = int(t)
            self._rgc_bound_batches = 0
            self._rgc_parent_only_batches = 0
            self._rgc_version_mismatches = 0
            self._rgc_emit({"event": "h6_rgc_task_reset", "task": int(t),
                            "tracker_version": int(self._rgc_tracker.version)})
        # CYCLE-01 / C001: continuous state gate (structural hook).  Inert
        # unless cfg.use_continuous_gate is on.  The gate consumes one observable
        # current-task batch plus the stored old-class count -- no task id, no
        # future information.  The computed gates are exposed on ``self`` for
        # the APG route decision and the telemetry pass.  Overriding the LEBT
        # activation threshold itself is deliberately deferred to the Brain's
        # line-by-line review (this stage only certifies wiring + legacy parity).
        if getattr(self, "_h6_hooks", None) is not None and self._h6_hooks.gate is not None:
            try:
                _feats = None
                for _imgs, _ in trn_loader:
                    with torch.no_grad():
                        _feats = self.model(_imgs.to(self.device, non_blocking=True))
                    break
                if _feats is not None:
                    _n_old = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
                    _seen = _n_old + int(self.classes_in_tasks[-1]) if getattr(
                        self, "classes_in_tasks", None) else max(1, _n_old)
                    _g = self._h6_hooks.task_gates(_feats, int(_seen), int(t))
                    if _g is not None:
                        self._h6_g_lebt, self._h6_g_apg, self._h6_phi = (
                            float(_g[0]), float(_g[1]), float(_g[2]))
            except Exception as _h6e:  # a diagnostic/gate must never break training
                print(f"[h6-gate] task {t} skipped: {_h6e!r}", flush=True)
        if getattr(self, "_glia", None) is not None:
            self._glia.on_task_boundary()
        if getattr(self, "_glia40", None) is not None:
            self._glia40.on_task_boundary(self, task_for_log_only=int(t))
        self._apg_old_q = self._build_old_class_basis()
        self._install_apg_support_prior(t)
        if self.task_proj > 0.0:
            self._build_task_conditioned_basis(t, trn_loader)

    def _install_apg_support_prior(self, t):
        """Install C014's per-direction support prior or fail closed.

        C013 swallowed every installation error, so a device mismatch between
        the NumPy basis and the CUDA stored statistics made the whole
        mechanism an empty op on every task.  When the switch is enabled we
        now require a real installation whenever stored old classes exist;
        silent fallback would invalidate the causal comparison.
        """
        _hooks = getattr(self, "_h6_hooks", None)
        if _hooks is None or not getattr(_hooks.cfg, "use_apg_support_refresh", False):
            return
        _apg = getattr(self, "_apg", None)
        self._h6_apg_support_install_attempts += 1
        if _apg is None:
            raise RuntimeError("C014 support refresh requires an initialized APG state")
        if self._apg_old_q is None:
            if int(t) > 0:
                raise RuntimeError(
                    "C014 support refresh missing old-class basis after task 0")
            self._h6_apg_support_conf = None
            self._h6_apg_pold_weights = None
            _apg.set_support_prior(None, None)
            return
        _conf = apg_support_confidence(self.means, self.covs, self._apg_old_q)
        if _conf.numel() != int(self._apg_old_q.shape[1]):
            raise RuntimeError(
                "C014 support confidence unavailable: "
                f"got {int(_conf.numel())} directions for rank {int(self._apg_old_q.shape[1])}")
        _conf_np = _conf.detach().float().cpu().numpy().astype(np.float64)
        if not np.isfinite(_conf_np).all() or float(np.max(_conf_np)) <= 1e-8:
            raise RuntimeError("C015 support confidence is non-finite or identically zero")
        # C015: APG free-gain contraction keeps C014's absolute confidence,
        # while the old-class projector uses relative weights normalized by the
        # best-supported direction so the protection budget is not collapsed.
        _pold_w_t = apg_pold_protection_weights(_conf)
        if (_pold_w_t.numel() != int(self._apg_old_q.shape[1])
                or not bool(torch.isfinite(_pold_w_t).all())):
            raise RuntimeError("C015 calibrated P_old weights unavailable")
        _pold_w = _pold_w_t.detach().float().cpu().numpy().astype(np.float64)
        if not np.isfinite(_pold_w).all() or float(np.max(_pold_w)) <= 1e-8:
            raise RuntimeError("C015 calibrated P_old weights are degenerate")
        _apg.set_support_prior(self._apg_old_q, _conf_np)
        self._h6_apg_support_conf = _conf_np
        self._h6_apg_pold_weights = _pold_w
        self._h6_apg_support_install_events += 1
        self._apg_emit({
            "event": "h6_apg_support_refresh",
            "phase": "boundary",
            "task": int(t),
            "support_installed": 1,
            "support_rank": int(self._apg_old_q.shape[1]),
            "support_conf_mean": float(np.mean(_conf_np)),
            "support_conf_std": float(np.std(_conf_np)),
            "support_conf_min": float(np.min(_conf_np)),
            "support_conf_max": float(np.max(_conf_np)),
            "support_conf_nonzero": int(np.count_nonzero(_conf_np > 1e-8)),
            "pold_weight_mean": float(np.mean(_pold_w)),
            "pold_weight_std": float(np.std(_pold_w)),
            "pold_weight_min": float(np.min(_pold_w)),
            "pold_weight_max": float(np.max(_pold_w)),
            "pold_weight_nonzero": int(np.count_nonzero(_pold_w > 1e-8)),
            "pold_weight_argmax": int(np.argmax(_pold_w)),
            "support_conf_argmax": int(np.argmax(_conf_np)),
            "support_install_events": int(self._h6_apg_support_install_events),
            "refresh_count": int(getattr(_apg, "refresh_count", 0)),
            "free_gain_removed_last": float(
                getattr(_apg, "support_free_gain_removed_last", 0.0)),
            "free_gain_removed_total": float(
                getattr(_apg, "support_free_gain_removed_total", 0.0)),
            "support_trace_fraction_last": float(
                getattr(_apg, "support_trace_fraction_last", 0.0)),
        })

    def eval(self, t, val_loader):
        """CYCLE-02: real mechanism telemetry after the official evaluation.

        Inert in legacy mode (no hooks / no telemetry).  When enabled, computes
        the readout's Bayes logits on one observable validation batch so that
        ``recency_logit_gap`` and ``operator_ad_cond`` are genuine measurements
        rather than the placeholders produced when logits/targets are absent.
        The return value and all accuracy numbers are untouched.
        """
        # R359: capture post-task state here too (LEBT tasks may bypass the
        # LEBT-only eval hook in the frozen source path).
        r359_state.capture_post(self, t, val_loader)
        out = super().eval(t, val_loader)
        _pgq = getattr(self, "_pgq", None)
        if _pgq is not None:
            try:
                _pgq.maybe_record_eval_telemetry(self, t, val_loader)
            except Exception as _pe:
                # Reporting must never change the canonical metric or stop a run.
                print(f"[pgq-eval-diag] skipped: {_pe!r}", flush=True)
        _hooks = getattr(self, "_h6_hooks", None)
        if _hooks is None or _hooks.telemetry is None:
            return out
        try:
            with torch.no_grad():
                # CYCLE-04 Gate-2 fix: tst_loader[u] carries ONLY task-u (new) classes,
                # so `targets < num_old_classes` was always empty -> recency_gap=0.
                # Prefer an OLD-class batch from the base class's cached per-task
                # val loaders (global labels) for a genuine D_test^old probe.
                _probe_loaders = []
                if int(t) > 0 and getattr(self, "val_data_loaders", None):
                    _probe_loaders = list(self.val_data_loaders[:int(t)])
                _probe_loaders.append(val_loader)   # fallback / t==0 case
                _probe_pairs = []
                for _ld in _probe_loaders:
                    for _bi, _bt in _ld:
                        _probe_pairs.append((_bi, _bt))
                        break
                for _imgs, _tgt in _probe_pairs:
                    _z = self.model(_imgs.to(self.device, non_blocking=True))
                    _means = self.means.detach().float()
                    _covs = self.covs.detach().float()
                    if _means.shape[0] == 0 or _z.shape[0] == 0:
                        break
                    _n_old = int(self.task_offset[int(t)]) if getattr(
                        self, "task_offset", None) else 0
                    # CYCLE-03 / C006: Bayes temperature calibration + entropy fusion.
                    # Brain §3.4: replace the UNCALIBRATED Gaussian log-likelihood.
                    # The facade returns None unless the corresponding switch is on,
                    # so C001-C005 keep the verbatim -Mahalanobis^2 probe below.
                    _hops = getattr(self, "_h6_class_hops", None)
                    if _hops is None:
                        _hops = torch.zeros(int(_means.shape[0]), device=_means.device)
                    else:
                        _hops = _hops[:int(_means.shape[0])].to(_means.device)
                    _logits = _hooks.calibrated_logits(_z, _means, _covs, _hops, _n_old)
                    if _logits is None:
                        # frozen, uncalibrated probe: -Mahalanobis^2
                        _eye = torch.eye(_covs.shape[-1], device=_covs.device,
                                         dtype=_covs.dtype).unsqueeze(0)
                        _L = torch.linalg.cholesky(0.5 * (_covs + _covs.transpose(-1, -2))
                                                   + 1e-4 * _eye)
                        _diff = _z.float().unsqueeze(1) - _means.unsqueeze(0)
                        _sol = torch.linalg.solve_triangular(
                            _L.unsqueeze(0).expand(_z.shape[0], -1, -1, -1),
                            _diff.unsqueeze(-1), upper=False).squeeze(-1)
                        _logits = -_sol.pow(2).sum(dim=-1)
                    else:
                        # entropy fusion against the raw Mahalanobis logits
                        _eye = torch.eye(_covs.shape[-1], device=_covs.device,
                                         dtype=_covs.dtype).unsqueeze(0)
                        _L = torch.linalg.cholesky(0.5 * (_covs + _covs.transpose(-1, -2))
                                                   + 1e-4 * _eye)
                        _diff = _z.float().unsqueeze(1) - _means.unsqueeze(0)
                        _sol = torch.linalg.solve_triangular(
                            _L.unsqueeze(0).expand(_z.shape[0], -1, -1, -1),
                            _diff.unsqueeze(-1), upper=False).squeeze(-1)
                        _raw = -_sol.pow(2).sum(dim=-1)
                        _g = float(getattr(self, "_h6_g_apg", 1.0))
                        _fused = _hooks.fuse_logits(_logits, _raw, _g)
                        if _fused is not None:
                            _logits = _fused
                    _hooks.log_task(
                        task_id=int(t), num_seen_classes=int(_means.shape[0]),
                        features=_z.detach(), covs=_covs,
                        logits=_logits,
                        targets=_tgt.to(self.device, non_blocking=True),
                        num_old_classes=_n_old,
                        linear_A=getattr(self, "adapter_module", None),
                        linear_D=getattr(self, "distiller_module", None))
                    break
        except Exception as _te:  # diagnostics must never change the verdict
            print(f"[h6-telemetry] eval task {t} skipped: {_te!r}", flush=True)
        return out

    def post_train_process(self, t, trn_loader):
        super().post_train_process(t, trn_loader)
        # ---- C074 TTFC: per-stage two-view readout telemetry ----------------
        # Emit the query-side flip displacement and the fraction of eval
        # decisions changed by the two-view readout since the previous stage.
        # Telemetry only; the readout itself runs inside bicyc.Appr.eval.
        _ttfc_hooks = getattr(self, "_h6_hooks", None)
        _ttfc_cfg = getattr(_ttfc_hooks, "cfg", None) if _ttfc_hooks is not None else None
        if h6_c074_ttfc.flag_enabled(_ttfc_cfg):
            try:
                _q_tot = float(getattr(self, "_ttfc_eval_queries", 0.0))
                _ch_tot = float(getattr(self, "_ttfc_eval_changed", 0.0))
                _pair_tot = float(getattr(self, "_ttfc_eval_pair_sum", 0.0))
                _q_prev = float(getattr(self, "_ttfc_reported_queries", 0.0))
                _ch_prev = float(getattr(self, "_ttfc_reported_changed", 0.0))
                _pair_prev = float(getattr(self, "_ttfc_reported_pair_sum", 0.0))
                _dq = max(0.0, _q_tot - _q_prev)
                _dch = max(0.0, _ch_tot - _ch_prev)
                _dpair = max(0.0, _pair_tot - _pair_prev)
                self._ttfc_reported_queries = _q_tot
                self._ttfc_reported_changed = _ch_tot
                self._ttfc_reported_pair_sum = _pair_tot
                _rec = {
                    "event": "h6_c074_ttfc",
                    "phase": "task_end",
                    "task": int(t),
                    "ttfc_active": 1,
                    "ttfc_queries_delta": _dq,
                    "ttfc_changed_delta": _dch,
                    "ttfc_changed_frac_delta": (_dch / _dq) if _dq > 0 else 0.0,
                    "ttfc_flip_dist_mean_delta": (_dpair / _dq) if _dq > 0 else 0.0,
                }
                self._apg_emit(_rec)
                print(f"[c074-ttfc] task {int(t)} queries_delta={_dq:.0f} "
                      f"changed_frac={_rec['ttfc_changed_frac_delta']:.4g} "
                      f"flip_dist={_rec['ttfc_flip_dist_mean_delta']:.4g}", flush=True)
            except Exception as _ttfc_e:      # telemetry must never break a run
                print(f"[c074-ttfc] telemetry skipped: {_ttfc_e!r}", flush=True)
        _hooks = getattr(self, "_h6_hooks", None)
        _apg = getattr(self, "_apg", None)
        if (_hooks is not None and getattr(_hooks.cfg, "use_apg_support_refresh", False)
                and _apg is not None):
            _conf = getattr(self, "_h6_apg_support_conf", None)
            _pold_w = getattr(self, "_h6_apg_pold_weights", None)
            self._apg_emit({
                "event": "h6_apg_support_refresh",
                "phase": "task_end",
                "task": int(t),
                "support_installed": int(_conf is not None),
                "support_install_attempts": int(self._h6_apg_support_install_attempts),
                "support_install_events": int(self._h6_apg_support_install_events),
                "refresh_count": int(getattr(_apg, "refresh_count", 0)),
                "support_events": int(getattr(_apg, "support_events", 0)),
                "free_gain_removed_last": float(
                    getattr(_apg, "support_free_gain_removed_last", 0.0)),
                "free_gain_removed_total": float(
                    getattr(_apg, "support_free_gain_removed_total", 0.0)),
                "support_trace_fraction_last": float(
                    getattr(_apg, "support_trace_fraction_last", 0.0)),
                "support_conf_mean": float(np.mean(_conf)) if _conf is not None else 0.0,
                "support_conf_std": float(np.std(_conf)) if _conf is not None else 0.0,
                "pold_weight_mean": float(np.mean(_pold_w)) if _pold_w is not None else 0.0,
                "pold_weight_std": float(np.std(_pold_w)) if _pold_w is not None else 0.0,
                "pold_weight_max": float(np.max(_pold_w)) if _pold_w is not None else 0.0,
            })
        # R346: optional boundary-capsule writer (diagnostic sidecar only).
        _cap = getattr(self, "_r346_capsule_stage", None)
        if _cap is not None:
            from approach import r346_capsule
            result = r346_capsule.finish_capture(self, _cap)
            self._r346_capsule_stage = None
            if result:
                print(f"[r346-capsule] task {t}: {result}", flush=True)
        # CYCLE-01 / Module 6: persist the in-memory telemetry after each task.
        # In legacy mode the hooks hold no records and the path env is absent,
        # so this block is entirely inert.
        if getattr(self, "_h6_hooks", None) is not None and self._h6_hooks.enabled:
            _tp = str(os.environ.get("GLIA_H6_TELEMETRY_PATH", "") or "").strip()
            _recs = self._h6_hooks.telemetry_records()
            if _tp and _recs:
                try:
                    import json as _json
                    with open(_tp, "w", encoding="utf-8") as _fh:
                        _json.dump({"variant": str(os.environ.get("GLIA_H6_VARIANT", "legacy")),
                                    "records": _recs}, _fh, indent=2, sort_keys=True)
                except Exception as _te:
                    print(f"[h6-telemetry] write skipped: {_te!r}", flush=True)
        if getattr(self, "_glia40", None) is not None:
            flush = getattr(self._glia40, "flush_identity", None)
            if flush is not None:
                flush()
        if getattr(self, "_pgq", None) is not None:
            # Stage test loop (main_incremental) runs immediately after this hook;
            # evaluation-only telemetry is enabled only for that loop, not for
            # the per-epoch validation calls inside train_loop.
            self._pgq_stage_eval_active = True

    @torch.no_grad()
    def _build_task_conditioned_basis(self, t, trn_loader):
        """Old-task bases + training-only closeness risk -> one PSD operator.

        At the start of task ``t`` the backbone is still the old model and
        ``self.means`` is expressed in that same old frame.  New-task features
        collected here are therefore directly comparable to the old means.
        """
        import torch
        self._task_q, self._task_lambda, self._task_risk = [], [], []
        self._task_p = None
        means = getattr(self, "means", None)
        if means is None or means.shape[0] < 20:
            return
        n_old = int(means.shape[0])
        n_tasks = n_old // 10
        old = means[: n_tasks * 10].detach().float()
        n_tasks = old.shape[0] // 10
        if n_tasks < 2:
            return
        # Collect a small, deterministic probe of incoming-task features.
        self.model.eval()
        zs, ys = [], []
        for images, target in trn_loader:
            z = self.model(images.to(self.device))
            zs.append(z.detach().float().cpu())
            ys.append(target.detach().cpu())
            if sum(x.shape[0] for x in zs) >= 512:
                break
        if not zs:
            return
        z = torch.cat(zs, 0)[:512]
        y = torch.cat(ys, 0)[:512]
        uniq = torch.unique(y)
        new_means = []
        for c in uniq.tolist():
            sel = (y == int(c))
            if int(sel.sum()) >= 2:
                new_means.append(z[sel].mean(0))
        if len(new_means) < 2:
            return
        Mnew = torch.stack(new_means, 0)
        Mn = torch.nn.functional.normalize(Mnew, p=2, dim=1)
        On = torch.nn.functional.normalize(old.cpu(), p=2, dim=1)
        sim = Mn @ On.t()                                    # (C_new, C_old)
        risk = sim.max(0).values.reshape(n_tasks, 10).max(1).values
        # Mean-one reallocation: total projection budget stays fixed.
        w = torch.softmax(risk / max(self.task_temp, 1e-6), 0) * float(n_tasks)
        lam = (float(self.task_proj_base) * w).clamp(0.0, 1.0)
        P = torch.eye(int(self.S), dtype=torch.float32)
        for u in range(n_tasks):
            Mu = old[u * 10:(u + 1) * 10]
            Mu = Mu - Mu.mean(0, keepdim=True)
            try:
                _, _, Vh = torch.linalg.svd(Mu, full_matrices=False)
            except Exception:
                continue
            k = max(1, min(int(self.task_k), Vh.shape[0]))
            Q = Vh[:k].t()                       # (S, k) feature-space directions
            self._task_q.append(Q)
            self._task_lambda.append(float(lam[u]))
            self._task_risk.append(float(risk[u]))
            P = P - float(lam[u]) * (Q @ Q.t())
        P = 0.5 * (P + P.t())
        ev, U = torch.linalg.eigh(P)
        P = (U * ev.clamp(0.0, 1.0)) @ U.t()
        self._task_p = P.numpy()

    def _apg_frac_gain(self):
        """C31: transport strength vs the stored fraction of the label space.

        The aligned control (same lambda_bi, transport off) learns the last two tasks
        +3.4..+4.0 pp *better* than the official baseline while U20 with the transport on
        learns them 1.9..3.9 pp worse: the transport, not the distillation weight, is what
        costs late-chain plasticity.  Scaling the routing strength with
        f = n_old/(n_old+n_new) keeps the early-chain protection (where f is small and the
        margin is earned) and gives the late tasks their plasticity back.

        kappa = 0 returns 1.0 exactly, so the reference operator is bit-identical.
        """
        means = getattr(self, "means", None)
        n_old = int(means.shape[0]) if means is not None else 0
        counts = getattr(self, "classes_in_tasks", None) or []
        n_new = int(counts[-1]) if counts else 0
        return frac_dose(self.apg_frac_mode, self.apg_frac_kappa, n_old, n_new)

    def _current_parent_operator(self) -> np.ndarray:
        """The complete existing H6 parent operator, before RGC composition."""
        P = super()._current_operator()
        if self.fusion_arm != "lebt_apg_transport_aware":
            return P
        dim = P.shape[0]
        if self.task_proj > 0.0 and self._task_p is not None:
            P = (1.0 - self.task_mix) * P + self.task_mix * self._task_p
        blend = (float(self._glia_action.get("apg_blend", self.apg_blend))
                 if getattr(self, "_glia_action", None) else self.apg_blend)
        blend = float(min(1.0, max(0.0, blend * self._apg_frac_gain())))
        if blend < 1.0:
            P = (1.0 - blend) * np.eye(dim) + blend * P
        if self.apg_old_proj > 0.0 and self._apg_old_q is not None:
            Q = self._apg_old_q
            _proj = float(self.apg_old_proj)
            _hooks = getattr(self, "_h6_hooks", None)
            if _hooks is not None and getattr(_hooks.cfg, "use_amap_separability_apg", False):
                _proj *= float(getattr(self, "_h6_apg_exposure_gain", 1.0))
            # C015: P_old uses relative-confidence weights calibrated by the
            # best-supported direction, while APG refresh keeps C014's raw c.
            _pold_w = getattr(self, "_h6_apg_pold_weights", None)
            if _pold_w is not None and len(_pold_w) == Q.shape[1]:
                _q_eff = Q * np.sqrt(np.clip(_pold_w, 0.0, 1.0))[None, :]
                P_old = np.eye(dim) - _proj * (_q_eff @ _q_eff.T)
            else:
                P_old = np.eye(dim) - _proj * (Q @ Q.T)
            P = (1.0 - self.apg_old_mix) * P + self.apg_old_mix * P_old
        return P

    def _current_operator(self) -> np.ndarray:
        P = self._current_parent_operator()
        tracker = getattr(self, "_rgc_tracker", None)
        if tracker is None or tracker.snapshot is None:
            self._rgc_active_snapshot = None
            return P
        from approach.h6_rgc_apg import bind_parent
        self._rgc_batch_counter = int(getattr(self, "_rgc_batch_counter", 0)) + 1
        try:
            snapshot = bind_parent(tracker.snapshot, P, self._rgc_batch_counter)
        except Exception as exc:
            self._rgc_active_snapshot = None
            self._rgc_emit({
                "event": "h6_rgc_fail_closed",
                "reason": type(exc).__name__ + ":" + str(exc),
                "tracker_version": int(tracker.version),
                "batch_id": int(self._rgc_batch_counter),
            })
            return P
        self._rgc_active_snapshot = snapshot
        return np.asarray(snapshot.composed).copy()

    def _rgc_emit(self, record):
        rec = dict(record)
        rec.setdefault("event", "h6_rgc_apg")
        rec.setdefault("task", int(getattr(self, "_rgc_task", -1)))
        self._apg_emit(rec)

    def _rgc_after_optimizer_step(self, features, targets, task, epoch, batch_idx, num_batches):
        tracker = getattr(self, "_rgc_tracker", None)
        if tracker is None:
            return
        global_targets = (targets.detach().cpu().numpy().astype(np.int64)
                          + int(self.task_offset[int(task)]))
        parent = self._current_parent_operator()
        installed = tracker.observe_after_step(
            features.detach().float().cpu().numpy(), global_targets, parent)
        if installed is not None:
            rec = dict(installed.telemetry)
            rec.update({
                "event": "h6_rgc_window_install",
                "task": int(task),
                "tracker_version": int(installed.version),
                "window_steps": int(tracker.window),
            })
            self._rgc_emit(rec)
        elif tracker.last_install_error:
            self._rgc_emit({
                "event": "h6_rgc_window_rejected",
                "task": int(task),
                "tracker_version": int(tracker.version),
                "reason": str(tracker.last_install_error),
            })
        if (int(epoch) == int(self.nepochs) - 1
                and int(batch_idx) == int(num_batches) - 1):
            self._rgc_emit({
                "event": "h6_rgc_task_binding_summary",
                "task": int(task),
                "tracker_version": int(tracker.version),
                "rgc_bound_batches": int(self._rgc_bound_batches),
                "rgc_parent_only_batches": int(self._rgc_parent_only_batches),
                "rgc_version_mismatches": int(self._rgc_version_mismatches),
                "rgc_observation_steps": int(tracker.steps),
            })

    def _route_gradient(self, features, P, probe):
        """Use one immutable snapshot for both the actual backward map and its probes."""
        snapshot = getattr(self, "_rgc_active_snapshot", None)
        tracker = getattr(self, "_rgc_tracker", None)
        if snapshot is None or tracker is None:
            if tracker is not None:
                self._rgc_parent_only_batches = int(
                    getattr(self, "_rgc_parent_only_batches", 0)) + 1
            return super()._route_gradient(features, P, probe)
        tracker_version = int(tracker.version)
        self._rgc_bound_batches = int(getattr(self, "_rgc_bound_batches", 0)) + 1
        if int(snapshot.version) != tracker_version:
            self._rgc_version_mismatches = int(
                getattr(self, "_rgc_version_mismatches", 0)) + 1
            raise RuntimeError(
                "RGC snapshot/tracker version mismatch before backward: "
                f"{snapshot.version} != {tracker_version}")
        # P is the tensor made by bicyc_apg._route_features from the exact
        # P_np returned by _current_operator.  Verify it is the snapshot matrix.
        p_live = P.detach().float().cpu().numpy()
        if not np.allclose(p_live, snapshot.composed, rtol=0.0, atol=2e-6):
            raise RuntimeError("RGC routed tensor does not match captured batch snapshot")
        probe.update(snapshot.telemetry)
        probe["rgc_snapshot_version"] = int(snapshot.version)
        probe["rgc_tracker_version_at_bind"] = tracker_version
        probe["rgc_version_match"] = 1
        probe["rgc_snapshot_batch_id"] = int(snapshot.telemetry["rgc_batch_id"])
        probe["rgc_route_used"] = 1
        from approach.h6_rgc_apg import route_gradient_snapshot
        return route_gradient_snapshot(features, snapshot, probe, operator=P)

    def _build_old_class_basis(self):
        """Top old-class between-class directions in the 64-D feature space."""
        if self.apg_old_proj <= 0.0:
            return None
        means = getattr(self, "means", None)
        if means is None or means.shape[0] < 2:
            return None
        M = means.detach().float().cpu().numpy()
        M = M - M.mean(axis=0, keepdims=True)
        # Economy SVD: rows are class means, columns are feature coordinates.
        _, _, vt = np.linalg.svd(M, full_matrices=False)
        k = max(1, min(int(self.apg_old_k), vt.shape[0], int(self.S)))
        # CYCLE-01 / C006: adaptive OLD_K from the observed old-class count.
        # Hooks return None in legacy mode, so this branch is inert there and
        # the frozen k above is used bit-for-bit.
        _dyn_k = self._h6_hooks.adaptive_old_k(int(means.shape[0]))
        if _dyn_k is not None:
            k = max(1, min(int(_dyn_k), vt.shape[0], int(self.S)))
            self._apg_old_k_eff = int(k)
        if self.apg_old_k_cover > 0.0:
            n_old = int(means.shape[0])
            k_cov = int(round(self.apg_old_k_cover * min(n_old, int(self.S))))
            k = max(k, min(k_cov, vt.shape[0], int(self.S)))
            self._apg_old_k_eff = int(k)
        return np.ascontiguousarray(vt[:k].T)

    def _apg_emit(self, record: dict):
        rec = dict(record)
        rec["mode"] = self.fusion_arm
        rec["apg_base_mode"] = self.apg_mode
        super()._apg_emit(rec)

    def adapt_distributions(self, t, trn_loader, val_loader):
        # C5 diagnostic: the naive arm also applies the *same* P to the adapter
        # transport update.  C3/C4 deliberately do not set this attribute, so
        # their adapter path remains the original LEBT path bit-for-bit.
        if self.fusion_arm == "lebt_apg_naive" and self.lebt_mode:
            self._lebt.apg_adapter_operator = self._current_operator()
        old_n = int(self.task_offset[int(t)])
        old_mu = (self.means[:old_n].detach().clone() if old_n > 0 else None)
        old_cov = (self.covs[:old_n].detach().clone() if old_n > 0 else None)
        out = super().adapt_distributions(t, trn_loader, val_loader)
        if getattr(self, "_glia40", None) is not None and old_mu is not None:
            after_mu = self.means[:old_n].detach()
            after_cov = self.covs[:old_n].detach()
            self._glia40.on_adaptation(old_mu, old_cov, after_mu, after_cov)
        # C009 (direction F): gate APG old-class protection by the relative
        # loss of stored old-class Fisher separability caused by A-map transport.
        # A bounded loss in [0,1] gives a bounded exposure gain, preventing the
        # long-horizon A_last/A_inc collapse seen in C008.
        _hooks = getattr(self, "_h6_hooks", None)
        if (_hooks is not None and old_mu is not None
                and getattr(_hooks.cfg, "use_amap_separability_apg", False)):
            try:
                _after_mu = self.means[:old_n].detach()
                _sep_loss = amap_separability_loss(old_mu, _after_mu, old_cov)
                _gain = _hooks.amap_apg_separability_gain(_sep_loss)
                self._h6_apg_sep_loss = float(_sep_loss)
                self._h6_apg_exposure_gain = float(_gain)
                self._h6_apg_exposure_events = int(
                    getattr(self, "_h6_apg_exposure_events", 0)) + 1
                self._apg_emit({
                    "event": "h6_apg_separability",
                    "task": int(t),
                    "sep_loss": float(_sep_loss),
                    "exposure_gain": float(_gain),
                    "apg_old_proj_eff": float(self.apg_old_proj) * float(_gain),
                    "exposure_events": int(self._h6_apg_exposure_events),
                })
            except Exception as _exc:  # diagnostics never break training
                print(f"[h6-c009] apg separability telemetry skipped: {_exc!r}", flush=True)
        return out
