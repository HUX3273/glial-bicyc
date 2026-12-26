"""Canonical continual-learning metrics: BiCyc ICLR 2026 Appendix A.3.2, Eq. (27)."""
from __future__ import annotations

from typing import Iterable, Dict, Any
import numpy as np

METRIC_DEFINITION_VERSION = "bicyc-iclr2026-appx-a3.2-eq27-v1"


def compute_official_metrics(accuracy_matrix: Iterable[Iterable[float]],
                             class_counts: Iterable[int]) -> Dict[str, Any]:
    """Compute A_last, A_inc and F_last from a stage×task accuracy matrix.

    Rows are completed training stages; columns are tasks. Entry [j, i] is
    defined only for i <= j. Accuracy units are preserved (fraction or percent).
    """
    a = np.asarray(accuracy_matrix, dtype=np.float64)
    n = np.asarray(list(class_counts), dtype=np.float64)
    if a.ndim != 2 or a.shape[0] != a.shape[1]:
        raise ValueError("accuracy_matrix must be a square K×K stage-by-task matrix")
    k = a.shape[0]
    if n.shape != (k,) or not np.all(np.isfinite(n)) or np.any(n <= 0):
        raise ValueError("class_counts must contain K finite positive values")
    if not np.all(np.isfinite(a[np.tril_indices(k)])):
        raise ValueError("all defined lower-triangular accuracy entries must be finite")

    stage_acc = []
    for j in range(k):
        weights = n[:j + 1]
        stage_acc.append(float(np.dot(weights, a[j, :j + 1]) / weights.sum()))

    final = a[-1, :]
    a_last = float(np.dot(n, final) / n.sum())

    task_forgetting = []
    for i in range(k):
        best_after_introduction = float(np.max(a[i:, i]))
        task_forgetting.append(max(0.0, best_after_introduction - float(a[-1, i])))
    f_last = float(np.dot(n, np.asarray(task_forgetting)) / n.sum())

    return {
        "A_last": a_last,
        "A_inc": float(np.mean(stage_acc)),
        "F_last": f_last,
        "per_task_final_accuracy": [float(x) for x in final],
        "per_task_forgetting": task_forgetting,
        "per_stage_weighted_accuracy": stage_acc,
        "task_class_counts": [int(x) for x in n],
        "accuracy_matrix": [[float(x) for x in row] for row in a],
        "metric_definition_version": METRIC_DEFINITION_VERSION,
    }
