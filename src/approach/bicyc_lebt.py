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
import json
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


class Appr(OfficialAppr):
    """Official BiCyC Appr + LEBT spectral routing (drop-in for --approach)."""

    # ---------------------------------------------------------------- hook 1
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        gv = os.environ.get("GLIA_VAR", "base")
        self.lebt_mode = (gv == "lebt")
        self.lebt_start_task = int(os.environ.get("GLIA_LEBT_START_TASK", "0") or 0)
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
        self._lebt = None
        self._official_history = []          # secondary readout, for dual reporting
        # R1-FULL Stage A diagnostics: both readouts on the same model/loader.
        # These hooks are inert unless the diagnostic environment variables are set.
        self._diag_train_task = -1
        self._dual_seq = 0
        self._dual_path = os.environ.get("GLIA_DUAL_READOUT_PATH", "").strip()
        self._ckpt_dir = os.environ.get("GLIA_CHECKPOINT_DIR", "").strip()
        # R1-FULL-E: one evaluation protocol for every task.
        #   GLIA_EVAL_PRIMARY=official  -> the *returned* readout is the official
        #   L2-normalised Mahalanobis readout at every task, including after LEBT
        #   becomes active.  The raw-gate readout is still computed and written to
        #   GLIA_DUAL_READOUT_PATH, but it can no longer reach `acc_tag`.
        #   Default "raw" preserves the historical behaviour bit-for-bit.
        self.eval_primary = os.environ.get("GLIA_EVAL_PRIMARY", "raw").strip().lower()
        if self.eval_primary not in ("raw", "official"):
            raise ValueError(
                f"GLIA_EVAL_PRIMARY must be raw|official, got {self.eval_primary!r}")
        self._class_acc_path = os.environ.get("GLIA_CLASS_ACC_PATH", "").strip()
        self._loss_probe_path = os.environ.get("GLIA_LOSS_PROBE_PATH", "").strip()
        self._grad_probe_path = os.environ.get("GLIA_GRAD_PROBE_PATH", "").strip()
        # R1-FULL-F: per-term gradient decomposition.  The R1-E probe measured the
        # gradient of the *whole* KD objective, which mixes D, A, cycle and pair.
        # This path separates every term, so "D is the only channel that reaches
        # the backbone" can be quantified instead of inferred.
        self._grad_decomp_path = os.environ.get("GLIA_GRAD_DECOMP_PATH", "").strip()
        self._probe_every = int(os.environ.get("GLIA_PROBE_EVERY", "40") or 40)
        self._probe_batch_idx = 0
        # Boundary checkpoints: R1-FULL-E needs task1/4/5/9 to localise the loss.
        self._ckpt_tasks = {int(x) for x in
                            os.environ.get("GLIA_CHECKPOINT_TASKS", "4,5,9").split(",")
                            if x.strip()}
        # Directional transport allocation (Stage B).  Defaults are exactly the
        # historical symmetric objective: D(new->old) and A(old->new) both 1.0.
        self.lambda_d = float(os.environ.get("GLIA_LAMBDA_D", "1") or 1.0)
        self.lambda_a = float(os.environ.get("GLIA_LAMBDA_A", "1") or 1.0)
        self.lambda_d_early = float(os.environ.get("GLIA_LAMBDA_D_EARLY",
                                                   self.lambda_d) or self.lambda_d)
        self.lambda_a_early = float(os.environ.get("GLIA_LAMBDA_A_EARLY",
                                                   self.lambda_a) or self.lambda_a)
        self.lambda_d_late = float(os.environ.get("GLIA_LAMBDA_D_LATE",
                                                  self.lambda_d) or self.lambda_d)
        self.lambda_a_late = float(os.environ.get("GLIA_LAMBDA_A_LATE",
                                                  self.lambda_a) or self.lambda_a)
        # ---- R1-FULL-G: acquisition-state-conditioned D consolidation ----
        self._acq_mode = os.environ.get("GLIA_ACQ_MODE", "off").strip().lower()
        self._acq_k = int(os.environ.get("GLIA_ACQ_K", "5"))
        self._acq_alpha = float(os.environ.get("GLIA_ACQ_ALPHA", "0.3"))
        self._acq_thr = float(os.environ.get("GLIA_ACQ_THR", "0.02"))
        self._acq_pat = int(os.environ.get("GLIA_ACQ_PAT", "2"))
        self._acq_d_low = float(os.environ.get("GLIA_ACQ_D_LOW", "1.0"))
        self._acq_d_high = float(os.environ.get("GLIA_ACQ_D_HIGH", "5.0"))
        self._acq_fixed_epoch = int(os.environ.get("GLIA_ACQ_FIXED_EPOCH", "15"))
        self._acq_task_max = int(os.environ.get("GLIA_ACQ_TASK_MAX", "4"))
        self._acq_trace_path = os.environ.get("GLIA_ACQ_TRACE_PATH", "").strip()
        self._acq_task = -1
        self._acq_state = "acquisition"
        self._acq_ema = None
        self._acq_hist = []
        self._acq_streak = 0
        self._acq_trigger_epoch = None
        # ---- R1-FULL-H: fixed dose x window pulses + per-epoch probes ----
        self._acq_pulse_start = int(os.environ.get("GLIA_ACQ_PULSE_START", "5"))
        self._acq_pulse_end = int(os.environ.get("GLIA_ACQ_PULSE_END", "19"))
        self._epoch_probe_path = os.environ.get("GLIA_EPOCH_PROBE_PATH", "").strip()
        self._drift_batch = int(os.environ.get("GLIA_DRIFT_BATCH", "256") or 256)
        self._probe_images = None
        self._probe_feat0 = None
        self._probe_feat_prev = None
        self._probe_param_snap = None
        self._probe_clip_stats = []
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
        super().pre_train_process(t, trn_loader)
        self._diag_train_task = int(t)
        self._acq_reset(t)
        self.lebt_active = bool(self.lebt_mode and int(t) >= int(self.lebt_start_task))
        if os.environ.get("GLIA_PRINT_DIRECTION", "0") == "1":
            # Authoritative effective weights of the running object, so the
            # report never has to trust the launcher's arithmetic.
            lam = float(self.lambda_bi)
            if self.lebt_lambda_task_scales:
                lam *= float(self.lebt_lambda_task_scales[int(t)])
            if self.lebt_active:
                d, a = lam * self.lambda_d_late, lam * self.lambda_a_late
                ph = "late"
            else:
                d, a = lam * self.lambda_d_early, lam * self.lambda_a_early
                ph = "early"
            print(f"[R1E-DIRECTION] task={int(t)} phase={ph} "
                  f"lebt_active={self.lebt_active} lam_bi_eff={lam:.6f} "
                  f"lambda_D={self.lambda_d_late if self.lebt_active else self.lambda_d_early:.6f} "
                  f"lambda_A={self.lambda_a_late if self.lebt_active else self.lambda_a_early:.6f} "
                  f"D_eff={d:.6f} A_eff={a:.6f}", flush=True)
        if self.lebt_active:
            self._lebt.build(t, self, trn_loader)
        self._capture_probe_batch(t, trn_loader)

    # ------------------------------------------------ acquisition-state controller
    def _acq_reset(self, t):
        """Per-task reset; D starts at the acquisition weight for tasks 1..4."""
        self._acq_task = int(t)
        self._acq_state = "acquisition"
        self._acq_ema = None
        self._acq_hist = []
        self._acq_streak = 0
        self._acq_trigger_epoch = None
        if (self._acq_mode in ("state", "fixed", "pulse")
                and 1 <= int(t) <= int(self._acq_task_max)):
            self.lambda_d_early = float(self._acq_d_low)

    def _acq_trace(self, t, epoch, ce, kd, acc, p, state_used, d_used):
        if not self._acq_trace_path:
            return
        self._append_jsonl(self._acq_trace_path, {
            "task": int(t), "epoch": int(epoch),
            "ce": float(ce), "kd": float(kd), "train_acc": float(acc),
            "p_e": None if p is None else float(p),
            "streak": int(self._acq_streak),
            "state_used": state_used,
            "state_end": self._acq_state,
            "d_weight_used": float(d_used),
            "d_weight_next": float(self.lambda_d_early),
            "trigger_detected_epoch": self._acq_trigger_epoch,
            "first_epoch_with_D5": (None if self._acq_trigger_epoch is None
                                    else int(self._acq_trigger_epoch) + 1),
            "d_high": float(self._acq_d_high),
            "pulse_start": (int(self._acq_pulse_start)
                            if self._acq_mode == "pulse" else None),
            "pulse_end": (int(self._acq_pulse_end)
                          if self._acq_mode == "pulse" else None),
        })

    def _epoch_end_hook(self, t, epoch, ce_mean, kd_mean, train_acc):
        """Switch D from the acquisition weight to the consolidation weight.

        mode=state : fire when the EMA-smoothed relative CE decline p_e has
                     stayed below GLIA_ACQ_THR for GLIA_ACQ_PAT epochs.
        mode=fixed : fire once epoch+1 >= GLIA_ACQ_FIXED_EPOCH (time control).

        Epoch boundary: the decision is taken at the END of epoch e, after the
        epoch has been trained with the old weight.  D therefore becomes 5 from
        epoch e+1 onward.  Both modes use the same boundary:
            state -> trigger_detected_epoch = e, first_epoch_with_D5 = e+1
            fixed -> trigger_detected_epoch = GLIA_ACQ_FIXED_EPOCH-1,
                     first_epoch_with_D5 = GLIA_ACQ_FIXED_EPOCH
        """
        if os.environ.get("GLIA_ACQ_DEBUG", "0") == "1":
            print(f"[ACQ-DBG] t={t} e={epoch} mode={self._acq_mode} "
                  f"path={self._acq_trace_path!r} d={self.lambda_d_early}",
                  flush=True)
        if self._acq_mode not in ("state", "fixed", "pulse"):
            return
        t = int(t)
        if t == 0 or t > int(self._acq_task_max):
            return
        if getattr(self, "_acq_task", -1) != t:
            self._acq_reset(t)
        if self._acq_mode == "pulse":
            d_used = float(self.lambda_d_early)
            state_used = ("consolidation"
                          if d_used > float(self._acq_d_low)
                          else "acquisition")
            next_ep = int(epoch) + 1
            in_window = (int(self._acq_pulse_start) <= next_ep
                         <= int(self._acq_pulse_end))
            target = (float(self._acq_d_high) if in_window
                      else float(self._acq_d_low))
            if abs(target - float(self.lambda_d_early)) > 1e-12:
                print(f"[R1H-PULSE] task={t} epoch={int(epoch)} "
                      f"next_epoch={next_ep} D={target:.3f} "
                      f"(window {int(self._acq_pulse_start)}-"
                      f"{int(self._acq_pulse_end)})", flush=True)
            self.lambda_d_early = target
            self._acq_state = ("consolidation" if in_window
                               else "acquisition")
            self._acq_trigger_epoch = int(self._acq_pulse_start) - 1
            self._acq_trace(t, epoch, ce_mean, kd_mean, train_acc, None,
                            state_used=state_used, d_used=d_used)
            return
        alpha = float(self._acq_alpha)
        self._acq_ema = (ce_mean if self._acq_ema is None
                         else alpha * ce_mean + (1.0 - alpha) * self._acq_ema)
        self._acq_hist.append(float(self._acq_ema))
        p = None
        k = int(self._acq_k)
        if len(self._acq_hist) > k:
            prev = self._acq_hist[-1 - k]
            p = (prev - self._acq_hist[-1]) / (prev + 1e-12)
        fired = False
        d_used = float(self.lambda_d_early)
        state_used = self._acq_state
        if self._acq_state == "acquisition":
            if self._acq_mode == "fixed":
                fired = (int(epoch) + 1) >= int(self._acq_fixed_epoch)
            elif p is not None:
                if p < float(self._acq_thr):
                    self._acq_streak += 1
                else:
                    self._acq_streak = 0
                fired = self._acq_streak >= int(self._acq_pat)
        if fired:
            self._acq_state = "consolidation"
            self._acq_trigger_epoch = int(epoch)
            self.lambda_d_early = float(self._acq_d_high)
            print(f"[R1G-ACQ] task={t} trigger_detected_epoch={int(epoch)} "
                  f"first_epoch_with_D5={int(epoch) + 1} -> D={self._acq_d_high:.3f} "
                  f"(mode={self._acq_mode} p_e={p if p is None else round(p, 4)})",
                  flush=True)
        self._acq_trace(t, epoch, ce_mean, kd_mean, train_acc, p,
                        state_used=state_used, d_used=d_used)

    # ------------------------------------------------- R1-FULL-H epoch probes
    @torch.no_grad()
    def _probe_forward(self):
        """Features of the fixed probe batch; eval mode, RNG/mode restored."""
        if self._probe_images is None:
            return None
        was_training = bool(self.model.training)
        rng = torch.get_rng_state()
        try:
            self.model.eval()
            f = self.model(self._probe_images)
            return f.detach().float().cpu()
        except Exception as exc:
            print("[R1H-PROBE] forward failed:", repr(exc), flush=True)
            return None
        finally:
            self.model.train(was_training)
            torch.set_rng_state(rng)

    def _capture_probe_batch(self, t, trn_loader):
        """One fixed batch per task; RNG is restored so training is unchanged."""
        if not self._epoch_probe_path:
            return
        self._probe_images = None
        self._probe_feat0 = None
        self._probe_feat_prev = None
        rng = torch.get_rng_state()
        try:
            it = iter(trn_loader)
            images, _ = next(it)
            del it
            self._probe_images = images[: int(self._drift_batch)].to(
                self.device).detach()
            torch.set_rng_state(rng)
        except Exception as exc:
            torch.set_rng_state(rng)
            print("[R1H-PROBE] capture failed:", repr(exc), flush=True)
            return
        f = self._probe_forward()
        self._probe_feat0 = f
        self._probe_feat_prev = f

    def _epoch_probe_begin(self, t, epoch):
        if not self._epoch_probe_path:
            return
        self._probe_param_snap = [p.detach().clone()
                                  for p in self._backbone_params()]
        self._probe_clip_stats = []
        self._probe_d_used = float(self.lambda_d_early)

    def _probe_note_clip(self, pre_norm):
        if not self._epoch_probe_path:
            return
        pre = float(pre_norm)
        post = pre * min(1.0, 1.0 / (pre + 1e-6))
        self._probe_clip_stats.append((pre, post))

    def _epoch_probe_end(self, t, epoch, ce, kd, acc):
        if not self._epoch_probe_path or self._probe_param_snap is None:
            return
        params = self._backbone_params()
        upd_sq, par_sq = 0.0, 0.0
        for p, snap in zip(params, self._probe_param_snap):
            d = (p.detach() - snap).float()
            upd_sq += float(d.pow(2).sum())
            par_sq += float(p.detach().float().pow(2).sum())
        self._probe_param_snap = None
        rec = {"task": int(t), "epoch": int(epoch),
               "ce": float(ce), "kd": float(kd), "train_acc": float(acc),
               "backbone_update_norm": upd_sq ** 0.5,
               "backbone_param_norm": par_sq ** 0.5,
               "d_weight_used": float(getattr(self, "_probe_d_used",
                                               self.lambda_d_early))}
        f = self._probe_forward()
        if f is not None and self._probe_feat0 is not None:
            f0 = self._probe_feat0
            fp = self._probe_feat_prev
            n0 = float(f0.norm())
            rec["feat_norm"] = float(f.norm())
            rec["feat_drift_from_start"] = float((f - f0).norm()) / max(n0, 1e-12)
            if fp is not None:
                rec["feat_drift_prev"] = (float((f - fp).norm())
                                          / max(float(fp.norm()), 1e-12))
                rec["feat_cos_prev"] = float(
                    torch.sum(f * fp)
                    / max(float(f.norm()) * float(fp.norm()), 1e-12))
            rec["feat_cos_start"] = float(
                torch.sum(f * f0) / max(float(f.norm()) * n0, 1e-12))
            self._probe_feat_prev = f
        if self._probe_clip_stats:
            pre = [x[0] for x in self._probe_clip_stats]
            post = [x[1] for x in self._probe_clip_stats]
            rec["clip_pre_mean"] = sum(pre) / len(pre)
            rec["clip_post_mean"] = sum(post) / len(post)
            rec["clip_pre_max"] = max(pre)
            rec["clip_frac"] = sum(1 for x in pre if x > 1.0) / len(pre)
        self._append_jsonl(self._epoch_probe_path, rec)

    # ---------------------------------------------------------------- hook 3
    def distill_bidirectional(self, t, base_loss, features, distiller, adapter, images):
        """Official loss; A/D routed through the spectral mask when LEBT is on."""
        if not self.lebt_active:
            # Task-conditioned budget must also cover the pre-LEBT tasks: Q03's
            # historical run passed lambda_bi=2.95 to the *official* path for
            # tasks 0-4, so "LEBT starts at 5" was not a clean late-start test.
            # Apply the per-task multiplier here too, and restore the global
            # value immediately so the active path still uses its own scaling.
            old_lam = float(self.lambda_bi)
            if self.lebt_lambda_task_scales:
                self.lambda_bi = old_lam * float(self.lebt_lambda_task_scales[int(t)])
            try:
                if (abs(self.lambda_d_early - 1.0) < 1e-12
                        and abs(self.lambda_a_early - 1.0) < 1e-12
                        and not (self._loss_probe_path or self._grad_probe_path
                                 or self._grad_decomp_path)):
                    return super().distill_bidirectional(
                        t, base_loss, features, distiller, adapter, images)
                return self._distill_official_weighted(
                    t, base_loss, features, distiller, adapter, images)
            finally:
                self.lambda_bi = old_lam
        return self._distill_routed(t, base_loss, features, distiller, adapter, images)

    def _distill_official_weighted(self, t, base_loss, features, distiller, adapter, images):
        """Official projected_bi objective with independent D/A weights.

        This is only used when GLIA_LAMBDA_D/A differ from 1; the default path
        remains the untouched official method.
        """
        if t == 0:
            return base_loss, torch.zeros((), device=self.device)
        self._teacher_capture_probe(images)
        with torch.no_grad():
            z_old = self.old_model(images)
        z_new = features
        z_old_hat = distiller(z_new)
        z_new_hat = adapter(z_old)
        L_new2old = F.mse_loss(z_old_hat, z_old)
        L_old2new = F.mse_loss(z_new_hat, z_new.detach())
        L_cycle_new = F.mse_loss(adapter(z_old_hat.detach()), z_new.detach())
        L_cycle_old = F.mse_loss(distiller(z_new_hat.detach()), z_old.detach())
        L_pair = torch.zeros((), device=self.device)
        if self.pair_preserve and self.lambda_pair > 0:
            L_pair = self._pairwise_geom_loss(z_new.detach(), z_new_hat) \
                   + self._pairwise_geom_loss(z_old.detach(), z_old_hat)
        w_d = float(self.lambda_bi) * self.lambda_d_early
        w_a = float(self.lambda_bi) * self.lambda_a_early
        kd = self.lambda_bi * (
            self.lambda_d_early * L_new2old + self.lambda_a_early * L_old2new
        ) + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
          + self.lambda_pair * L_pair
        terms = {
            "D": w_d * L_new2old,
            "A": w_a * L_old2new,
            "cycle_new": self.lambda_cycle * L_cycle_new,
            "cycle_old": self.lambda_cycle * L_cycle_old,
            "pair": self.lambda_pair * L_pair,
        }
        self._direction_probe(
            t, L_new2old, L_old2new, w_d, w_a,
            kd, base_loss, "early",
            extra={"cycle_new": float(L_cycle_new.detach()),
                   "cycle_old": float(L_cycle_old.detach()),
                   "lam_bi_eff": float(self.lambda_bi)},
            terms=terms, modules=(distiller, adapter))
        return base_loss + kd, kd

    # ---------------------------------------------------------------- hook 4
    def adapt_distributions(self, t, trn_loader, val_loader):
        """Official prototype transport; adapter routed through the mask."""
        if not (self.lebt_active and self.adaptation_strategy != "none"):
            return super().adapt_distributions(t, trn_loader, val_loader)
        return self._adapt_routed(t, trn_loader, val_loader)

    # ---------------------------------------------------------------- hook 5
    def eval(self, t, val_loader):
        """Evaluate under an explicit, task-independent primary readout.

        R1-FULL-E fixes the historical inconsistency: the returned value used to
        switch from the official normalised Mahalanobis readout to the raw-gate
        readout the moment LEBT became active, so the per-task matrix mixed two
        evaluators (task0-4 official, task5-9 raw+Ca gate).  With
        ``GLIA_EVAL_PRIMARY=official`` the returned value is the official readout
        for every task; the raw-gate readout is still computed and persisted for
        diagnosis, but never reaches ``acc_tag``.
        """
        if not self.lebt_active:
            out = super().eval(t, val_loader)
            # LEBT is off, so the official readout is also the raw-gate readout.
            # Record the identity pair anyway; Stage-A then has an explicit
            # 55-point dual matrix instead of relying on an implicit fallback.
            self._record_dual_readout(t, out, out[2], out[1])
            self._record_class_acc(t, val_loader)
            return out

        # Auxiliary readout: never returned when the primary readout is official.
        self._lebt.snapshot("eval_before")
        try:
            raw_out = self._evaluate_raw_gate(t, val_loader)
        finally:
            self._lebt.snapshot("eval_after")

        acc_off = None
        acc_off_taw = None
        off_out = None
        try:
            _, acc_off_taw, acc_off = super().eval(t, val_loader)
            off_out = (0.0, float(acc_off_taw), float(acc_off))
            self._official_history.append({
                "train_task": int(self._diag_train_task),
                "task": int(t),
                "acc_official": float(acc_off),
                "acc_official_taw": float(acc_off_taw),
            })
        except Exception as exc:                     # reporting must never break training
            print("[dual-readout] official eval failed:", repr(exc), flush=True)
        self._record_dual_readout(t, raw_out, acc_off, acc_off_taw)
        self._record_class_acc(t, val_loader)

        if self.eval_primary == "official":
            if off_out is None:
                # Do not silently fall back to a different evaluator: that is the
                # exact defect this switch exists to remove.
                raise RuntimeError(
                    "GLIA_EVAL_PRIMARY=official but the official readout failed; "
                    "refusing to substitute the raw-gate readout")
            return off_out
        return raw_out

    @staticmethod
    def _append_jsonl(path, rec):
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()

    @torch.no_grad()
    def _record_class_acc(self, t, val_loader):
        """Per-class test accuracy for the first 20 classes (task0 + task1).

        Uses the official readout, i.e. the same evaluator as the primary
        matrix.  Only eval tasks 0 and 1 are dumped; together they cover
        classes 0-19 and give the per-class drift curve Brain asked for.
        """
        if not self._class_acc_path or int(t) > 1:
            return
        if self.classifier != "bayes":
            raise RuntimeError("per-class probe assumes the bayes readout")
        self.model.eval()
        # Diagnostic-only: iterating val_loader creates a DataLoader iterator
        # whose worker base_seed is drawn from the global CPU RNG.  Without
        # isolation this shifts the shuffle order of every later task's train
        # loader (measured: task1 epoch0 kd 73.85 -> 73.42).  Save/restore the
        # RNG state so the probe is numerically inert.
        _rng_state = torch.get_rng_state()
        offset = int(self.task_offset[t])
        n_cls = int(self.classes_in_tasks[t])
        correct = np.zeros(n_cls, dtype=np.int64)
        total = np.zeros(n_cls, dtype=np.int64)
        n_samples = 0
        for images, target in val_loader:
            images = images.to(self.device, non_blocking=True)
            features = self.model(images)
            if self.is_normalization:
                diff = (F.normalize(features.unsqueeze(1), p=2, dim=-1)
                        - F.normalize(self.means.unsqueeze(0), p=2, dim=-1))
            else:
                diff = features.unsqueeze(1) - self.means.unsqueeze(0)
            res = diff.unsqueeze(2) @ self.covs_inverted.unsqueeze(0)
            dist = (res @ diff.unsqueeze(3)).squeeze(2).squeeze(2)
            preds = torch.argmin(dist, dim=1).cpu().numpy()
            targets = target.cpu().numpy()
            for c in range(n_cls):
                m = targets == (offset + c)
                total[c] += int(m.sum())
                correct[c] += int((preds[m] == (offset + c)).sum())
            n_samples += int(len(targets))
        torch.set_rng_state(_rng_state)
        self._append_jsonl(self._class_acc_path, {
            "train_task": int(self._diag_train_task),
            "eval_task": int(t),
            "n_samples": int(n_samples),
            "class_ids": [int(offset + c) for c in range(n_cls)],
            "class_acc": [float(correct[c] / max(total[c], 1)) for c in range(n_cls)],
            "class_total": [int(total[c]) for c in range(n_cls)],
            "mean_acc": float(correct.sum() / max(total.sum(), 1)),
        })

    def _record_dual_readout(self, t, raw_out, acc_off, acc_off_taw):
        """Append one same-state, same-loader diagnostic record (inert by default)."""
        if not self._dual_path:
            return
        rec = {
            "train_task": int(self._diag_train_task),
            "eval_task": int(t),
            "seq": int(self._dual_seq),
            "acc_raw": float(raw_out[2]),
            "acc_raw_taw": float(raw_out[1]),
            "acc_official": None if acc_off is None else float(acc_off),
            "acc_official_taw": None if acc_off_taw is None else float(acc_off_taw),
        }
        self._dual_seq += 1
        os.makedirs(os.path.dirname(self._dual_path) or ".", exist_ok=True)
        with open(self._dual_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()

    # ------------------------------------------------- R1-FULL-E loss probe
    def _backbone_params(self):
        """Backbone subset of the official parameter groups (head excluded)."""
        params = [p for p in self.model.parameters() if p.requires_grad]
        return params[:-1] if len(params) > 1 else params

    def _direction_probe(self, t, l_d, l_a, w_d, w_a, kd, base_loss, phase,
                         extra=None, terms=None, modules=None):
        """Record D/A loss terms and, on sampled batches, CE-vs-transport grads.

        Two extra backward passes over the backbone are run only on sampled
        batches (GLIA_PROBE_EVERY, default every 40th batch); the graph is kept
        alive with retain_graph=True so the real update is untouched.  This is
        instrumentation only: no parameter, gradient or RNG state is modified.
        """
        self._probe_batch_idx += 1
        if not (self._loss_probe_path or self._grad_probe_path
                or self._grad_decomp_path):
            return
        if self._probe_every > 1 and (self._probe_batch_idx % self._probe_every) != 0:
            return
        rec = {
            "task": int(t),
            "batch_seq": int(self._probe_batch_idx),
            "phase": phase,
            "epoch": int(getattr(self, "_apg_epoch", -1)),
            "L_D": float(l_d.detach()),
            "L_A": float(l_a.detach()),
            "w_D": float(w_d),
            "w_A": float(w_a),
            "w_D_contrib": float(w_d) * float(l_d.detach()),
            "w_A_contrib": float(w_a) * float(l_a.detach()),
            "kd_total": float(kd.detach()),
            "ce_loss": float(base_loss.detach()),
        }
        if extra:
            rec.update(extra)
        if self._loss_probe_path:
            self._append_jsonl(self._loss_probe_path, rec)
        if self._grad_probe_path:
            rec = dict(rec)
            rec.update(self._grad_probe(base_loss, kd))
            self._append_jsonl(self._grad_probe_path, rec)
        if self._grad_decomp_path and terms:
            rec2 = {"task": int(t), "batch_seq": int(self._probe_batch_idx),
                    "phase": phase,
                    "epoch": int(getattr(self, "_apg_epoch", -1)),
                    "w_D": float(w_d), "w_A": float(w_a)}
            rec2.update(self._grad_decomp(base_loss, terms, modules=modules))
            self._append_jsonl(self._grad_decomp_path, rec2)

    def _grad_probe(self, base_loss, kd):
        """||g_ce||, ||g_transport||, ratio and cosine on the backbone params."""
        params = self._backbone_params()
        try:
            g_ce = torch.autograd.grad(base_loss, params, retain_graph=True,
                                       allow_unused=True)
            g_kd = torch.autograd.grad(kd, params, retain_graph=True,
                                       allow_unused=True)
        except Exception as exc:                     # never break training
            return {"grad_probe_error": repr(exc)}
        flat_ce, flat_kd = [], []
        for p, a, b in zip(params, g_ce, g_kd):
            zero = torch.zeros_like(p).reshape(-1)
            flat_ce.append((zero if a is None else a).reshape(-1))
            flat_kd.append((zero if b is None else b).reshape(-1))
        v_ce = torch.cat(flat_ce)
        v_kd = torch.cat(flat_kd)
        n_ce = float(v_ce.norm())
        n_kd = float(v_kd.norm())
        dot = float(torch.dot(v_ce, v_kd))
        cos = dot / max(n_ce * n_kd, 1e-12)
        return {
            "g_ce_norm": n_ce,
            "g_transport_norm": n_kd,
            "g_ratio_transport_over_ce": n_kd / max(n_ce, 1e-12),
            "g_ratio_ce_over_transport": n_ce / max(n_kd, 1e-12),
            "g_dot": dot,
            "g_cosine": cos,
            "g_n_backbone_params": int(len(params)),
        }

    @staticmethod
    def _flatten_grads(params, grads):
        flat = []
        for p, g in zip(params, grads):
            zero = torch.zeros_like(p).reshape(-1)
            flat.append((zero if g is None else g).reshape(-1))
        return torch.cat(flat) if flat else torch.zeros(1, device="cpu")

    def _grad_decomp(self, base_loss, terms, modules=None):
        """Per-term gradients of the D/A/cycle/pair decomposition.

        Every term is differentiated separately against the same graph the real
        update uses (retain_graph=True).  Read-only: no ``.grad`` field is
        written, no parameter is touched, no RNG is consumed.
        """
        params = self._backbone_params()
        out = {}
        try:
            g_ce = torch.autograd.grad(base_loss, params, retain_graph=True,
                                       allow_unused=True)
            v_ce = self._flatten_grads(params, g_ce)
            out["g_ce_backbone_norm"] = float(v_ce.norm())
            vecs = {}
            for name, term in terms.items():
                if term is None or not torch.is_tensor(term) or not term.requires_grad:
                    out[f"g_{name}_backbone_norm"] = 0.0
                    continue
                g = torch.autograd.grad(term, params, retain_graph=True,
                                        allow_unused=True)
                vecs[name] = self._flatten_grads(params, g)
                out[f"g_{name}_backbone_norm"] = float(vecs[name].norm())
            n_ce = out["g_ce_backbone_norm"]
            if "D" in vecs:
                n_d = out["g_D_backbone_norm"]
                out["ce_D_cosine"] = float(torch.dot(v_ce, vecs["D"])) / max(n_ce * n_d, 1e-12)
                out["d_over_ce"] = n_d / max(n_ce, 1e-12)
            if "A" in vecs:
                out["a_over_ce"] = out["g_A_backbone_norm"] / max(n_ce, 1e-12)
            if "cycle_new" in vecs:
                out["cycnew_over_ce"] = out["g_cycle_new_backbone_norm"] / max(n_ce, 1e-12)
            if "cycle_old" in vecs:
                out["cycold_over_ce"] = out["g_cycle_old_backbone_norm"] / max(n_ce, 1e-12)
        except Exception as exc:                     # never break training
            return {"grad_decomp_error": repr(exc)}
        if modules is not None:
            distiller, adapter = modules
            for tag, mod, key in (("D", distiller, "distiller"),
                                  ("A", adapter, "adapter")):
                term = terms.get(tag)
                field = f"g_{tag}_{key}_norm"
                if term is None or not torch.is_tensor(term) or not term.requires_grad:
                    out[field] = 0.0
                    continue
                mp = [q for q in mod.parameters() if q.requires_grad]
                try:
                    gm = torch.autograd.grad(term, mp, retain_graph=True,
                                             allow_unused=True)
                    out[field] = float(sum(float(x.pow(2).sum()) for x in gm
                                           if x is not None) ** 0.5)
                except Exception as exc:
                    out[field + "_error"] = repr(exc)
        return out

    def train_loop(self, t, trn_loader, val_loader, all_val_loader=None):
        """Official train loop, then optional Stage-A boundary checkpoint."""
        out = super().train_loop(
            t, trn_loader, val_loader, all_val_loader=all_val_loader)
        if self._ckpt_dir and int(t) in self._ckpt_tasks:
            self._save_diag_checkpoint(int(t))
        return out

    def _save_diag_checkpoint(self, t):
        """Save backbone, prototype state and class bookkeeping at task t."""
        import torch as _torch
        os.makedirs(self._ckpt_dir, exist_ok=True)
        path = os.path.join(self._ckpt_dir, f"checkpoint_task{t}.pt")
        payload = {
            "task": int(t),
            "model": self.model.state_dict(),
            "means": self.means.detach().cpu(),
            "covs": self.covs.detach().cpu(),
            "covs_inverted": (self.covs_inverted.detach().cpu()
                              if self.covs_inverted is not None else None),
            "class_ca_states": self.class_ca_states.detach().cpu(),
            "task_offset": list(self.task_offset),
            "classes_in_tasks": list(self.classes_in_tasks),
            "S": int(self.S),
            "lebt_start_task": int(self.lebt_start_task),
        }
        _torch.save(payload, path)
        print(f"[dual-readout] checkpoint saved: {path}", flush=True)

    # ---------------------------------------------------------------- hook 6
    @torch.no_grad()
    def create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
        """Official prototype build; R1 settlement runs at this task boundary."""
        ctl = getattr(self, "_lebt", None)
        if (ctl is not None and ctl.r1_arm != "off" and ctl._r1_task == int(t)
                and ctl.r1_events_task):
            ctl._r1_settle(int(t))
        out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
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
        return out

    # ------------------------------------------------------------------------
    # Routed implementations (verbatim from code_v1, only names changed)
    # ------------------------------------------------------------------------
    def _distill_routed(self, t, base_loss, features, distiller, adapter, images):
        """LEBT: glia-organised directional spectral transport + selective cycle."""
        ctl = self._lebt
        if t == 0 or ctl.P_A is None:
            return super().distill_bidirectional(t, base_loss, features, distiller, adapter, images)
        self._teacher_capture_probe(images)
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
            L_new2old = F.mse_loss(z_old_hat, z_old)
        L_old2new = F.mse_loss(z_new_hat, z_new.detach())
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
        if self.lebt_lambda_task_scales:
            lam_bi *= float(self.lebt_lambda_task_scales[int(t)])
        kd = lam_bi * (self.lambda_d_late * L_new2old + self.lambda_a_late * L_old2new) \
           + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
           + self.lambda_pair * L_pair
        if L_tctc_geom is not None:
            kd = kd + self.tctc_geom * L_tctc_geom
        if L_engram is not None:
            kd = kd + ctl.ecaf_leng * L_engram
        self._direction_probe(
            t, L_new2old, L_old2new,
            lam_bi * self.lambda_d_late, lam_bi * self.lambda_a_late,
            kd, base_loss, "late",
            extra={"cycle_new": float(L_cycle_new.detach()),
                   "cycle_old": float(L_cycle_old.detach()),
                   "lam_bi_eff": float(lam_bi)},
            terms={
                "D": lam_bi * self.lambda_d_late * L_new2old,
                "A": lam_bi * self.lambda_a_late * L_old2new,
                "cycle_new": self.lambda_cycle * L_cycle_new,
                "cycle_old": self.lambda_cycle * L_cycle_old,
                "pair": self.lambda_pair * L_pair,
            }, modules=(distiller, adapter))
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
        for epoch in range(self.nepochs // 2):
            adapter.train()
            for images, _ in trn_loader:
                images = images.to(self.device, non_blocking=True)
                optimizer.zero_grad()
                with torch.no_grad():
                    z_new = self.model(images)
                    z_old = self.old_model(images)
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
        with torch.no_grad():
            if self.adaptation_strategy == "mean":
                self.means = A_g(self.means)
            if self.adaptation_strategy in ("full", "diag"):
                for c in range(self.means.size(0)):
                    dist = self._safe_mvn(old_means[c], old_covs[c])
                    samples = dist.sample((self.N,))
                    samples_new = A_g(samples)
                    mu_new = samples_new.mean(0)
                    cov_raw_new = torch.cov(samples_new.t())
                    cov_new = self.shrink_cov(cov_raw_new, self.shrink)
                    if self.adaptation_strategy == "diag":
                        cov_new = torch.diag(torch.diag(cov_new))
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
            tag_preds = torch.argmax(logits, dim=1)
            taw_preds = torch.argmax(logits[:, offset:offset + self.classes_in_tasks[t]], dim=1) + offset
            tag_acc.update(tag_preds.cpu(), target)
            taw_acc.update(taw_preds.cpu(), target)
        return 0, float(taw_acc.compute()), float(tag_acc.compute())