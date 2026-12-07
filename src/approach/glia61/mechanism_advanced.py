"""Independent FSCCL-61 mechanisms with causal, hazard and sparse memories."""
from __future__ import annotations
from collections import deque
import numpy as np

from .mechanism_base import IndependentMechanism61
from .base import BASE_ACTION


_BASE7 = np.asarray([1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0])


def _basis7():
    b = np.eye(7, dtype=np.float64)
    for j in range(4):
        v = np.zeros(7)
        v[3:7] = -0.25
        v[3 + j] += 1.0
        b[3 + j] = v / max(1e-8, np.linalg.norm(v))
    return b


class M07CausalMicroIntervention(IndependentMechanism61):
    mechanism_id = "M07"
    name = "R61-M07"
    required_hooks = ("causal_micro_intervention",)

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.basis = _basis7()
        self.ledger = deque(maxlen=1024)
        self.paired_counts = np.zeros(7, dtype=np.int64)
        self.effects = np.zeros(7, dtype=np.float64)
        self.pending_probe = None
        self.last_intervention_record = None
        self.delta = np.asarray([0.025, 0.02, 0.025, 0.035, 0.035, 0.035, 0.035])

    def _paired_effect(self, dim, state):
        rows = [r for r in self.ledger if r["dim"] == dim
                and np.linalg.norm(r["state"] - state) < 1.5]
        pos = [r for r in rows if r["dose"] > 0]
        neg = [r for r in rows if r["dose"] < 0]
        if len(pos) < 1 or len(neg) < 1:
            return None
        mp = float(np.mean([r["utility"] for r in pos]))
        mn = float(np.mean([r["utility"] for r in neg]))
        dp = float(np.mean([r["dose"] for r in pos]))
        dn = float(np.mean([r["dose"] for r in neg]))
        if abs(dp - dn) < 1e-5:
            return None
        return (mp - mn) / (dp - dn)

    def act(self, state):
        x = self.normalize_state(state)
        uncertainty = 1.0 / np.sqrt(self.paired_counts.astype(np.float64) + 1.0)
        # Thompson-style stochastic allocation: the next probe is selected by
        # posterior uncertainty, not a task/epoch schedule or fixed dimension cycle.
        logits = uncertainty - 0.05 * np.abs(self.effects)
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        dim = int(self.rng.choice(7, p=probs))
        sign = int(self.rng.choice([-1, 1]))
        dose = float(self.delta[dim])
        vec = _BASE7 + sign * dose * self.basis[dim]
        self.pending_probe = {
            "dim": dim, "sign": sign, "requested_dose": dose,
            "propensity": 0.5, "state": x.copy(),
        }
        self.last_intervention_record = {
            "dimension": dim, "sign": sign, "requested_dose": dose,
            "propensity": 0.5, "policy": "uncertainty_weighted_symmetric_probe",
        }
        self.last_hooks = ["causal_micro_intervention"]
        return self.action_from_full(vec)

    def observe(self, tr):
        if self.pending_probe is not None:
            p = self.pending_probe
            actual = np.asarray(tr.action, dtype=np.float64) - _BASE7
            dose = float(actual @ self.basis[p["dim"]])
            self.ledger.append({
                "state": p["state"].copy(), "dim": p["dim"], "dose": dose,
                "utility": float(tr.outcome[0] + tr.outcome[1]),
                "propensity": float(p["propensity"]),
            })
            effect = self._paired_effect(p["dim"], p["state"])
            if effect is not None and np.isfinite(effect):
                n = self.paired_counts[p["dim"]]
                self.effects[p["dim"]] += (effect - self.effects[p["dim"]]) / float(n + 1)
                self.paired_counts[p["dim"]] = n + 1
            self.pending_probe = None
        super().observe(tr)


class M08ClassFunctionalHazard(IndependentMechanism61):
    mechanism_id = "M08"
    name = "R61-M08"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.classes = {}
        self.hazard_decay = 0.90

    def act(self, state):
        risks = [v["hazard"] for v in self.classes.values() if v["count"] > 1]
        if not risks:
            self.last_hooks = ["class_hazard_cold_start"]
            return dict(BASE_ACTION)
        risk = float(np.clip(0.7 * np.mean(risks) + 0.3 * max(risks), 0.0, 1.0))
        signal = np.asarray([0.9 * risk, 0.65 * risk, -0.25 * risk])
        self.last_hooks = ["class_wise_functional_hazard_read"]
        return self.action_from_signal(signal)

    def observe(self, tr):
        for class_id, rec in (tr.class_signals or {}).items():
            margin = float(rec.get("logit_margin_mean", 0.0))
            accuracy = float(rec.get("accuracy", 0.0))
            old = self.classes.get(str(class_id))
            if old is None:
                self.classes[str(class_id)] = {
                    "margin": margin, "accuracy": accuracy,
                    "hazard": 0.0, "count": 1,
                }
                continue
            event = max(0.0, old["margin"] - margin)
            event += 0.5 * max(0.0, old["accuracy"] - accuracy)
            old["hazard"] = self.hazard_decay * old["hazard"] + (1.0 - self.hazard_decay) * min(1.0, event)
            old["margin"] = margin
            old["accuracy"] = accuracy
            old["count"] += 1
        super().observe(tr)


class M09SparseFunctionalCollisionRepair(IndependentMechanism61):
    mechanism_id = "M09"
    name = "R61-M09"
    layer_action = True
    needs_grad = True
    required_hooks = ("layer_gradient_probe",)

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.atoms = {k: [] for k in ("layer1", "layer2", "layer3", "layer4")}
        self.max_atoms_per_layer = 24

    def act(self, state):
        x = self.normalize_state(state)
        layer_risk = np.zeros(4, dtype=np.float64)
        for i, layer in enumerate(("layer1", "layer2", "layer3", "layer4")):
            scored = []
            for atom in self.atoms[layer]:
                d = float(np.linalg.norm(x - atom["center"]) / np.sqrt(32.0))
                activation = np.exp(-d) * atom["risk"]
                if activation > 0.05:
                    scored.append(activation)
            if scored:
                layer_risk[i] = sum(sorted(scored, reverse=True)[:2])
        signal = np.zeros(7)
        signal[3:7] = -0.9 * np.clip(layer_risk, 0.0, 1.0)
        self.last_hooks = ["sparse_collision_dictionary_lookup"]
        return self.action_from_signal(signal, use_layers=True)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        retention = float(tr.outcome[1])
        for layer in ("layer1", "layer2", "layer3", "layer4"):
            rec = (tr.layer_signals or {}).get(layer, {})
            cosine = float(rec.get("cosine", 0.0))
            negproj = float(rec.get("negative_projection", 0.0))
            conflict = max(negproj, max(0.0, -cosine))
            if conflict < 0.12:
                continue
            risk = float(np.clip(conflict * max(0.0, 0.2 - retention) * 3.0, 0.0, 1.0))
            atoms = self.atoms[layer]
            if atoms:
                distances = [np.linalg.norm(a["center"] - x) for a in atoms]
                j = int(np.argmin(distances))
            else:
                j = -1
            if j >= 0 and distances[j] < 2.5:
                atom = atoms[j]
                n = atom["count"]
                atom["center"] += (x - atom["center"]) / float(n + 1)
                atom["risk"] = 0.8 * atom["risk"] + 0.2 * risk
                atom["count"] = n + 1
            elif len(atoms) < self.max_atoms_per_layer:
                atoms.append({"center": x.copy(), "risk": risk, "count": 1})
        super().observe(tr)
