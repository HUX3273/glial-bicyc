# C061 — Research evidence: source locations, history, data, activation contract

Every claim below is tied to a source location, a historical candidate/experiment ID, an
Evidence path, a unit-test assertion, or an explicit "not claimed" note. Line numbers
refer to the post-change files in `variant_worktrees[0]`.

## 1. Source facts (H6-AR parent = C015 `7dfec3241f23`, base `d7dbe41f`)

| Fact | Source | Line |
|---|---|---|
| Old-space basis built from stored class means (S_b eigenbasis) | `src/approach/lebt_controller.py` | 809–831 (`_centres = appr.means[:n_old]`; `_hooks.discriminative_old_basis(_centres, covs=_covs)`; mode `whitened_centers_fisher` with `grad_z=None` falls to the class-centre scatter branch) |
| New-space basis built by unsupervised hypergraph co-activation | `src/approach/lebt_controller.py` | 712 `_hypergraph_basis`, 908 `U_new, _ = self._hypergraph_basis(Z, self.k_act)` |
| A-map gate `M_A = floor_A + (1-floor_A) ca_new`, `P_A = U_new diag(M_A) U_new^T` | same | 1037, 1060 |
| D-map gate `M_D = floor_D + (1-floor_D) core + bridge_D bridge`, `P_D = U_old diag(M_D) U_old^T` | same | 1034, 1047–1048 |
| Cycle weights `W_cyc = ca_energy/mean`, `W_cyc_new = ca_new/mean` | same | 1050–1053 |
| Cycle losses consume `U_new/W_cyc_new` and `U_old/W_cyc` | `src/approach/bicyc_lebt.py` | 1171, 1181 |
| Routed map `x + (MLP(x) - x) @ P` | `src/approach/lebt_controller.py` | 445–446 `LEBTSpectralTransport.forward`; `wrap()` 2557 |
| `D_g` identity bypass `(I - P_D)` is the backbone anchor (C045 measured it) | `src/approach/bicyc_lebt.py` | `_distill_routed` L_new2old path; C045 archive |
| Frozen base config hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` | `src/approach/glia61/config.py` `FROZEN_H6_EFF` | verified by `config_hash(FROZEN_H6_EFF)` |

## 2. C061 mechanism path (source → activation site)

| Step | Source | Line | Role |
|---|---|---|---|
| Flag declared | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_reciprocal_routing_basis` (last field, default `False`) | legacy default off |
| Flag enabled | `src/approach/glia61/config.py` | `H6-AR` entry: `use_reciprocal_routing_basis=True` | H6-AR only |
| C061 substitution | `src/approach/lebt_controller.py` | 909–938 (`_rrb_on` block: parent-basis overlap diagnostic, then `U_new = U_old`) | the single mechanistic change |
| `v_new` | same | 942 | `diag(U_new^T C_slow U_new)`, equals `v_old` when on |
| `ca_new` | same | 971/975 `self._consolidation(v_new/...)` | equals `ca_old` when on |
| `M_A` | same | 1037 `floor_A + (1-floor_A) ca_new` | A-map gain |
| `P_A` | same | 1060 `((U_new * M_A) @ U_new^T)` | A-map projector |
| `W_cyc_new` | same | 1050 `ca_new.clone()` | A-side cycle weight |
| Telemetry record | `src/approach/lebt_controller.py` | `self.records.append` block (`c061_*` fields) | per-boundary record |
| Telemetry copy-out | same | `glial_diag` key tuple | JSONL `lebt_s0.jsonl` |

## 3. Historical candidate / evidence references (why this is new)

* Parent C015 (`7dfec3241f23`, knowledge archive `knowledge_archive/C015.md`; 10ep
  `verify/7dfec3241f23/result.json`): P0 d_A_last +1.44, d_A_inc +0.469, d_F_last +1.73,
  coverage 8/10 (terminal deltas `[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`); P3
  +1.94/+0.909/+0.74, coverage 16/20 (`[2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]`).
  30ep failed (P0 5/10, P3 13/20, P0 d_F_last −0.43).
* Canonical decomposition (C058/C059 archive, immutable acc_tag + acc_taw vs B0 seed0):
  10ep P0 mean dtaw +2.35 / dgap −0.91; 10ep P3 dtaw +3.98 / dgap −2.04 (P3 t8 dtaw +13.6,
  dgap −14.4; t19 +11.0 / −13.6).
* Old-space basis / profile edits (all failed 10ep, do-not-repeat family):
  C007 (whitened Fisher, 30ep fail), C012 (whitened-Fisher dispatch, 10ep P0 4/10 P3 8/20),
  C017 (basis inertia, P0 7/10 P3 15/20), C022 (SNR mask on returned columns, P0 9/10 P3 15/20),
  C049 (FMRP Rayleigh rescoring, P0 7/10 P3 13/20), C050 (D-map polarity swap, P0 5/10 P3 10/20).
* A-map mask edit: C010 (attenuate M_A by `ov_new`, 10ep P0 7/10 P3 16/20).
* Backbone anchor evidence: C045 (bypass-detached `D_g`, 10ep P0 9/10 P3 14/20; terminal
  deltas P0 `[3.1,0.7,3.0,0.2,-0.2,1.0,4.9,1.6,1.5,1.2]`, P3 `[0.2,5.2,0.8,3.2,6.2,-2.4,2.0,1.6,0.4,0.0,-3.4,-0.4,8.0,-0.4,-4.0,4.6,6.2,0.0,5.0,-0.4]`).
* No candidate in C001–C060 modified `U_new`, `P_A`, `ca_new` or `W_cyc_new` (checked across
  `mechanism_fingerprints.json` for C001–C060: no entry mentions `U_new`, `P_A`, `ca_new`,
  `hypergraph`, `W_cyc_new`).

## 4. Unit-test evidence (local, Python 3.12, torch 2.15 cpu)

`PYTHONPATH=src;tests python -m unittest -v test_h6_c061_reciprocal_routing_basis`
-> 5 tests, OK:

1. `test_flag_is_h6ar_only_and_frozen_base_is_untouched`: legacy default off; H6-AR on;
   `FROZEN_H6_EFF` hash `2d93f81d…a1b287` unchanged.
2. `test_reciprocal_identity_holds_when_enabled`: `torch.equal(ctl.U_new, ctl.U_old)`,
   `|ca_new - ca_old|_max < 1e-7`, `|P_A - [floor_A I + (1-floor_A) U_old diag(ca_old) U_old^T]|_max < 1e-5`,
   `P_A` symmetric, `eig(P_A) ⊂ [0.15 - 1e-5, 1 + 1e-5]`.
3. `test_parent_basis_is_different_and_off_is_inert`: flag off -> `U_new != U_old`, `P_A`
   differs from the on-path, parent formula reproduced to `<1e-5`,
   `c061_reciprocal_basis=False`, `c061_reciprocal_applied=False`, `c061_parent_basis_overlap=None`.
4. `test_pa_dominates_pd_in_the_shared_basis`: `M_A - M_D >= -1e-6`, `eig(P_A - P_D).min() >= -1e-5`,
   `trace(P_A) >= trace(P_D) - 1e-5`.
5. `test_glial_diag_exposes_c061_telemetry`: all five `c061_*` keys present, ca diff < 1e-7,
   `P_A` residual < 1e-5.

Server CPU verification (independent fresh dir, base `git archive`, per-file SHA256 check,
new test module + 13 related regression modules): see `_evidence_evolve_C061_01_6e01556d/`.

## 5. Not claimed

* No accuracy claim from CPU tests. Only identity, wiring, bounds, and inertness.
* No statement about the parent's 30ep failure attribution beyond the cited archive facts.
* No claim that the mechanism changes anything in the APG, readout, or loss paths.
