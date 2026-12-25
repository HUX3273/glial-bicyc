# C040: Discriminative-Subspace-Aware Transport Decay — Complete Pseudocode

## Module: `src/approach/bicyc_lebt_apg.py`

### Function: `_compute_effective_rank(self, means, theta=0.90)`

Compute the effective discriminative rank of stored old-class means.

```python
def _compute_effective_rank(self, means, theta=0.90):
    """
    Compute effective discriminative rank from between-class scatter eigenvalues.

    Args:
        means: torch.Tensor [C, S] float32, detached, on device.
               Stored old-class means (C classes, S feature dims).
        theta: float in (0, 1), coverage threshold for trace(Sb).

    Returns:
        int: effective rank r_eff, 1 <= r_eff <= min(C-1, S).
             Returns 1 if C < 2 or means is empty/invalid.
    """
    import numpy as np
    import torch

    # Input validation and early exit
    if means is None or means.shape[0] < 2:
        return 1

    C, S = means.shape
    max_rank = min(C - 1, S)

    # Detach and move to CPU for stable float64 eigen decomposition
    with torch.no_grad():
        M = means.detach().float().cpu().numpy().astype(np.float64)

    # Center the means
    Mc = M - M.mean(axis=0, keepdims=True)  # [C, S]

    # Between-class scatter: Sb = Mc^T @ Mc / (C - 1)
    Sb = (Mc.T @ Mc) / float(C - 1)  # [S, S]

    # Symmetrize for numerical stability
    Sb = 0.5 * (Sb + Sb.T)

    # Eigenvalue decomposition in float64
    try:
        eigenvalues = np.linalg.eigvalsh(Sb)  # ascending order
        eigenvalues = np.flip(eigenvalues)     # descending
    except np.linalg.LinAlgError:
        return 1

    # Clamp to non-negative (numerical noise can produce tiny negatives)
    eigenvalues = np.maximum(eigenvalues, 0.0)

    total = float(np.sum(eigenvalues))
    if total <= 1e-12:
        return 1

    # Find smallest r covering theta fraction of trace
    cumsum = np.cumsum(eigenvalues) / total
    r_eff = int(np.searchsorted(cumsum, theta, side='left')) + 1
    r_eff = max(1, min(r_eff, max_rank))

    return r_eff
```

### Function: `_transport_decay_from_rank(self, r_eff, S)`

Compute transport decay factor from effective rank.

```python
def _transport_decay_from_rank(self, r_eff, S):
    """
    Compute transport decay factor g(f_eff) = 1 - f_eff^3.

    Args:
        r_eff: int, effective discriminative rank.
        S: int, feature dimension.

    Returns:
        float: decay factor g in [0, 1].
    """
    f_eff = float(r_eff) / float(S)
    f_eff = max(0.0, min(1.0, f_eff))
    g = 1.0 - f_eff ** 3
    return float(max(0.0, min(1.0, g)))
```

### Modified Method: `_current_operator(self)`

Replace the existing `_current_operator` to incorporate rank-based transport decay.

```python
def _current_operator(self):
    """
    Construct the APG routing operator with rank-aware transport decay.

    Returns:
        np.ndarray [S, S] float32: the operator P_eff.
    """
    import numpy as np

    # Get base APG operator from parent class
    P = super()._current_operator()

    # Only apply decay in transport-aware mode with old classes present
    if self.fusion_arm != "lebt_apg_transport_aware":
        return P

    means = getattr(self, "means", None)
    if means is None or means.shape[0] < 2:
        return P

    S = P.shape[0]

    # Compute effective discriminative rank
    r_eff = self._compute_effective_rank(means, theta=0.90)

    # Compute transport decay factor
    g = self._transport_decay_from_rank(r_eff, S)

    # Scale the APG blend
    base_blend = float(self.apg_blend)
    b_eff = base_blend * g

    # Construct effective operator: P_eff = (1 - b_eff) I + b_eff P
    P_eff = (1.0 - b_eff) * np.eye(S, dtype=P.dtype) + b_eff * P

    # Store diagnostics for telemetry
    self._c040_r_eff = r_eff
    self._c040_f_eff = float(r_eff) / float(S)
    self._c040_g = g
    self._c040_b_eff = b_eff
    self._c040_base_blend = base_blend

    return P_eff
```

### Integration Point: Where `_current_operator` is Called

The existing code in `bicyc_lebt_apg.py` already calls `self._current_operator()` in `_route_features()`:

```python
# In _route_features(self, features, t, P_np):
# P_np comes from self._current_operator() called in pre_train_process or adapt_distributions
# The modification ensures P_np already incorporates the rank-based decay.
```

No changes needed to `_route_features`, `pre_train_process`, `adapt_distributions`, or any other caller. The decay is transparently applied through the operator.

### Diagnostics Logging (Required, for telemetry + mechanism evidence)

Emit from the boundary hook (`pre_train_process` after `_install_apg_support_prior`, or `post_train_process`) via `_apg_emit`. NOTE on the harness evidence contract: `_apg_emit` writes JSONL lines into `diag/apg_s{seed}.jsonl`, so these records raise the `apg` line count in the protected harness `diag_counts` (keys fixed to {apg, lebt, pgq, pgq_eval}). `r_eff`, `f_eff`, `g`, `b_eff` are per-record fields for offline post-processing, NOT `diag_counts` keys, and must not be declared in the card's `mechanism_evidence.activation_counts`.

```python
def _emit_c040_diagnostics(self, t):
    """Emit C040-specific diagnostics into diag/apg_s{seed}.jsonl."""
    self._apg_emit({
        "event": "c040_transport_decay",
        "task": int(t),
        "r_eff": int(getattr(self, "_c040_r_eff", 0)),
        "f_eff": float(getattr(self, "_c040_f_eff", 0.0)),
        "g": float(getattr(self, "_c040_g", 1.0)),
        "b_eff": float(getattr(self, "_c040_b_eff", self.apg_blend)),
        "base_blend": float(getattr(self, "_c040_base_blend", self.apg_blend)),
    })
```

### Edge Cases Handled

1. **No old classes** (`means is None` or `means.shape[0] < 2`): return base operator unchanged.
2. **Single class**: `_compute_effective_rank` returns 1, decay factor `g = 1 - (1/64)^3 ≈ 1`, minimal decay.
3. **All classes identical**: `Sb` is zero matrix, `total = 0`, return `r_eff = 1`.
4. **Eigenvalue computation fails**: catch `LinAlgError`, return `r_eff = 1`.
5. **Legacy mode**: `fusion_arm != "lebt_apg_transport_aware"`, skip decay entirely.
6. **NaN/Inf in means**: `np.linalg.eigvalsh` will fail; caught and returns 1.

### Numerical Stability

- All eigenvalue computations in float64 on CPU.
- Symmetrization of `Sb` before eigendecomposition.
- Eigenvalues clamped to non-negative.
- `r_eff` bounded to `[1, min(C-1, S)]`.
- `g` clamped to `[0, 1]`.
- `b_eff` bounded to `[0, base_blend]`.
