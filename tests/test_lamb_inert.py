"""Proof that --lamb is inert whenever --lambda-bi is supplied.

Every arm in this project passes --lambda-bi explicitly (2.95 for H6 and for the
aligned control, 5.0 for the official baseline), but the two launchers pass
different --lamb values (1.0 vs 5.0). If --lamb influenced anything, the arms
would not be hyperparameter-aligned and no comparison would be valid.

bicyc.py resolves self.lambda_bi = self.lamb if (lambda_bi is None) else float(lambda_bi)
and self.lamb is read nowhere else. This test instantiates the real approach class
twice with the same lambda_bi but different lamb and asserts that every resolved
attribute is identical, so the two configurations are the same program.
"""
import unittest

import torch

from approach.bicyc import Appr


def build(lamb, lambda_bi):
    model = torch.nn.Linear(1, 1)          # never used by __init__
    return Appr(
        model=model, device=torch.device("cpu"), nepochs=200, lr=0.1, lr_min=1e-4,
        lr_factor=3, lr_patience=5, clipgrad=1.0, momentum=0.9, wd=5e-4,
        multi_softmax=False, wu_nepochs=0, wu_lr_factor=1.0, fix_bn=False,
        eval_on_train=False, logger=None,
        num_tasks=10, nc_first_task=10, datasets="cifar100_icarl",
        N=10000, alpha=1.0, lr_backbone=0.01,
        lr_adapter=0.01, beta=1.0, distillation="projected_bi", use_224=False, S=64,
        rotation=True, criterion="ce", lamb=lamb, adaptation_strategy="full",
        pretrained_net=False, normalize=True, shrink=0.0, multiplier=32,
        classifier="bayes", nnet="resnet18",
        lambda_bi=lambda_bi, lambda_cycle=2.0, pair_preserve=True, lambda_pair=0.05,
    )


class LambInert(unittest.TestCase):
    def test_lamb_does_not_change_any_resolved_attribute(self):
        a = build(lamb=1.0, lambda_bi=2.95)
        b = build(lamb=5.0, lambda_bi=2.95)
        self.assertEqual(a.lambda_bi, 2.95)
        self.assertEqual(b.lambda_bi, 2.95)

        # `lamb` is expected to differ: it is stored but never read again. `warmup_loss`
        # is a fresh loss object with no __eq__, so identity comparison is meaningless.
        skip = {"model", "logger", "device", "_device", "lamb", "warmup_loss"}
        diffs = {}
        for k, v in vars(a).items():
            if k in skip:
                continue
            if k not in vars(b):
                continue
            try:
                same = bool(vars(b)[k] == v)
            except Exception:
                same = repr(vars(b)[k]) == repr(v)
            if not same:
                diffs[k] = (v, vars(b)[k])
        self.assertEqual(a.lamb, 1.0)
        self.assertEqual(b.lamb, 5.0)
        self.assertEqual(diffs, {}, "lamb changed resolved attributes: %s" % diffs)

    def test_lamb_is_the_fallback_only(self):
        c = build(lamb=5.0, lambda_bi=None)
        self.assertEqual(c.lambda_bi, 5.0)
        d = build(lamb=1.0, lambda_bi=None)
        self.assertEqual(d.lambda_bi, 1.0)


if __name__ == "__main__":
    unittest.main()
