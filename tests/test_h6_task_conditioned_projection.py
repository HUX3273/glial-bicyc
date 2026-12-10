import random
import unittest
from types import SimpleNamespace

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from approach.bicyc_lebt_apg import Appr, build_task_conditioned_projection


def _legacy_t10(old, new, task_k=8, temperature=0.1, base=0.75):
    old_n = torch.nn.functional.normalize(old.float(), p=2, dim=1)
    new_n = torch.nn.functional.normalize(new.float(), p=2, dim=1)
    sim = new_n @ old_n.t()
    n_tasks = old.shape[0] // 10
    risk = sim.max(0).values.reshape(n_tasks, 10).max(1).values
    weights = torch.softmax(risk / temperature, 0) * float(n_tasks)
    P = torch.eye(old.shape[1], dtype=torch.float32)
    ranks = []
    lambdas = []
    for u in range(n_tasks):
        M = old[u * 10:(u + 1) * 10].float()
        M = M - M.mean(0, keepdim=True)
        _, _, vh = torch.linalg.svd(M, full_matrices=False)
        k = min(task_k, vh.shape[0])
        Q = vh[:k].t()
        lam = min(1.0, max(0.0, float(base) * float(weights[u])))
        ranks.append(k)
        lambdas.append(lam)
        P = P - lam * (Q @ Q.t())
    P = 0.5 * (P + P.t())
    eig, vec = torch.linalg.eigh(P)
    P = (vec * eig.clamp(0.0, 1.0)) @ vec.t()
    return P, ranks, lambdas


class H6TaskConditionedProjectionTests(unittest.TestCase):
    def setUp(self):
        g = torch.Generator().manual_seed(20261210)
        self.old = torch.randn(30, 64, generator=g)
        self.new = torch.randn(10, 64, generator=g)

    def test_t10_matches_legacy_equal_partition(self):
        actual, _, lambdas, records = build_task_conditioned_projection(
            self.old, self.new, [0, 10, 20, 30], 64,
            task_k=8, temperature=0.1, total_rank_strength=0.75,
        )
        expected, ranks, legacy_lambdas = _legacy_t10(self.old, self.new)
        self.assertEqual([r["rank"] for r in records], ranks)
        self.assertEqual(len(lambdas), 3)
        self.assertLess(float((actual - expected).abs().max()), 1e-5)
        for a, b in zip(lambdas, legacy_lambdas):
            self.assertAlmostEqual(a, b, places=5)

    def test_t20_uses_true_five_class_task_boundaries(self):
        old = self.old[:20]
        P, bases, lambdas, records = build_task_conditioned_projection(
            old, self.new, [0, 5, 10, 15, 20], 64,
            task_k=8, temperature=0.1, total_rank_strength=0.75,
        )
        self.assertEqual(len(records), 4)
        self.assertEqual([r["end"] - r["start"] for r in records], [5, 5, 5, 5])
        self.assertEqual([r["rank"] for r in records], [4, 4, 4, 4])
        self.assertEqual([tuple(q.shape) for q in bases], [(64, 4)] * 4)
        eig = torch.linalg.eigvalsh(P)
        self.assertGreaterEqual(float(eig.min()), -1e-5)
        self.assertLessEqual(float(eig.max()), 1.0 + 1e-5)

    def test_unequal_task_sizes_preserve_rank_weighted_budget(self):
        old = self.old[:29]
        P, _, lambdas, records = build_task_conditioned_projection(
            old, self.new, [0, 12, 17, 29], 64,
            task_k=8, temperature=1.0, total_rank_strength=0.1,
        )
        self.assertIsNotNone(P)
        self.assertEqual([r["rank"] for r in records], [8, 4, 8])
        actual_budget = sum(lam * rec["rank"] for lam, rec in zip(lambdas, records))
        expected_budget = 0.1 * sum(r["rank"] for r in records)
        self.assertAlmostEqual(actual_budget, expected_budget, places=5)

    def test_bad_offsets_fail_closed(self):
        with self.assertRaises(ValueError):
            build_task_conditioned_projection(
                self.old, self.new, [0, 10, 29], 64,
            )


    def test_probe_restores_rng_generators_and_model_mode(self):
        class IdentityModel(torch.nn.Module):
            def forward(self, x):
                return x

        obj = SimpleNamespace()
        obj.model = IdentityModel()
        obj.model.train()
        obj.device = "cpu"
        obj.means = torch.randn(20, 64)
        obj.task_offset = [0, 10, 20]
        obj.S = 64
        obj.task_k = 8
        obj.task_temp = 0.1
        obj.task_proj_base = 0.75

        data_gen = torch.Generator().manual_seed(1234)
        images = torch.randn(64, 64, generator=data_gen)
        labels = torch.tensor([20, 21, 22, 23] * 16)
        loader_gen = torch.Generator().manual_seed(5678)
        loader = DataLoader(
            TensorDataset(images, labels), batch_size=16, shuffle=True,
            generator=loader_gen, num_workers=0,
        )

        py_before = random.getstate()
        np_before = np.random.get_state()
        torch_before = torch.get_rng_state().clone()
        loader_before = loader_gen.get_state().clone()
        cuda_before = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
        mode_before = obj.model.training

        Appr._build_task_conditioned_basis(obj, 2, loader)

        py_after = random.getstate()
        np_after = np.random.get_state()
        torch_after = torch.get_rng_state()
        loader_after = loader_gen.get_state()
        cuda_after = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None

        self.assertEqual(py_before, py_after)
        self.assertEqual(np_before[0], np_after[0])
        self.assertTrue(np.array_equal(np_before[1], np_after[1]))
        self.assertEqual(np_before[2:], np_after[2:])
        self.assertTrue(torch.equal(torch_before, torch_after))
        self.assertTrue(torch.equal(loader_before, loader_after))
        self.assertEqual(mode_before, obj.model.training)
        if cuda_before is not None:
            self.assertEqual(len(cuda_before), len(cuda_after))
            self.assertTrue(all(torch.equal(a, b) for a, b in zip(cuda_before, cuda_after)))
        self.assertIsNotNone(obj._task_p)
        self.assertEqual(len(obj._task_records), 2)

    def test_single_old_task_has_no_task_competition(self):
        P, bases, lambdas, records = build_task_conditioned_projection(
            self.old[:10], self.new, [0, 10], 64,
        )
        self.assertIsNone(P)
        self.assertEqual(bases, [])
        self.assertEqual(lambdas, [])
        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
