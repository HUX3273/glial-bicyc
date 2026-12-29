import torch
import torch.nn.functional as F

from approach.h6_functional_innovation import (
    empirical_ce_fisher,
    functional_innovation_reinvestment,
    old_readout_margin_fisher,
)


def _fixture(batch=12, classes=5, dim=8):
    torch.manual_seed(17)
    x = torch.randn(batch, dim)
    head = torch.nn.Linear(dim, classes, bias=False)
    y = torch.randint(0, classes, (batch,))
    logits = head(x)
    return x, head, y, logits


def test_old_margin_fisher_is_psd_and_class_permutation_invariant():
    torch.manual_seed(3)
    means = torch.randn(9, 8)
    a = torch.randn(9, 8, 8)
    precision = a @ a.transpose(1, 2) + 0.2 * torch.eye(8)
    f1, s1 = old_readout_margin_fisher(means, precision, normalize=True)
    order = torch.randperm(9)
    f2, s2 = old_readout_margin_fisher(means[order], precision[order], normalize=True)
    assert torch.isfinite(f1).all()
    assert torch.allclose(f1, f1.T, atol=1e-6)
    assert torch.linalg.eigvalsh(f1).min() >= -1e-6
    assert torch.allclose(f1, f2, atol=2e-5, rtol=2e-5)
    assert s1["fnir_old_rank"] == s2["fnir_old_rank"]


def test_empirical_ce_feature_gradient_matches_autograd():
    x, head, y, logits = _fixture()
    x.requires_grad_(True)
    logits = head(x)
    loss = F.cross_entropy(logits, y, reduction="mean", label_smoothing=0.0)
    actual = torch.autograd.grad(loss, x)[0]
    per_example, fisher = empirical_ce_fisher(logits, y, head.weight)
    assert torch.allclose(actual, per_example / x.shape[0], atol=1e-6, rtol=1e-5)
    assert torch.allclose(fisher, fisher.T, atol=1e-6)
    assert torch.linalg.eigvalsh(fisher).min() >= -1e-6


def test_identity_apg_returns_exact_zero_correction():
    x, head, y, logits = _fixture()
    per_example, _ = empirical_ce_fisher(logits, y, head.weight)
    raw = per_example / x.shape[0]
    old = torch.eye(x.shape[1])
    correction, stats = functional_innovation_reinvestment(
        raw, logits, y, head.weight, torch.eye(x.shape[1]), old)
    assert torch.equal(correction, torch.zeros_like(correction))
    assert stats["fnir_active"] == 0.0


def test_reinvestment_is_bounded_and_stays_in_attenuated_apg_subspace():
    x, head, y, logits = _fixture(dim=8)
    per_example, _ = empirical_ce_fisher(logits, y, head.weight)
    raw = per_example / x.shape[0]
    p = torch.diag(torch.tensor([0.5, 1.4, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]))
    routed = raw @ p.T
    correction, stats = functional_innovation_reinvestment(
        routed, logits, y, head.weight, p, torch.eye(8))
    assert torch.isfinite(correction).all()
    assert correction.norm() <= (raw - routed).norm() + 1e-6
    # Only the first feature axis is attenuated; all amplified/identity axes
    # must remain untouched even after generalized-metric mixing.
    assert torch.allclose(correction[:, 1:], torch.zeros_like(correction[:, 1:]), atol=1e-6)
    assert ((raw * correction).sum(dim=1) >= -1e-7).all()
    assert stats["fnir_route_match_rel"] < 1e-5


def test_nonsymmetric_apg_and_route_mismatch_fail_closed():
    x, head, y, logits = _fixture(dim=8)
    per_example, _ = empirical_ce_fisher(logits, y, head.weight)
    raw = per_example / x.shape[0]
    old = torch.eye(8)
    p = torch.eye(8)
    p[0, 1] = 0.2
    correction, stats = functional_innovation_reinvestment(
        raw, logits, y, head.weight, p, old)
    assert torch.equal(correction, torch.zeros_like(correction))
    assert stats["fnir_active"] == 0.0

    p = 0.5 * torch.eye(8)
    wrong_routed = raw
    correction, stats = functional_innovation_reinvestment(
        wrong_routed, logits, y, head.weight, p, old)
    assert torch.equal(correction, torch.zeros_like(correction))
    assert stats["fnir_route_match_rel"] > 2e-3
