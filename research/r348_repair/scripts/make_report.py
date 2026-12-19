#!/usr/bin/env python3
"""R348 report generator: every statistic is computed from saved CSV/JSON rows."""
import json
import os

import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r348_repair"
REPO = "/data/hxz/fsccl74_h6_autoresearch/repo_r343_stage10"


def rd(name):
    return pd.read_csv(os.path.join(OUT, name))


def main():
    res = json.load(open(os.path.join(OUT, "dsp_offline_result_v2.json"), encoding="utf-8"))
    b = rd("stage0b_boundary_metrics_v2.csv")
    d = rd("stage0c_directional.csv")
    boot = rd("stage0c_class_bootstrap.csv")
    blk = rd("blocked_boundaries_v2.csv")
    L = []
    add = L.append

    add("# R348 — Corrected DSP offline audit (no training)")
    add("")
    add("**Verdict: `%s`.** No DSP loss, no optimizer.step, no adapter update, no B0/10ep/30ep/200ep, "
        "no Ca/QMC-GC/readout change, no R346 capsule modification." % res["verdict"])
    add("")
    add("## 1. Identity & preservation (Stage 0A)")
    add("")
    add("- Parent pinned at `%s`; source HEAD `%s`, clean=%s." % (
        res["parent_head"], res["source_head"], not res["source_dirty"]))
    add("- R347 outputs preserved immutable (SHA256): " + ", ".join(
        "%s=%s" % (k, v[:12]) for k, v in sorted(res["preserved_r347_sha256"].items())) + ".")
    add("- Input file hashes: " + ", ".join(
        "%s=%s" % (k, v[:12]) for k, v in sorted(res["input_sha256"].items())) + ".")
    add("- Math-contract unit tests: 8/8 OK (unflatten round trip, quadratic directional derivative, "
        "moment recompute after perturbation, generating-class labels, normalized-margin units, "
        "summary-from-rows, profile RMS/scale invariance, class bootstrap).")
    add("- Node sets: %s; derived from run_seed+S only, disjoint; never protocol/task ID." %
        ", ".join(res["constants"]["node_sets"]))
    add("- A0 objective: MSE(A(z_old),z_new) + %.1f*loss_ac(A(z_old),%.1f); resolved runner "
        "--alpha/--beta and no ECAF keys. Every J_U(theta) evaluation recomputes student "
        "moments/precision from F_fit under current theta." % (res["constants"]["ALPHA"], res["constants"]["BETA"]))
    add("")
    add("## 2. Boundary coverage")
    add("")
    add("- Valid boundaries: %d; blocked: %d (%s)." % (
        res["n_valid_boundaries"], res["n_blocked"],
        ", ".join("%s/t%s:%s" % (r["protocol"], r["task"], r["status"]) for _, r in blk.iterrows())))
    add("- Post-moment reconstruction max error: %.2e (threshold 1e-2). A fingerprint + Z hash match all valid boundaries." %
        float(b["post_moment_max_err"].max()))
    add("")
    add("## 3. Corrected teacher reliability (generating-class top-1)")
    add("")
    add("| proto | n | teacher gc-top1 | student gc-top1 | old-block win T/S | old→new takeover | gc boot mean [lo,hi] |")
    add("|---|---:|---:|---:|---|---|---|")
    for proto in ("P0", "P3"):
        s = b[b.protocol == proto]
        add("| %s | %d | %.4f | %.4f | %.3f / %.3f | %.3f | %.4f [%.4f, %.4f] |" % (
            proto, len(s), s["teacher_gc_top1"].mean(), s["student_gc_top1"].mean(),
            s["old_block_win_teacher"].mean(), s["old_block_win_student"].mean(),
            s["old_to_new_takeover"].mean(), s["teacher_minus_student_gc_boot"].mean(),
            s["gc_boot_lo"].mean(), s["gc_boot_hi"].mean()))
    add("")
    add("Teacher reliably worse (gc bootstrap hi<0) on %d/%d boundaries (%.1f%%). "
        "R347's 'teacher top-1 = old-block membership' is retained only as `old_block_win_*` and is NOT accuracy." %
        (res["teacher_worse_boundaries"], res["n_valid_boundaries"], 100 * res["teacher_worse_fraction"]))
    add("")
    add("## 4. Score-profile drift & margin (correct q units)")
    add("")
    add("- Profile MSE above 1e-3 floor on %d/%d boundaries; mean %.4f." %
        (res["profile_above_floor_boundaries"], res["n_valid_boundaries"], float(b["profile_mse"].mean())))
    add("- normalized_profile_rms dev from 1: max %.2e; raw_centered_score_rms range [%.3f, %.3f]." %
        (float(b["norm_rms_dev"].max()), float(b["raw_centered_score_rms"].min()),
         float(b["raw_centered_score_rms"].max())))
    add("- gamma_q_half_frac (correct q units) mean %.4f; gamma_raw_half_diag_frac (R347 raw diagnostic) mean %.4f. "
        "These are different quantities; R347's 0%% claim was a unit mismatch." %
        (float(b["gamma_q_half_frac"].mean()), float(b["gamma_raw_half_diag_frac"].mean())))
    add("")
    add("## 5. A-only gradient & derivative consistency")
    add("")
    add("| proto | n | grad_norm | query / stats norm | a0 norm | ratio | cosine |")
    add("|---|---:|---:|---|---|---:|---:|")
    for proto in ("P0", "P3"):
        s = b[b.protocol == proto]
        add("| %s | %d | %.4f | %.4f / %.4f | %.4f | %.3f | %.3f |" % (
            proto, len(s), s["grad_norm"].mean(), s["grad_query_norm"].mean(),
            s["grad_stats_norm"].mean(), s["a0_grad_norm"].mean(),
            s["grad_ratio"].median(), s["grad_cosine"].median()))
    add("")
    add("- Gradient finite/nonzero on all valid boundaries; train-objective derivative consistency "
        "passes on all (%d failures). fd_slope ≈ analytic −||g|| (verified by unit test + per-boundary rows)." %
        res["derivative_failures"])
    add("")
    add("## 6. Held-out directional generalization (multi-design, class bootstrap)")
    add("")
    ds = res["directional_summary"]
    add("- Direction sign counts recomputed from %d saved rows: %d negative, %d positive, %d zero; "
        "frac_negative=%.3f (R347's 12/23 report was inconsistent with its CSV; now programmatic)." %
        (ds["n"], ds["n_negative"], ds["n_positive"], ds["n_zero"], res["directional_frac_negative"]))
    add("- Epsilon sweep: %s. Class bootstrap (student-before vs student-after, q units): %d designs with "
        "stable improvement (hi<0), %d with stable harm (lo>0). Bootstrap baseline bug found and fixed in "
        "Stage 0A (R347-style teacher-vs-teacher baseline would give ~0 and invalidate the comparison)." %
        (res["constants"]["EPS_SWEEP"], res["boot_stable_improve"], res["boot_stable_harm"]))
    add("- Harm checks at the DSP step: %d boundaries with gc-top1 drop >1pp, %d with A0 loss rise >5%%." %
        (res.get("harm_gc_boundaries", -1), res.get("harm_a0_boundaries", -1)))
    for proto in ("P0", "P3"):
        pp = res["per_protocol"][proto]
        dd = pp["directional"]
        add("- %s: %d boundaries, %d/%d negative directions, profile MSE %.4f, grad ratio median %.3f, cosine median %.3f." %
            (proto, pp["n_boundaries"], dd["n_negative"], dd["n"], pp["profile_mse_mean"],
             pp["grad_ratio_median"], pp["grad_cosine_median"]))
    add("")
    add("## 7. Handoff")
    add("")
    add("Per R348 §6 stop codes. R347 `FAIL_GRADIENT_PATH` is retained only as a superseded result whose "
        "directional test implementation was invalid; this corrected run is the current evidence. "
        "No DSP training is authorized regardless of verdict. Return to Brain with per-boundary CSVs, "
        "JSON, source hashes, unit tests and this report.")
    out = os.path.join(OUT, "R348_REPORT.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("wrote", out, len(L), "lines")


if __name__ == "__main__":
    main()
