"""Contract tests for FSCCL-60 R41-R60.

Run with the jittor env:
    PYTHONPATH=src python tests/test_glia60.py
"""
import numpy as np

from approach.glia40.state import Transition40
from approach.glia60.policies import POLICIES60, build_policy60


ARMS = sorted(POLICIES60)


def _state(rng, scale=0.25):
    s = rng.randn(32) * scale
    s[21] = abs(s[21]) + 0.5
    s[2] = 0.5 + 0.1 * s[2]
    return np.clip(s, -2.0, 2.0)


def _transition(state, action, reward, rng):
    return Transition40(
        state=state.copy(),
        action=np.asarray(action, dtype=np.float64),
        reward=float(reward),
        next_state=state.copy(),
        outcome=np.array([
            rng.uniform(-1, 1), rng.uniform(-1, 1),
            rng.rand(), rng.rand(), rng.uniform(-1, 1),
        ]),
        arm="test",
        info={"stable": True},
    )


def test_action_bounded_and_finite(arm):
    rng = np.random.RandomState(11)
    policy = build_policy60(arm, seed=3)
    for _ in range(40):
        s = _state(rng)
        a = policy.act(s)
        assert set(("distill_mult", "apg_blend", "lr_mult")).issubset(a)
        assert 0.10 <= a["distill_mult"] <= 1.50
        assert 0.0 <= a["apg_blend"] <= 1.0
        assert 0.50 <= a["lr_mult"] <= 1.50
        assert np.isfinite([a["distill_mult"], a["apg_blend"], a["lr_mult"]]).all()
        policy.observe(_transition(s, [a["distill_mult"], a["apg_blend"], a["lr_mult"]],
                                   rng.uniform(-1, 1), rng))


def test_state_dependent_action(arm):
    policy = build_policy60(arm, seed=5)
    rng = np.random.RandomState(13)
    acts = []
    for i in range(120):
        s = _state(rng, scale=0.6)
        s[21] = 0.15 if i % 2 == 0 else 1.8
        s[22] = -0.5 if i % 2 == 0 else 0.4
        a = policy.act(s)
        v = np.array([a["distill_mult"], a["apg_blend"], a["lr_mult"]])
        acts.append(v)
        policy.observe(_transition(s, v, rng.uniform(-1, 1), rng))
    acts = np.asarray(acts)
    assert acts.std(0).max() > 1e-4, f"{arm} has no state-dependent action variation"


def test_boundary_does_not_crash(arm):
    policy = build_policy60(arm, seed=7)
    policy.on_task_boundary()
    a = policy.act(_state(np.random.RandomState(1)))
    assert np.isfinite([a["distill_mult"], a["apg_blend"], a["lr_mult"]]).all()


def test_registry_has_20_independent_arms():
    assert ARMS == [f"R{i}" for i in range(41, 61)]
    assert len({POLICIES60[a].__name__ for a in ARMS}) == 20


if __name__ == "__main__":
    for arm in ARMS:
        test_action_bounded_and_finite(arm)
        test_state_dependent_action(arm)
        test_boundary_does_not_crash(arm)
    test_registry_has_20_independent_arms()
    print(f"ALL PASS: {len(ARMS)} arms, bounded/state-dependent/boundary")
