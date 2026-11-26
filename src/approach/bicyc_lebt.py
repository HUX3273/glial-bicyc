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

import numpy as np
import torch
import torch.nn.functional as F

from approach.bicyc import Appr as OfficialAppr
# `loss_ac` is a MODULE-LEVEL helper in the official file (bicyc.py:31). The old
# code inherited it from a global scope that no longer exists; importing it
# explicitly is the only reason this line is here (bug found 2026-11-26:
# NameError inside _adapt_routed crashed every lebt run at task 1).
from approach.bicyc import loss_ac

from .lebt_controller import LEBTController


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
        self.class_ca_states = torch.zeros(100, device=self.device)
        self._lebt = None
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
        super().pre_train_process(t, trn_loader)
        if self.lebt_mode:
            self._lebt.build(t, self, trn_loader)

    # ---------------------------------------------------------------- hook 3
    def distill_bidirectional(self, t, base_loss, features, distiller, adapter, images):
        """Official loss; A/D routed through the spectral mask when LEBT is on."""
        if not self.lebt_mode:
            return super().distill_bidirectional(t, base_loss, features, distiller, adapter, images)
        return self._distill_routed(t, base_loss, features, distiller, adapter, images)

    # ---------------------------------------------------------------- hook 4
    def adapt_distributions(self, t, trn_loader, val_loader):
        """Official prototype transport; adapter routed through the mask."""
        if not (self.lebt_mode and self.adaptation_strategy != "none"):
            return super().adapt_distributions(t, trn_loader, val_loader)
        return self._adapt_routed(t, trn_loader, val_loader)

    # ---------------------------------------------------------------- hook 5
    def eval(self, t, val_loader):
        """Primary readout for LEBT; official readout otherwise.

        For LEBT, the official readout is ALSO computed and appended to
        `_official_history`, so both can be reported without redefining what
        `aia` / `last` have always meant.
        """
        if not self.lebt_mode:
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
        return out

    # ------------------------------------------------------------------------
    # Routed implementations (verbatim from code_v1, only names changed)
    # ------------------------------------------------------------------------
    def _distill_routed(self, t, base_loss, features, distiller, adapter, images):
        """LEBT: glia-organised directional spectral transport + selective cycle."""
        ctl = self._lebt
        if t == 0 or ctl.P_A is None:
            return super().distill_bidirectional(t, base_loss, features, distiller, adapter, images)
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
        L_new2old = F.mse_loss(z_old_hat, z_old)
        L_old2new = F.mse_loss(z_new_hat, z_new.detach())
        r_new = A_g(z_old_hat.detach()) - z_new.detach()        # cycle residual, NEW space
        r_old = D_g(z_new_hat.detach()) - z_old.detach()        # cycle residual, OLD space
        L_cycle_new = (((r_new @ ctl.U_new) ** 2) * ctl.W_cyc_new).mean()
        L_cycle_old = (((r_old @ ctl.U_old) ** 2) * ctl.W_cyc).mean()
        L_pair = torch.zeros((), device=self.device)
        if self.pair_preserve and self.lambda_pair > 0:
            L_pair = self._pairwise_geom_loss(z_new.detach(), z_new_hat) \
                   + self._pairwise_geom_loss(z_old.detach(), z_old_hat)
        # ECAF layer 5: capture-weighted between-class angular geometry of the OLD
        # prototypes under the A router (adapter parameters only; no new parameters).
        L_engram = ctl.ecaf_engram_loss(A_g)
        kd = self.lambda_bi * (L_new2old + L_old2new) \
           + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
           + self.lambda_pair * L_pair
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
                loss = F.mse_loss(z_old_to_new, z_new)
                if self.alpha > 0:
                    ac, _ = loss_ac(z_old_to_new, self.beta)
                    loss = loss + self.alpha * ac
                # ECAF layer 5 in the ADAPTATION loop as well: this is where the old
                # prototypes are actually re-mapped, so a geometry constraint living
                # only in backbone training would be discarded by the fresh adapter.
                L_engram = ctl.ecaf_engram_loss(A_g)
                if L_engram is not None:
                    loss = loss + ctl.ecaf_leng * L_engram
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
                    cov_new = torch.cov(samples_new.t())
                    cov_new = self.shrink_cov(cov_new, self.shrink)
                    if self.adaptation_strategy == "diag":
                        cov_new = torch.diag(torch.diag(cov_new))
                    self.means[c] = mu_new
                    self.covs[c] = cov_new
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
            # Diagnostic: per spectral mode, how far A_g displaces old means (new-space basis)
            if ctl.P_A is not None and old_means.shape[0] > 0:
                disp = A_g(old_means) - old_means
                ctl.transport_drift = ((disp @ ctl.U_new) ** 2).mean(0).sqrt().detach()
            if sh is not None:
                ctl.shadow["tasks"].append(sh)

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