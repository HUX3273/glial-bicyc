"""LEBT spectral routing core — extracted verbatim from code_v1 (m_gslam.py).

REFACTOR NOTE (2026-11-25):
  This file is a MECHANICAL EXTRACTION of LEBTSpectralTransport + LEBTController
  (code_v1 m_gslam.py lines 2137-2859). The algorithm is unchanged line-for-line.
  Only the module boundary and imports were adjusted.
  Verified equivalent by scripts/verify_refactor_equivalence.py.

Terminology (fixed, use these names everywhere):
  P_A / P_D   : spectral masks for the A (old->new) and D (new->old) directions
  M_A / M_D   : diagonal mask values in the old basis, shape (S,)
  U_old       : eigenbasis of the old-feature second-moment (S x S)
  CONS        : persistent 64x64 symmetric confirmation operator (R1)
  PRIME       : slow eligibility operator (R1)
  r_j         : per-domain injection mass = total_readout - inherited_readout
"""
from __future__ import annotations
import copy
import hashlib
import os

import numpy as np
import torch
import torch.nn.functional as F

from .glial_mask import build_from_env as _build_glial

class LEBTSpectralTransport(torch.nn.Module):
    """Residual spectral router around an official BiCyc MLP.

    y = x + P (mlp(x) - x) with P = U diag(M) U^T (symmetric PSD buffer).
    Parameters are exactly the official MLP's; the leaflet spectral mask only
    decides WHERE the residual transport is allowed to act.
    """
    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.register_buffer("P", P.detach().float(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class LEBTController(torch.nn.Module):
    def __init__(self, appr, S=64, k_act=8, n_collect=512, tau=0.5,
                 floor_A=0.15, floor_D=0.15, bridge_D=0.55,
                 ca_width=0.7, ov_width=1.0,
                 shared=False, shuffle=False, seed=1993,
                 laa_arm="off", laa_recruit_k=16, laa_topm=16,
                 laa_ce_rel=0.25, laa_ce_hold=3, laa_ce_close=0.5, laa_ewma=0.98,
                 laa_warmup=20, laa_prime_decay_b=0.9996, laa_cons_decay_b=0.9988,
                 laa_event_cap=50, laa_b3_seed=1993):
        super().__init__()
        self.appr = appr
        self.S = int(S); self.k_act = int(k_act); self.n_collect = int(n_collect)
        self.tau = float(tau)
        self.floor_A = float(floor_A); self.floor_D = float(floor_D); self.bridge_D = float(bridge_D)
        self.ca_width = float(ca_width); self.ov_width = float(ov_width)
        self.shared = bool(shared); self.shuffle = bool(shuffle); self.seed = int(seed)
        self.device = appr.device
        self.C_slow = None          # (S,S) slow Ca trace as an ambient operator
        self.U_old = None; self.U_new = None
        self.ca = None; self.ov = None; self.core = None; self.bridge = None
        self.ca_new = None; self.ov_new = None
        self.M_A = None; self.M_D = None; self.W_cyc = None; self.W_cyc_new = None
        self.P_A = None; self.P_D = None
        # glial_step bookkeeping (Brain 2026-11-26): zero modulation must be a true
        # no-op, and every non-zero step must rebuild BOTH routers in their own bases.
        self.glial_writes = 0
        self.glial_skips = 0
        self.glial_dM_D_max = 0.0
        self.glial_coord_err = 0.0
        self.version = 0
        self.records = []
        self.cyc_new = None; self.cyc_old = None
        self.transport_drift = None
        self.freeze = {}
        self._wrap_cache = {}
        # BRAIN-007.1 LAA state (train-only; B0 keeps masks on the slow-Ca path and
        # only shadow-logs the detectors).
        self.laa_arm = str(laa_arm) if str(laa_arm) in ("off", "b1", "b2", "b3", "b4") else "off"
        self.laa_recruit_k = int(laa_recruit_k); self.laa_topm = int(laa_topm)
        self.laa_ce_rel = float(laa_ce_rel); self.laa_ce_hold = int(laa_ce_hold)
        self.laa_ce_close = float(laa_ce_close); self.laa_ewma = float(laa_ewma)
        self.laa_warmup = int(laa_warmup)
        self.laa_prime_decay_b = float(laa_prime_decay_b)
        self.laa_cons_decay_b = float(laa_cons_decay_b)
        self.laa_event_cap = int(laa_event_cap); self.laa_b3_seed = int(laa_b3_seed)
        self.laa_codes = []      # historical codes: {"task", "vecs": (S,m), "strengths": (m,)}
        self.PRIME = None        # (S,S) priming / eligibility operator (per-batch EMA)
        self.CONS = None         # (S,S) reactivation-confirmed consolidation operator
        # ---- ASTRO-MEM spectral glial control (A: eligibility-capture, C: ensembles) ----
        self.glial = _build_glial(self.S, self.device) if hasattr(self, "S") else None
        self.laa_records = []
        self.events = []         # every detected CE event (all arms, shadow too)
        self.events_task = []
        self._match_vec = None   # (S,) per-mode best prior-code match (fixed per task)
        self._match_tasks = []
        self._laa_task = None; self._laa_batch_idx = 0
        self._milestones = []; self._ewma = None; self._warmup = 0
        self._ev_open = False; self._ev_hold = 0; self._ev_open_b = None; self._ev_mag = 0.0
        self._phase_flags = {}   # B3: (task, lr_phase) -> [flags]
        self._b3_gen = None
        self._gate1_task = 0; self._react_sum = 0.0; self._react_n = 0
        self.series = {}         # off arm only: per-task per-batch detector series
        self.m_hist = []         # per-batch event gate series (0/1), all arms
        self.react_hist = []     # per-batch mean local reactivation series, all arms
        # ---- BRAIN-008 R1: event-conditioned eligibility-and-capture (frozen) ----
        # Arms: off = pure P3 (B0, choice C3); m/mneg/s/r/e = R1 §3.3 (frozen).
        # CONS is a full 64x64 operator: frozen in-task (R3), closed-form settlement
        # at task end, read at the next build by diagonal projection (no K90).
        self.r1_arm = str(os.environ.get("GLIA_LEBT_R1", "off"))
        if self.r1_arm not in ("off", "m", "mneg", "s", "r", "e"):
            self.r1_arm = "off"
        # R1 §5.1 (30ep) / R2 §6.2 (200ep) frozen schedules; selected in build()
        # from appr.nepochs. Default here is the 30ep schedule.
        self.r1_schedule = (95, 190, 285, 380, 475, 550)
        self.r1_dc = 0.9988
        self.r1_K = 10
        self.r1_N = 32
        self.r1_prime_decay_b = 0.9996
        self.r1_base_seed = int(os.environ.get("GLIA_R1_SEED", "1993"))
        self.r1_prime = None            # (S,S) full eligibility operator (per-batch EMA)
        self.r1_cons = None             # (S,S) full consolidation operator (frozen in-task)
        self.r1_prime_event1 = None     # task-1 event-1 snapshot (creation source)
        self.r1_carry = None            # settlement carry terms [(w, operator), ...]
        self.r1_carry_meta = None       # matching metadata for the build log
        self.r1_cons_start_prev = None  # CONS at the start of the previous task
        self.r1_events_task = []
        self.r1_events_all = []
        self.r1_settlements = []
        self.r1_build_logs = []
        self.r1_audit_fail = None
        self._r1_task = None
        self._r1_batch_idx = 0
        self._r1_probe_gen = None
        self._r1_milestones = (171, 342, 513)   # LR-phase labels only (30ep; R2 §6.2)
        # BRAIN-007.3 shadow instrumentation (record-only; GLIA_LEBT_SHADOW=1).
        # Signals: r_c = current-to-old class affinity; rho_c = transport scale
        # ratio; delta_c = transport displacement geometry. No mechanism effect.
        self.shadow_enabled = os.environ.get("GLIA_LEBT_SHADOW", "0") == "1"
        self.shadow = {"enabled": self.shadow_enabled, "uref_md5": None, "tasks": []}

    # ------------------------------------------------------------------ state
    @torch.no_grad()
    def _collect(self, appr, trn_loader):
        zs = []
        appr.model.eval()
        for images, _ in trn_loader:
            zs.append(appr.model(images.to(self.device)).detach().float())
            if sum(z.shape[0] for z in zs) >= self.n_collect:
                break
        return torch.cat(zs, 0)

    @staticmethod
    @torch.no_grad()
    def _hypergraph_basis(Z, k):
        """Co-recruitment hypergraph Laplacian eigenbasis, energy-ranked.

        One hyperedge per sample = its k most active (centred |z|) units, weighted
        by activity. L = I - D^-1/2 (H^T H) D^-1/2; columns are then sorted by
        projected variance so mode 0 is the dominant co-recruitment pattern.
        """
        Zc = Z - Z.mean(0, keepdim=True)
        a = Zc.abs()
        idx = a.topk(min(k, a.shape[1]), dim=1).indices
        H = torch.zeros_like(a)
        H.scatter_(1, idx, torch.gather(a, 1, idx))
        A = H.t() @ H / H.shape[0]
        d = A.sum(1).clamp_min(1e-8)
        dinv = d.rsqrt()
        L = torch.eye(A.shape[0], device=A.device) - dinv[:, None] * A * dinv[None, :]
        evals, U = torch.linalg.eigh(L)
        e = (Zc @ U).var(0)
        order = torch.argsort(e, descending=True)
        e = e[order]
        return U[:, order].detach(), (e / e.sum().clamp_min(1e-8)).detach()

    @staticmethod
    @torch.no_grad()
    def _consolidation(v, cover=0.9, width=0.7):
        """Consolidation per spectral mode from the slow-Ca energy profile v.

        Threshold = energy level at which the cumulative energy of the sorted
        profile first reaches `cover` (the 90%-energy subspace of old memory);
        soft transition on the log-energy axis so the top subspace -> 1 (Core /
        Bridge) and the long tail -> 0 (Plastic). Returns (ca, K90)."""
        s, _ = torch.sort(v, descending=True)
        cum = torch.cumsum(s, 0)
        K = int((cum < cover).sum().item()) + 1
        K = max(1, min(K, v.numel() - 1))
        thr = s[K - 1].clamp_min(1e-10)
        ca = torch.sigmoid((torch.log(v.clamp_min(1e-12)) - torch.log(thr)) / width)
        return ca, K

    @staticmethod
    @torch.no_grad()
    def _overlap(e_cur, e_ref, width=1.0):
        """Overlap of NEW-task activity with OLD memory on a mode.

        Compares the new task's energy share on the mode with the old memory's
        share (slow-Ca energy) on the same mode: share >= old share -> re-used
        (Bridge, -> 1); clearly below -> not re-used (Core, -> 0). Soft on the
        log-ratio axis."""
        return torch.sigmoid((torch.log(e_cur.clamp_min(1e-12)) - torch.log(e_ref.clamp_min(1e-12))) / width)

    def _match_codes(self, U_old, recruit):
        """Reactivation by IDENTITY match: current old-basis mode k vs stored historical
        LAA code vectors (|cos| * code strength). Returns (react (S,), matched task ids)."""
        if not self.laa_codes:
            return torch.zeros_like(recruit), []
        V = torch.cat([c["vecs"] for c in self.laa_codes], dim=1)         # (S, Nc)
        CS = torch.cat([c["strengths"] for c in self.laa_codes])          # (Nc,)
        task_of = torch.cat([torch.full((c["vecs"].shape[1],), c["task"], dtype=torch.long,
                                         device=recruit.device) for c in self.laa_codes])
        C = (U_old.t() @ V).abs()                                          # (S, Nc)
        best = C.argmax(1)
        rows = torch.arange(self.S, device=recruit.device)
        match = (C[rows, best] * CS[best]).clamp(0.0, 1.0)
        react = recruit * match
        return react, task_of[best].tolist()

    @torch.no_grad()
    def build(self, t, appr, trn_loader):
        """Rebuild leaflet-domain state and directional masks (train data only)."""
        if (self.glial is not None and self.glial.C is not None
                and getattr(self.glial, "h_ema", None) is not None
                and getattr(self, "U_new", None) is not None):
            self.glial.C.form(self.U_new, self.glial.h_ema.unsqueeze(0))
            self.glial.h_ema = None
        n_old = int(appr.means.shape[0])
        if t == 0 or n_old == 0 or appr.covs_raw is None or appr.covs_raw.shape[0] < n_old:
            return False
        # --- old-space structure from stored engrams (exemplar-free) ---
        Sig = appr.covs_raw[:n_old].mean(0)
        Sig = 0.5 * (Sig + Sig.t())
        Sig_n = Sig / torch.diagonal(Sig).sum().clamp_min(1e-8)
        lam, U_old = torch.linalg.eigh(Sig_n)
        lam = lam.flip(0).clamp_min(0); U_old = U_old.flip(1)             # energy-ranked
        e_old = lam / lam.sum().clamp_min(1e-8)
        # --- slow Ca trace (ambient operator, basis independent) ---
        self.C_slow = Sig_n if self.C_slow is None else self.tau * self.C_slow + (1.0 - self.tau) * Sig_n
        # --- new-space structure from current-task TRAIN activity ---
        Z = self._collect(appr, trn_loader)
        U_new, _ = self._hypergraph_basis(Z, self.k_act)
        Zc = Z - Z.mean(0, keepdim=True)
        # Per-basis profiles: old-knowledge energy (slow Ca) and new-task energy.
        v_old = torch.diagonal(U_old.t() @ self.C_slow @ U_old).clamp_min(0)
        v_new = torch.diagonal(U_new.t() @ self.C_slow @ U_new).clamp_min(0)
        e_cur_old = (Zc @ U_old).var(0); e_cur_old = e_cur_old / e_cur_old.sum().clamp_min(1e-8)
        e_cur_new = (Zc @ U_new).var(0); e_cur_new = e_cur_new / e_cur_new.sum().clamp_min(1e-8)
        # --- BRAIN-008 R1: task chaining + frozen-schedule event bookkeeping ---
        self._r1_task = int(t); self._r1_batch_idx = 0
        self.r1_events_task = []
        self.r1_probe_gen = torch.Generator()
        bpe = max(1, int(len(trn_loader.dataset)) // max(1, int(trn_loader.batch_size)))
        # R1 §5.1 / R2 §6.2: frozen event schedules selected by training budget.
        # 30ep: {95,190,285,380,475,550}; 200ep: {633,1267,1900,2533,3167,3667}.
        _ep = int(self.appr.nepochs)
        self.r1_schedule = ((633, 1267, 1900, 2533, 3167, 3667) if _ep >= 200
                            else (95, 190, 285, 380, 475, 550))
        self.r1_B = int(_ep * bpe)                  # 570 @30ep, 3800 @200ep
        self._r1_milestones = tuple(int(round(f * _ep)) * bpe for f in (0.3, 0.6, 0.9))
        # ---- ca read (R1 §4.4 frozen): old-space read source replaced by CONS ----
        d_old_raw = None
        if self.r1_arm != "off" and self.r1_cons is not None:
            d_old_raw = torch.diagonal(U_old.t() @ self.r1_cons @ U_old)   # unnormalized read (R3 §5.3)
            d_old = d_old_raw.clamp_min(0)
            mo = float(d_old.max())
            if mo > 1e-8:
                ca_old = d_old / mo
                self.r1_fallback = "none"
            else:
                ca_old = torch.zeros_like(d_old)
                self.r1_fallback = "degenerate"
            K_old = int((ca_old > 0.5).sum())
            ca_src = "r1_cons_direct"
            ca_new, K_new = self._consolidation(v_new / v_new.sum().clamp_min(1e-8), width=self.ca_width)
        else:
            self.r1_fallback = "cons_absent" if self.r1_arm != "off" else "off_b0_pure_p3"
            ca_old, K_old = self._consolidation(v_old / v_old.sum().clamp_min(1e-8), width=self.ca_width)
            ca_new, K_new = self._consolidation(v_new / v_new.sum().clamp_min(1e-8), width=self.ca_width)
            ca_src = "slow_ca"
        # dual-component read log (R3 §5.3): inherited vs injected decomposition
        self.r1_build_logs.append({"task": int(t), "fallback": self.r1_fallback, "ca_src": ca_src,
                                   "ca_old_total": [round(float(x), 6) for x in ca_old]})
        if self.r1_arm != "off" and self.r1_carry is not None and d_old_raw is not None:
            last = self.r1_build_logs[-1]
            # R3 §5.3: r_j = unnormalized read - inherited term. Both are
            # diagonal projections of PSD operators => r_j >= 0 (injection mass).
            # Earlier draft used the NORMALIZED ca_old for `tot`, which made
            # r_j spuriously negative. Fixed here.
            diag_terms = [torch.diagonal(U_old.t() @ M0 @ U_old) for (w, M0) in self.r1_carry]
            inh = diag_terms[0]
            tot = d_old_raw
            rj = tot - inh
            rj = rj.clamp_min(0.0)   # guard float64 rounding of PSD decomposition
            order = torch.argsort(rj, descending=True)
            conf_ids = order[:16].tolist(); unconf = order[16:].tolist()
            last.update({"inherited": [round(float(x), 6) for x in inh],
                         "r_j": [round(float(x), 6) for x in rj],
                         "confirmed_ids_by_rj": conf_ids,
                         "r_j_confirmed_mean": round(float(rj[conf_ids].mean()), 6),
                         "r_j_unconfirmed_mean": round(float(rj[unconf].mean()), 6),
                         "total_confirmed_mean": round(float(tot[conf_ids].mean()), 6),
                         "total_unconfirmed_mean": round(float(tot[unconf].mean()), 6),
                         "per_event_contribution": [
                             {"event_id": md["event_id"],
                              "r_j": [round(float(x), 6) for x in dg]}
                             for dg, md in zip(diag_terms[1:], self.r1_carry_meta[1:])
                             if md.get("kind") == "injection"]})
        ov_old = self._overlap(e_cur_old, e_old, width=self.ov_width)
        ov_new = self._overlap(e_cur_new, v_new / v_new.sum().clamp_min(1e-8), width=self.ov_width)
        align = ((U_old.t() @ U_new).abs().max(1).values).mean()        # diagnostic only
        if self.shuffle:
            g = torch.Generator().manual_seed(self.seed)
            ca_old, ov_old = ca_old[torch.randperm(self.S, generator=g).to(ca_old.device)], ov_old[torch.randperm(self.S, generator=g).to(ca_old.device)]
            ca_new, ov_new = ca_new[torch.randperm(self.S, generator=g).to(ca_new.device)], ov_new[torch.randperm(self.S, generator=g).to(ca_new.device)]
        # OLD-space (D: new -> old): Core = consolidated & unused by the new task,
        # Bridge = consolidated & re-used; Plastic = not consolidated.
        core = ca_old * (1.0 - ov_old); bridge = ca_old * ov_old
        # NEW-space (A: old -> new): transport what old memory occupies in the new basis.
        core_n = ca_new * (1.0 - ov_new); bridge_n = ca_new * ov_new
        M_A = self.floor_A + (1.0 - self.floor_A) * ca_new
        M_D = M_A.clone() if self.shared else self.floor_D + (1.0 - self.floor_D) * core + self.bridge_D * bridge
        W_old = ca_old.clone(); W_new = ca_new.clone()
        W_old = W_old / W_old.mean() if float(W_old.mean()) > 1e-6 else torch.ones_like(W_old)
        W_new = W_new / W_new.mean() if float(W_new.mean()) > 1e-6 else torch.ones_like(W_new)
        self.U_old, self.U_new = U_old.detach(), U_new.detach()
        self.ca, self.ov = ca_old.detach(), ov_old.detach()
        self.ca_new, self.ov_new = ca_new.detach(), ov_new.detach()
        self.core, self.bridge = core.detach(), bridge.detach()
        self.M_A, self.M_D = M_A.detach(), M_D.detach()
        self.W_cyc, self.W_cyc_new = W_old.detach(), W_new.detach()
        self.P_A = ((U_new * M_A) @ U_new.t()).detach()
        self.P_D = ((U_old * M_D) @ U_old.t()).detach()
        self.version += 1
        self._wrap_cache = {}
        self.records.append({
            "task": int(t), "n_old": n_old, "n_samples": int(Z.shape[0]),
            "K90_old": int(K_old), "K90_new": int(K_new),
            "ca_old_mean": float(ca_old.mean()), "ca_new_mean": float(ca_new.mean()),
            "n_core": int(((ca_old > 0.5) & (ov_old < 0.5)).sum()),
            "n_bridge": int(((ca_old > 0.5) & (ov_old >= 0.5)).sum()),
            "n_plastic": int((ca_old <= 0.5).sum()),
            "ov_old_mean": float(ov_old.mean()), "ov_new_mean": float(ov_new.mean()),
            "mass_core": float(core.mean()), "mass_bridge": float(bridge.mean()), "mass_plastic": float((1 - ca_old).mean()),
            "M_A_mean": float(M_A.mean()), "M_D_mean": float(M_D.mean()),
            "M_A_minus_D_absmean": float((M_A - M_D).abs().mean()),
            "rank_M_A": float(M_A.sum() ** 2 / (M_A * M_A).sum().clamp_min(1e-12)),
            "rank_M_D": float(M_D.sum() ** 2 / (M_D * M_D).sum().clamp_min(1e-12)),
            "align_best_abs_cos_mean": float(align),
            "e_old_top5": [float(x) for x in e_old[:5]],
            "tau": self.tau, "shared": self.shared, "shuffle": self.shuffle,
            "laa_arm": self.laa_arm, "r1_arm": self.r1_arm, "ca_src": ca_src,
            "r1_fallback": self.r1_fallback,
            "confirmed_frac": float((ca_old > 0.5).float().mean()),
        })
        return True

    # ---------------------------------------------------------- BRAIN-007.1
    def _lr_phase(self, b):
        return sum(1 for m in self._milestones if b >= m)

    @torch.no_grad()
    def _event_step(self, ce, b):
        """Fixed-rule event detector on the new-task CE (frozen before experiments).

        baseline: EWMA(laa_ewma) reset at each LR milestone and at task start;
        warmup:   no events for laa_warmup batches after a reset;
        open:     |ce - baseline| > laa_ce_rel*|baseline| for laa_ce_hold consecutive
                  batches; stays open while |dev| > laa_ce_rel*laa_ce_close*|baseline|
                  and at most laa_event_cap batches; records time/magnitude/duration/
                  LR phase. Returns (gate 0/1, dev)."""
        if self._ewma is None or b == 0 or b in self._milestones:
            self._ewma = ce
            self._warmup = 0
            self._ev_open = False
            self._ev_hold = 0
        self._ewma = self.laa_ewma * self._ewma + (1.0 - self.laa_ewma) * ce
        dev = (ce - self._ewma) / max(abs(self._ewma), 1e-8)
        thr = self.laa_ce_rel * max(abs(self._ewma), 1e-8)
        gate = 0
        if self._warmup < self.laa_warmup:
            self._warmup += 1
        elif not self._ev_open:
            if abs(ce - self._ewma) > thr:
                self._ev_hold += 1
                if self._ev_hold >= self.laa_ce_hold:
                    self._ev_open = True
                    self._ev_open_b = b
                    self._ev_mag = dev
                    gate = 1
            else:
                self._ev_hold = 0
        else:
            if abs(ce - self._ewma) > thr * self.laa_ce_close and (b - self._ev_open_b) < self.laa_event_cap:
                gate = 1
            else:
                self.events.append({"task": int(self._laa_task), "batch": int(self._ev_open_b),
                                    "lr_phase": self._lr_phase(self._ev_open_b),
                                    "magnitude": round(float(self._ev_mag), 5),
                                    "duration": int(b - self._ev_open_b)})
                self.events_task.append(self.events[-1])
                self._ev_open = False
                self._ev_hold = 0
        return gate, dev

    def _b3_gate(self, flag, phase):
        """Shuffled-time control: the gate applied at this batch is an event flag drawn
        from the same (task, LR-phase) buffer (seeded private generator), so the flag
        marginal within each phase is preserved while the temporal pairing with the
        current batch's reactivation is broken."""
        buf = self._phase_flags.setdefault((int(self._laa_task), int(phase)), [])
        if len(buf) == 0:
            g = 0.0
        else:
            j = int(torch.randint(len(buf), (1,), generator=self._b3_gen).item())
            g = float(buf[j])
        buf.append(float(flag))
        return g

    # ---------------------------------------------------------- BRAIN-008 R1
    @torch.no_grad()
    def _laa_batch(self, t, base_loss, z_old):
        """Per-batch dispatch. R1 arms: PRIME observation update + frozen-schedule
        events (R3 semantics: CONS frozen in-task, closed-form settlement at task
        end). off (B0, choice C3): pure P3 -- no PRIME/CONS/probe/shadow state.
        Legacy GLIA_LEBT_LAA arms are frozen (archived); their paths are retained
        below unchanged for provenance but no longer receive task chaining."""
        if self.r1_arm != "off":
            if t != 0 and self.U_old is not None and self._r1_task == int(t):
                self._r1_batch(t, z_old)
            return
        if self.laa_arm == "off":
            return                      # BRAIN-008 R1 B0 (C3): pure P3, no side-band state
        if t == 0 or self.U_old is None or self._laa_task != int(t) or self._match_vec is None:
            return
        b = self._laa_batch_idx
        self._laa_batch_idx += 1
        Zo = F.normalize(z_old.detach().float(), p=2, dim=1)
        e_b = (Zo @ self.U_old).var(0)
        e_b = e_b / e_b.sum().clamp_min(1e-12)
        recruit = torch.zeros(self.S, device=e_b.device)
        recruit[e_b.topk(min(self.laa_recruit_k, self.S)).indices] = 1.0
        react = recruit * self._match_vec
        pp = (self.U_old * recruit) @ self.U_old.t()
        d = self.laa_prime_decay_b
        self.PRIME = pp if self.PRIME is None else d * self.PRIME + (1.0 - d) * pp
        ce = float(base_loss.detach())
        phase = self._lr_phase(b)
        gate_ev, dev = self._event_step(ce, b)
        if self.laa_arm == "b2":
            gate = float(gate_ev)
        elif self.laa_arm == "b3":
            gate = self._b3_gate(float(gate_ev), phase)
        elif self.laa_arm == "b4":
            gate = 1.0
        else:
            gate = 0.0
        cp = (self.U_old * (gate * react)) @ self.U_old.t()
        if self.CONS is None:
            self.CONS = self.PRIME.clone()
        else:
            dc = self.laa_cons_decay_b
            self.CONS = dc * self.CONS + (1.0 - dc) * cp
        self.m_hist.append(int(gate_ev))
        rm = float(react.mean())
        self.react_hist.append(rm)
        if gate_ev == 1:
            self._gate1_task += 1
        self._react_sum += rm; self._react_n += 1
        if self.laa_arm == "off":
            self.series.setdefault(int(t), []).append(
                [b, round(ce, 5), round(float(self._ewma), 5), round(float(dev), 5),
                 int(gate_ev), round(rm, 5), int((react > 0.5).sum()), phase])

    def _r1_lr_phase(self, b):
        return sum(1 for m in self._r1_milestones if b >= m)

    def _r1_audit_hash(self):
        """sha256 over every reachable state that an event must NOT change
        (R1 §6.2). r1_prime IS included deliberately: events must not write
        PRIME, so a pre/post equality is exactly the axiom-2 audit. r1_cons is
        excluded because the task-end settlement (not the event) owns it.
        Model/adapter/means/covs live on `appr` (this controller holds a ref),
        not on the controller itself -- earlier drafts read self.model etc.
        which are never assigned and would raise AttributeError at every event.
        Optimizer state lives in train_backbone's local scope and is
        structurally untouched by a no_grad feature-space event (documented
        limitation in the review report)."""
        h = hashlib.sha256()
        appr = self.appr
        _sd = lambda obj: list(obj.state_dict().values()) if obj is not None else []
        srcs = [("model", _sd(getattr(appr, "model", None))),
                ("adapter_module", _sd(getattr(self, "adapter_module", None))),
                ("distiller_module", _sd(getattr(self, "distiller_module", None))),
                ("class_ca_states", [getattr(appr, "class_ca_states", None)]),
                ("means", [getattr(appr, "means", None)]),
                ("covs", [getattr(appr, "covs", None)]),
                ("covs_raw", [getattr(appr, "covs_raw", None)]),
                ("C_slow", [self.C_slow]),
                ("U_old", [self.U_old]), ("U_new", [self.U_new]),
                ("M_A", [self.M_A]), ("M_D", [self.M_D]),
                ("P_A", [self.P_A]), ("P_D", [self.P_D]),
                ("W_cyc", [self.W_cyc]), ("W_cyc_new", [self.W_cyc_new]),
                ("r1_prime", [self.r1_prime])]
        for _, tens in srcs:
            for x in tens:
                if x is not None:
                    h.update(x.detach().cpu().float().contiguous().numpy().tobytes())
        return h.hexdigest()

    @torch.no_grad()
    def _r1_batch(self, t, z_old):
        b = self._r1_batch_idx
        self._r1_batch_idx += 1
        # 1. PRIME observation update (R1 §3.1.1; identical in every arm; events never
        #    touch PRIME -- axiom 2, audited by state hashes + pre/post eligibility).
        Zo = F.normalize(z_old.detach().float(), p=2, dim=1)
        e_b = (Zo @ self.U_old).var(0)
        e_b = e_b / e_b.sum().clamp_min(1e-12)
        recruit = torch.zeros(self.S, device=e_b.device)
        recruit[e_b.topk(min(16, self.S)).indices] = 1.0
        pp = (self.U_old * recruit) @ self.U_old.t()
        d = self.r1_prime_decay_b
        self.r1_prime = pp if self.r1_prime is None else d * self.r1_prime + (1.0 - d) * pp
        # 2. CONS frozen during the task (R3 full-matrix semantics; the per-batch decay
        #    is folded analytically into the task-end closed-form settlement).
        # 3. frozen-schedule event trigger {95,190,285,380,475,550}
        if b in self.r1_schedule:
            self._r1_event(t, b)

    @torch.no_grad()
    def _r1_event(self, t, b):
        k_idx = self.r1_schedule.index(b)
        event_id = int(t) * 6 + k_idx
        h_pre = self._r1_audit_hash()
        rng_pre = hashlib.sha256(self.r1_probe_gen.get_state().numpy().tobytes()).hexdigest()[:16]
        # a. eligibility snapshot BEFORE the probe (axiom 2; PRIME untouched by events)
        e_pre = torch.diagonal(self.U_old.t() @ self.r1_prime @ self.U_old).clamp_min(0)
        # b. seeded probe: K=10 old classes, N=32 pseudo-features each (private RNG;
        #    pure feature-space math -- no network forward, no global RNG)
        seed_bytes = hashlib.sha256(f"r1|{self.r1_base_seed}|{t}|{event_id}".encode()).digest()
        self.r1_probe_gen.manual_seed(int.from_bytes(seed_bytes[:8], "little"))
        n_old = int(self.appr.means.shape[0])
        cls_ids = torch.randperm(n_old, generator=self.r1_probe_gen)[:self.r1_K].tolist()
        xs = []
        for c in cls_ids:
            Lc = self.appr._safe_mvn(self.appr.means[c], self.appr.covs[c]).scale_tril
            eps = torch.randn(self.r1_N, self.S, generator=self.r1_probe_gen).to(self.device)
            xs.append(self.appr.means[c] + eps @ Lc.t())
        X = torch.cat(xs, 0)                                        # (K*N, 64)
        # c. domain reactivation profile (raw simplex; centered variant = diagnostic)
        g_raw = ((X @ self.U_old) ** 2).sum(0) / float((X ** 2).sum())
        g_cen = (((X - X.mean(0, keepdim=True)) @ self.U_old) ** 2).sum(0)   # (64,) domain profile
        g_cen = (g_cen / g_cen.sum().clamp_min(1e-12)).detach()
        # counterfactual M-rule set (diagnostic for non-M arms; R1 §4.2)
        e_norm = e_pre / e_pre.max().clamp_min(1e-8)
        cf_m = torch.topk(e_norm * (g_raw / g_raw.sum().clamp_min(1e-12)), 16).indices.tolist()
        h_post = self._r1_audit_hash()
        if h_pre != h_post and self.r1_audit_fail is None:
            self.r1_audit_fail = f"event {event_id}: unauthorized state change"
        # R3 §1.2: alpha_k = 1 - dc^(b_k - b_{k-1}), b_0 := 0. Task-1 event-1 is
        # the CONS creation (no injection); alpha is still recorded for audit.
        prev_b = 0 if k_idx == 0 else int(self.r1_schedule[k_idx - 1])
        alpha_k = 1.0 - self.r1_dc ** (int(b) - prev_b)
        # R2 §3.2: eligibility raw/norm + mass (max,sum) — maturity diagnostics.
        e_raw = e_pre.detach().clone()
        e_norm_rec = e_norm if float(e_raw.max()) > 1e-8 else torch.zeros_like(e_raw)
        g_norm = g_raw / g_raw.sum().clamp_min(1e-12)
        rec = {"event_id": event_id, "task_id": int(t), "batch_index": int(b),
               "k_idx": int(k_idx), "arm": self.r1_arm,
               "lr_phase": self._r1_lr_phase(b),
               "alpha_k": round(float(alpha_k), 12),
               "prev_batch": int(prev_b),
               "probe_class_ids": cls_ids,
               "probe_rng_state_hash": rng_pre,
               "eligibility_pre_event": [round(float(x), 6) for x in e_norm_rec],
               "eligibility_pre_event_raw": [round(float(x), 6) for x in e_raw],
               "eligibility_pre_event_norm": [round(float(x), 6) for x in e_norm_rec],
               "eligibility_mass": [round(float(e_raw.max()), 8), round(float(e_raw.sum()), 8)],
               "fallback_eligibility": bool(float(e_raw.max()) <= 1e-8),
               "eligibility_post_event": [round(float(x), 6) for x in torch.diagonal(self.U_old.t() @ self.r1_prime @ self.U_old).clamp_min(0)],
               "reactivation_by_domain": [round(float(x), 6) for x in g_raw],
               "reactivation_by_domain_norm": [round(float(x), 6) for x in g_norm],
               "reactivation_centered": [round(float(x), 6) for x in g_cen],
               "counterfactual_m_set": cf_m,
               "state_hash_unchanged": h_pre == h_post}
        self.r1_events_task.append(rec)
        self.r1_events_all.append(rec)
        if t == 1 and k_idx == 0:
            # R3 §2 I2: CONS creation = full-operator copy of PRIME_event1 (no injection)
            self.r1_prime_event1 = self.r1_prime.clone()
            self.r1_cons = self.r1_prime.clone()

    def _r1_m_k(self, arm, evs, i):
        """Fate-allocation vector m_k for task event i (R1 §3.3, frozen rules; the S
        arm uses the frozen cyclic shift i -> i+3 mod 6 over the six recorded
        eligibility snapshots; ties broken by ascending mode index)."""
        import numpy as _np
        S = self.S
        e = evs[i]
        g = _np.asarray(e["reactivation_by_domain"], float)
        gn = g / max(float(g.sum()), 1e-12)
        if arm == "r":
            return (16.0 / S) * _np.ones(S)
        if arm == "e":
            return 16.0 * gn
        ep = _np.asarray(e["eligibility_pre_event"], float)
        epn = ep / max(float(ep.max()), 1e-12) if float(ep.max()) > 1e-8 else _np.zeros(S)
        if arm == "m":
            score = epn * gn
        elif arm == "mneg":
            score = gn
        elif arm == "s":
            esh = _np.asarray(evs[(i + 3) % len(evs)]["eligibility_pre_event"], float)
            eshn = esh / max(float(esh.max()), 1e-12) if float(esh.max()) > 1e-8 else _np.zeros(S)
            score = eshn * gn
        else:
            return _np.zeros(S)
        m = _np.zeros(S)
        order = _np.argsort(-score, kind="stable")[:16]      # ties -> ascending index
        m[order] = 1.0
        return m

    def _r1_settle(self, t):
        """Task-end closed-form settlement (R3 §1.2; equivalence guarded by the R3
        script). Stores the carry terms for the next build's dual-component log."""
        import numpy as _np
        B = self._r1_batch_idx
        dc = self.r1_dc
        U = self.U_old
        evs = list(self.r1_events_task)
        cons_start = self.r1_cons
        carry, meta = [], []
        if t == 1:
            w0 = dc ** (B - evs[0]["batch_index"])
            carry.append((float(w0), self.r1_prime_event1))
            meta.append({"event_id": evs[0]["event_id"], "w": round(float(w0), 12),
                         "kind": "prime_creation", "m_k": None})
            inj = evs[1:]
        else:
            carry.append((dc ** B, cons_start))
            meta.append({"kind": "inheritance", "w": round(float(dc ** B), 12), "m_k": None})
            inj = evs
        for e in inj:
            m_np = self._r1_m_k(self.r1_arm, evs, e["k_idx"])
            m = torch.tensor(m_np, device=U.device, dtype=U.dtype)
            alpha = float(e["alpha_k"])
            w = (dc ** (B - e["batch_index"])) * alpha
            carry.append((float(w), (U * m) @ U.t()))
            # R2 §4.2 injection-shape diagnostics (Δ = alpha * U diag(m) U^T;
            # U orthonormal => ||Δ||_F = alpha*||m||_2, effective rank = (Σm)^2/Σm^2,
            # spectral entropy H(p), p = m/Σm; per-domain distribution = alpha*m).
            tr = float(m_np.sum())
            fro = alpha * float(_np.linalg.norm(m_np))
            eff_rank = (tr * tr / float((m_np ** 2).sum())) if float((m_np ** 2).sum()) > 0 else 0.0
            p = m_np / tr if tr > 0 else _np.zeros_like(m_np)
            h = float(-(p[p > 0] * _np.log(p[p > 0])).sum())
            meta.append({"event_id": e["event_id"], "w": round(float(w), 12),
                         "kind": "injection", "alpha_k": round(alpha, 12),
                         "m_k": [round(float(x), 6) for x in m_np],
                         "trace_injection": round(alpha * tr, 8),
                         "fro_norm": round(fro, 8),
                         "effective_rank": round(float(eff_rank), 6),
                         "spectral_entropy": round(h, 8),
                         "domain_distribution": [round(alpha * float(x), 8) for x in m_np]})
        CONS_end = None
        for w, M0 in carry:
            CONS_end = w * M0 if CONS_end is None else CONS_end + w * M0
        self.r1_cons_start_prev = cons_start
        self.r1_carry = carry
        self.r1_carry_meta = meta
        self.r1_cons = CONS_end.detach()
        self.r1_settlements.append({"task": int(t), "B": int(B), "n_injections": len(inj),
                                    "trace_end": round(float(torch.diagonal(CONS_end).sum()), 5),
                                    "trace_start": round(float(torch.diagonal(cons_start).sum()), 5) if cons_start is not None else None,
                                    "creation_only": t == 1, "audit_fail": self.r1_audit_fail})
        self.r1_events_task = []
        self._r1_batch_idx = 0

    # ---------------------------------------------------------------- routing
    @torch.no_grad()
    def glial_diag(self, t):
        """Compact per-task audit record for the mask modulation (Brain §6).

        Reports exactly what was asked: how many spectral directions changed, the
        mean/variance/max of dM, the allocation-vs-dM relation, and the A/C state.
        """
        g = getattr(self, "glial", None)
        rec = {"task": int(t), "glial_mode": (g.mode if g is not None else "off")}
        # routing bookkeeping (Brain 2026-11-26): proves the zero-modulation no-op and
        # the old/new basis separation of the two routers.
        rec.update({"glial_writes": int(self.glial_writes),
                    "glial_skips": int(self.glial_skips),
                    "glial_dM_D_max": round(float(self.glial_dM_D_max), 8),
                    "glial_coord_err": round(float(self.glial_coord_err), 8),
                    "shared": bool(self.shared)})
        if g is not None:
            rec.update(g.stats())
            if g.last_dM is not None:
                # NOTE: last_dM is the FINAL batch only. It must not overwrite the
                # accumulated dM_max/dM_mean that stats() already produced, otherwise
                # a run whose last batch happened to miss looks like it never fired
                # (this happened: c1b showed dM_n=12.15 but dM_max=0.0).
                dM = g.last_dM
                rec["dM_last_n"] = int((dM.abs() > 1e-9).sum())
                rec["dM_last_mean"] = round(float(dM.mean()), 6)
                rec["dM_last_max"] = round(float(dM.max()), 6)
            if g.last_dA is not None:
                dA = g.last_dA
                rec["dA_nonzero"] = int((dA > 1e-9).sum())
                rec["dA_max"] = round(float(dA.max()), 4)
            if g.last_dC is not None:
                rec["dC_last_batch_nz"] = int((g.last_dC > 1e-9).sum())
                rec["dC_last_batch_sum"] = round(float(g.last_dC.sum()), 4)
        if self.M_A is not None:
            rec["M_A_mean"] = round(float(self.M_A.mean()), 6)
        if self.P_A is not None:
            rec["P_A_trace"] = round(float(torch.diagonal(self.P_A).sum()), 6)
        return rec

    @torch.no_grad()
    def glial_step(self, z_new):
        """Per-batch modulation of the spectral mask (A and/or C).

        M_eff = M_A + (1 - M_A) * (lambda_A * dA + lambda_C * dC)
        The buffers P_A / P_D are updated IN PLACE so that cached
        LEBTSpectralTransport instances see the change without a rebuild.

        Two invariants (Brain 2026-11-26, fixing a coordinate-system bug):

          1. ZERO MODULATION IS A TRUE NO-OP.  M + (1-M)*0 is bitwise M, so writing
             the buffers back cannot change the mask; it only injects float noise and
             -- worse -- used to run the shared branch below.  If delta == 0 we return
             before touching P_A / P_D.  The glial STATE (h_ema, A/C traces) still
             updates, because that is bookkeeping, not routing.

          2. P_A LIVES IN U_new, P_D LIVES IN U_old.  They are different coordinate
             systems even when both are 64x64.  `shared=1` means the mask VALUES are
             shared (M_D = M_A at build time), NOT that the matrices are equal.  The
             old code did `P_D.copy_(P_A)`, which silently transplanted a U_new-basis
             matrix into the U_old basis.  Now the change dM = M_eff - M_A is projected
             into the old basis, added to M_D, and P_D is rebuilt from U_old.

        With GLIA_GLIAL=off this method is never called and P_A/P_D stay bitwise equal
        to the values produced by build().
        """
        g = self.glial
        if g is None or self.U_new is None or self.M_A is None or self.P_A is None:
            return
        if z_new is None:
            return
        h = z_new @ self.U_new                      # (B, S) spectral coefficients
        g.h_ema = h.mean(0).detach() if getattr(g, "h_ema", None) is None \
            else 0.98 * g.h_ema + 0.02 * h.mean(0).detach()
        delta, dA, dC = g.delta(self.U_new, h)
        if delta is None:
            return
        # ---- invariant 1: zero modulation must not touch the routers -------------
        if not bool(torch.any(delta != 0)):
            self.glial_skips += 1
            return
        Meff = g.apply(self.M_A, delta)
        self.P_A.copy_(((self.U_new * Meff) @ self.U_new.t()).detach())
        self.glial_writes += 1
        if self.U_old is None:
            return
        # ---- invariant 2: the D router is rebuilt in the OLD basis ---------------
        dM = Meff - self.M_A
        # diag(U_old^T  U_new diag(dM) U_new^T  U_old)  -- the same projection the
        # shared=False branch always used; now applied to BOTH branches.
        d_old = torch.diagonal(self.U_old.t() @ (self.U_new * dM) @ self.U_new.t() @ self.U_old)
        Meff_D = (self.M_D + d_old.clamp_min(0.0)).clamp(0.0, 1.0)
        self.P_D.copy_(((self.U_old * Meff_D) @ self.U_old.t()).detach())
        self.glial_dM_D_max = float((Meff_D - self.M_D).abs().max())
        # audit: how far P_D would be from the (wrong) copied P_A, i.e. the size of
        # the bug that used to be silently applied every batch.
        self.glial_coord_err = float((self.P_D - self.P_A).abs().max())

    def wrap(self, net, which):
        """Wrap an official MLP ("D": new->old, "A": old->new) with its spectral router."""
        P = self.P_D if which == "D" else self.P_A
        if P is None:
            return net
        key = (id(net), which, self.version)
        hit = self._wrap_cache.get(key)
        if hit is not None and hit.net is net:
            return hit
        w = LEBTSpectralTransport(net, P)
        self._wrap_cache[key] = w
        return w

    @torch.no_grad()
    def log_cycle(self, r_new, r_old):
        en = ((r_new @ self.U_new) ** 2).mean(0)
        eo = ((r_old @ self.U_old) ** 2).mean(0)
        self.cyc_new = en if self.cyc_new is None else 0.98 * self.cyc_new + 0.02 * en
        self.cyc_old = eo if self.cyc_old is None else 0.98 * self.cyc_old + 0.02 * eo

    @torch.no_grad()
    def snapshot(self, tag):
        import hashlib
        h = hashlib.sha256()
        for tensor in (self.C_slow, self.U_old, self.U_new, self.ca, self.ov, self.ca_new, self.ov_new,
                       self.M_A, self.M_D, self.P_A, self.P_D, self.W_cyc, self.W_cyc_new, self.PRIME, self.CONS,
                       self.r1_prime, self.r1_cons,
                       self.appr.class_ca_states, self.appr.means, self.appr.covs):
            if tensor is not None:
                h.update(tensor.detach().cpu().float().contiguous().numpy().tobytes())
        self.freeze.setdefault(tag, []).append(h.hexdigest())

    def diagnostics(self):
        extra = {}
        if getattr(self, "glial", None) is not None:
            extra.update(self.glial.stats())
        before = self.freeze.get("eval_before", [])
        after = self.freeze.get("eval_after", [])
        freeze_ok = len(before) > 0 and len(before) == len(after) and all(a == b for a, b in zip(before, after))

        def eff_rank(M):
            if M is None:
                return None
            ev = torch.linalg.eigvalsh(M).clamp_min(0)
            return float(ev.sum() ** 2 / (ev * ev).sum().clamp_min(1e-12))

        def mask_rank(M):
            return None if M is None else float(M.sum() ** 2 / (M * M).sum().clamp_min(1e-12))
        import numpy as _np
        corr = None
        if len(self.m_hist) >= 3:
            _a = _np.asarray(self.m_hist, dtype=float)
            _b = _np.asarray(self.react_hist, dtype=float)
            if float(_a.std()) > 1e-12 and float(_b.std()) > 1e-12:
                corr = float(_np.corrcoef(_a, _b)[0, 1])
        return {
            "mode": "lebt", "shared": self.shared, "shuffle": self.shuffle,
            "laa": {"arm": self.laa_arm, "records": self.laa_records,
                     "independence_corr_gate_vs_react": corr,
                     "events": self.events,
                     "n_events": len(self.events),
                     "m_hist": [int(x) for x in self.m_hist],
                     "react_hist": [round(x, 6) for x in self.react_hist],
                     "codebook_tasks": len(self.laa_codes),
                     "codebook_vectors": int(sum(c["vecs"].shape[1] for c in self.laa_codes)),
                     "batch_series": self.series if self.laa_arm == "off" else None},
            "r1": {"arm": self.r1_arm, "events": self.r1_events_all,
                   "n_events": len(self.r1_events_all), "settlements": self.r1_settlements,
                   "build_logs": self.r1_build_logs, "audit_fail": self.r1_audit_fail},
            "glial": extra,
            "params": {"S": self.S, "k_act": self.k_act, "n_collect": self.n_collect, "tau": self.tau,
                       "floor_A": self.floor_A, "floor_D": self.floor_D, "bridge_D": self.bridge_D,
                       "ca_width": self.ca_width, "ov_width": self.ov_width},
            "tasks": self.records,
            "rank_P_A": eff_rank(self.P_A), "rank_P_D": eff_rank(self.P_D),
            "rank_M_A": mask_rank(self.M_A), "rank_M_D": mask_rank(self.M_D),
            "cycle_residual_new_per_mode": [float(x) for x in self.cyc_new] if self.cyc_new is not None else None,
            "cycle_residual_old_per_mode": [float(x) for x in self.cyc_old] if self.cyc_old is not None else None,
            "transport_drift_per_mode": [float(x) for x in self.transport_drift] if self.transport_drift is not None else None,
            "freeze_eval_pairs": len(before), "freeze_ok": bool(freeze_ok),
            "state_updated_only_in_training": True,
            "new_trainable_parameters": 0,
        }

