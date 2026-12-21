# FAMe Prior-Art Audit and Novelty Boundary

This review is intentionally conservative. It is not an exhaustive global patent or paper-priority search.

| Work | Already established | FAMe cannot claim | Remaining distinction to test |
|---|---|---|---|
| OGD (Farajtabar et al., AISTATS 2020) | Store old output-gradient directions; project updates orthogonally; no replay needed in the basic method | First no-sample output-gradient protection | FAMe stores signed margin facets with offsets and uncertainty bounds, not only a homogeneous gradient span |
| SketchOGD (Wright et al., 2023) | Online fixed-size sketches of correct-class logit gradients; no old samples; projection away from the sketched span; sketch error guarantees | First bounded gradient memory or first online sketch | FAMe's state is a bounded active set of affine margin halfspaces, not a global gradient subspace sketch |
| QGPM (Kim et al., ICLR 2026) | Quantized gradient-subspace memory, quantization-aware projection and sparse sketching under fixed memory | First compressed/sparse gradient memory | FAMe's sparse representation is per-facet and carries exact residual-norm uncertainty into a one-sided margin bound |
| Aljundi et al. (NeurIPS 2019) | Task-free online learning as intersection of historical loss-gradient halfspaces; fixed subset approximates the feasible region | First task-free fixed-budget constraint reduction | Their operational state is old examples and they rehearse; FAMe stores sparse margin normals/intercepts only, with no old inputs or labels |
| Evron et al. (ICML 2023) | Hard margin-feasible-set projections and sequential max-margin dynamics for linear classification | First margin projection in continual learning | Their projection uses all samples of the current task; they do not specify a bounded task-free memory of old sample-specific neural margin facets |
| DPR (Zhu et al., 2026 preprint) | Exemplar-free old-class pairwise-logit-margin preservation; classifier-derived discriminative feature subspace; affine statistics transport | First exemplar-free margin preservation | DPR is task-wise and protects a shared old-class feature subspace on current examples; FAMe proposes online samplewise parameter-margin facets with bounded active-set memory |
| RSJ / Sketched Structural Regularization | Jacobian sketching and online importance sketch aggregation | First Jacobian sketch or fixed-size Jacobian importance state | FAMe uses one-sided signed-margin feasibility rather than a quadratic average over output-Jacobian drift |
| AFCS (internal candidate) | Fixed-rank affine output-Jacobian sketch with an aggregate non-increase energy constraint | First affine Jacobian sketch or first aggregate function-preservation constraint | FAMe targets worst-case decision feasibility and explicitly tracks sparse/curvature uncertainty; AFCS remains a required baseline |
| ALASSO (Park et al., ICCV 2019) | One-sided asymmetric quadratic surrogate in parameter coordinates without old samples | First one-sided old-knowledge surrogate | FAMe's one-sidedness is in a sample-specific output-margin lower bound, not per-parameter curvature |

## Key mathematical distinction

OGD/SketchOGD retain homogeneous normals (a_i) and require new updates to lie in (or near) their common nullspace. AFCS retains a quadratic aggregate of affine output-Jacobian residuals. DPR penalizes a classifier-defined feature-drift subspace.

FAMe instead retains the **offset halfspace**

\[
\tilde a_i^\top\theta+b_i
-\epsilon_i d_i
-\tfrac12\kappa_i d_i^2\ge0,
\]

where (b_i) preserves the acquired margin at its anchor, (\epsilon_i) bounds sparse-gradient truncation, and (d_i) upper-bounds parameter distance from that anchor. The constraint is one-sided: it preserves a sufficient condition for the old decision, rather than forcing every output to remain unchanged.

## Critical prior-art risk

FAMe may still be judged a straightforward combination of:
1. OGD/SketchOGD gradient memory;
2. SVM/online margin constraints;
3. sparse gradient compression;
4. active-set pruning.

The proposed novelty is therefore modest until a direct comparison demonstrates that the *affine offset + margin semantics + sparse residual/path-length lower bound + dual-pressure fixed active set* yields a capability that those methods do not already provide.

A negative novelty review is a valid outcome. Do not hide this risk in a paper introduction.
