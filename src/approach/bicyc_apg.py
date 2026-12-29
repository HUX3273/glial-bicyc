"""BT-APG R1 plugin for the official BiCyC Appr.

Deployment
----------
This file is a *new* sibling module.  It does not modify ``approach/bicyc.py``
or any other official file.  The official main discovers it automatically and
runs it with ``--approach bicyc_apg``.

Modes
-----
``off``       exact official ``train_backbone`` (direct ``super()`` call).
``all``       B1: APG routes CE + anti-collapse + new->old distillation
              gradients that reach the 64-D backbone feature.
``plastic``   B2: APG routes CE + anti-collapse only; the new->old
              distillation path receives the unmodified feature tensor.
``shuffled``  B3: same as B2, with ``Q P Q^T`` (fixed per-run permutation Q).
``isotropic`` B4: same as B2, with a Frobenius-norm-matched ``scale * I``.

The split is implemented with a custom autograd Function whose forward is the
identity and whose backward multiplies only the 64-D feature gradient by
``P.T``.  Classifier, adapter, and distiller parameter gradients are untouched.
"""
import copy
import json
import os
from argparse import ArgumentParser
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch

from approach.bicyc import Appr as OfficialAppr
from approach.bicyc import compute_rotations, loss_ac
from approach import r358_diag
from approach.h6_functional_innovation import (
    empirical_ce_fisher,
    functional_innovation_reinvestment,
    old_readout_margin_fisher,
)

from approach.apg_geometry import (
    APG,
    EventCapture,
    calibrate_time_constant,
    make_isotropic_operator,
    make_shuffled_operator,
    matrix_stats,
    q_stats,
    resolve_top_k,
    restrict_to_span,
    discriminative_basis,
    restrict_to_basis,
    route_gradient,
)


_APG_MODES = ("off", "all", "plastic", "shuffled", "isotropic")
# Fusion labels are accepted by the parser but are only meaningful for the
# LEBT+APG combined approach (``bicyc_lebt_apg``).  Keeping them in the parser
# lets the experiment command line name the *functional* arm directly instead
# of translating it to an APG base mode by hand.
_FUSION_MODES = ("lebt_apg_transport_aware", "lebt_apg_naive")
_PARSER_MODES = _APG_MODES + _FUSION_MODES


def apg_gate_open(n_old: int, need: int, end_task: int, t: int) -> bool:
    """Pure helper for the count-based APG onset, kept testable without a model."""
    if t > end_task:
        return False
    return int(n_old) >= int(need)


class Appr(OfficialAppr):
    """Official BiCyC + APG feature-gradient routing."""

    # ------------------------------------------------------------------ parser
    @staticmethod
    def extra_parser(args):
        parent, extra = OfficialAppr.extra_parser(args)
        parser = ArgumentParser()
        parser.add_argument("--apg-mode", type=str, default="off", choices=_PARSER_MODES)
        parser.add_argument("--apg-beta", type=float, default=10.0,
                            help="APG spectral feedback strength (R059 default: 10.0).")
        parser.add_argument("--apg-seed", type=int, default=0,
                            help="Seed for the fixed B3 permutation (local RNG only).")
        parser.add_argument("--apg-diag-path", type=str, default="",
                            help="JSONL path for APG diagnostics; empty disables logging.")
        parser.add_argument("--apg-horizon-tasks", type=float, default=1.0,
                            help="APG memory horizon measured in whole tasks (default: 1.0).")
        parser.add_argument("--apg-stage", type=str, default="",
                            help="Optional stage label (R1S/R1F) written to diagnostics.")
        ours, extra = parser.parse_known_args(extra)
        for key, value in vars(ours).items():
            setattr(parent, key, value)
        return parent, extra

    # ------------------------------------------------------------------ init
    def __init__(
        self,
        *args,
        apg_mode: str = "off",
        apg_beta: float = 10.0,
        apg_seed: int = 0,
        apg_diag_path: str = "",
        apg_horizon_tasks: float = 1.0,
        apg_stage: str = "",
        **kwargs,
    ):
        super().__init__(*args, **kwargs)

        self.apg_mode = str(apg_mode).lower()
        if self.apg_mode not in _APG_MODES:
            raise ValueError(f"Unknown apg_mode={apg_mode!r}; expected one of {_APG_MODES}")
        self.apg_beta = float(apg_beta)
        if self.apg_beta < 0.0:
            raise ValueError(f"apg_beta must be >=0, got {apg_beta}")
        self.apg_seed = int(apg_seed)
        self.apg_diag_path = str(apg_diag_path)
        self.apg_horizon_tasks = float(apg_horizon_tasks)
        self.apg_stage = str(apg_stage)

        # R1-S4 search controls.  Defaults reproduce the R1-S3 behaviour
        # bit-for-bit; these are read from the environment so a single code
        # tree can evaluate a grid of LEBT x APG designs.
        self.apg_top_k_override = int(os.environ.get("GLIA_APG_TOPK", "0") or 0)
        self.apg_free_gain = float(os.environ.get("GLIA_APG_FREE_GAIN", "0.5"))
        self.apg_start_task = int(os.environ.get("GLIA_APG_START_TASK", "0") or 0)
        # C28: which quantity decides whether the APG routing is on.
        #   fixed  - the frozen absolute task index (GLIA_APG_START_TASK=6)
        #   count  - the observed size of the old-class set: activate once
        #            GLIA_APG_ONSET_CLASSES class means exist
        #   never  - leave the plastic-channel gradient un-routed for the whole chain
        # With onset=6 the same number acts at 50% of a 10-task chain and 30% of a
        # 20-task chain, so it means different things per protocol - one of the three
        # dependences listed in R59/R60 and the only one still in the code. It is also
        # the exact boundary of the per-task deficit measured at 200ep (tasks 6..9 are
        # the only tasks where the candidate loses final accuracy), so it is replaced
        # here rather than tuned.
        # R113 instrumentation: how many batches actually went through the routing
        # gate.  The diagnostic emitted batch/epoch records regardless of the gate, so
        # whether the routing fired at all was unmeasurable - an arm that claims
        # 'routing off' could not be verified.  Write-only.
        self._routed_batches = 0
        self._route_calls = 0
        self.apg_onset = str(os.environ.get("GLIA_APG_ONSET", "fixed") or "fixed")
        # C29: >= 0 enables the subspace restriction; the value is the rank cap
        # (0 = use the full old-class span).  -1 keeps the frozen full-space operator.
        self.apg_subspace = int(os.environ.get("GLIA_APG_SUBSPACE", "-1") or -1)
        self.apg_onset_classes = int(os.environ.get("GLIA_APG_ONSET_CLASSES", "0") or 0)
        self.apg_end_task = int(os.environ.get("GLIA_APG_END_TASK", "999999") or 999999)
        self.apg_late_start = int(os.environ.get("GLIA_APG_LATE_START", "999999") or 999999)
        self.apg_late_scale = float(os.environ.get("GLIA_APG_LATE_SCALE", "1.0"))
        self.apg_refresh = int(os.environ.get("GLIA_APG_REFRESH", "10") or 10)
        # C14: "fixed" keeps the frozen step-based cadence; "horizon" holds the
        # number of operator rebuilds per task constant across protocol/budget.
        self.apg_refresh_mode = str(
            os.environ.get("GLIA_APG_REFRESH_MODE", "fixed") or "fixed").strip()
        if self.apg_refresh_mode not in ("fixed", "horizon"):
            raise ValueError(
                f"GLIA_APG_REFRESH_MODE must be fixed|horizon, got {self.apg_refresh_mode!r}")
        self._apg_refresh = int(self.apg_refresh)
        self._apg_refresh_n = 0
        self.apg_epoch_start = int(os.environ.get("GLIA_APG_EPOCH_START", "0") or 0)
        self.apg_epoch_end = int(os.environ.get("GLIA_APG_EPOCH_END", "999999") or 999999)
        self._apg_epoch = 0

        self._apg: Optional[APG] = None
        self._apg_event: Optional[EventCapture] = None
        self._apg_q: Optional[np.ndarray] = None
        self._apg_q_matrix: Optional[np.ndarray] = None
        self._apg_diag_fh = None
        self._apg_last_q: Optional[np.ndarray] = None
        self._apg_prev_P: Optional[np.ndarray] = None
        self._apg_batches_per_task: Optional[int] = None
        self._apg_rho: Optional[float] = None
        self._apg_alpha: Optional[float] = None
        self._apg_top_k: Optional[int] = None
        # Per-parameter-group gradient/update ledger (sampled).  This is pure
        # instrumentation: it runs after backward and after optimizer.step(),
        # never modifies gradients or parameter values.
        self._apg_group_metrics: Optional[Dict[str, dict]] = None
        self._apg_group_snapshot: Optional[Dict[str, List[torch.Tensor]]] = None
        self._apg_group_names: List[str] = []

        # FSCCL Stage A-2: write-only checkpoint snapshots.  This is not a
        # probe: no forward pass, no loss/gradient/optimizer change.  Default
        # off, so H6 without GLIA_FUNC_CKPT_DIR is bit-for-bit unchanged.
        self._func_ckpt_dir = os.environ.get("GLIA_FUNC_CKPT_DIR", "").strip()
        raw_epochs = os.environ.get("GLIA_FUNC_CKPT_EPOCHS", "0,1,2,5,10,20,50,100,200")
        self._func_ckpt_epochs = sorted({
            int(x) for x in raw_epochs.split(",") if x.strip()
        })
        self._func_ckpt_count = 0

        # FSCCL-40: the glia20 controller is kept intact; this is a separate
        # state-consequent controller with a time-aligned observe/act path.
        # Without GLIA_FSCCL40_ARM the H6 path is bit-for-bit unchanged.
        self._glia_action = None
        self._glia40 = None
        self._glia40_action = None
        _arm61 = os.environ.get("GLIA_FSCCL61_ARM", "").strip()
        _arm60 = os.environ.get("GLIA_FSCCL60_ARM", "").strip()
        _arm40 = os.environ.get("GLIA_FSCCL40_ARM", "").strip()
        if _arm61 and (_arm60 or _arm40 or os.environ.get("GLIA_FSCCL_ARM", "").strip()):
            raise ValueError(
                "FSCCL-61 forbids multiple glia controller entries in one run: "
                f"61={_arm61!r} 60={_arm60!r} 40={_arm40!r} "
                f"20={os.environ.get('GLIA_FSCCL_ARM', '')!r}")
        if _arm61:
            from approach.glia61.controller import Glia61Controller
            self._glia40 = Glia61Controller(
                _arm61,
                seed=int(os.environ.get("GLIA_FSCCL61_SEED", "0") or 0),
                log_path=os.environ.get("GLIA_FSCCL61_LOG", ""),
                lr=float(os.environ.get("GLIA_FSCCL61_LR", "0.02") or 0.02),
                eps=float(os.environ.get("GLIA_FSCCL61_EPS", "0.0") or 0.0),
                grad_every=int(os.environ.get("GLIA_FSCCL61_GRAD_EVERY", "4") or 4),
            )
            self._glia40.attach_layer_hooks(self.model)
        elif _arm60:
            from approach.glia60.controller import Glia60Controller
            self._glia40 = Glia60Controller(
                _arm60,
                seed=int(os.environ.get("GLIA_FSCCL60_SEED", "0") or 0),
                log_path=os.environ.get("GLIA_FSCCL60_LOG", ""),
                lr=float(os.environ.get("GLIA_FSCCL60_LR", "0.02") or 0.02),
                eps=float(os.environ.get("GLIA_FSCCL60_EPS", "0.35") or 0.35),
                grad_every=int(os.environ.get("GLIA_FSCCL60_GRAD_EVERY", "4") or 4),
            )
            self._glia40.attach_layer_hooks(self.model)
        elif _arm40:
            from approach.glia40.controller import Glia40Controller
            self._glia40 = Glia40Controller(
                _arm40,
                seed=int(os.environ.get("GLIA_FSCCL40_SEED", "0") or 0),
                log_path=os.environ.get("GLIA_FSCCL40_LOG", ""),
                lr=float(os.environ.get("GLIA_FSCCL40_LR", "0.02") or 0.02),
                eps=float(os.environ.get("GLIA_FSCCL40_EPS", "0.35") or 0.35),
                grad_every=int(os.environ.get("GLIA_FSCCL40_GRAD_EVERY", "4") or 4),
            )
            self._glia40.attach_layer_hooks(self.model)

    # ------------------------------------------------------------ task hooks
    def pre_train_process(self, t, trn_loader):
        super().pre_train_process(t, trn_loader)
        # C111 FNIR: the stored old-class statistics (means / covs_inverted)
        # change at every task boundary; drop any per-task Fisher cache and
        # telemetry accumulator so the next task rebuilds them from the
        # current stored state.
        self._fnir_old_cache = None
        self._fnir_acc = None
        if self.apg_mode == "off":
            return

        if t == 0:
            # The loader here is the un-rotated task loader (batch size 256).
            # The official train_backbone() rebuilds it with drop_last=True, so
            # use floor(N/batch) rather than len(loader) (which includes the
            # final partial batch).  CIFAR100-10x10 has 5,000 samples/task:
            # 19 updates/epoch, 570 for 30 epochs and 3,800 for 200 epochs.
            # Task 0's rotation wrapper later expands the actual number of
            # updates, which only means K reaches steady state faster during
            # warm-up.
            bs = int(getattr(trn_loader, "batch_size", 0) or 0)
            if bs > 0:
                batches_per_epoch = max(1, len(trn_loader.dataset) // bs)
            else:
                batches_per_epoch = max(1, len(trn_loader))
            batches_per_task = max(1, batches_per_epoch * int(self.nepochs))
            rho, alpha = calibrate_time_constant(
                batches_per_task, horizon_tasks=self.apg_horizon_tasks
            )
            top_k = resolve_top_k(self.S)
            if self.apg_top_k_override > 0:
                top_k = min(int(self.apg_top_k_override), int(self.S))
            # C14 (R71-R80): horizon-relative operator refresh.
            # The frozen cadence is expressed in raw batch steps, so the
            # preconditioner is rebuilt a different number of times per task in
            # every protocol and at every budget (R52: 9..340, a 37.8x spread).
            # In "horizon" mode the rebuild count per task is held at
            # GLIA_APG_REFRESH_N, which makes the mechanism identical across the
            # 10/30/200ep ladder and across P0/P3.  "fixed" is the frozen
            # behaviour and is bit-identical to the previous code.
            refresh_eff = int(self.apg_refresh)
            refresh_n = int(os.environ.get("GLIA_APG_REFRESH_N", "340") or 340)
            if self.apg_refresh_mode == "horizon" and refresh_n > 0:
                _H = float(batches_per_task) * float(self.apg_horizon_tasks)
                refresh_eff = max(1, int(round(_H / float(refresh_n))))
            self._apg_refresh = int(refresh_eff)
            self._apg_refresh_n = int(refresh_n)
            self._apg_event = EventCapture(self.S)
            self._apg = APG(
                self.S,
                rho=rho,
                alpha=alpha,
                beta=self.apg_beta,
                refresh=int(refresh_eff),
                top_k=top_k,
                free_gain=float(self.apg_free_gain),
            )
            self._apg_batches_per_task = batches_per_task
            self._apg_rho = rho
            self._apg_alpha = alpha
            self._apg_top_k = top_k
            if self.apg_mode == "shuffled":
                from approach.apg_geometry import permutation_matrix
                self._apg_q_matrix = permutation_matrix(self.S, self.apg_seed)
            self._apg_emit({
                "event": "init",
                "task": int(t),
                "batches_per_epoch": int(batches_per_epoch),
                "batches_per_task": int(batches_per_task),
                "horizon_tasks": float(self.apg_horizon_tasks),
                "nepochs": int(self.nepochs),
                "refresh_mode": self.apg_refresh_mode,
                "refresh_eff": int(refresh_eff),
                "refresh_n_target": int(refresh_n),
                "rebuilds_expected_per_task": int(batches_per_task // max(1, int(refresh_eff))),
                "seed": int(self.apg_seed),
                "top_k": int(top_k),
                "beta": float(self.apg_beta),
                "free_gain": float(self.apg_free_gain),
                "start_task": int(self.apg_start_task),
                "end_task": int(self.apg_end_task),
                "late_start": int(self.apg_late_start),
                "late_scale": float(self.apg_late_scale),
                "refresh": int(self.apg_refresh),
                "epoch_start": int(self.apg_epoch_start),
                "epoch_end": int(self.apg_epoch_end),
            })
        else:
            if self._apg is None or self._apg_event is None:
                raise RuntimeError("APG state is not initialized; task 0 must run first")
            # K and the geometry persist; only the coordinate-local fast state
            # is reset at a task boundary.
            self._apg_event.reset_fast()
            if t >= self.apg_late_start:
                self._apg.beta = float(self.apg_beta) * float(self.apg_late_scale)
            else:
                self._apg.beta = float(self.apg_beta)
            self._apg_emit({
                "event": "task_boundary",
                "task": int(t),
                "K_trace": float(np.trace(self._apg.K)),
                "P_fro_norm": float(np.linalg.norm(self._apg.operator(), ord="fro")),
            })

    # ------------------------------------------------------------- routing
    def _current_operator(self) -> np.ndarray:
        if self._apg is None:
            raise RuntimeError("APG operator requested before initialization")
        P = self._apg.operator()
        if self.apg_mode == "shuffled":
            if self._apg_q_matrix is None:
                raise RuntimeError("B3 permutation matrix is missing")
            return self._apg_q_matrix @ P @ self._apg_q_matrix.T
        if self.apg_mode == "isotropic":
            return make_isotropic_operator(P)
        if self.apg_subspace >= 0:
            # C29: project the correction into the old-class span so the orthogonal
            # complement is left exactly invariant.  The measured per-task profile is
            # that late tasks lose peak accuracy under the routing while the aligned
            # control (no routing) is strong there, i.e. the constraint is being paid
            # in directions the current task needs.  Restricting the correction to the
            # span of the stored class means removes exactly that cost while keeping
            # the consolidation inside the old subspace.
            means = getattr(self, "means", None)
            M = None if means is None else np.asarray(means.detach().cpu(), dtype=float)
            if M is not None and len(M) > 1:
                # Importance-ordered, not span-based: the means span the whole feature
                # space once 64 classes exist, so a span restriction would free nothing
                # on the late tasks where the cost is paid.  The between-class scatter's
                # leading directions stay low-rank, so the complement keeps 64 - r free
                # dimensions at every point in the chain.
                rank = int(self.apg_subspace) if int(self.apg_subspace) > 0 else 8
                basis = discriminative_basis(M, rank)
                P = restrict_to_basis(P, basis, rank)
        return P

    def _apg_gate_open(self, t: int) -> bool:
        """Whether the plastic-channel routing applies at task ``t``.

        ``fixed`` reproduces the frozen absolute-index window exactly. ``count``
        replaces the index with the observed number of old class means, and
        ``never`` leaves the routing off while the APG state still accumulates,
        so the routing contribution can be isolated without touching anything else.
        """
        if self.apg_onset == "never":
            return False
        if self.apg_onset == "count":
            means = getattr(self, "means", None)
            n_old = int(means.shape[0]) if means is not None else 0
            return apg_gate_open(n_old, self.apg_onset_classes, self.apg_end_task, t)
        return t >= self.apg_start_task and t <= self.apg_end_task

    def _route_features(
        self,
        features: torch.Tensor,
        t: int,
        P_np: np.ndarray,
    ) -> Tuple[torch.Tensor, torch.Tensor, Dict[str, float], Dict[str, float], List]:
        """Return (features_cls, features_kd, probe_cls, probe_kd, handles).

        B2/B3/B4 use a separate identity view for the distillation path.  A
        ``view_as`` is numerically identical to the original tensor and has an
        identity backward, so the D path receives exactly the gradient it would
        receive without APG; the view exists only so the diagnostic hook can
        measure that path separately from the routed CE/AC path.
        """
        if t == 0 or not features.requires_grad:
            return features, features, {}, {}, []
        if getattr(self, "_rt_task", None) != t:
            self._rt_task = t
            self._routed_at_task_start = self._routed_batches
        self._route_calls += 1
        if not self._apg_gate_open(t):
            # R1-S4: optional task window.  The APG state still accumulates,
            # but the plastic-channel gradient is left un-routed outside it.
            return features, features, {}, {}, []
        if self._apg_epoch < self.apg_epoch_start or self._apg_epoch > self.apg_epoch_end:
            # R1-S4: optional within-task epoch window (e.g. consolidate only
            # in the last 10 epochs, after the new task has been acquired).
            return features, features, {}, {}, []

        self._routed_batches += 1
        P = torch.as_tensor(P_np, device=features.device, dtype=features.dtype)
        probe_cls: Dict[str, float] = {}
        probe_kd: Dict[str, float] = {}
        handles = []

        if self.apg_mode == "all":
            features_cls = route_gradient(features, P, probe_cls)
            features_kd = route_gradient(features, P, probe_kd)
        elif self.apg_mode in ("plastic", "shuffled", "isotropic"):
            features_cls = route_gradient(features, P, probe_cls)
            features_kd = features.view_as(features)

            def _kd_hook(grad):
                probe_kd["before"] = float(grad.detach().norm())
                probe_kd["after"] = float(grad.detach().norm())

            handles.append(features_kd.register_hook(_kd_hook))
        else:
            raise ValueError(f"Unsupported APG mode: {self.apg_mode}")

        return features_cls, features_kd, probe_cls, probe_kd, handles

    # ------------------------------------------------------- gradient ledger
    @staticmethod
    def _apg_param_norm(params) -> float:
        sq = 0.0
        for p in params:
            if p.grad is not None:
                sq += float(p.grad.detach().pow(2).sum())
        return float(sq ** 0.5)

    @staticmethod
    def _apg_group_params(param_groups, names):
        out = []
        for name, group in zip(names, param_groups):
            out.append((name, [p for p in group["params"] if p.requires_grad]))
        return out

    def _apg_is_profile_batch(self, batch_idx: int, num_batches: int) -> bool:
        return batch_idx % 100 == 0 or batch_idx == num_batches - 1

    def _apg_capture_gradients(self, param_groups, batch_idx: int, num_batches: int):
        """Sample per-group pre-clip gradient norms and snapshot parameters.

        The official non-pretrained path builds a *single* SGD parameter group
        from ``flat_params``; ``param_groups`` here is the semantic partition
        (backbone / classifier / distiller / adapter) used for audit only.
        """
        self._apg_group_metrics = None
        self._apg_group_snapshot = None
        if not self._apg_is_profile_batch(batch_idx, num_batches):
            return
        names = ["backbone", "classifier", "distiller", "adapter"]
        self._apg_group_names = names
        groups = self._apg_group_params(param_groups, names)
        metrics: Dict[str, dict] = {}
        snapshot: Dict[str, List[torch.Tensor]] = {}
        total_sq = 0.0
        for name, params in groups:
            sq = 0.0
            for p in params:
                if p.grad is not None:
                    sq += float(p.grad.detach().pow(2).sum())
            total_sq += sq
            metrics[name] = {
                "grad_norm_preclip": float(sq ** 0.5),
                "num_params": int(sum(p.numel() for p in params)),
            }
            snapshot[name] = [p.detach().clone() for p in params]
        total = float(total_sq ** 0.5)
        metrics["all"] = {"grad_norm_preclip": total}
        metrics["clip_scale"] = float(min(1.0, 1.0 / (total + 1e-6)))
        self._apg_group_metrics = metrics
        self._apg_group_snapshot = snapshot
        if getattr(self, "_bh", None) is not None:
            self._bh.observe_param(metrics)

    def _apg_capture_postclip(self, param_groups):
        if self._apg_group_metrics is None:
            return
        groups = self._apg_group_params(param_groups, self._apg_group_names)
        for name, params in groups:
            self._apg_group_metrics[name]["grad_norm_postclip"] = self._apg_param_norm(params)

    def _apg_capture_updates(self, param_groups):
        if self._apg_group_metrics is None or self._apg_group_snapshot is None:
            return
        groups = self._apg_group_params(param_groups, self._apg_group_names)
        for name, params in groups:
            before = self._apg_group_snapshot.get(name, [])
            sq = 0.0
            for p, p0 in zip(params, before):
                sq += float((p.detach() - p0).pow(2).sum())
            self._apg_group_metrics[name]["update_norm"] = float(sq ** 0.5)

    # ---------------------------------------------------------- diagnostics
    def _apg_open_log(self):
        if self._apg_diag_fh is not None or not self.apg_diag_path:
            return
        parent = os.path.dirname(os.path.abspath(self.apg_diag_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._apg_diag_fh = open(self.apg_diag_path, "w", encoding="utf-8", buffering=1)

    def _apg_emit(self, record: dict):
        if not self.apg_diag_path:
            return
        self._apg_open_log()
        record = dict(record)
        record.setdefault("mode", self.apg_mode)
        record.setdefault("stage", self.apg_stage or ("R1S" if int(self.nepochs) == 30 else "R1F"))
        record.setdefault("nepochs", int(self.nepochs))
        record.setdefault("rho", self._apg_rho)
        record.setdefault("alpha", self._apg_alpha)
        record.setdefault("top_k", self._apg_top_k)
        record.setdefault("beta", float(self.apg_beta))
        # R53 instrumentation: make the operator-refresh cadence measurable.
        # R52 showed the frozen cadence rebuilds the preconditioner a different
        # number of times per task in every protocol and budget (9..340), but the
        # count was only derivable from the formula, not recorded.
        _apg = getattr(self, "_apg", None)
        if _apg is not None:
            record.setdefault("op_refresh_count", int(getattr(_apg, "refresh_count", -1)))
            record.setdefault("op_step", int(getattr(_apg, "_step", -1)))
            record.setdefault("op_refresh_every", int(getattr(_apg, "refresh", -1)))
        if self._apg_diag_fh is not None:
            self._apg_diag_fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _apg_batch_record(
        self,
        t: int,
        epoch: int,
        batch: int,
        q: np.ndarray,
        P_np: np.ndarray,
        probe_cls: Dict[str, float],
        probe_kd: Dict[str, float],
        refreshed_delta: int,
    ) -> dict:
        K = self._apg.K if self._apg is not None else np.zeros((self.S, self.S))
        rec = {
            "event": "batch",
            "task": int(t),
            "epoch": int(epoch),
            "batch": int(batch),
            "q": q_stats(q),
            "K": matrix_stats(K, "K"),
            "P": matrix_stats(P_np, "P"),
            "P_is_identity": bool(np.allclose(P_np, np.eye(self.S), atol=1e-10)),
            "K_is_zero": bool(np.trace(K) < 1e-12),
            "apg_refreshed": bool(refreshed_delta > 0),
            "refresh_delta": int(refreshed_delta),
            "grad_cls_norm_before": float(probe_cls.get("before", 0.0)),
            "grad_cls_norm_after": float(probe_cls.get("after", 0.0)),
            "grad_distill_norm_before": float(probe_kd.get("before", 0.0)),
            "grad_distill_norm_after": float(probe_kd.get("after", 0.0)),
        }
        if self._apg_prev_P is None:
            rec["P_delta_fro"] = 0.0
        else:
            rec["P_delta_fro"] = float(np.linalg.norm(P_np - self._apg_prev_P, ord="fro"))
        if self._apg_group_metrics is not None:
            rec["param_groups"] = self._apg_group_metrics
        self._apg_prev_P = P_np.copy()
        return rec

    # --------------------------------------------------------- Stage A probe
    # Diagnostic-only hook, enabled by GLIA_STAGE_A_PATH.  It measures the
    # *real* H6 update on a sampled batch: the CE (new-task) gradient, the
    # distillation/old-teacher gradient, their first-order conflict, and the
    # realised change in CE loss / old-prototype distance after optimizer.step.
    # It never changes the loss, gradients, or optimizer state.
    @staticmethod
    def _stage_a_flat_grad(loss, params):
        grads = torch.autograd.grad(
            loss, params, retain_graph=True, allow_unused=True
        )
        parts = []
        for g, p in zip(grads, params):
            parts.append((g if g is not None else torch.zeros_like(p)).reshape(-1))
        return torch.cat(parts) if parts else torch.zeros(0, device=loss.device)

    @torch.no_grad()
    def _stage_a_feature_stats(self, features):
        f = features.detach().float()
        rec = {
            "feature_norm": float(f.norm(dim=1).mean()),
            "feature_batch_std": float(f.std(dim=0).mean()),
        }
        means = getattr(self, "means", None)
        if means is not None and means.shape[0] > 0:
            d = torch.cdist(f, means.detach().float()).min(dim=1).values
            rec["old_mean_min_dist"] = float(d.mean())
        return rec

    def _stage_a_capture_old_val(self, t, val_loader):
        """Keep a tiny oracle set of *validation* images for old-task readout.

        This buffer is diagnostic only: it never enters the loss, gradients or
        optimizer, and it is populated after the task has finished training.
        It exists because the final BiCyC readout is Mahalanobis distance on
        A(z); stored class means alone cannot reveal how A(z) drifts on old
        inputs.  The buffer therefore has to contain old inputs, not just means.
        """
        if not os.environ.get("GLIA_STAGE_A_PATH", ""):
            return
        if not hasattr(self, "_stage_a_diag"):
            self._stage_a_diag = []
        per_class = int(os.environ.get("GLIA_STAGE_A_DIAG_PER_CLASS", "2"))
        seen = {}
        for images, targets in val_loader:
            for img, y in zip(images, targets):
                y = int(y)
                if seen.get(y, 0) >= per_class:
                    continue
                self._stage_a_diag.append(
                    (img.detach().clone().cpu(), y, int(t))
                )
                seen[y] = seen.get(y, 0) + 1
            if len(seen) >= 1 and all(v >= per_class for v in seen.values()):
                # Cannot know the full class set here; stop after a bounded
                # number of batches instead of scanning the whole loader.
                if len(self._stage_a_diag) >= per_class * 100:
                    break

    @torch.no_grad()
    def _stage_a_old_val_risk(self):
        """Direct R_old: final BiCyC readout on held-out old-task images.

        Returns tag/taw accuracy and the true-vs-nearest-other Mahalanobis
        margin.  The model is switched to eval and restored, so BN running
        statistics are not touched.
        """
        buf = getattr(self, "_stage_a_diag", None)
        means = getattr(self, "means", None)
        covs = getattr(self, "covs_inverted", None)
        if not buf or means is None or covs is None or means.shape[0] == 0:
            return {}
        # Run the oracle readout on a CPU copy.  A forward pass on the live GPU
        # model changes cuDNN workspace/algorithm selection and perturbs the
        # training trajectory even under no_grad/eval; the CPU copy is read-only
        # with respect to the training model and keeps the probe inert.
        if not hasattr(self, "_stage_a_cpu_model"):
            self._stage_a_cpu_model = copy.deepcopy(self.model).cpu().eval()
        cpu_model = self._stage_a_cpu_model
        cpu_model.load_state_dict(
            {k: v.detach().cpu() for k, v in self.model.state_dict().items()}
        )
        images = torch.stack([b[0] for b in buf]).cpu()
        labels = torch.tensor([b[1] for b in buf])
        src_tasks = torch.tensor([b[2] for b in buf])
        with torch.no_grad():
            feats = cpu_model(images).detach().float()
        m = means.detach().cpu().float()
        covs = covs.detach().cpu().float()
        if getattr(self, "is_normalization", False):
            feats = torch.nn.functional.normalize(feats, p=2, dim=-1)
            m = torch.nn.functional.normalize(m, p=2, dim=-1)
        diff = feats.unsqueeze(1) - m.unsqueeze(0)
        res = diff.unsqueeze(2) @ covs.unsqueeze(0)
        dist = (res @ diff.unsqueeze(3)).squeeze(2).squeeze(2)
        tag_pred = dist.argmin(dim=1)
        tag_acc = float((tag_pred == labels).float().mean())

        taw_hits = []
        margins = []
        per_src = {}
        for src in src_tasks.unique().tolist():
            sel = src_tasks == int(src)
            lo = int(self.task_offset[int(src)])
            hi = int(self.task_offset[int(src) + 1])
            local = dist[sel][:, lo:hi]
            pred = local.argmin(dim=1) + lo
            src_hits = (pred == labels[sel]).float()
            taw_hits.append(src_hits)
            true_d = dist[sel].gather(1, labels[sel, None]).squeeze(1)
            masked = dist[sel].scatter(
                1, labels[sel, None], float("inf")
            )
            nearest_other = masked.min(dim=1).values
            src_margin = nearest_other - true_d
            margins.append(src_margin)
            per_src[f"old_src{int(src)}_tag_acc"] = float(
                (tag_pred[sel] == labels[sel]).float().mean()
            )
            per_src[f"old_src{int(src)}_margin"] = float(
                src_margin.mean()
            )
            per_src[f"old_src{int(src)}_n"] = int(sel.sum())
        taw_acc = float(torch.cat(taw_hits).mean()) if taw_hits else 0.0
        margin_mean = (
            float(torch.cat(margins).mean()) if margins else 0.0
        )
        out = {
            "old_val_tag_acc": tag_acc,
            "old_val_taw_acc": taw_acc,
            "old_val_margin": margin_mean,
            "n_old_val": int(len(buf)),
        }
        out.update(per_src)
        return out

    def _stage_a_pre(self, cls_loss, kd_loss, flat_params, t, epoch, batch,
                     features):
        # Task 0 has no old teacher; the official KD term is a constant zero.
        if int(t) == 0 or not kd_loss.requires_grad:
            return None
        params = [p for p in flat_params if p.requires_grad]
        g_new = self._stage_a_flat_grad(cls_loss, params)
        g_old = self._stage_a_flat_grad(kd_loss, params)
        gn = float(g_new.norm())
        go = float(g_old.norm())
        dot = float(torch.dot(g_new, g_old))
        cos = dot / max(gn * go, 1e-12)
        # first-order coefficient of the minimal conflicting projection
        # g_safe = g_new - min(0, <g_new,g_old>/||g_old||^2) g_old
        proj = min(0.0, dot / max(go * go, 1e-12))
        rec = {
            "event": "stage_a_update",
            "task": int(t),
            "epoch": int(epoch),
            "batch": int(batch),
            "g_new_norm": gn,
            "g_old_norm": go,
            "g_dot": dot,
            "g_cos": cos,
            "proj_coef": float(proj),
            "cls_loss_before": float(cls_loss.detach()),
            "kd_loss_before": float(kd_loss.detach()),
        }
        rec.update(self._stage_a_old_val_risk())
        rec.update(self._stage_a_feature_stats(features))
        return rec

    def _stage_a_post(self, rec, features_before, features_after, cls_loss_after):
        rec["cls_loss_after"] = float(cls_loss_after.detach())
        rec["delta_cls_loss"] = rec["cls_loss_after"] - rec["cls_loss_before"]
        rec["feature_drift"] = float(
            (features_after.detach().float() - features_before.detach().float())
            .norm(dim=1).mean()
        )
        after = self._stage_a_feature_stats(features_after)
        rec["old_mean_min_dist_after"] = after.get("old_mean_min_dist")
        if "old_mean_min_dist" in rec and rec["old_mean_min_dist_after"] is not None:
            rec["delta_old_mean_dist"] = (
                rec["old_mean_min_dist_after"] - rec["old_mean_min_dist"]
            )
        risk_after = self._stage_a_old_val_risk()
        for key, value in risk_after.items():
            rec[key + "_after"] = value
            if key in rec and isinstance(value, (int, float)):
                rec["delta_" + key] = value - rec[key]
        path = os.environ.get("GLIA_STAGE_A_PATH", "")
        if path:
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception as exc:
                print("[stage-a] dump failed:", repr(exc), flush=True)
        return rec

    # --------------------------------------------------------- official loop
    def _save_func_checkpoint(self, t, epoch):
        """Save model + old-class readout state; no forward, no RNG use.

        The checkpoint is written after the optimizer step.  ``state_dict``
        tensors are copied to CPU only for serialization.  It is deliberately
        *not* a training probe and never reads old validation images.
        """
        if not self._func_ckpt_dir:
            return
        import torch as _torch
        os.makedirs(self._func_ckpt_dir, exist_ok=True)
        path = os.path.join(
            self._func_ckpt_dir, f"task{int(t):02d}_epoch{int(epoch):03d}.pt"
        )
        payload = {
            "task": int(t),
            "epoch": int(epoch),
            "model": {k: v.detach().cpu()
                      for k, v in self.model.state_dict().items()},
            "means": self.means.detach().cpu(),
            "covs": self.covs.detach().cpu(),
            "covs_inverted": (self.covs_inverted.detach().cpu()
                              if self.covs_inverted is not None else None),
            "task_offset": list(self.task_offset),
            "classes_in_tasks": list(self.classes_in_tasks),
            "S": int(self.S),
            "is_normalization": bool(self.is_normalization),
            "is_rotation": bool(self.is_rotation),
            "network": str(self.nnet),
        }
        tmp = path + ".tmp"
        _torch.save(payload, tmp)
        os.replace(tmp, path)
        self._func_ckpt_count += 1
        if self._func_ckpt_count <= 5 or int(epoch) in (0, 1, 2, 5):
            print(f"[func-ckpt] saved {path}", flush=True)

    # ------------------------------------------------------- C111 FNIR hook
    def _fnir_enabled(self) -> bool:
        """True only when the H6 config carries the FNIR flag and env allows."""
        if str(os.environ.get("GLIA_H6_FNIR", "")).strip() == "0":
            return False
        cfg = getattr(self, "_h6_cfg", None)
        return bool(getattr(cfg, "use_functional_innovation_reinvestment", False))

    def _fnir_old_fisher(self, t: int):
        """Build/cache the stored old-class margin Jacobian Fisher for task t.

        Uses only the stored Gaussian sufficient statistics that the canonical
        readout consumes (means + covs_inverted, with the runtime normalisation
        flag).  Rebuilt when the task or the stored old-class count changes.
        """
        n_old = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
        cache = getattr(self, "_fnir_old_cache", None)
        if (cache is not None and cache.get("task") == int(t)
                and cache.get("n_old") == n_old):
            return cache["fisher"], cache["stats"]
        prec = getattr(self, "covs_inverted", None)
        zero_stats = {
            "fnir_old_classes": float(n_old),
            "fnir_old_trace": 0.0,
            "fnir_old_rank": 0.0,
            "fnir_old_margin_grad_mean": 0.0,
        }
        if n_old < 2 or prec is None or int(prec.shape[0]) < n_old:
            fisher = torch.zeros((int(self.S), int(self.S)), device=self.device,
                                 dtype=torch.float32)
            stats = dict(zero_stats)
        else:
            fisher, stats = old_readout_margin_fisher(
                self.means[:n_old].detach().float(),
                prec[:n_old].detach().float(),
                normalize=bool(getattr(self, "is_normalization", True)))
            fisher = fisher.detach().to(device=self.device, dtype=torch.float32)
            stats = dict(stats)
        self._fnir_old_cache = {
            "task": int(t), "n_old": int(n_old),
            "fisher": fisher, "stats": stats,
        }
        return fisher, stats

    def _fnir_accumulate(self, t: int, stats: dict) -> None:
        """Accumulate numeric per-batch FNIR telemetry for the task summary."""
        acc = getattr(self, "_fnir_acc", None)
        if acc is None or acc.get("task") != int(t):
            acc = {"task": int(t), "n": 0, "active": 0, "fail": 0, "sums": {}}
            self._fnir_acc = acc
        acc["n"] += 1
        if float(stats.get("fnir_active", 0.0)) > 0.5:
            acc["active"] += 1
        if float(stats.get("fnir_fail_closed", 0.0)) > 0.5:
            acc["fail"] += 1
        skip = ("fnir_batch", "fnir_epoch", "fnir_batch_size", "fnir_reason_code")
        for key, val in stats.items():
            if key in skip or isinstance(val, (str, bool)):
                continue
            try:
                fv = float(val)
            except Exception:
                continue
            if fv == fv and abs(fv) != float("inf"):
                acc["sums"][key] = float(acc["sums"].get(key, 0.0)) + fv

    def _fnir_apply_correction(self, t, epoch, batch_idx, cls_loss, logits,
                               targets, features, P_np, handles, num_batches,
                               criterion):
        """Bounded CE-only feature-gradient reinvestment for one batch.

        The correction is computed on the exact routed CE feature gradient and
        the stored old-class margin Fisher, added to the shared feature tensor
        through a temporary backward hook, and removed in train_backbone's
        existing finally block.  Every failure mode fails closed to a zero
        correction with a numeric reason code; it never raises into training.
        """
        stats = {
            "fnir_active": 0.0,
            "fnir_fail_closed": 0.0,
            "fnir_reason_code": 0.0,
            "fnir_batch": float(batch_idx),
            "fnir_epoch": float(epoch),
            "fnir_batch_size": float(features.shape[0]),
            "fnir_old_classes": 0.0,
            "fnir_old_trace": 0.0,
            "fnir_old_rank": 0.0,
            "fnir_old_margin_grad_mean": 0.0,
            "fnir_new_trace": 0.0,
            "fnir_max_gen_eig": 0.0,
            "fnir_mean_gate": 0.0,
            "fnir_lost_norm": 0.0,
            "fnir_corr_norm": 0.0,
            "fnir_raw_norm": 0.0,
            "fnir_routed_norm": 0.0,
            "fnir_corr_raw_cos": 0.0,
            "fnir_corr_routed_cos": 0.0,
            "fnir_negative_sample_frac": 0.0,
            "fnir_route_match_rel": 0.0,
            "fnir_apg_sym_err": 0.0,
            "fnir_lost_old_energy": 0.0,
            "fnir_corr_old_energy": 0.0,
            "fnir_lost_new_energy": 0.0,
            "fnir_corr_new_energy": 0.0,
            "fnir_old_new_ratio_lost": 0.0,
            "fnir_old_new_ratio_corr": 0.0,
        }
        try:
            head = getattr(criterion, "head", None)
            smoothing = float(getattr(criterion, "smoothing", -1.0))
            if not isinstance(head, torch.nn.Linear) or smoothing != 0.0:
                stats["fnir_fail_closed"] = 1.0
                stats["fnir_reason_code"] = 1.0
                self._fnir_accumulate(t, stats)
                return stats
            routed = torch.autograd.grad(
                cls_loss, features, retain_graph=True, create_graph=False,
                allow_unused=True)[0]
            if routed is None or not bool(torch.isfinite(routed).all()):
                stats["fnir_fail_closed"] = 1.0
                stats["fnir_reason_code"] = 2.0
                self._fnir_accumulate(t, stats)
                return stats
            old_fisher, old_stats = self._fnir_old_fisher(t)
            stats.update(old_stats)
            stats["fnir_routed_norm"] = float(routed.detach().float().norm())
            corr, hstats = functional_innovation_reinvestment(
                routed.detach(), logits.detach(), targets.detach(),
                head.weight.detach(), P_np, old_fisher)
            stats.update(hstats)
            stats["fnir_active"] = float(hstats.get("fnir_active", 0.0))
            if stats["fnir_active"] > 0.5:
                # Energy telemetry (old-margin vs current-task Fisher) on the
                # APG-suppressed component and the correction; telemetry only.
                try:
                    per_ex, f_new = empirical_ce_fisher(
                        logits.detach(), targets.detach(), head.weight.detach())
                    raw = per_ex / float(max(1, int(features.shape[0])))
                    stats["fnir_raw_norm"] = float(raw.norm())
                    p_t = torch.as_tensor(P_np, device=raw.device, dtype=torch.float32)
                    p_sym = 0.5 * (p_t + p_t.t())
                    ev, evec = torch.linalg.eigh(p_sym)
                    att = (1.0 - ev).clamp_min(0.0)
                    attenuator = (evec * att.unsqueeze(0)) @ evec.t()
                    lost = raw @ attenuator.t()
                    f_old_f = old_fisher.to(device=raw.device, dtype=torch.float32)
                    corr_f = corr.detach().float().to(device=raw.device)

                    def _q(energy, metric):
                        denom = float((energy * energy).sum())
                        if denom <= 1e-12:
                            return 0.0
                        return float((energy * (energy @ metric)).sum() / denom)

                    lo, co = _q(lost, f_old_f), _q(corr_f, f_old_f)
                    ln, cn = _q(lost, f_new), _q(corr_f, f_new)
                    stats["fnir_lost_old_energy"] = lo
                    stats["fnir_corr_old_energy"] = co
                    stats["fnir_lost_new_energy"] = ln
                    stats["fnir_corr_new_energy"] = cn
                    stats["fnir_old_new_ratio_lost"] = float(lo / max(ln, 1e-12))
                    stats["fnir_old_new_ratio_corr"] = float(co / max(cn, 1e-12))
                    rn = float(routed.detach().float().norm())
                    cn_n = float(corr_f.norm())
                    stats["fnir_corr_routed_cos"] = float(
                        (routed.detach().float() * corr_f).sum()
                        / max(rn * cn_n, 1e-12))
                except Exception:
                    pass
                corr_dev = corr.to(device=features.device, dtype=features.dtype)
                corr_dev = corr_dev.detach()

                def _fnir_feature_hook(grad, _c=corr_dev):
                    return grad + _c

                handles.append(features.register_hook(_fnir_feature_hook))
        except Exception as exc:
            stats["fnir_active"] = 0.0
            stats["fnir_fail_closed"] = 1.0
            stats["fnir_reason_code"] = 3.0
            stats["fnir_error"] = str(exc)[:160]
        self._fnir_accumulate(t, stats)
        if batch_idx % 100 == 0 or batch_idx == num_batches - 1:
            rec = {
                "event": "h6_functional_innovation",
                "phase": "batch",
                "task": int(t),
                "epoch": int(epoch),
                "batch": int(batch_idx),
            }
            for key, val in stats.items():
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    rec[key] = float(val)
            if "fnir_error" in stats:
                rec["fnir_error"] = str(stats["fnir_error"])
            self._apg_emit(rec)
        return stats

    def train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
        # Off is a *direct* super() call: B0-equivalence is structural, not a
        # reimplementation.  The on-path below mirrors bicyc.py:371-497.
        if self.apg_mode == "off":
            return super().train_backbone(t, trn_loader, val_loader, num_classes_in_t)

        trn_loader = torch.utils.data.DataLoader(
            trn_loader.dataset,
            batch_size=trn_loader.batch_size,
            num_workers=trn_loader.num_workers,
            shuffle=True,
            drop_last=True,
        )
        val_loader = torch.utils.data.DataLoader(
            val_loader.dataset,
            batch_size=val_loader.batch_size,
            num_workers=val_loader.num_workers,
            shuffle=False,
            drop_last=True,
        )

        local_C = num_classes_in_t
        if t == 0 and self.is_rotation:
            local_C = 4 * num_classes_in_t
            trn_loader = torch.utils.data.DataLoader(
                trn_loader.dataset,
                batch_size=max(1, trn_loader.batch_size // 4),
                num_workers=trn_loader.num_workers,
                shuffle=True,
                drop_last=True,
            )
            val_loader = torch.utils.data.DataLoader(
                val_loader.dataset,
                batch_size=max(1, val_loader.batch_size // 4),
                num_workers=trn_loader.num_workers,
                shuffle=False,
                drop_last=False,
            )

        distiller = self._build_mlp().to(self.device, non_blocking=True)
        adapter = self._build_mlp().to(self.device, non_blocking=True)
        criterion = self.criterion(local_C, self.S, self.device, smoothing=0.0)

        flat_params = list(self.model.parameters()) + list(criterion.parameters()) \
                    + list(distiller.parameters()) + list(adapter.parameters())

        param_groups = [
            {"params": list(self.model.parameters())[:-1], "lr": self.lr_backbone},
            {"params": list(self.model.parameters())[-1:] + list(criterion.parameters())},
            {"params": list(distiller.parameters()),
             **({"lr": self.DA_lr} if self.DA_lr > 0 else {}),
             **({"weight_decay": self.DA_wd} if self.DA_wd > 0 else {})},
            {"params": list(adapter.parameters()),
             **({"lr": self.DA_lr} if self.DA_lr > 0 else {"lr": self.lr_adapter}),
             **({"weight_decay": self.DA_wd} if self.DA_wd > 0 else {})},
        ]

        optimizer, lr_scheduler = self.get_optimizer(
            param_groups if self.pretrained else flat_params, t, self.wd
        )

        # theta_{j,0}: state before the first update of this task.  For j>0
        # this is the post-previous-task model with its old-class readout.
        if 0 in self._func_ckpt_epochs:
            self._save_func_checkpoint(t, 0)

        for epoch in range(self.nepochs):
            self._apg_epoch = int(epoch)
            self.model.train()
            criterion.train()
            distiller.train()
            adapter.train()

            train_total, train_hits = 0, 0.0
            loss_sum, kd_sum = 0.0, 0.0

            for batch_idx, (images, targets) in enumerate(trn_loader):
                if t == 0 and self.is_rotation:
                    images, targets = compute_rotations(images, targets, num_classes_in_t)

                targets = targets - self.task_offset[t]

                images = images.to(self.device, non_blocking=True)
                targets = targets.to(self.device, non_blocking=True)

                bsz = images.size(0)
                train_total += bsz

                optimizer.zero_grad()

                # FSCCL-20: choose a bounded action from the previous
                # transition before building the current preconditioner.
                if getattr(self, "_glia40", None) is not None:
                    self._glia40_action = self._glia40.act(self, self._current_operator())
                    self._glia_action = self._glia40_action
                elif getattr(self, "_glia", None) is not None:
                    self._glia_action = self._glia.act(self, self._current_operator())
                # Read the operator formed by the PREVIOUS batch.  The current
                # batch cannot influence its own preconditioner.
                P_np = self._current_operator()
                refresh_before = self._apg.refresh_count

                features = self.model(images)
                if epoch < int(self.nepochs * 0.01):
                    features = features.detach()

                features_cls, features_kd, probe_cls, probe_kd, handles = \
                    self._route_features(features, t, P_np)

                try:
                    cls_loss, logits = criterion(features_cls, targets)

                    total_loss, kd_loss = self.distill_bidirectional(
                        t=t,
                        base_loss=cls_loss,
                        features=features_kd,
                        distiller=distiller,
                        adapter=adapter,
                        images=images,
                    )

                    if (t == 0) and (self.rho_ce > 0) and (self.lambda_fp_ce > 0):
                        def _ce_loss_fn(z_):
                            l, _ = criterion(z_, targets)
                            return l

                        z_adv = self._fp_make_adv(features_cls, _ce_loss_fn, rho=self.rho_ce)
                        if z_adv is not None:
                            loss_adv, _ = criterion(z_adv, targets)
                            total_loss = total_loss + self.lambda_fp_ce * loss_adv

                            if self.fp_use_grad_norm and self.lambda_fp_gn > 0:
                                gn = self._fp_gradnorm(z_adv, _ce_loss_fn)
                                total_loss = total_loss + self.lambda_fp_gn * gn

                    if self.alpha > 0:
                        ac, _ = loss_ac(features_cls, self.beta)
                        total_loss = total_loss + self.alpha * ac

                    # C111 FNIR: bounded CE-only reinvestment of APG-suppressed
                    # functional innovations.  Activates only when the flag is
                    # on, the tensor carries gradients and the APG plastic
                    # route actually ran (features_cls/features_kd are the
                    # routed views).  KD, AC, head parameters and every other
                    # gradient path are untouched; a failure fails closed to a
                    # zero correction and never breaks training.
                    if (self._fnir_enabled() and int(t) > 0
                            and bool(features.requires_grad)
                            and features_cls is not features
                            and features_kd is not features):
                        self._fnir_apply_correction(
                            t, epoch, batch_idx, cls_loss, logits, targets,
                            features, P_np, handles, len(trn_loader), criterion)

                    stage_a_rec = None
                    stage_a_path = os.environ.get("GLIA_STAGE_A_PATH", "")
                    if stage_a_path:
                        every = max(1, int(os.environ.get("GLIA_STAGE_A_EVERY", "100")))
                        if batch_idx % every == 0:
                            stage_a_rec = self._stage_a_pre(
                                cls_loss, kd_loss, flat_params, t, epoch,
                                batch_idx, features_cls,
                            )
                    if getattr(self, "_glia40", None) is not None:
                        # Two retained-gradient probes (CE and KD) supply the
                        # real g_new/g_old geometry and per-layer hooks.  This
                        # runs before the normal backward and never changes the
                        # H6 loss or optimizer.
                        self._glia40.prepare_gradients(
                            self, cls_loss, kd_loss, flat_params, batch_idx)
                    total_loss.backward()
                    self._apg_capture_gradients(
                        param_groups, batch_idx, len(trn_loader)
                    )
                finally:
                    for handle in handles:
                        handle.remove()

                torch.nn.utils.clip_grad_norm_(flat_params, 1.0)
                self._apg_capture_postclip(param_groups)
                _glia_lr = (float(self._glia_action.get("lr_mult", 1.0))
                            if getattr(self, "_glia_action", None) else 1.0)
                _old_lrs = [float(g.get("lr", 0.0)) for g in optimizer.param_groups]
                if _glia_lr != 1.0:
                    for g in optimizer.param_groups:
                        g["lr"] = float(g.get("lr", 0.0)) * _glia_lr
                if getattr(self, "_glia40", None) is not None:
                    self._glia40.apply_layer_scales(self, self._glia40_action or {})
                optimizer.step()
                if _glia_lr != 1.0:
                    for g, old_lr in zip(optimizer.param_groups, _old_lrs):
                        g["lr"] = old_lr
                self._apg_capture_updates(param_groups)
                if getattr(self, "_glia40", None) is not None:
                    self._glia40.observe(
                        self, loss=float(cls_loss.detach()), kd=float(kd_loss.detach()),
                        logits=logits, targets=targets, features=features,
                        P_np=P_np, param_groups=param_groups,
                        flat_params=flat_params,
                    )
                elif getattr(self, "_glia", None) is not None:
                    self._glia.observe(
                        self, loss=float(cls_loss.detach()), kd=float(kd_loss.detach()),
                        logits=logits, targets=targets, features=features,
                        P_np=P_np, param_groups=param_groups,
                    )

                if stage_a_rec is not None:
                    # The diagnostic forward must not update BatchNorm running
                    # statistics or consume RNG: otherwise the probe itself
                    # changes the H6 trajectory it is supposed to measure.
                    was_training = self.model.training
                    rng_cpu = torch.get_rng_state()
                    rng_cuda = (torch.cuda.get_rng_state_all()
                                if torch.cuda.is_available() else None)
                    self.model.eval()
                    with torch.no_grad():
                        features_after = self.model(images)
                        cls_after, _ = criterion(features_after, targets)
                    self.model.train(was_training)
                    torch.set_rng_state(rng_cpu)
                    if rng_cuda is not None:
                        torch.cuda.set_rng_state_all(rng_cuda)
                    self._stage_a_post(
                        stage_a_rec, features_cls, features_after, cls_after,
                    )

                # APG observes the current batch only after the optimizer step;
                # it can affect only the next batch.
                h_np = features.detach().float().cpu().numpy()
                q = self._apg_event.update(h_np)
                self._apg_last_q = q
                self._apg.form(h_np, q)
                refreshed_delta = self._apg.refresh_count - refresh_before

                if os.environ.get("GLIA_FSCCL61_TRACE_PATH", "").strip():
                    try:
                        from approach.glia61.trace import write_step_trace
                        write_step_trace(
                            task=int(t), epoch=int(epoch), batch_idx=int(batch_idx),
                            loss=float(total_loss.detach()),
                            cls_loss=float(cls_loss.detach()),
                            kd_loss=float(kd_loss.detach()),
                            params=flat_params,
                            optimizer=optimizer,
                            lr=float(optimizer.param_groups[0].get("lr", 0.0)),
                            action=(dict(self._glia40_action)
                                    if getattr(self, "_glia40_action", None) else None),
                        )
                    except Exception as exc:
                        print("[fsccl61-trace] failed:", repr(exc), flush=True)

                if batch_idx % 100 == 0 or batch_idx == len(trn_loader) - 1:
                    self._apg_emit(self._apg_batch_record(
                        t, epoch, batch_idx, q, P_np, probe_cls, probe_kd,
                        refreshed_delta,
                    ))

                with torch.no_grad():
                    if logits is not None:
                        train_hits += float((logits.argmax(1) == targets).sum())
                    loss_sum += float(bsz * cls_loss.detach())
                    kd_sum += float(bsz * kd_loss.detach())

            lr_scheduler.step()
            train_acc = train_hits / max(train_total, 1e-8)
            print(f"Epoch {epoch:03d} | loss {loss_sum / max(train_total,1):.4f} "
                  f"| kd {kd_sum / max(train_total,1):.4f} | acc {100 * train_acc:.2f}")
            self._apg_emit({
                "event": "epoch_end",
                "task": int(t),
                "epoch": int(epoch),
                "train_acc": float(train_acc),
                "K_trace": float(np.trace(self._apg.K)),
                "P_fro_norm": float(np.linalg.norm(self._current_operator(), ord="fro")),
            })
            if int(epoch + 1) in self._func_ckpt_epochs:
                self._save_func_checkpoint(t, int(epoch + 1))

        self.distiller_module = copy.deepcopy(distiller).eval()
        self.adapter_module = copy.deepcopy(adapter).eval()
        # R358 telemetry only: preserve the current task's trained CE head for
        # cross-model semantic checks at the next boundary. No training effect.
        if r358_diag.enabled():
            self._r358_head = copy.deepcopy(criterion.head).eval()
            for _p in self._r358_head.parameters():
                _p.requires_grad_(False)

        # C111 FNIR: per-task aggregate telemetry (activation fraction,
        # fail-closed fraction, mean norms/cosines/energies over routed batches).
        if self._fnir_enabled():
            _fnir_acc = getattr(self, "_fnir_acc", None)
            if (_fnir_acc is not None and _fnir_acc.get("task") == int(t)
                    and int(_fnir_acc.get("n", 0)) > 0):
                _fn = max(1, int(_fnir_acc["n"]))
                _fnrec = {
                    "event": "h6_functional_innovation",
                    "phase": "task_end",
                    "task": int(t),
                    "fnir_batches": float(_fnir_acc["n"]),
                    "fnir_activation_frac": float(_fnir_acc["active"]) / float(_fn),
                    "fnir_fail_closed_frac": float(_fnir_acc["fail"]) / float(_fn),
                }
                for _fk, _fv in _fnir_acc["sums"].items():
                    _fnrec[str(_fk) + "_mean"] = float(_fv) / float(_fn)
                self._apg_emit(_fnrec)
                print(f"[c111-fnir] task {int(t)} batches={int(_fnir_acc['n'])} "
                      f"active_frac={_fnrec['fnir_activation_frac']:.4g} "
                      f"lost_norm={_fnrec.get('fnir_lost_norm_mean', 0.0):.4g} "
                      f"corr_norm={_fnrec.get('fnir_corr_norm_mean', 0.0):.4g} "
                      f"cos={_fnrec.get('fnir_corr_raw_cos_mean', 0.0):.4g}", flush=True)
            self._fnir_acc = None

        self._apg_emit({
            "event": "task_end",
            "task": int(t),
            "applied": bool(t > 0),
            "route_calls": int(getattr(self, "_route_calls", 0)),
            "routed_batches": int(getattr(self, "_routed_batches", 0)),
            "routed_per_task": int(getattr(self, "_routed_batches", 0) - getattr(self, "_routed_at_task_start", 0)),
            "K_trace": float(np.trace(self._apg.K)),
            "P_fro_norm": float(np.linalg.norm(self._current_operator(), ord="fro")),
            "q_last_mean": float(self._apg_last_q.mean()) if self._apg_last_q is not None else 0.0,
        })
        # Diagnostic oracle for the *next* tasks: after this task is fully
        # trained, keep a few of its validation images so R_old can be measured
        # on actual A(z), not on frozen class means.  Never used in training.
        self._stage_a_capture_old_val(t, val_loader)
