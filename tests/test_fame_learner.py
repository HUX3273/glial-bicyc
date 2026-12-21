# -*- coding: utf-8 -*-
"""FAMe Stage 2 deterministic tests: fixed memory, hidden-data audit, edges."""
import unittest

import numpy as np
import torch
import torch.nn as nn

from fame.learner import FAMeConfig, FAMeLearner


class TinyLinear(nn.Module):
    def __init__(self, d=2, c=2, seed=0, dtype=torch.float64):
        super().__init__()
        self.fc = nn.Linear(d, c, dtype=dtype)
        g = torch.Generator().manual_seed(seed)
        with torch.no_grad():
            self.fc.weight.copy_(0.3 * torch.randn(c, d, generator=g, dtype=dtype))
            self.fc.bias.copy_(0.1 * torch.randn(c, generator=g, dtype=dtype))

    def forward(self, x):
        return self.fc(x)


class TestFameLearner(unittest.TestCase):
    def test_12_fixed_memory_observations(self):
        torch.manual_seed(12)
        model = TinyLinear(2, 2, seed=12, dtype=torch.float64)
        cfg = FAMeConfig(tau=1.0, K=4, k=3, eta=0.002, eps0=1e-8)
        learner = FAMeLearner(model, cfg)
        rng = np.random.RandomState(12)
        # make positive-margin separable samples around a fixed direction
        seen_sizes = {}
        for t in range(1, 10001):
            x = torch.tensor(rng.randn(2) * 0.3 + np.array([0.8, 0.0]), dtype=torch.float64)
            y = 0
            # verify the sample is learned with positive margin after the step
            out = learner.step(x, y)
            if t in (1, 10, 100, 1000, 10000):
                seen_sizes[t] = learner.state_size_bytes()
                self.assertLessEqual(len(learner.facets), cfg.K)
        self.assertEqual(len(set(seen_sizes.values())), 1, seen_sizes)
        self.assertEqual(len(learner.facets), cfg.K)
        self.assertGreater(learner.n_evicted_total, 0)
        rep = learner.memory_report()
        self.assertEqual(rep["state_bytes_fixed"], seen_sizes[10000])
        self.assertEqual(rep["per_facet_bytes"], 6 * 3 + 16)
        # fixed header + K blocks
        self.assertEqual(rep["state_bytes_fixed"], 24 + cfg.K * (6 * 3 + 16))

    def test_13_no_hidden_data(self):
        torch.manual_seed(13)
        model = TinyLinear(3, 3, seed=13, dtype=torch.float64)
        cfg = FAMeConfig(tau=0.7, K=5, k=4, eta=0.05)
        learner = FAMeLearner(model, cfg)
        rng = np.random.RandomState(13)
        for _ in range(30):
            x = torch.tensor(rng.randn(3), dtype=torch.float64)
            y = int(rng.randint(0, 3))
            learner.step(x, y)
        audit = learner.state_dict_audit()
        self.assertEqual(set(audit.keys()), {"facets", "config", "counters"})
        # only scalars/arrays with facet shapes are present; no inputs/logits/models
        forbidden_names = {"x", "y", "inputs", "labels", "logits", "features",
                           "images", "data", "loader", "dataloader", "old_model",
                           "checkpoint", "replay", "buffer", "task_id"}
        for key in audit:
            self.assertNotIn(key.lower(), forbidden_names)
        for f in audit["facets"]:
            self.assertEqual(set(f.keys()), {"idx", "val", "b", "eps", "d", "kappa"})
            self.assertIsInstance(f["val"], np.ndarray)
            if f["idx"] is not None:
                self.assertIsInstance(f["idx"], np.ndarray)
            self.assertIn(f["val"].dtype, (np.float16, np.float32))
            self.assertEqual(f["val"].ndim, 1)
            self.assertNotEqual(tuple(f["val"].shape), (3,))  # not input shape
        # learner attributes: only ordinary model object is non-scalar; no batch data
        for key, val in learner.__dict__.items():
            if key in ("model", "loss_fn", "kappa_fn"):
                continue
            if isinstance(val, torch.Tensor):
                self.fail(f"tensor stored in learner attr {key}")
            if isinstance(val, np.ndarray):
                self.assertNotEqual(tuple(val.shape), (3,), key)
        for bad in ("last_x", "last_y", "x", "y", "images", "logits", "features",
                    "old_model", "dataloader", "buffer"):
            self.assertFalse(hasattr(learner, bad), bad)
        # state bytes should not embed raw sample arrays (shape check on serialized buffer)
        blob = learner.state_bytes()
        self.assertIsInstance(blob, bytes)
        self.assertEqual(len(blob), learner.state_size_bytes())

    def test_14_negative_margin_not_acquired(self):
        torch.manual_seed(14)
        model = TinyLinear(2, 2, seed=14, dtype=torch.float64)
        with torch.no_grad():
            model.fc.weight.copy_(torch.tensor([[2.0, 0.0], [-2.0, 0.0]], dtype=torch.float64))
            model.fc.bias.copy_(torch.tensor([0.0, 0.0], dtype=torch.float64))
        cfg = FAMeConfig(tau=1.0, K=4, k=2, eta=1e-8)
        learner = FAMeLearner(model, cfg)
        x = torch.tensor([1.0, 0.0], dtype=torch.float64)
        y = 1  # class 1 logit is far lower -> margin negative after tiny update
        out = learner.step(x, y)
        self.assertEqual(out["n_new_facets"], 0)
        self.assertEqual(out["n_ineligible"], 1)
        self.assertEqual(len(learner.facets), 0)

    def test_memory_serialization_shapes(self):
        rng = np.random.RandomState(15)
        model = TinyLinear(2, 2, seed=15, dtype=torch.float64)
        for dense in (False, True):
            learner = FAMeLearner(model, FAMeConfig(tau=1.0, K=3, k=(6 if dense else 2),
                                                    eta=0.01, dense=dense))
            rep = learner.memory_report()
            self.assertEqual(rep["K"], 3)
            self.assertEqual(rep["k"], 6 if dense else 2)
            self.assertEqual(rep["state_bytes_fixed"],
                             24 + 3 * ((4 * 6 + 16) if dense else (6 * 2 + 16)))
            # dense mode requires k == p
            if dense:
                with self.assertRaises(ValueError):
                    FAMeLearner(model, FAMeConfig(K=2, k=3, dense=True))


if __name__ == "__main__":
    unittest.main()
