"""FSCCL-61 frozen H6_eff configuration and precedence.

Priority (task book 1.4):
  1. frozen H6_eff base
  2. candidate mechanism parameters (only GLIA_FSCCL61_* keys)
  3. generic defaults

The mechanism cannot overwrite H6's LEBT/APG keys.  It may only add
FSCCL-61-scoped parameters, which the mechanism policy reads itself.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, Mapping

# The exact H6_eff base.  Values are strings because they are written to the
# process environment before the H6 Appr constructors read them.
FROZEN_H6_EFF: Dict[str, str] = {
    "GLIA_VAR": "lebt",
    "GLIA_GLIAL": "off",
    "GLIA_LEBT_SHARED": "0",
    "GLIA_LAMBDA_BI": "2.95",
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0",
    "GLIA_LEBT_K": "8",
    "GLIA_LEBT_N": "512",
    "GLIA_LEBT_TAU": "0.5",
    "GLIA_LEBT_FLOOR_A": "0.15",
    "GLIA_LEBT_FLOOR_D": "0.15",
    "GLIA_LEBT_BRIDGE_D": "0.55",
    "GLIA_LEBT_CA_WIDTH": "0.7",
    "GLIA_LEBT_OV_WIDTH": "1.0",
    "GLIA_LEBT_SHUFFLE": "0",
    "GLIA_LEBT_SEED": "1993",
    "GLIA_LEBT_LAA": "off",
    "GLIA_TCTC_GEOM": "0.0",
    "GLIA_APG_START_TASK": "6",
    "GLIA_APG_BLEND": "0.10",
    "GLIA_APG_OLD_PROJ": "0.5",
    "GLIA_APG_OLD_MIX": "0.75",
    "GLIA_APG_OLD_K": "16",
    "GLIA_APG_TOPK": "0",
    "GLIA_APG_FREE_GAIN": "0.5",
    "GLIA_APG_REFRESH": "10",
    "GLIA_EVAL_PRIMARY": "official",
}


def parse_mechanism_config(raw: str | None = None) -> Dict[str, str]:
    text = raw if raw is not None else os.environ.get("GLIA_FSCCL61_MECHANISM_JSON", "")
    if not text.strip():
        return {}
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError("GLIA_FSCCL61_MECHANISM_JSON must be a JSON object")
    out: Dict[str, str] = {}
    for k, v in obj.items():
        key = str(k)
        if not key.startswith("GLIA_FSCCL61_"):
            raise ValueError(
                f"mechanism config may only use GLIA_FSCCL61_* keys, got {key!r}")
        out[key] = str(v)
    return out


def effective_config(mechanism: Mapping[str, str] | None = None) -> Dict[str, str]:
    cfg = dict(FROZEN_H6_EFF)
    cfg.update(dict(mechanism or {}))
    return cfg


def config_hash(cfg: Mapping[str, str]) -> str:
    payload = json.dumps(dict(cfg), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def apply_policy61() -> Dict[str, str]:
    """Apply frozen base + mechanism params, then record the effective config.

    This is called from ``bicyc_lebt_apg.Appr.__init__`` when
    ``GLIA_FSCCL61_ARM`` is set.  It must not call the legacy
    ``apply_policy()``, which would overwrite the frozen base.
    """
    mechanism = parse_mechanism_config()
    cfg = effective_config(mechanism)
    for k, v in cfg.items():
        os.environ[k] = str(v)
    h = config_hash(cfg)
    os.environ["GLIA_FSCCL61_CONFIG_HASH"] = h
    os.environ["GLIA_FSCCL61_EFFECTIVE_CONFIG"] = json.dumps(cfg, sort_keys=True)

    run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
    if run_dir:
        os.makedirs(run_dir, exist_ok=True)
        _write(os.path.join(run_dir, "requested_config.json"), mechanism)
        _write(os.path.join(run_dir, "effective_config.json"), cfg)
        _write(os.path.join(run_dir, "config_hash.json"),
               {"config_hash": h, "effective_config": cfg})
    return cfg


def _write(path: str, payload) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# CYCLE-01 (Research Brain): protocol-/task-invariant native H6 operators.
#
# This registry is deliberately SEPARATE from FROZEN_H6_EFF above.  Adding it
# does not touch a single byte of the frozen base or of config_hash(); the
# recomputed FROZEN_H6_EFF hash stays 2d93f81d...b287.  The config objects live
# in approach.h6_invariant_ops, which imports torch, so they are built by a
# lazy factory to keep this module importable by lightweight tooling.
# ---------------------------------------------------------------------------

def candidate_h6_config(name: str):
    """Return the H6InvariantConfig for a CYCLE-01 candidate id.

    ``legacy`` (and the empty string) return ``None``: the caller's hooks are
    then inert and the training path is bit-identical to the pre-wiring tree.
    An unknown name raises rather than silently falling back to legacy.
    """
    key = str(name or "legacy").strip()
    if key in ("", "legacy"):
        return None
    from approach.h6_invariant_ops import H6InvariantConfig
    # REF_PROBE: a read-only telemetry probe for the H6-REF (frozen) arithmetic.
    # All switches default False -> the training/eval path is bit-identical to
    # legacy, but hooks.enabled=True so H6TelemetryMonitor records the four
    # physical diagnostics.  This is how Brain Gate 2's H6-REF baseline is
    # obtained without any archived checkpoint (none exist) and without touching
    # FROZEN_H6_EFF.  It is a diagnostic-only variant, never an acceptance arm.
    if key == "REF_PROBE":
        return H6InvariantConfig()
    base = dict(use_continuous_gate=True, use_drift_refresh=True)
    table = {
        # C001: remove hard-coded task indices + fixed refresh cadence.
        "C001": {},
        # C002: class-centred between-class scatter + PR-adaptive rank + soft mask.
        # CYCLE-02 anchors: sb_within_alpha=0.10, min_rank=2, max_rank=12.
        # CYCLE-03: structural candidates are screened WITHOUT C001's early smooth
        # gate (Brain Step 2) -- mature-onset only, so the causal effect measured is
        # the structural operator alone, not an early-onset/open-too-soon artifact.
        "C002": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="class_centered_sb", sb_within_alpha=0.10,
                     use_adaptive_rank=True, min_rank=2, max_rank=12,
                     use_soft_spectral_mask=True),
        # C003: class-centre gradient proxy (parallel to C002), not classifier EFM.
        # build() supplies centred stored class means as grad_z; no logits/Jacobian
        # enter this path, so C002 and C003 are the same between-class scatter here.
        # CYCLE-02 anchors: min_rank=2, max_rank=12.
        "C003": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad",
                     use_adaptive_rank=True, min_rank=2, max_rank=12,
                     use_soft_spectral_mask=True),
        # C004: hop/sample-aware covariance shrinking + angular SCC + separation.
        # CYCLE-02 anchors: cov_shrink_base=0.05, cov_shrink_hop_rate=0.08.
        "C004": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.05),
        # C005: scale-normalised lambda_bi + operator homeostasis.
        "C005": dict(use_bi_scale_norm=True, lambda_homeostasis=0.01),
        # C006: adaptive OLD_K + Bayes temperature + entropy fusion.
        # CYCLE-02 anchors: bayes_temp_eta=0.15.
        "C006": dict(use_adaptive_old_k=True, use_bayes_temp_calib=True,
                     bayes_temp_eta=0.15, use_entropy_fusion=True),
        # ---- CYCLE-04 orthogonal synthesis (Brain directive) ----
        # Mature onset only (no C001 early gate).  spectral_basis_mode is a mutual
        # exclusion enum: C007/C008/C009 use efm_grad, C010 uses class_centered_sb.
        # C007 = C003 (EFM routing) + C004 (cov shrink + angular SCC + sep).
        "C007": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.05),
        # C008 = C003 (EFM routing) + C006 (Bayes temp + entropy fusion).
        "C008": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_adaptive_old_k=True, use_bayes_temp_calib=True,
                     bayes_temp_eta=0.15, use_entropy_fusion=True),
        # C009 = C007 + C006: full three-stage orthogonal synergy (main candidate).
        "C009": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.05, use_adaptive_old_k=True,
                     use_bayes_temp_calib=True, bayes_temp_eta=0.15,
                     use_entropy_fusion=True),
        # C010 = C009 with the OTHER spectral basis (class-centred S_b), parallel control.
        "C010": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="class_centered_sb", sb_within_alpha=0.10,
                     use_adaptive_rank=True, min_rank=2, max_rank=12,
                     use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.05, use_adaptive_old_k=True,
                     use_bayes_temp_calib=True, bayes_temp_eta=0.15,
                     use_entropy_fusion=True),
        # ---- CYCLE-05: clean orthogonal pair C004 + C006 (no spectral-routing change) ----
        # C011 = C004 (Domain III: covariance shrinkage + angular SCC + proto separation)
        #      + C006 (Domain IV: adaptive OLD_K + Bayes temperature + entropy fusion).
        # Spectral routing stays frozen at raw_svd, with no adaptive rank / soft mask and
        # no continuous gate: the two mechanisms act on orthogonal stages (training-time
        # second-order shaping vs inference-time readout) and avoid the C002/C003 routing
        # tension identified in CYCLE-04.
        "C011": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="raw_svd",
                     use_adaptive_rank=False, use_soft_spectral_mask=False,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.05, use_adaptive_old_k=True,
                     use_bayes_temp_calib=True, bayes_temp_eta=0.15,
                     use_entropy_fusion=True),
        # ---- CYCLE-06: plasticity recovery + orthogonal synthesis ----
        # C012 = C003 (class-centre proxy routing) + C004-shrink ONLY: covariance shrinkage
        # retained, angular SCC and proto separation switched OFF (no zero-space lock).
        "C012": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=False,
                     lambda_proto_sep=0.0),
        # C013 = C012 + Domain II bidirectional class-entropy / stock normalization.
        "C013": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=False,
                     lambda_proto_sep=0.0, use_bi_scale_norm=True,
                     n_classes_ref=10, bi_entropy_exp=0.5, bi_stock_exp=0.5),
        # C014 = C013 + half-strength C006 (Bayes temp eta=0.075 + entropy fusion),
        # avoiding the C011 double uncertainty penalty.
        "C014": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=False,
                     lambda_proto_sep=0.0, use_bi_scale_norm=True,
                     n_classes_ref=10, bi_entropy_exp=0.5, bi_stock_exp=0.5,
                     use_adaptive_old_k=True, use_bayes_temp_calib=True,
                     bayes_temp_eta=0.075, use_entropy_fusion=True),
        # ---- CYCLE-07: C015 = C014 minus bi_scale_norm (strict lambda_bi=2.95
        # alignment with B0-H6WEIGHT) + mild angular proto protection (scc/proto_sep
        # 0.02, margin 0.35) ------------------------------------------------
        "C015": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="efm_grad", use_adaptive_rank=True,
                     min_rank=2, max_rank=12, use_soft_spectral_mask=True,
                     use_cov_shrinkage=True, cov_shrink_base=0.05,
                     cov_shrink_hop_rate=0.08, use_angular_scc=True,
                     lambda_proto_sep=0.02, proto_sep_margin=0.35,
                     use_bi_scale_norm=False,
                     use_adaptive_old_k=True, use_bayes_temp_calib=True,
                     bayes_temp_eta=0.075, use_entropy_fusion=True),
        # ---- CYCLE-08: isolate the actual output sensitivity of H6's own readout.
        # C016 changes only C003's spectral statistic: class-centre offsets are replaced
        # by a prototype-probed predictive Fisher matrix derived from the exact
        # Mahalanobis precision matrices used by BiCyc eval.  Rank and soft-mask rules
        # remain identical to C003; no covariance shrink, loss scaling or APG changes.
        "C016": dict(use_continuous_gate=False, use_drift_refresh=False,
                     spectral_basis_mode="mahalanobis_predictive_fisher",
                     use_adaptive_rank=True, min_rank=2, max_rank=12,
                     use_soft_spectral_mask=True),
        # ---- CYCLE-09: measure the existing H6 D-direction distillation error in
        # the readout's own predictive-Fisher metric.  C018 changes exactly one
        # object: the metric of L_new2old = E[(D(z_new) - z_old)^T M (D(z_new) - z_old)].
        # M is the trace-normalised PSD metric built from the exact official Bayes
        # readout statistics (stored means + covs_inverted).  Spectral routing stays
        # at the frozen raw_svd basis; no adaptive rank, mask, shrinkage or readout
        # calibration is added.
        "C018": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_readout_metric_transport=True),
        # ---- CYCLE-10: isolate the acquisition-side half of the H6 routing.
        # C019 sets the APG plastic-channel feature-gradient operator to the
        # identity (apg_mode=off): the old-class-discriminative-subspace shrink
        # (P_eff ~ 0.975 I - 0.375 Q Q^T) and the activity preconditioner are
        # removed from the CE/anti-collapse gradient channel.  LEBT routing,
        # Gaussian transport, losses, adapters and the readout are unchanged.
        "C019": dict(use_continuous_gate=False, use_drift_refresh=False,
                     disable_apg_routing=True),
        # ---- CYCLE-11: decision-space transport --------------------------
        # C020 keeps every frozen H6 field and the LEBT spectral routing, and
        # changes one object: the D-direction distillation target.  Instead of
        # regressing D(z_new) onto the OLD FEATURE COORDINATES z_old (Euclidean
        # MSE), it matches the official Bayes readout's posterior over the old
        # classes: KL( pi_old(z_old) || pi_old(D(z_new)) ), with the readout's
        # own stored old-class means and precision matrices and a scale-free
        # auto-temperature (median cross-class score spread at the centres).
        "C020": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_posterior_transport=True),
        # ---- CYCLE-11b: dose-matched posterior transport ------------------
        # C021 keeps C020's decision-space target and adds one scalar: the KL
        # is expressed in the running loss units of the coordinate MSE it
        # replaced (ratio of two detached EMAs, updated per batch).  10ep/30ep
        # of C020 showed its KL is ~50x smaller than the MSE (mse/kl ~ 48-60),
        # so C020 tested "almost no D-protection", not "decision-space
        # protection".  C021 restores the dose at the same posterior target.
        "C021": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_posterior_transport=True,
                     posterior_transport_dose_matched=True),
        # ---- CYCLE-11c: angular (readout-space) D anchor ------------------
        # C022 keeps the coordinate anchor of H6 and changes only the geometry
        # in which it is measured: the D-direction term becomes the squared
        # distance between the L2-normalised mapped features and the
        # L2-normalised old features -- the space the official Bayes readout
        # actually consumes (bicyc.eval normalises both z and mu).  The radial
        # component is dropped from the anchor; everything else is frozen.
        "C022": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_angular_transport_target=True),
        # ---- CYCLE-11d: dose-matched angular anchor -----------------------
        # C023 is C022 plus one scalar: the angular chord loss is expressed in the
        # running loss units of the coordinate MSE it replaced (mse_ema/ang_ema,
        # detached).  C022's probes showed the chord loss is ~1/9-1/11 of the MSE,
        # so C022 mixed "angular geometry" with "~10x weaker anchor dose"; C023
        # restores the dose at the same angular geometry.
        "C023": dict(use_continuous_gate=False, use_drift_refresh=False,
                     use_angular_transport_target=True,
                     angular_transport_dose_matched=True),
        # R341: Persistent Gaussian Quadrature (PGQ) candidate.  Changes ONLY the
        # old-class state recursion: a fixed deterministic quadrature cloud is
        # initialised at class birth and pushed through every later A_g map
        # without intermediate Gaussian re-projection.  All other H6 fields stay
        # at their frozen defaults (no gate, no drift refresh, raw_svd routing,
        # no covariance shrinkage/angular SCC/Bayes calibration, no APG change).
        "PGQ": dict(use_continuous_gate=False, use_drift_refresh=False,
                    quadrature_state_mode="persistent"),
        # R341: matched QMC-GC diagnostic control (NOT a candidate).  Same Z, N,
        # Cholesky, adapter, moment estimator and covariance processing as PGQ,
        # but regenerates the cloud from the stored Gaussian at every boundary.
        "QMC-GC": dict(use_continuous_gate=False, use_drift_refresh=False,
                       quadrature_state_mode="qmc_gaussian_closure"),
        # R368: compose C003 class-centre discriminative routing with QMC-GC
        # deterministic Gaussian state transport.  Relative to C003, only the
        # old-Gaussian transport estimator is changed.
        "QMC-GC-C003": dict(use_continuous_gate=False, use_drift_refresh=False,
                            spectral_basis_mode="efm_grad",
                            use_adaptive_rank=True, min_rank=2, max_rank=12,
                            use_soft_spectral_mask=True,
                            quadrature_state_mode="qmc_gaussian_closure"),
        # H6-AR: the evolving candidate arm of the continuous autoresearch run.
        # Starts (foundation) as the exact clean composition QMC-GC + C003 +
        # native H6 APG ON, bit-identical in configuration to QMC-GC-C003.
        # Autoresearch iterations evolve this entry and the code paths it
        # activates; the name stays fixed so verify/guard are stable.
        "H6-AR": dict(use_continuous_gate=False, use_drift_refresh=False,
                      spectral_basis_mode="whitened_centers_fisher",
                      fisher_reg_rel=0.05, fisher_cover=0.90,
                      use_adaptive_rank=True, min_rank=2, max_rank=12,
                      use_soft_spectral_mask=True,
                      quadrature_state_mode="qmc_gaussian_closure",
                      use_amap_separability_apg=True, amap_separability_scale=1.0,
                      use_apg_support_refresh=True,
                      use_two_view_flip_consistent_readout=True,
                      use_rgc_apg_version_bound=True),
        # RGC-APG: exact H6-AR foundation plus reliability-gated complementary
        # metric on the CE+AC plastic feature-gradient route only.  Kept as an
        # explicit alias for direct launch; the official H6-AR entry above
        # enables the same flag so the stable candidate_variant activates it.
        "RGC-APG": dict(use_continuous_gate=False, use_drift_refresh=False,
                        spectral_basis_mode="whitened_centers_fisher",
                        fisher_reg_rel=0.05, fisher_cover=0.90,
                        use_adaptive_rank=True, min_rank=2, max_rank=12,
                        use_soft_spectral_mask=True,
                        quadrature_state_mode="qmc_gaussian_closure",
                        use_amap_separability_apg=True, amap_separability_scale=1.0,
                        use_apg_support_refresh=True,
                        use_two_view_flip_consistent_readout=True,
                        use_rgc_apg_version_bound=True),
    }
    if key not in table:
        raise ValueError(
            f"unknown h6_variant {key!r}; expected legacy or one of "
            f"{sorted(table)}")
    cfg = dict(base)
    cfg.update(table[key])
    return H6InvariantConfig(**cfg)


def candidate_h6_config_ids():
    """Names accepted by ``--h6-variant`` (kept here so the runner need not
    import the torch-based ops module just to build argparse choices)."""
    return ["legacy", "C001", "C002", "C003", "C004", "C005", "C006",
            "C007", "C008", "C009", "C010", "C011", "C012", "C013",
            "C014", "C015", "C016", "C018", "C019", "C020", "C021", "C022", "C023",
            "PGQ", "QMC-GC", "QMC-GC-C003", "H6-AR", "RGC-APG", "REF_PROBE"]
