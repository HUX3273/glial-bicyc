"""Independent FSCCL-61 mechanism learners M01-M06.

Each class owns a different state representation or memory update rule.  The
registry intentionally remains fail-closed until all twenty mechanisms pass
their own behavior tests and the blocked mechanisms receive their prerequisites.
"""
from __future__ import annotations

from collections import deque
import numpy as np

from .mechanism_base import IndependentMechanism61, MechanismPrerequisiteError
from .action_schema import project_layer_scales
from .base import BASE_ACTION


class M01PredictiveFunctionalState(IndependentMechanism61):
    mechanism_id = "M01"
    name = "R61-M01"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.latent_dim = 8
        self.enc = self.rng.normal(0.0, 0.035, (32, 8))
        self.enc_bias = np.zeros(8)
        self.dec = self.rng.normal(0.0, 0.015, (8, 37))
        self.pred_error = 1.0

    def act(self, state):
        x = self.normalize_state(state)
        z = np.tanh(x @ self.enc + self.enc_bias)
        pred = z @ self.dec
        self.last_prediction = pred.copy()
        yhat = pred[32:]
        acq, ret, eff = yhat[:3]
        uncertainty = min(2.0, self.pred_error)
        signal = np.zeros(7)
        signal[0] = max(0.0, -ret) + 0.1 * uncertainty
        signal[1] = max(0.0, -ret + 0.5 * acq)
        signal[2] = max(0.0, 0.15 - eff) + 0.1 * uncertainty
        signal[3:7] = np.asarray([max(0.0, -ret)] * 4) * 0.15
        self.last_hooks = ["predictive_state_encode", "predictive_outcome_read"]
        return self.action_from_signal(signal, use_layers=True)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        xn = self.normalize_state(tr.next_state)
        target = np.concatenate((xn, self.outcome(tr)))
        z = np.tanh(x @ self.enc + self.enc_bias)
        pred = z @ self.dec
        err = np.clip(pred - target, -5.0, 5.0)
        self.pred_error = 0.95 * self.pred_error + 0.05 * float(np.mean(err ** 2))
        grad_z = self.dec @ err
        grad_pre = grad_z * (1.0 - z * z)
        rate = min(0.02, max(1e-4, self.lr * 0.25))
        self.dec -= rate * np.outer(z, err)
        self.enc -= rate * np.outer(x, grad_pre)
        self.enc_bias -= rate * grad_pre
        super().observe(tr)


class M02OutcomeContrastiveStates(IndependentMechanism61):
    mechanism_id = "M02"
    name = "R61-M02"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.embed = self.rng.normal(0.0, 0.04, (32, 8))
        self.prototypes = {0: np.zeros(8), 1: np.zeros(8)}
        self.counts = {0: 0, 1: 0}
        self.examples = deque(maxlen=384)
        self.margin = 0.8

    def _label(self, y):
        return int(float(y[1]) + 0.5 * float(y[0]) > 0.0)

    def act(self, state):
        x = self.normalize_state(state)
        z = np.tanh(x @ self.embed)
        available = [k for k in (0, 1) if self.counts[k] > 0]
        if not available:
            self.last_hooks = ["outcome_contrastive_cold_start"]
            return dict(BASE_ACTION)
        logits = np.asarray([
            -np.linalg.norm(z - self.prototypes[k]) /
            max(0.25, 1.0 / np.sqrt(self.counts[k])) for k in available
        ])
        logits -= logits.max()
        probs = np.exp(logits)
        probs /= probs.sum()
        p_good = float(sum(p for p, k in zip(probs, available) if k == 1))
        risk = 1.0 - p_good
        signal = np.asarray([0.8 * risk, 0.5 * risk, 0.2 * risk])
        self.last_hooks = ["outcome_prototype_retrieval"]
        return self.action_from_signal(signal)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        z = np.tanh(x @ self.embed)
        y = self.outcome(tr)
        label = self._label(y)
        dose = float(np.linalg.norm(self.action_delta(tr)))
        matched = [e for e in self.examples if abs(e[2] - dose) <= 0.08]
        positives = [e[0] for e in matched if e[1] == label]
        negatives = [e[0] for e in matched if e[1] != label]
        if positives and negatives:
            pos = np.mean(positives, axis=0)
            neg = np.mean(negatives, axis=0)
            g = (z - pos)
            dneg = z - neg
            dn = max(1e-8, float(np.linalg.norm(dneg)))
            if dn < self.margin:
                g -= 0.5 * (self.margin - dn) * dneg / dn
            pre = np.arctanh(np.clip(z, -0.999, 0.999))
            self.embed -= min(0.01, self.lr * 0.1) * np.outer(x, g * (1.0 - z * z))
        n = self.counts[label]
        self.prototypes[label] = (
            (self.prototypes[label] * n + z) / float(n + 1)
        )
        self.counts[label] = n + 1
        self.examples.append((z.copy(), label, dose))
        super().observe(tr)


class M03KoopmanFunctionalMemory(IndependentMechanism61):
    mechanism_id = "M03"
    name = "R61-M03"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        q, _ = np.linalg.qr(self.rng.normal(size=(32, 8)))
        self.proj = q[:, :8]
        self.theta = np.zeros((64, 13), dtype=np.float64)
        self.cov = np.eye(64, dtype=np.float64) * 8.0
        self.forgetting = 0.995

    def _phi(self, x, action):
        z = np.asarray(x) @ self.proj
        da = np.asarray(action) - np.asarray(
            [1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0])
        return np.concatenate([z] + [float(v) * z for v in da])

    def act(self, state):
        x = self.normalize_state(state)
        base = np.asarray([1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0])
        candidates = [base.copy()]
        for i, delta in ((0, 0.10), (1, 0.06), (2, 0.08)):
            for sign in (-1.0, 1.0):
                v = base.copy()
                v[i] += sign * delta
                candidates.append(v)
        for i in range(3, 7):
            for sign in (-1.0, 1.0):
                v = base.copy()
                v[i] += sign * 0.08
                v[3:7] = project_layer_scales(v[3:7])
                candidates.append(v)
        scored = []
        for v in candidates:
            pred = self._phi(x, v) @ self.theta
            y = pred[8:]
            dose = float(np.linalg.norm(v - base))
            phi = self._phi(x, v)
            uncertainty = float(np.sqrt(max(0.0, phi @ self.cov @ phi)))
            score = float(y[0] + y[1] + 0.1 * y[2] - 0.02 * abs(y[3])
                          - 0.01 * dose * dose + 0.005 * uncertainty)
            scored.append((score, v))
        best = max(scored, key=lambda p: p[0])[1]
        self.last_prediction = max(scored, key=lambda p: p[0])[0]
        self.last_hooks = ["koopman_operator_rollout"]
        return self.action_from_full(best)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        xn = self.normalize_state(tr.next_state)
        z_next = xn @ self.proj
        target = np.concatenate((z_next, self.outcome(tr)))
        phi = self._phi(x, tr.action)
        pphi = self.cov @ phi
        den = self.forgetting + float(phi @ pphi)
        gain = pphi / max(1e-9, den)
        err = target - phi @ self.theta
        self.theta += np.outer(gain, err)
        self.cov = (self.cov - np.outer(gain, phi @ self.cov)) / self.forgetting
        self.cov = 0.5 * (self.cov + self.cov.T)
        super().observe(tr)


class M04HierarchicalFunctionalContext(IndependentMechanism61):
    mechanism_id = "M04"
    name = "R61-M04"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.parents = []
        self.max_parents = 8
        self.max_leaves = 8

    @staticmethod
    def _new_node(x):
        return {"center": x.copy(), "count": 0,
                "action": np.asarray([1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0]),
                "outcome": np.zeros(5), "leaves": []}

    def _parent(self, coarse, create=False):
        if not self.parents:
            if create:
                self.parents.append(self._new_node(coarse))
            return None if not self.parents else self.parents[0]
        d = [np.linalg.norm(p["center"] - coarse) for p in self.parents]
        i = int(np.argmin(d))
        if create and d[i] > 2.5 and len(self.parents) < self.max_parents:
            p = self._new_node(coarse)
            self.parents.append(p)
            return p
        return self.parents[i]

    def _leaf(self, parent, x, create=False):
        leaves = parent["leaves"]
        if not leaves:
            if create:
                leaf = self._new_node(x)
                leaves.append(leaf)
                return leaf
            return None
        d = [np.linalg.norm(l["center"] - x) / np.sqrt(32.0) for l in leaves]
        i = int(np.argmin(d))
        if create and d[i] > 1.8 and len(leaves) < self.max_leaves:
            leaf = self._new_node(x)
            leaves.append(leaf)
            return leaf
        return leaves[i]

    @staticmethod
    def _update_node(node, x, action, outcome):
        n = node["count"]
        rate = 1.0 / float(n + 1)
        node["center"] += rate * (x - node["center"])
        node["action"] += rate * (action - node["action"])
        node["outcome"] += rate * (outcome - node["outcome"])
        node["count"] = n + 1

    def act(self, state):
        x = self.normalize_state(state)
        parent = self._parent(x[::4], create=False)
        if parent is None:
            self.last_hooks = ["hierarchical_context_cold_start"]
            return dict(BASE_ACTION)
        leaf = self._leaf(parent, x, create=False)
        pa = parent["action"]
        if leaf is None or leaf["count"] == 0:
            chosen = pa
        else:
            weight = leaf["count"] / float(leaf["count"] + 4)
            chosen = weight * leaf["action"] + (1.0 - weight) * pa
        chosen = chosen + self.rng.normal(0.0, self.exploration_scale, 7)
        self.last_hooks = ["hierarchical_parent_retrieval", "hierarchical_leaf_retrieval"]
        return self.action_from_full(chosen)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        a = np.asarray(tr.action, dtype=np.float64)
        y = self.outcome(tr)
        parent = self._parent(x[::4], create=True)
        leaf = self._leaf(parent, x, create=True)
        self._update_node(parent, x[::4], a, y)
        self._update_node(leaf, x, a, y)
        super().observe(tr)


class M05FunctionalTransitionGraph(IndependentMechanism61):
    mechanism_id = "M05"
    name = "R61-M05"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        q, _ = np.linalg.qr(self.rng.normal(size=(32, 8)))
        self.proj = q[:, :8]
        self.nodes = []
        self.edges = {}
        self.max_nodes = 64

    def _node(self, x, create=False):
        z = x @ self.proj
        if not self.nodes:
            if create:
                self.nodes.append({"center": z.copy(), "count": 0})
                return 0
            return None
        d = [np.linalg.norm(n["center"] - z) for n in self.nodes]
        i = int(np.argmin(d))
        if create and d[i] > 1.5 and len(self.nodes) < self.max_nodes:
            self.nodes.append({"center": z.copy(), "count": 0})
            return len(self.nodes) - 1
        n = self.nodes[i]
        n["count"] += 1
        n["center"] += (z - n["center"]) / float(n["count"] + 1)
        return i

    def act(self, state):
        x = self.normalize_state(state)
        src = self._node(x, create=False)
        choices = [(k, e) for k, e in self.edges.items() if k[0] == src]
        if not choices:
            exploratory = np.asarray(
                [1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float64)
            exploratory[:3] += self.rng.normal(
                0.0, self.exploration_scale, 3)
            self.last_hooks = ["functional_transition_graph_exploration"]
            return self.action_from_full(exploratory)
        key, edge = max(choices, key=lambda kv: (
            kv[1]["outcome"][0] + kv[1]["outcome"][1]
            + 0.1 * kv[1]["outcome"][2] - 0.01 * kv[1]["dose"]))
        self.last_hooks = ["functional_transition_out_edge_retrieval"]
        return self.action_from_full(edge["action"])

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        xn = self.normalize_state(tr.next_state)
        src = self._node(x, create=True)
        dst = self._node(xn, create=True)
        key = (src, dst)
        edge = self.edges.get(key)
        a = np.asarray(tr.action, dtype=np.float64)
        y = self.outcome(tr)
        if edge is None:
            self.edges[key] = {"count": 1, "action": a.copy(),
                               "outcome": y.copy(),
                               "dose": float(np.linalg.norm(self.action_delta(tr)))}
        else:
            n = edge["count"]
            edge["action"] += (a - edge["action"]) / float(n + 1)
            edge["outcome"] += (y - edge["outcome"]) / float(n + 1)
            edge["dose"] += (float(np.linalg.norm(self.action_delta(tr))) -
                             edge["dose"]) / float(n + 1)
            edge["count"] = n + 1
        super().observe(tr)


class M06DelayedFunctionalCredit(IndependentMechanism61):
    mechanism_id = "M06"
    name = "R61-M06"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.gamma = 0.97
        self.lam = 0.90
        self.eligibility = np.zeros(39)
        self.value_w = np.zeros(39)
        self.actor_w = self.rng.normal(0.0, 0.004, (39, 7))
        self.pending_phi = None

    def _phi(self, state, action_delta=None):
        x = self.normalize_state(state)
        d = np.zeros(7) if action_delta is None else np.asarray(action_delta)
        return np.concatenate((x, d))

    def act(self, state):
        phi = self._phi(state)
        signal = phi @ self.actor_w
        if self.eps > 0:
            signal = signal + self.rng.normal(0.0, self.exploration_scale, 7)
        self.pending_phi = phi.copy()
        self.last_hooks = ["eligibility_trace_read"]
        return self.action_from_signal(signal, use_layers=True)

    def observe(self, tr):
        phi = self.pending_phi
        if phi is None:
            phi = self._phi(tr.state, self.action_delta(tr))
        next_phi = self._phi(tr.next_state)
        value = float(phi @ self.value_w)
        next_value = float(next_phi @ self.value_w)
        td = float(tr.reward) + self.gamma * next_value - value
        self.eligibility = self.gamma * self.lam * self.eligibility + phi
        rate = min(0.01, max(1e-5, self.lr * 0.1))
        self.value_w += rate * td * self.eligibility
        da = self.action_delta(tr)
        self.actor_w += rate * td * np.outer(self.eligibility, da)
        self.pending_phi = None
        super().observe(tr)


# M07-M20 are intentionally not registered until their own independent
# computational paths, prerequisites and behavior tests are implemented.
UNIMPLEMENTED_IDS = tuple("M%02d" % i for i in range(7, 21))


def build_mechanism61(arm: str, seed: int = 0, lr: float = 0.02,
                      eps: float = 0.0):
    key = str(arm).strip().upper()
    mid = key[4:7] if key.startswith("R61-M") else ""
    if key != "R61-" + mid:
        raise KeyError("unknown FSCCL-61 mechanism arm %r" % key)
    from . import mechanism_advanced as advanced
    classes = {
        "M01": M01PredictiveFunctionalState,
        "M02": M02OutcomeContrastiveStates,
        "M03": M03KoopmanFunctionalMemory,
        "M04": M04HierarchicalFunctionalContext,
        "M05": M05FunctionalTransitionGraph,
        "M06": M06DelayedFunctionalCredit,
        "M07": advanced.M07CausalMicroIntervention,
        "M08": advanced.M08ClassFunctionalHazard,
        "M09": advanced.M09SparseFunctionalCollisionRepair,
        "M10": advanced.M10FunctionalJacobianDamagePredictor,
        "M11": advanced.M11FunctionalNullspaceProtection,
        "M12": advanced.M12LayerwiseFunctionalConsequence,
        "M13": advanced.M13AcquisitionPlateauPredictor,
        "M14": advanced.M14ClassAcquisitionElasticity,
        "M15": advanced.M15FunctionalGradientNovelty,
        "M16": advanced.M16RetentionAcquisitionPareto,
        "M17": advanced.M17PredictiveFunctionalMPC,
        "M18": advanced.M18StateConditionedMetaplasticity,
        "M19": advanced.M19LEBTAPGChannelArbitration,
        "M20": advanced.M20CrossStateFunctionalTransfer,
    }
    if mid in classes:
        return classes[mid](seed=seed, lr=lr, eps=eps)
    raise KeyError("unknown FSCCL-61 mechanism %r" % mid)
