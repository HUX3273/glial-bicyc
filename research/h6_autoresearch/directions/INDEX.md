# Research Directions Index

| ID | key | mechanism family | status (2026-12-22) | first assigned |
|----|-----|------------------|---------------------|----------------|
| A | `a_map_continuity` | Boundary-local A-map dynamics / optimizer-scheduler continuity across task boundaries | not yet explored as a primary direction | next least-used (planned C005) |
| C | `transport_composition` | Composition-aware Gaussian transport and moment-closure accumulation | not yet explored | after A |
| D | `lebt_basis_geometry` | Discriminative LEBT routing-basis dynamics (C003 class-centre basis stability / rank / rotation) | C003 built the static basis; dynamics not yet controlled | after C |
| E | `apg_long_horizon` | APG long-horizon readout exposure and interaction with the A-map | only measured/ablated (R374, R358); not yet used as an active mechanism | after D |
| F | `open_direction` | New source-grounded mechanisms beyond the fixed list | open | rotates in after E |
| B | `affine_support_anchor` | Support-extrapolation-aware affine A-map anchor on Gaussian sufficient statistics | **already explored: C001-C004** (ridge-affine anchor; covariance-aware variants) | only on explicit re-assignment |

The list order for tie-breaking is A, C, D, E, F, B, so the heavily used
affine-anchor family B comes last and only returns when every other family has
received at least as many candidates.

Direction briefs: A_A_MAP.md (A), C_TRANSPORT.md (C), D_LEBT.md (D), E_APG.md (E), F_OPEN_DIRECTION.md (F), B_ANCHOR.md (B). Direction rotation is Controller's schedule, not a ban on evidence-backed pivot; justify any pivot in output.
