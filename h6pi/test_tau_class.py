#!/usr/bin/env python3
"""Executable check for the class-referenced slow-trace decay (H6-PI B2).

The slow Ca trace advances once per task:  C <- tau*C + (1-tau)*Sig, so its memory
is tau/(1-tau) TASKS = tau/(1-tau) * classes_per_task CLASSES.  Splitting CIFAR-100
as 10x10 -> 20x5 therefore halves the class memory of the consolidation statistics --
a protocol dependence hidden inside an H6 mechanism.

Correction (GLIA_LEBT_TAU_CLASS_REF=N), memory held fixed in CLASSES:
    M       = tau/(1-tau) * N
    tau_eff = M / (M + n_new)
With n_new == N this returns tau EXACTLY (floating-point identity), so the frozen
T10 behaviour is preserved bit for bit.

Run:  python h6pi/test_tau_class.py
"""
from __future__ import annotations

import sys


def tau_eff(tau: float, n_new: int, ref: float) -> float:
    if ref <= 0:
        return tau
    m = (float(tau) / max(1.0 - float(tau), 1e-6)) * float(ref)
    return m / (m + float(n_new))


def mem_classes(t: float, n_new: float) -> float:
    return (t / (1.0 - t)) * n_new


def main() -> int:
    tau, ref = 0.5, 10.0
    # T10 (10 classes/task): must be bit-identical to the frozen value
    got = tau_eff(tau, 10, ref)
    assert got == tau, got
    assert got.hex() == tau.hex()
    # T20 (5 classes/task): decay must slow so the CLASS memory is unchanged
    t20 = tau_eff(tau, 5, ref)
    print(f"tau={tau}  tau_eff(T10)={tau_eff(tau,10,ref):.6f}  tau_eff(T20)={t20:.6f}")
    print(f"class memory: T10={mem_classes(tau,10):.3f}  T20(corrected)={mem_classes(t20,5):.3f}"
          f"  T20(frozen)={mem_classes(tau,5):.3f}")
    assert abs(mem_classes(tau, 10) - mem_classes(t20, 5)) < 1e-9
    # disabled knob is the identity for every protocol
    assert tau_eff(tau, 5, 0) == tau and tau_eff(tau, 10, 0) == tau
    # a task with 20 classes (T5 protocol) must decay faster, not slower
    assert tau_eff(tau, 20, ref) < tau
    print("TAU_CLASS EQUIVALENCE PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
