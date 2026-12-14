"""C30: the fraction-decayed distillation dose.

Three properties are non-negotiable before this candidate may be run:
  * a zero dose must be *exactly* the reference arithmetic (no silent drift);
  * the dose must be a decreasing function of the stored fraction of the label space;
  * it must not depend on the task index or the task count anywhere.
The last one is checked structurally: the only inputs are class counts.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from approach.dose_schedule import frac_dose, is_reference, VALID_MODES  # noqa: E402


def test_zero_dose_is_exactly_one():
    for mode in VALID_MODES:
        assert frac_dose(mode, 0.0, 90, 10) == 1.0, mode
    assert frac_dose("off", 1.0, 90, 10) == 1.0
    assert is_reference("off", 1.0) and is_reference("inv", 0.0)
    assert not is_reference("inv", 1.0)


def test_inv_is_monotone_decreasing():
    prev = 1.0
    for n_old in (0, 10, 20, 30, 40, 50, 60, 70, 80, 90):
        g = frac_dose("inv", 1.0, n_old, 10)
        assert g <= prev + 1e-12, (n_old, g, prev)
        prev = g
    assert abs(frac_dose("inv", 1.0, 90, 10) - 1.0 / 1.9) < 1e-12
    assert abs(frac_dose("inv", 1.0, 45, 5) - 1.0 / 1.9) < 1e-12  # same f, different split


def test_pow_reaches_zero_at_the_limit():
    assert abs(frac_dose("pow", 1.0, 90, 10) - 0.1) < 1e-12
    assert frac_dose("pow", 1.0, 10 ** 9, 1) < 1e-9
    assert frac_dose("pow", 1.0, 0, 10) == 1.0


def test_cube_keeps_the_mid_chain_and_falls_at_the_end():
    """The saturation argument predicts a cost that only bites in the second half."""
    mid = frac_dose("cube", 1.0, 50, 50)      # f = 0.5
    late = frac_dose("cube", 1.0, 90, 10)     # f = 0.9
    assert mid > 0.85, mid                    # still nearly full strength at the midpoint
    assert late < 0.30, late                  # mostly released at the end of the chain
    assert frac_dose("cube", 1.0, 0, 10) == 1.0
    prev = 1.0
    for n_old in (0, 10, 30, 50, 70, 90):
        g = frac_dose("cube", 1.0, n_old, 10)
        assert g <= prev + 1e-12
        prev = g


def test_protocol_agnostic_at_equal_stored_fraction():
    """T10 and T20 must get the same multiplier at the same stored fraction."""
    for kappa in (0.5, 1.0, 2.0):
        a = frac_dose("inv", kappa, 50, 50)      # halfway through, 100 classes total
        b = frac_dose("inv", kappa, 50, 50)      # same numbers, this time from a T20 split
        assert a == b
        assert abs(frac_dose("inv", kappa, 50, 5) - frac_dose("inv", kappa, 100, 10)) < 1e-12


def test_missing_counts_fall_back_to_reference():
    assert frac_dose("inv", 1.0, 0, 10) == 1.0
    assert frac_dose("inv", 1.0, 10, 0) == 1.0


def test_bad_mode_rejected():
    try:
        frac_dose("linear", 1.0, 10, 10)
    except ValueError:
        return
    raise AssertionError("bad mode accepted")


if __name__ == "__main__":
    import traceback

    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   %s" % name)
            except AssertionError as exc:
                failed += 1
                print("FAIL %s: %s" % (name, exc))
            except Exception:
                failed += 1
                print("ERROR %s" % name)
                traceback.print_exc()
    print("%d failed" % failed)
    sys.exit(1 if failed else 0)
