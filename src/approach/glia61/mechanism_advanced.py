"""Independent FSCCL-61 mechanisms with causal, hazard and sparse memories."""
from __future__ import annotations
from collections import deque
import numpy as np

from .mechanism_base import IndependentMechanism61
from .base import BASE_ACTION
from .action_schema import project_layer_scales
from .m07_contract import (
    M07_LAYER_BASIS, M07_POLICY, M07_PROPENSITY_SEMANTICS,
    m07_realised_layer_dose, m07_stabilized_ipw_weight,
)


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
    """Contextual randomized dose-response learner for functional consequences.

    Only three zero-sum layer contrasts are perturbed. Scalar controls remain
    exactly at H6_eff, avoiding the order-dependent scalar DoseBalancer path.
    Sign assignment is randomized with a logged, bounded propensity; an
    online contextual RLS model estimates acquisition and old-prototype
    retention proxy responses to the *realised* post-projection dose.
    """
    mechanism_id = "M07"
    name = "R61-M07"
    layer_action = True
    required_hooks = ("causal_micro_intervention",)

    CONTEXT_INDEX = (17, 18, 19, 20, 21, 22, 25, 26, 27, 31)
    BASE = _BASE7.copy()
    DOSE = 0.035
    FORGETTING = 0.999

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        # Orthonormal contrasts span the three-dimensional mean-one layer
        # allocation space; no scalar hyperparameter is experimentally moved.
        self.basis = np.asarray(M07_LAYER_BASIS, dtype=np.float64)
        # Each model regresses [acquisition, old-prototype retention proxy]
        # on context and realised dose x context.
        self.models = []
        self.counts = np.zeros(3, dtype=np.int64)
        for _ in range(3):
            self.models.append({
                "theta": np.zeros((22, 2), dtype=np.float64),
                "P": np.eye(22, dtype=np.float64) * 8.0,
            })
        self.pending_probe = None
        self.last_applied_probe = None
        self.credit_queued = 0
        self.credit_updates = 0
        self.last_intervention_record = None
        self.last_effect_estimates = np.zeros(3, dtype=np.float64)
        self._prequential = {
            "all": self._empty_prequential_bucket(),
            "by_dimension": {
                str(i): self._empty_prequential_bucket() for i in range(3)
            },
        }

    @staticmethod
    def _empty_prequential_bucket():
        return {
            "n": 0,
            "sum_target": [0.0, 0.0],
            "sum_prediction": [0.0, 0.0],
            "sum_error": [0.0, 0.0],
            "sum_abs_error": [0.0, 0.0],
            "sum_sq_error": [0.0, 0.0],
            "sum_weight": [0.0, 0.0],
            "sum_weighted_error": [0.0, 0.0],
            "sum_weighted_abs_error": [0.0, 0.0],
            "sum_weighted_sq_error": [0.0, 0.0],
        }

    def _record_prequential(self, dim, prediction, target, weight):
        for bucket in (self._prequential["all"],
                       self._prequential["by_dimension"][str(int(dim))]):
            bucket["n"] += 1
            for j in range(2):
                error = float(target[j] - prediction[j])
                bucket["sum_target"][j] += float(target[j])
                bucket["sum_prediction"][j] += float(prediction[j])
                bucket["sum_error"][j] += error
                bucket["sum_abs_error"][j] += abs(error)
                bucket["sum_sq_error"][j] += error * error
                bucket["sum_weight"][j] += float(weight)
                bucket["sum_weighted_error"][j] += float(weight) * error
                bucket["sum_weighted_abs_error"][j] += float(weight) * abs(error)
                bucket["sum_weighted_sq_error"][j] += float(weight) * error * error

    @staticmethod
    def _summarize_prequential_bucket(bucket):
        n = int(bucket["n"])
        channels = {}
        names = ("acquisition_training_proxy", "old_prototype_retention_training_proxy")
        for j, name in enumerate(names):
            sw = float(bucket["sum_weight"][j])
            channels[name] = {
                "n": n,
                "mean_target": (float(bucket["sum_target"][j]) / n) if n else None,
                "mean_prediction": (float(bucket["sum_prediction"][j]) / n) if n else None,
                "bias_prediction_minus_target": (
                    -float(bucket["sum_error"][j]) / n) if n else None,
                "mae": (float(bucket["sum_abs_error"][j]) / n) if n else None,
                "rmse": (float(bucket["sum_sq_error"][j]) / n) ** 0.5 if n else None,
                "ipw_weight_sum": sw,
                "ipw_weighted_bias_prediction_minus_target": (
                    -float(bucket["sum_weighted_error"][j]) / sw) if sw else None,
                "ipw_weighted_mae": (
                    float(bucket["sum_weighted_abs_error"][j]) / sw) if sw else None,
                "ipw_weighted_rmse": (
                    float(bucket["sum_weighted_sq_error"][j]) / sw) ** 0.5 if sw else None,
            }
        return channels

    def diagnostics(self):
        queued = int(self.credit_queued)
        credited = int(self.credit_updates)
        right_censored = int(self.last_applied_probe is not None)
        unobserved = int(self.pending_probe is not None)
        return {
            "schema": "m07_runtime_diagnostics_v1",
            "outcome_semantics": (
                "training_batch_acquisition_and_old_prototype_retention_proxies"),
            "credit_accounting": {
                "queued_actions": queued,
                "credited_actions": credited,
                "right_censored_actions": right_censored,
                "actions_not_yet_observed": unobserved,
                "accounting_identity": "queued=credited+right_censored",
                "accounting_valid": (
                    queued == credited + right_censored and unobserved == 0),
            },
            "response_model": {
                "estimator": "prequential_one_step_ahead_weighted_rls",
                "reference_assignment": "uniform_three_contrasts_and_two_signs",
                "forgetting_factor": float(self.FORGETTING),
                "credited_samples_by_contrast": {
                    str(i): int(self.counts[i]) for i in range(3)
                },
                "prequential_calibration": {
                    "all_contrasts": self._summarize_prequential_bucket(
                        self._prequential["all"]),
                    "by_contrast": {
                        str(i): self._summarize_prequential_bucket(
                            self._prequential["by_dimension"][str(i)])
                        for i in range(3)
                    },
                },
                "last_predicted_effect_by_contrast": [
                    float(x) for x in self.last_effect_estimates
                ],
                "model_parameter_norms": [
                    float(np.linalg.norm(m["theta"])) for m in self.models
                ],
            },
        }

    def _context(self, state):
        x = self.normalize_state(state)
        selected = np.clip(x[np.asarray(self.CONTEXT_INDEX, dtype=np.int64)],
                           -2.0, 2.0)
        return np.concatenate(([1.0], selected))

    @staticmethod
    def _features(context, dose):
        c = np.asarray(context, dtype=np.float64).reshape(11)
        return np.concatenate((c, float(dose) * c))

    def _slope(self, context, dim):
        theta = self.models[int(dim)]["theta"]
        # Sum acquisition and retention proxy marginal effects per unit dose.
        return float(np.asarray(context) @ (theta[11:, 0] + theta[11:, 1]))

    def act(self, state):
        context = self._context(state)
        uncertainty = 1.0 / np.sqrt(self.counts.astype(np.float64) + 1.0)
        logits = uncertainty - uncertainty.max()
        probs = np.exp(logits)
        probs /= probs.sum()
        dim = int(self.rng.choice(3, p=probs))

        slope = self._slope(context, dim)
        estimated_gain = float(np.clip(slope * self.DOSE / 0.02, -20.0, 20.0))
        sigmoid = 1.0 / (1.0 + np.exp(-estimated_gain))
        # Keep both signs identifiable forever; propensity is known and logged.
        p_positive = float(0.25 + 0.50 * sigmoid)
        sign = 1 if self.rng.random() < p_positive else -1
        dose = self.DOSE
        layer_delta = sign * dose * self.basis[:, dim]
        vector = self.BASE.copy()
        vector[3:7] += layer_delta
        vector[3:7] = project_layer_scales(vector[3:7])

        # Log the probability of the realised sign, not only P(sign=+1).
        # The canonical propensity is the joint probability of selecting this
        # contrast and this sign. Keep its factors separately for auditability.
        sign_propensity = p_positive if sign == 1 else (1.0 - p_positive)
        dimension_propensity = float(probs[dim])
        joint_propensity = dimension_propensity * sign_propensity
        ipw_weight = m07_stabilized_ipw_weight(joint_propensity)
        self.pending_probe = {
            "dim": dim, "sign": sign, "context": context.copy(),
            "propensity_positive": p_positive,
            "sign_propensity": sign_propensity,
            "dimension_propensity": dimension_propensity,
            "joint_propensity": joint_propensity,
            "stabilized_ipw_weight": ipw_weight,
        }
        self.last_intervention_record = {
            "dimension": dim, "sign": sign,
            "propensity": joint_propensity,
            "propensity_positive": p_positive,
            "dimension_propensity": dimension_propensity,
            "joint_propensity": joint_propensity,
            "sign_propensity": sign_propensity,
            "propensity_semantics": M07_PROPENSITY_SEMANTICS,
            "stabilized_ipw_weight": ipw_weight,
            "weighting_target": "uniform_three_contrasts_and_two_signs",
            "requested_dose": dose,
            "policy": M07_POLICY,
            "outcome_semantics": "training_batch_acquisition_and_old_prototype_retention_proxies",
        }
        self.last_effect_estimates = np.asarray([
            self._slope(context, j) * self.DOSE for j in range(3)
        ], dtype=np.float64)
        self.last_hooks = ["causal_micro_intervention",
                           "contextual_functional_consequence_model"]
        return self.action_from_full(vector)

    def observe(self, tr):
        # The training loop selects action_t before the forward pass, but
        # outcome_t is computed from that forward pass before optimizer.step().
        # Therefore outcome_t is evidence about action_(t-1), not action_t.
        # Credit the previous applied probe first, then queue this batch's
        # realised action for the next observation.
        if self.last_applied_probe is not None:
            previous = self.last_applied_probe
            target = np.asarray(tr.outcome, dtype=np.float64)[:2]
            phi = self._features(previous["context"], previous["realised_dose"])
            model = self.models[int(previous["dim"])]
            P = model["P"]
            # The contrast and sign assignments are adaptive. Stabilized
            # inverse-joint-propensity weighting targets a fixed uniform
            # reference assignment over 3 contrasts x 2 signs, avoiding a
            # self-confirming response fit driven by the policy's own sampling.
            weight = float(previous["stabilized_ipw_weight"])
            pphi = P @ phi
            den = self.FORGETTING + weight * float(phi @ pphi)
            gain = weight * pphi / max(1e-10, den)
            # Record prequential (before-update) predictions. These are
            # calibration diagnostics for training proxies only, not held-out
            # task accuracy or a causal estimate of final continual-learning
            # metrics.
            prediction = phi @ model["theta"]
            self._record_prequential(
                int(previous["dim"]), prediction, target, weight)
            error = target - prediction
            model["theta"] += np.outer(gain, error)
            model["P"] = (P - np.outer(gain, phi @ P)) / self.FORGETTING
            model["P"] = 0.5 * (model["P"] + model["P"].T)
            self.counts[int(previous["dim"])] += 1
            self.credit_updates += 1

        if self.pending_probe is not None:
            pending = self.pending_probe
            realised_dose = m07_realised_layer_dose(
                np.asarray(tr.action, dtype=np.float64), int(pending["dim"]))
            expected_dose = int(pending["sign"]) * self.DOSE
            if abs(realised_dose - expected_dose) > 1e-7:
                raise RuntimeError(
                    "M07 assigned dose was not recovered from the canonical applied action")
            self.last_applied_probe = {
                "dim": int(pending["dim"]),
                "context": pending["context"].copy(),
                "realised_dose": realised_dose,
                "propensity_positive": float(pending["propensity_positive"]),
                "sign_propensity": float(pending["sign_propensity"]),
                "dimension_propensity": float(pending["dimension_propensity"]),
                "joint_propensity": float(pending["joint_propensity"]),
                "stabilized_ipw_weight": float(pending["stabilized_ipw_weight"]),
            }
            self.credit_queued += 1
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


class M13AcquisitionPlateauPredictor(IndependentMechanism61):
    mechanism_id = "M13"
    name = "R61-M13"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.w = np.zeros(32)
        self.bias = 0.0
        self.retention_ema = 0.0
        self.last_plateau_probability = 0.5

    def act(self, state):
        x = self.normalize_state(state)
        p = 1.0 / (1.0 + np.exp(-np.clip(x @ self.w + self.bias, -20, 20)))
        self.last_plateau_probability = float(p)
        retention_guard = float(np.clip(max(0.0, -self.retention_ema), 0.0, 1.0))
        gain = p * (1.0 - 0.8 * retention_guard)
        self.last_hooks = ["acquisition_plateau_prediction"]
        return self.action_from_signal([0.15 * gain, 0.05 * gain, 0.75 * gain])

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        delta = float(tr.next_state[31] - tr.state[31])
        target = float(abs(delta) < 0.002)
        p = 1.0 / (1.0 + np.exp(-np.clip(x @ self.w + self.bias, -20, 20)))
        err = p - target
        rate = min(0.02, max(1e-4, self.lr * 0.2))
        self.w -= rate * err * x
        self.bias -= rate * err
        self.retention_ema = 0.9 * self.retention_ema + 0.1 * float(tr.outcome[1])
        super().observe(tr)


class M14ClassAcquisitionElasticity(IndependentMechanism61):
    mechanism_id = "M14"
    name = "R61-M14"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.class_models = {}
        self.last_class = {}

    def act(self, state):
        weights = [v["w"] for v in self.class_models.values() if v["count"] >= 2]
        if not weights:
            exploration = self.rng.normal(
                0.0, self.exploration_scale, 7)
            self.last_hooks = ["class_elasticity_cold_start_exploration"]
            return self.action_from_signal(exploration, use_layers=True)
        elasticity = np.mean(weights, axis=0)
        exploration = self.rng.normal(
            0.0, self.exploration_scale, 7)
        self.last_hooks = ["class_wise_acquisition_elasticity"]
        return self.action_from_signal(0.4 * elasticity + exploration,
                                       use_layers=True)

    def observe(self, tr):
        dose = self.action_delta(tr)
        for cid, rec in (tr.class_signals or {}).items():
            current = {
                "ce": float(rec.get("ce_mean", 0.0)),
                "margin": float(rec.get("logit_margin_mean", 0.0)),
            }
            previous = self.last_class.get(str(cid))
            self.last_class[str(cid)] = current
            if previous is None or np.linalg.norm(dose) < 1e-5:
                continue
            gain = (previous["ce"] - current["ce"]) + 0.5 * (
                current["margin"] - previous["margin"])
            model = self.class_models.setdefault(str(cid), {
                "w": np.zeros(7), "P": np.eye(7) * 10.0, "count": 0,
            })
            px = model["P"] @ dose
            den = 1.0 + float(dose @ px)
            k = px / max(1e-8, den)
            err = gain - float(dose @ model["w"])
            model["w"] += k * err
            model["P"] -= np.outer(k, dose @ model["P"])
            model["P"] = 0.5 * (model["P"] + model["P"].T)
            model["count"] += 1
        super().observe(tr)


class M15FunctionalGradientNovelty(IndependentMechanism61):
    mechanism_id = "M15"
    name = "R61-M15"
    needs_grad = True
    required_hooks = ("layer_gradient_probe",)

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.clusters = []
        self.latest_novelty = 0.0
        self.latest_gradient = None
        self.latest_gradient_state = None
        self.latest_retention = 0.0

    def _cluster(self, x, create=False):
        if not self.clusters:
            if create:
                self.clusters.append({
                    "center": x.copy(), "mean": np.zeros(128),
                    "count": 0, "m2": 0.0,
                })
            return None if not self.clusters else self.clusters[0]
        ds = [np.linalg.norm(c["center"] - x) / np.sqrt(32.0)
              for c in self.clusters]
        i = int(np.argmin(ds))
        if create and ds[i] > 1.5 and len(self.clusters) < 64:
            c = {"center": x.copy(), "mean": np.zeros(128),
                 "count": 0, "m2": 0.0}
            self.clusters.append(c)
            return c
        return self.clusters[i]

    def act(self, state):
        x = self.normalize_state(state)
        cluster = self._cluster(x, create=False)
        novelty = (self.latest_novelty
                   if cluster is not None and self.latest_gradient_state is not None
                   and np.linalg.norm(self.latest_gradient_state - x) <= 1.5
                   else 0.0)
        retention_guard = float(np.clip(max(0.0, -self.latest_retention), 0.0, 1.0))
        gain = novelty / (1.0 + novelty) * (1.0 - 0.8 * retention_guard)
        signal = np.asarray([0.2 * gain, 0.15 * gain, 0.7 * gain,
                             *([0.15 * gain] * 4)])
        self.last_hooks = ["functional_gradient_novelty_retrieval"]
        return self.action_from_signal(signal, use_layers=True)

    def observe(self, tr):
        sketch = tr.gradient_sketch
        if sketch is not None:
            x = self.normalize_state(tr.state)
            g = np.asarray(sketch, dtype=np.float64).reshape(128)
            cluster = self._cluster(x, create=True)
            if cluster["count"] > 0:
                residual = g - cluster["mean"]
                self.latest_novelty = float(
                    np.linalg.norm(residual) /
                    max(1e-6, np.linalg.norm(cluster["mean"]) + 0.1))
                cluster["m2"] += float(residual @ residual)
                cluster["mean"] += residual / float(cluster["count"] + 1)
            else:
                cluster["mean"] = g.copy()
                self.latest_novelty = 1.0
            cluster["center"] += (x - cluster["center"]) / float(cluster["count"] + 1)
            cluster["count"] += 1
            self.latest_gradient = g.copy()
            self.latest_gradient_state = x.copy()
        self.latest_retention = float(tr.outcome[1])
        super().observe(tr)


class M16RetentionAcquisitionPareto(IndependentMechanism61):
    mechanism_id = "M16"
    name = "R61-M16"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.experiences = deque(maxlen=512)

    @staticmethod
    def _nondominated(rows):
        front = []
        for row in rows:
            a, r = row["acq"], row["ret"]
            dominated = any(
                other["acq"] >= a and other["ret"] >= r
                and (other["acq"] > a or other["ret"] > r)
                for other in rows if other is not row
            )
            if not dominated:
                front.append(row)
        return front

    def act(self, state):
        x = self.normalize_state(state)
        if not self.experiences:
            self.last_hooks = ["pareto_memory_cold_start"]
            return dict(BASE_ACTION)
        rows = sorted(self.experiences,
                      key=lambda r: np.linalg.norm(r["state"] - x))[:24]
        front = self._nondominated(rows)
        if not front:
            self.last_hooks = ["pareto_front_empty"]
            return dict(BASE_ACTION)
        if len(self.experiences) < 8:
            exploratory = _BASE7.copy()
            exploratory[:3] += self.rng.normal(0.0, self.exploration_scale, 3)
            self.last_hooks = ["local_pareto_bootstrap_exploration"]
            return self.action_from_full(exploratory)
        best = max(front, key=lambda r: (
            min(r["acq"], r["ret"]) + 0.25 * (r["acq"] + r["ret"])
            - 0.01 * np.linalg.norm(r["action"] - _BASE7)))
        self.last_hooks = ["local_retention_acquisition_pareto_read"]
        return self.action_from_full(best["action"])

    def observe(self, tr):
        self.experiences.append({
            "state": self.normalize_state(tr.state),
            "action": np.asarray(tr.action, dtype=np.float64).copy(),
            "acq": float(tr.outcome[0]),
            "ret": float(tr.outcome[1]),
        })
        super().observe(tr)


class M17PredictiveFunctionalMPC(IndependentMechanism61):
    mechanism_id = "M17"
    name = "R61-M17"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.ensemble = []
        for _ in range(3):
            w = self.rng.normal(0.0, 0.12, (39, 24))
            b = self.rng.uniform(-np.pi, np.pi, 24)
            self.ensemble.append({
                "W": w, "b": b, "theta": np.zeros((24, 37)),
            })

    def _phi(self, model, x, action):
        inp = np.concatenate((x, np.asarray(action) - _BASE7))
        return np.tanh(inp @ model["W"] + model["b"])

    def _predict(self, model, x, action):
        return self._phi(model, x, action) @ model["theta"]

    def act(self, state):
        x = self.normalize_state(state)
        candidates = [_BASE7.copy()]
        for _ in range(3):
            exploratory = _BASE7.copy()
            exploratory[:3] += self.rng.normal(0.0, self.exploration_scale, 3)
            candidates.append(exploratory)
        for i, d in ((0, 0.10), (1, 0.05), (2, 0.08)):
            for sign in (-1.0, 1.0):
                v = _BASE7.copy()
                v[i] += sign * d
                candidates.append(v)
        scored = []
        for action in candidates:
            preds1 = np.asarray([self._predict(m, x, action) for m in self.ensemble])
            mean1 = preds1.mean(0)
            x1 = np.clip(mean1[:32], -5.0, 5.0)
            preds2 = np.asarray([self._predict(m, x1, action) for m in self.ensemble])
            mean2 = preds2.mean(0)
            uncertainty = float(np.mean(np.var(preds1[:, 32:], axis=0)) +
                                0.5 * np.mean(np.var(preds2[:, 32:], axis=0)))
            y1, y2 = mean1[32:], mean2[32:]
            dose = float(np.linalg.norm(action - _BASE7))
            score = (y1[0] + y1[1] + 0.5 * (y2[0] + y2[1])
                     + 0.1 * y1[2] - 0.25 * uncertainty - 0.01 * dose * dose)
            scored.append((score, action))
        best = max(scored, key=lambda p: p[0])[1]
        self.last_prediction = max(scored, key=lambda p: p[0])[0]
        self.last_hooks = ["nonlinear_ensemble_rollout", "predictive_model_control"]
        return self.action_from_full(best)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        xn = self.normalize_state(tr.next_state)
        target = np.concatenate((xn, self.outcome(tr)))
        action = np.asarray(tr.action, dtype=np.float64)
        rate = min(0.01, max(1e-4, self.lr * 0.1))
        for model in self.ensemble:
            if self.rng.rand() < 0.8:
                phi = self._phi(model, x, action)
                err = np.clip(phi @ model["theta"] - target, -4.0, 4.0)
                model["theta"] -= rate * np.outer(phi, err)
        super().observe(tr)


class M18StateConditionedMetaplasticity(IndependentMechanism61):
    mechanism_id = "M18"
    name = "R61-M18"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.model = np.zeros((32, 5))
        self.contexts = []
        self.meta_lr = 0.05

    def _context(self, x, create=False):
        if not self.contexts:
            if create:
                self.contexts.append({
                    "center": x.copy(), "eta": 0.02,
                    "error": 1.0, "count": 0,
                })
            return None if not self.contexts else self.contexts[0]
        ds = [np.linalg.norm(c["center"] - x) / np.sqrt(32.0)
              for c in self.contexts]
        i = int(np.argmin(ds))
        if create and ds[i] > 1.4 and len(self.contexts) < 48:
            c = {"center": x.copy(), "eta": 0.02, "error": 1.0, "count": 0}
            self.contexts.append(c)
            return c
        return self.contexts[i]

    def act(self, state):
        x = self.normalize_state(state)
        c = self._context(x, create=False)
        eta = 0.02 if c is None else c["eta"]
        prediction = x @ self.model
        risk = max(0.0, -float(prediction[1]))
        gain = float(np.clip(eta / 0.02, 0.1, 2.0))
        self.last_hooks = ["state_conditioned_glial_meta_rate_read"]
        return self.action_from_signal([
            gain * 0.25 * risk, gain * 0.15 * risk,
            gain * 0.4 * max(0.0, 0.1 - prediction[0])
        ])

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        y = self.outcome(tr)
        c = self._context(x, create=True)
        pred = x @ self.model
        err = y - pred
        e = float(np.mean(err ** 2))
        c["error"] = 0.9 * c["error"] + 0.1 * e
        target_eta = float(np.clip(0.03 / (1.0 + c["error"]), 0.002, 0.04))
        c["eta"] += self.meta_lr * (target_eta - c["eta"])
        c["center"] += (x - c["center"]) / float(c["count"] + 1)
        c["count"] += 1
        # The learned eta changes the update rate of the glial outcome model.
        self.model += c["eta"] * np.outer(x, err) / (1.0 + float(x @ x))
        super().observe(tr)


class M19LEBTAPGChannelArbitration(IndependentMechanism61):
    mechanism_id = "M19"
    name = "R61-M19"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.contexts = []

    def _context(self, x, create=False):
        if not self.contexts:
            if create:
                self.contexts.append({
                    "center": x.copy(), "count": 0,
                    "le": {"dose2": 1e-4, "cross": np.zeros(2), "n": 0},
                    "apg": {"dose2": 1e-4, "cross": np.zeros(2), "n": 0},
                })
            return None if not self.contexts else self.contexts[0]
        ds = [np.linalg.norm(c["center"] - x) / np.sqrt(32.0)
              for c in self.contexts]
        i = int(np.argmin(ds))
        if create and ds[i] > 1.5 and len(self.contexts) < 48:
            c = {"center": x.copy(), "count": 0,
                 "le": {"dose2": 1e-4, "cross": np.zeros(2), "n": 0},
                 "apg": {"dose2": 1e-4, "cross": np.zeros(2), "n": 0}}
            self.contexts.append(c)
            return c
        return self.contexts[i]

    def act(self, state):
        x = self.normalize_state(state)
        c = self._context(x, create=False)
        if c is None:
            self.last_hooks = ["channel_ledger_cold_start"]
            return dict(BASE_ACTION)
        le = c["le"]["cross"] / c["le"]["dose2"]
        apg = c["apg"]["cross"] / c["apg"]["dose2"]
        le_delta = float(np.clip(0.12 * (le[0] + le[1]), -0.25, 0.25))
        apg_delta = float(np.clip(0.08 * (apg[0] + apg[1]), -0.15, 0.15))
        le_delta += float(self.rng.normal(0.0, self.exploration_scale))
        apg_delta += float(self.rng.normal(0.0, self.exploration_scale))
        self.last_hooks = ["lebt_channel_utility_read", "apg_channel_utility_read"]
        return {
            "distill_mult": float(np.clip(1.0 + le_delta, 0.1, 1.5)),
            "apg_blend": float(np.clip(0.10 + apg_delta, 0.0, 1.0)),
            "lr_mult": 1.0,
        }

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        c = self._context(x, create=True)
        a = np.asarray(tr.action, dtype=np.float64)
        y = np.asarray([tr.outcome[0], tr.outcome[1]], dtype=np.float64)
        for key, dose in (("le", a[0] - 1.0), ("apg", a[1] - 0.10)):
            model = c[key]
            model["dose2"] += dose * dose
            model["cross"] += dose * y
            model["n"] += 1
        c["center"] += (x - c["center"]) / float(c["count"] + 1)
        c["count"] += 1
        super().observe(tr)


class M20CrossStateFunctionalTransferV1(IndependentMechanism61):
    mechanism_id = "M20"
    name = "R61-M20-V1"

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        q, _ = np.linalg.qr(self.rng.normal(size=(32, 8)))
        self.proj = q[:, :8]
        self.nodes = []
        self.maps = {}
        self.max_nodes = 48

    def _node(self, x, create=False):
        z = x @ self.proj
        if not self.nodes:
            if create:
                self.nodes.append({"center": z.copy(), "action": np.zeros(7),
                                   "outcome": np.zeros(5), "count": 0})
            return None if not self.nodes else 0
        ds = [np.linalg.norm(n["center"] - z) for n in self.nodes]
        i = int(np.argmin(ds))
        if create and ds[i] > 1.5 and len(self.nodes) < self.max_nodes:
            self.nodes.append({"center": z.copy(), "action": np.zeros(7),
                               "outcome": np.zeros(5), "count": 0})
            return len(self.nodes) - 1
        return i

    def act(self, state):
        x = self.normalize_state(state)
        target = self._node(x, create=False)
        if target is None:
            self.last_hooks = ["cross_state_transfer_cold_start"]
            return dict(BASE_ACTION)
        choices = []
        for (src, dst), transfer in self.maps.items():
            if dst != target or self.nodes[src]["count"] < 2:
                continue
            source_delta = self.nodes[src]["action"]
            candidate = _BASE7 + transfer["T"] @ source_delta
            confidence = transfer["count"] / float(transfer["count"] + 4)
            score = confidence * (self.nodes[src]["outcome"][0] +
                                  self.nodes[src]["outcome"][1])
            choices.append((score, candidate))
        if not choices:
            has_source_policy = any(
                np.linalg.norm(n["action"]) > 1e-4 for n in self.nodes
            )
            if not has_source_policy:
                exploratory = _BASE7.copy()
                exploratory[:3] += self.rng.normal(
                    0.0, self.exploration_scale, 3)
                self.last_hooks = ["cross_state_source_policy_exploration"]
                return self.action_from_full(exploratory)
            self.last_hooks = ["cross_state_transfer_no_supported_map"]
            return dict(BASE_ACTION)
        best = max(choices, key=lambda z: z[0])[1]
        self.last_hooks = ["cross_state_relation_map_retrieval",
                           "cross_state_action_transform"]
        return self.action_from_full(best)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        z = x @ self.proj
        idx = self._node(x, create=True)
        node = self.nodes[idx]
        a_delta = self.action_delta(tr)
        y = self.outcome(tr)
        n = node["count"]
        node["center"] += (z - node["center"]) / float(n + 1)
        node["action"] += (a_delta - node["action"]) / float(n + 1)
        node["outcome"] += (y - node["outcome"]) / float(n + 1)
        node["count"] = n + 1
        # Learn source->target transformations only when source and target
        # contexts have similar observed functional outcomes. This is a
        # relation map, not nearest-neighbour action copying.
        for src, source in enumerate(self.nodes):
            if src == idx or source["count"] < 2:
                continue
            if np.linalg.norm(source["outcome"][:2] - node["outcome"][:2]) > 0.75:
                continue
            transfer = self.maps.setdefault((src, idx), {
                "T": np.eye(7), "count": 0,
            })
            xsrc = source["action"]
            pred = transfer["T"] @ xsrc
            err = a_delta - pred
            rate = min(0.05, max(1e-4, self.lr * 0.2))
            transfer["T"] += rate * np.outer(err, xsrc) / (
                1.0 + float(xsrc @ xsrc))
            transfer["count"] += 1
        super().observe(tr)



class M20CrossStateFunctionalTransfer(IndependentMechanism61):
    """Target-validated cross-state functional transfer (FSCCL-62 revision)."""
    mechanism_id = "M20"
    name = "R61-M20"
    ACTION_SCALE = np.asarray([0.40, 0.30, 0.50, 0.50, 0.50, 0.50, 0.50])
    LOCAL_BANDWIDTH = 0.20
    MIN_LOCAL_EFFECTIVE_N = 3.0
    MIN_NODE_SAMPLES = 12
    TRANSFER_MARGIN = 0.01

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        q, _ = np.linalg.qr(self.rng.normal(size=(32, 8)))
        self.proj = q[:, :8]
        self.nodes = []
        self.maps = {}
        self.max_nodes = 48
        self.last_transfer_audit = None

    def _node(self, x, create=False):
        z = x @ self.proj
        if not self.nodes:
            if create:
                self.nodes.append({
                    "center": z.copy(), "action": np.zeros(7),
                    "outcome": np.zeros(5), "count": 0, "samples": [],
                })
            return None if not self.nodes else 0
        ds = [np.linalg.norm(n["center"] - z) for n in self.nodes]
        i = int(np.argmin(ds))
        if create and ds[i] > 1.5 and len(self.nodes) < self.max_nodes:
            self.nodes.append({
                "center": z.copy(), "action": np.zeros(7),
                "outcome": np.zeros(5), "count": 0, "samples": [],
            })
            return len(self.nodes) - 1
        return i

    @classmethod
    def _canonical_candidate(cls, vector):
        v = np.asarray(vector, dtype=np.float64).reshape(7).copy()
        if not np.all(np.isfinite(v)):
            return None
        v[0] = np.clip(v[0], 0.10, 1.50)
        v[1] = np.clip(v[1], 0.00, 1.00)
        v[2] = np.clip(v[2], 0.50, 1.50)
        v[3:7] = project_layer_scales(v[3:7])
        return v

    @classmethod
    def _predict_target_outcome(cls, node, action):
        """Kernel estimate from this target node only; fail closed if unsupported."""
        samples = node.get("samples", ())
        if len(samples) < cls.MIN_NODE_SAMPLES:
            return None
        a = np.asarray(action, dtype=np.float64).reshape(7)
        deltas = np.asarray([r[0] for r in samples], dtype=np.float64)
        outcomes = np.asarray([r[1] for r in samples], dtype=np.float64)
        distances = np.linalg.norm(
            (deltas - (a - _BASE7)[None, :]) / cls.ACTION_SCALE[None, :],
            axis=1,
        )
        keep = distances <= 1.25
        if int(keep.sum()) < 3:
            return None
        d = distances[keep]
        y = outcomes[keep]
        weights = np.exp(-0.5 * (d / cls.LOCAL_BANDWIDTH) ** 2)
        sw = float(weights.sum())
        sw2 = float(np.dot(weights, weights))
        n_eff = sw * sw / max(sw2, 1e-12)
        if n_eff < cls.MIN_LOCAL_EFFECTIVE_N:
            return None
        mean = np.sum(y * weights[:, None], axis=0) / max(sw, 1e-12)
        var = np.sum(weights[:, None] * (y - mean) ** 2, axis=0) / max(sw, 1e-12)
        se = np.sqrt(np.maximum(var, 0.0).sum() / max(n_eff, 1.0))
        mean_distance = float(np.dot(weights, d) / max(sw, 1e-12))
        lcb = float(mean[0] + mean[1] - se - 0.02 * mean_distance)
        return {
            "lcb": lcb, "mean_acq": float(mean[0]), "mean_ret": float(mean[1]),
            "se": float(se), "n_eff": float(n_eff),
            "mean_distance": mean_distance,
        }

    def act(self, state):
        x = self.normalize_state(state)
        target = self._node(x, create=False)
        if target is None:
            self.last_transfer_audit = {"status": "cold_start"}
            self.last_hooks = ["cross_state_transfer_cold_start"]
            return dict(BASE_ACTION)

        target_node = self.nodes[target]
        neutral = self._predict_target_outcome(target_node, _BASE7)
        choices = []
        for (src, dst), transfer in self.maps.items():
            if dst != target or src == target or self.nodes[src]["count"] < 2:
                continue
            source_delta = self.nodes[src]["action"]
            candidate = self._canonical_candidate(_BASE7 + transfer["T"] @ source_delta)
            if candidate is None:
                continue
            pred = self._predict_target_outcome(target_node, candidate)
            if pred is None or neutral is None:
                continue
            map_conf = float(transfer["count"] / (transfer["count"] + 4.0))
            score = pred["lcb"] - neutral["lcb"] - self.TRANSFER_MARGIN
            choices.append((score, candidate, pred, (src, dst), map_conf))

        valid = [row for row in choices if row[0] > 0.0 and row[4] >= 0.25]
        if valid:
            score, best, pred, edge, map_conf = max(valid, key=lambda row: row[0])
            self.last_transfer_audit = {
                "status": "accepted", "edge": list(edge), "margin": float(score),
                "target_lcb": pred["lcb"], "neutral_lcb": neutral["lcb"],
                "target_n_eff": pred["n_eff"], "map_confidence": map_conf,
            }
            self.last_hooks = [
                "cross_state_relation_map_retrieval",
                "cross_state_target_outcome_validation",
                "cross_state_action_transform",
            ]
            return self.action_from_full(best)

        has_source_policy = any(
            n["count"] >= 2 and np.linalg.norm(n["action"]) > 1e-4
            for n in self.nodes
        )
        self.last_transfer_audit = {
            "status": "rejected_or_unsupported",
            "target_node": int(target),
            "target_samples": len(target_node["samples"]),
            "neutral_supported": neutral is not None,
            "candidate_edges": len(choices),
        }
        if not has_source_policy:
            exploratory = _BASE7.copy()
            exploratory[:3] += self.rng.normal(0.0, self.exploration_scale, 3)
            self.last_hooks = ["cross_state_source_policy_exploration"]
            return self.action_from_full(exploratory)
        self.last_hooks = ["cross_state_transfer_rejected_target_evidence"]
        return dict(BASE_ACTION)

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        z = x @ self.proj
        idx = self._node(x, create=True)
        node = self.nodes[idx]
        a_delta = self.action_delta(tr)
        y = self.outcome(tr)
        n = node["count"]
        node["center"] += (z - node["center"]) / float(n + 1)
        node["action"] += (a_delta - node["action"]) / float(n + 1)
        node["outcome"] += (y - node["outcome"]) / float(n + 1)
        node["count"] = n + 1
        node["samples"].append((a_delta.copy(), y[:2].copy()))
        if len(node["samples"]) > 256:
            node["samples"] = node["samples"][-256:]

        # The relation map proposes; target-local evidence alone validates.
        for src, source in enumerate(self.nodes):
            if src == idx or source["count"] < 2:
                continue
            if np.linalg.norm(source["outcome"][:2] - node["outcome"][:2]) > 0.75:
                continue
            transfer = self.maps.setdefault((src, idx), {
                "T": np.eye(7), "count": 0,
            })
            xsrc = source["action"]
            pred = transfer["T"] @ xsrc
            err = a_delta - pred
            rate = min(0.05, max(1e-4, self.lr * 0.2))
            transfer["T"] += rate * np.outer(err, xsrc) / (
                1.0 + float(xsrc @ xsrc))
            transfer["count"] += 1
        super().observe(tr)



class M10FunctionalJacobianDamagePredictor(IndependentMechanism61):
    mechanism_id = "M10"
    name = "R61-M10"
    needs_grad = True
    required_hooks = ("functional_feature_gradient", "functional_margin_jacobian")

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.history = deque(maxlen=512)
        self.calibration = 1.0
        self.predicted_damage = 0.0
        self.previous_margin = None

    def act(self, state):
        x = self.normalize_state(state)
        if self.history:
            d = [np.linalg.norm(r["state"] - x) for r in self.history]
            nearest = self.history[int(np.argmin(d))]
            risk = max(0.0, nearest["predicted_damage"] * self.calibration)
        else:
            risk = self.predicted_damage
        self.last_hooks = ["functional_jacobian_damage_prediction"]
        return self.action_from_signal([
            0.8 * risk, 0.7 * risk, -0.6 * risk
        ])

    def observe(self, tr):
        jac = tr.jacobian_sketch
        grad = tr.feature_gradient_sketch
        margin = tr.info.get("old_margin", float(tr.next_state[21]))
        if jac is not None and grad is not None:
            jac = np.asarray(jac, dtype=np.float64)
            grad = np.asarray(grad, dtype=np.float64)
            # Gradient descent follows -g; positive distance change is a
            # predicted loss of the old-prototype functional proxy.
            predicted = max(0.0, -float(jac @ grad))
            actual = 0.0
            if margin is not None and self.previous_margin is not None:
                actual = max(0.0, float(self.previous_margin) - float(margin))
            if predicted > 1e-8:
                target_scale = actual / predicted
                self.calibration = float(np.clip(
                    0.95 * self.calibration + 0.05 * target_scale, 0.1, 5.0))
            self.predicted_damage = predicted
            self.history.append({
                "state": self.normalize_state(tr.state),
                "jacobian": jac.copy(), "gradient": grad.copy(),
                "predicted_damage": predicted, "actual_damage_proxy": actual,
            })
        if margin is not None:
            self.previous_margin = float(margin)
        super().observe(tr)


class M11FunctionalNullspaceProtection(IndependentMechanism61):
    mechanism_id = "M11"
    name = "R61-M11"
    needs_grad = True
    required_hooks = ("functional_kd_feature_gradient", "functional_margin_jacobian")

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.basis_memory = deque(maxlen=256)
        self.latest_gradient = None
        self.latest_gradient_state = None
        self.latest_leakage = 0.0

    def act(self, state):
        x = self.normalize_state(state)
        if (self.latest_gradient is None or self.latest_gradient_state is None
                or not self.basis_memory
                or np.linalg.norm(self.latest_gradient_state - x) > 1.5):
            self.last_hooks = ["functional_nullspace_cold_start_or_state_mismatch"]
            return self.action_from_signal(np.zeros(7), use_layers=True)
        rows = sorted(
            self.basis_memory,
            key=lambda r: np.linalg.norm(r["state"] - x)
        )[:32]
        matrix = np.stack([r["jacobian"] for r in rows], axis=0)
        _, singular, vh = np.linalg.svd(matrix, full_matrices=False)
        rank = int(np.sum(singular > max(1e-6, singular.max() * 0.05))) if singular.size else 0
        if rank <= 0:
            leakage = 0.0
        else:
            basis = vh[:rank].T
            g = self.latest_gradient
            projection = basis @ (basis.T @ g)
            leakage = float(np.linalg.norm(projection) /
                            max(1e-8, np.linalg.norm(g)))
        self.latest_leakage = float(np.clip(leakage, 0.0, 1.0))
        signal = np.zeros(7)
        # The feature Jacobian is the final-stage functional coordinate; only
        # layer4 is attenuated. This is an explicit blockwise approximation.
        signal[6] = -1.2 * self.latest_leakage
        self.last_hooks = ["historical_jacobian_basis_retrieval",
                           "feature_gradient_nullspace_projection"]
        return self.action_from_signal(signal, use_layers=True)

    def observe(self, tr):
        if tr.jacobian_sketch is not None:
            self.basis_memory.append({
                "state": self.normalize_state(tr.state),
                "jacobian": np.asarray(tr.jacobian_sketch, dtype=np.float64).copy(),
            })
        if tr.kd_feature_gradient_sketch is not None:
            self.latest_gradient = np.asarray(
                tr.kd_feature_gradient_sketch, dtype=np.float64).copy()
            self.latest_gradient_state = self.normalize_state(tr.state)
        super().observe(tr)


class M12LayerwiseFunctionalConsequence(IndependentMechanism61):
    mechanism_id = "M12"
    name = "R61-M12"
    needs_grad = True
    layer_action = True
    required_hooks = ("layer_gradient_probe", "sampled_parameter_update")

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed, lr, eps)
        self.models = [
            {"w": np.zeros((13, 2)), "P": np.eye(13) * 12.0, "count": 0,
             "update_rms": 0.0}
            for _ in range(4)
        ]

    def _phi(self, x, layer_doses, update_rms):
        return np.concatenate((x[::4], layer_doses, [np.log1p(max(0.0, update_rms))]))

    def act(self, state):
        x = self.normalize_state(state)
        scales = np.ones(4)
        if sum(m["count"] for m in self.models) < 8:
            noise = self.rng.normal(0.0, self.exploration_scale, 4)
            noise -= noise.mean()
            scales = project_layer_scales(1.0 + noise)
            self.last_hooks = ["layer_consequence_orthogonal_exploration"]
            return self.action_from_full(np.concatenate((_BASE7[:3], scales)))
        for i, model in enumerate(self.models):
            utilities = []
            for value in (0.90, 1.10):
                doses = np.zeros(4)
                doses[i] = value - 1.0
                phi = self._phi(x, doses, model["update_rms"])
                pred = phi @ model["w"]
                utilities.append(float(pred[0] + pred[1]))
            marginal = (utilities[1] - utilities[0]) / 0.20
            scales[i] = 1.0 + 0.18 * np.tanh(marginal)
        self.last_hooks = ["four_independent_layer_consequence_models"]
        return self.action_from_full(np.concatenate((_BASE7[:3],
                                                       project_layer_scales(scales))))

    def observe(self, tr):
        x = self.normalize_state(tr.state)
        doses = np.asarray(tr.action[3:7], dtype=np.float64) - 1.0
        y = np.asarray([tr.outcome[0], tr.outcome[1]], dtype=np.float64)
        for i, layer in enumerate(("layer1", "layer2", "layer3", "layer4")):
            rec = (tr.layer_signals or {}).get(layer, {})
            update_rms = float(rec.get("sampled_parameter_update_rms", 0.0))
            model = self.models[i]
            phi = self._phi(x, doses, update_rms)
            px = model["P"] @ phi
            gain = px / max(1e-8, 1.0 + float(phi @ px))
            err = y - phi @ model["w"]
            model["w"] += np.outer(gain, err)
            model["P"] -= np.outer(gain, phi @ model["P"])
            model["P"] = 0.5 * (model["P"] + model["P"].T)
            model["count"] += 1
            model["update_rms"] = (
                0.9 * model["update_rms"] + 0.1 * update_rms
            )
        super().observe(tr)
