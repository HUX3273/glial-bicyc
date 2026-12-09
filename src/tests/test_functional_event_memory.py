import sys
from pathlib import Path

import torch

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from approach.functional_event_memory import ParetoFunctionalEventMemory


def test_empty_memory_is_exact_identity():
    m = ParetoFunctionalEventMemory(4)
    x = torch.tensor([1., 2., 3., 4.])
    assert torch.equal(m.operator(x, x), torch.eye(4))


def test_only_jointly_harmful_events_are_admitted():
    m = ParetoFunctionalEventMemory(4)
    s = torch.tensor([1., 0., 0., 0.])
    a = torch.tensor([0., 1., 0., 0.])
    m.add(s, a, -1, -1)
    m.add(s, torch.tensor([0., 0., 1., 0.]), -1, 1)
    p = m.operator(s, a)
    assert p[1, 1] < 1.
    assert torch.allclose(p[2, 2], torch.tensor(1.))


def test_state_conditioning():
    m = ParetoFunctionalEventMemory(3, state_temperature=.05)
    s = torch.tensor([1., 0., 0.])
    a = torch.tensor([0., 1., 0.])
    m.add(s, a, -1, -1)
    p_match = m.operator(s, a)
    p_mismatch = m.operator(torch.tensor([0., 1., 0.]), a)
    assert p_match[1, 1] < p_mismatch[1, 1] + 1e-5
    assert torch.equal(p_mismatch, torch.eye(3))


def test_action_conditioning():
    m = ParetoFunctionalEventMemory(3)
    s = torch.tensor([1., 0., 0.])
    a = torch.tensor([0., 1., 0.])
    m.add(s, a, -1, -1)
    p_match = m.operator(s, a)
    p_orthogonal = m.operator(s, torch.tensor([0., 0., 1.]))
    assert p_match[1, 1] < p_orthogonal[1, 1]
    weak = m.operator(s, torch.tensor([.2, .98, 0.]))
    assert weak[1, 1] > p_match[1, 1]


def test_operator_is_symmetric_psd_contraction():
    m = ParetoFunctionalEventMemory(5)
    s = torch.randn(5)
    for _ in range(20):
        m.add(s, torch.randn(5), -1, -1)
    p = m.operator(s, torch.randn(5))
    eig = torch.linalg.eigvalsh(p)
    assert torch.allclose(p, p.T, atol=1e-6)
    assert eig.min() >= -1e-5
    assert eig.max() <= 1. + 1e-5


def test_capacity_and_memory_bytes():
    m = ParetoFunctionalEventMemory(8, capacity=3)
    for _ in range(5):
        m.add(torch.randn(8), torch.randn(8), -1, -1)
    assert m.size == 3
    assert m.bytes == 3 * (8 * 4 + 8 * 4 + 1 + 1)


def test_labels_must_be_signed():
    m = ParetoFunctionalEventMemory(2)
    try:
        m.add(torch.ones(2), torch.ones(2), 0, -1)
    except ValueError:
        return
    raise AssertionError("zero label should be rejected")
