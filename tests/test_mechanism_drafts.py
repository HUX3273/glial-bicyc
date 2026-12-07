"""Behavior tests for the first six independent FSCCL-61 learner drafts."""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from approach.glia61.action_schema import BASE_FULL_VEC
from approach.glia61.transition import Transition61
from approach.glia61.mechanisms import (
    M01PredictiveFunctionalState, M02OutcomeContrastiveStates,
    M03KoopmanFunctionalMemory, M04HierarchicalFunctionalContext,
    M05FunctionalTransitionGraph, M06DelayedFunctionalCredit,
)


def transition(i, good=True):
    x = np.sin(np.arange(32, dtype=np.float64) * 0.11 + i * 0.07)
    xn = x + 0.01 * np.cos(np.arange(32, dtype=np.float64) * 0.13 + i)
    action = np.asarray(BASE_FULL_VEC, dtype=np.float64).copy()
    action[0] = 1.05
    y = np.asarray([0.15 if good else -0.10,
                    0.12 if good else -0.18,
                    0.25, 0.01, 0.0], dtype=np.float64)
    return Transition61(
        state=x, action=action, reward=float(y[0] + y[1] - 0.0005),
        next_state=xn, outcome=y, arm="R61-M-DRAFT",
        info={"outcome_kind": "training_batch_proxy",
              "jacobian_semantics": "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
              "feature_gradient_semantics": "current_batch_total_loss_gradient_wrt_feature_mean_v1",
              "kd_feature_gradient_semantics": "current_batch_kd_gradient_wrt_feature_mean_v1",
              "layer_action_regularizer": 0.0},
        layer_signals={k: {} for k in
                       ("layer1", "layer2", "layer3", "layer4")},
        class_signals={}, gradient_sketch=None,
    )


class IndependentMechanismDraftTest(unittest.TestCase):
    def setUp(self):
        self.classes = [
            M01PredictiveFunctionalState, M02OutcomeContrastiveStates,
            M03KoopmanFunctionalMemory, M04HierarchicalFunctionalContext,
            M05FunctionalTransitionGraph, M06DelayedFunctionalCredit,
        ]

    def test_all_six_produce_finite_bounded_actions_and_learn(self):
        for cls in self.classes:
            with self.subTest(mechanism=cls.mechanism_id):
                p = cls(seed=13, lr=0.02, eps=0.01)
                before = {}
                if cls is M01PredictiveFunctionalState:
                    before["enc"] = p.enc.copy()
                elif cls is M02OutcomeContrastiveStates:
                    before["embed"] = p.embed.copy()
                elif cls is M03KoopmanFunctionalMemory:
                    before["theta"] = p.theta.copy()
                elif cls is M04HierarchicalFunctionalContext:
                    before["parents"] = len(p.parents)
                elif cls is M05FunctionalTransitionGraph:
                    before["edges"] = len(p.edges)
                elif cls is M06DelayedFunctionalCredit:
                    before["actor"] = p.actor_w.copy()
                for i in range(24):
                    state = transition(i, good=(i % 2 == 0)).state
                    action = p.act(state)
                    self.assertTrue(np.isfinite([
                        action["distill_mult"], action["apg_blend"],
                        action["lr_mult"]]).all())
                    self.assertTrue(0.10 <= action["distill_mult"] <= 1.50)
                    self.assertTrue(0.0 <= action["apg_blend"] <= 1.0)
                    self.assertTrue(0.50 <= action["lr_mult"] <= 1.50)
                    if "layer_scales" in action:
                        scales = np.asarray(action["layer_scales"])
                        self.assertTrue(np.all((scales >= 0.5) & (scales <= 1.5)))
                        self.assertAlmostEqual(float(scales.mean()), 1.0, places=8)
                    p.observe(transition(i, good=(i % 2 == 0)))
                self.assertEqual(len(p.memory.slow), 24)
                if cls is M01PredictiveFunctionalState:
                    self.assertGreater(np.linalg.norm(p.enc - before["enc"]), 0.0)
                elif cls is M02OutcomeContrastiveStates:
                    self.assertEqual(sum(p.counts.values()), 24)
                    self.assertGreater(np.linalg.norm(p.prototypes[0] -
                                                      p.prototypes[1]), 0.0)
                elif cls is M03KoopmanFunctionalMemory:
                    self.assertGreater(np.linalg.norm(p.theta - before["theta"]), 0.0)
                elif cls is M04HierarchicalFunctionalContext:
                    self.assertGreater(len(p.parents), before["parents"])
                    self.assertGreater(sum(len(n["leaves"]) for n in p.parents), 0)
                elif cls is M05FunctionalTransitionGraph:
                    self.assertGreater(len(p.edges), before["edges"])
                elif cls is M06DelayedFunctionalCredit:
                    self.assertGreater(np.linalg.norm(p.eligibility), 0.0)
                    self.assertGreater(np.linalg.norm(p.actor_w - before["actor"]), 0.0)

    def test_functional_memory_survives_task_boundary(self):
        p = M06DelayedFunctionalCredit(seed=5, eps=0.01)
        for i in range(3):
            p.act(transition(i).state)
            p.observe(transition(i))
        n = len(p.memory.slow)
        trace = p.eligibility.copy()
        p.on_task_boundary()
        self.assertEqual(len(p.memory.slow), n)
        np.testing.assert_array_equal(p.eligibility, trace)


if __name__ == "__main__":
    unittest.main()
