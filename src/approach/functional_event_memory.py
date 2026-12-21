"""Pareto-Dominance Functional Event Memory (FSCCL-73).

Isolated feature-space primitive: no data access, task IDs, optimizer state,
or file I/O. Events are admitted only when paired causal measurements say
that the same update harmed both old and new functional utility.
""" 
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
import torch

@dataclass
class EventBatch:
    states: torch.Tensor
    actions: torch.Tensor
    old_sign: torch.Tensor
    new_sign: torch.Tensor

class ParetoFunctionalEventMemory:
    """Bounded associative memory of state-conditioned update consequences."""
    def __init__(self, dim: int, capacity: int = 256, state_temperature: float = 0.15,
                 action_power: float = 2.0, min_state_similarity: float = 0.5,
                 eps: float = 1e-8):
        if dim <= 0 or capacity <= 0 or state_temperature <= 0 or action_power <= 0:
            raise ValueError("dim/capacity/temperature/action_power must be positive")
        self.dim, self.capacity = int(dim), int(capacity)
        self.state_temperature, self.action_power = float(state_temperature), float(action_power)
        self.min_state_similarity, self.eps = float(min_state_similarity), float(eps)
        self._states = self._actions = self._old = self._new = None
        self._cursor = 0

    @property
    def size(self):
        return 0 if self._states is None else min(self.capacity, self._cursor if self._cursor < self.capacity else self.capacity)

    @property
    def bytes(self):
        return sum(x.numel() * x.element_size() for x in (self._states, self._actions, self._old, self._new) if x is not None)

    def clear(self):
        self._states = self._actions = self._old = self._new = None
        self._cursor = 0

    def add(self, state: torch.Tensor, action: torch.Tensor, old_sign: int, new_sign: int):
        if int(old_sign) not in (-1, 1) or int(new_sign) not in (-1, 1):
            raise ValueError("outcome labels must be -1 or +1")
        state = torch.as_tensor(state).detach().reshape(-1)
        action = torch.as_tensor(action, device=state.device, dtype=state.dtype).detach().reshape(-1)
        if state.numel() != self.dim or action.numel() != self.dim:
            raise ValueError(f"state/action must each have {self.dim} elements")
        if not torch.isfinite(state).all() or not torch.isfinite(action).all():
            raise ValueError("state/action must be finite")
        state = torch.nn.functional.normalize(state, dim=0, eps=self.eps)
        action = torch.nn.functional.normalize(action, dim=0, eps=self.eps)
        if state.norm() <= self.eps or action.norm() <= self.eps:
            raise ValueError("zero state/action key is not admissible")
        if self._states is None:
            self._states = state.new_zeros((self.capacity, self.dim))
            self._actions = state.new_zeros((self.capacity, self.dim))
            self._old = torch.zeros(self.capacity, device=state.device, dtype=torch.int8)
            self._new = torch.zeros(self.capacity, device=state.device, dtype=torch.int8)
        if self._states.device != state.device or self._states.dtype != state.dtype:
            raise ValueError("all events in one memory must share device and dtype")
        i = self._cursor % self.capacity
        self._states[i].copy_(state); self._actions[i].copy_(action)
        self._old[i] = int(old_sign); self._new[i] = int(new_sign)
        self._cursor += 1

    def snapshot(self):
        if self._states is None:
            raise RuntimeError("cannot snapshot empty memory")
        n = min(self.capacity, self._cursor)
        return EventBatch(self._states[:n].detach().clone(), self._actions[:n].detach().clone(),
                          self._old[:n].detach().clone(), self._new[:n].detach().clone())

    def operator(self, state: torch.Tensor, candidate_action: torch.Tensor, return_diagnostics: bool = False):
        state = torch.as_tensor(state).detach().reshape(-1)
        action = torch.as_tensor(candidate_action, device=state.device, dtype=state.dtype).detach().reshape(-1)
        if state.numel() != self.dim or action.numel() != self.dim:
            raise ValueError(f"state/action must each have {self.dim} elements")
        if not torch.isfinite(state).all() or not torch.isfinite(action).all():
            raise ValueError("state/action must be finite")
        state = torch.nn.functional.normalize(state, dim=0, eps=self.eps)
        action = torch.nn.functional.normalize(action, dim=0, eps=self.eps)
        eye = torch.eye(self.dim, device=state.device, dtype=state.dtype)
        if self.size == 0:
            d = {"n_dominated": 0, "n_eligible": 0, "operator_trace": float(self.dim)}
            return (eye, d) if return_diagnostics else eye
        mem = self.snapshot()
        if mem.states.device != state.device or mem.states.dtype != state.dtype:
            raise ValueError("query and memory must share device and dtype")
        ss = (mem.states @ state).clamp(-1, 1)
        aa = (mem.actions @ action).clamp(0, 1)
        dominated = (mem.old_sign < 0) & (mem.new_sign < 0)
        state_conf = ((ss - self.min_state_similarity) / max(1.0 - self.min_state_similarity, self.eps)).clamp(0, 1)
        match_conf = state_conf * aa.pow(self.action_power)
        eligible = dominated & (match_conf > 0)
        if not bool(eligible.any()):
            d = {"n_dominated": int(dominated.sum()), "n_eligible": 0, "operator_trace": float(self.dim)}
            return (eye, d) if return_diagnostics else eye
        logits = ss / self.state_temperature + self.action_power * torch.log(aa.clamp_min(self.eps))
        logits = logits.masked_fill(~eligible, -torch.inf)
        weights = torch.softmax(logits, dim=0)[eligible]
        confidence = match_conf[eligible].max()
        atoms = mem.actions[eligible]
        k = confidence * torch.einsum("n,ni,nj->ij", weights, atoms, atoms)
        k = 0.5 * (k + k.T)
        vals, vecs = torch.linalg.eigh(k)
        vals = vals.clamp(0, 1)
        k = (vecs * vals.unsqueeze(0)) @ vecs.T
        p = 0.5 * ((eye - k) + (eye - k).T)
        eig = torch.linalg.eigvalsh(p)
        d = {"n_dominated": int(dominated.sum()), "n_eligible": int(eligible.sum()),
             "operator_trace": float(torch.trace(p)), "min_eigenvalue": float(eig.min()),
             "max_eigenvalue": float(eig.max()), "match_confidence": float(confidence)}
        return (p, d) if return_diagnostics else p

    def route(self, gradient: torch.Tensor, state: torch.Tensor, return_diagnostics: bool = False):
        if gradient.shape[-1] != self.dim:
            raise ValueError(f"gradient last dimension must be {self.dim}")
        action = gradient.detach().reshape(-1, self.dim).mean(0)
        p, diag = self.operator(state, action, return_diagnostics=True)
        routed = gradient @ p.T
        return (routed, diag) if return_diagnostics else routed
