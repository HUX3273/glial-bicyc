# -*- coding: utf-8 -*-
"""FAMe: Functional Affine Margin Envelope (standalone synthetic implementation)."""
from .margin import (Facet, SparseSpec, build_facet, margin_and_grad,
                     smooth_margin, topk_sparsify_fp16)
from .solver import (facet_h_values, facet_lower_bounds, solve_projection,
                     solve_projection_cvxpy, solve_projection_slsqp)
from .learner import FAMeConfig, FAMeLearner, select_active_indices
from .baselines import (AFCS, DiagonalEWC, OGD, PlainSGD, QGPMReference,
                        SketchOGD)

__all__ = [
    "smooth_margin", "margin_and_grad", "topk_sparsify_fp16", "build_facet",
    "Facet", "SparseSpec", "solve_projection", "solve_projection_slsqp",
    "solve_projection_cvxpy", "facet_h_values", "facet_lower_bounds",
    "FAMeConfig", "FAMeLearner", "select_active_indices",
    "PlainSGD", "DiagonalEWC", "OGD", "SketchOGD", "QGPMReference", "AFCS",
]
