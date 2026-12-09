"""CPU-only tests for FSCCL-74 IUSM state mapping and lifecycle.

Run from the repo root with the Stage-1C Python:
    PYTHONPATH=src python fsccl74/tests/test_iusm_state.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

import torch
from torch import nn

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from approach.bicyc_iusm import BackboneOptimizerMemory, state_checksum


def make_model(dim: int = 8) -> tuple[nn.Module, nn.Module]:
    backbone = nn.Sequential(nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, dim))
    head = nn.Linear(dim, 3)
    return backbone, head


def one_step(backbone, head, optimizer, x, y):
    optimizer.zero_grad()
    loss = nn.CrossEntropyLoss()(head(backbone(x)), y)
    loss.backward()
    optimizer.step()


def main() -> int:
    torch.manual_seed(0)
    with tempfile.TemporaryDirectory() as td:
        audit = os.path.join(td, "audit.jsonl")
        states = os.path.join(td, "states")
        b1, h1 = make_model()
        # Both backbone and head are optimized, but only backbone is remembered.
        opt1 = torch.optim.SGD(
            list(b1.parameters()) + list(h1.parameters()),
            lr=0.1, momentum=0.9, weight_decay=5e-4)
        mem1 = BackboneOptimizerMemory(b1, audit_path=audit, state_dir=states)
        x = torch.randn(4, 8)
        y = torch.randint(0, 3, (4,))
        for _ in range(3):
            one_step(b1, h1, opt1, x, y)
        payload = mem1.capture(opt1, 0)
        n_params = len(dict(b1.named_parameters()))
        assert set(payload["param_names"]) == set(dict(b1.named_parameters()))
        assert len(payload["param_names"]) == n_params
        assert payload["n_state_tensors"] == n_params
        assert os.path.isfile(mem1.last_state_file)

        # New parameter objects and a new optimizer: no Python id may be used
        # across the boundary.  Names are the only bridge.
        b2, h2 = make_model()
        with torch.no_grad():
            for (n1, p1), (n2, p2) in zip(b1.named_parameters(), b2.named_parameters()):
                assert n1 == n2
                p2.copy_(p1)
            h2.load_state_dict(h1.state_dict())
        opt2 = torch.optim.SGD(
            list(b2.parameters()) + list(h2.parameters()),
            lr=0.1, momentum=0.9, weight_decay=5e-4)
        mem2 = BackboneOptimizerMemory(b2, audit_path=audit, state_dir=states)
        # Recover the file pointer from the previous lifecycle, as the real
        # runner does across task boundaries.
        mem2.last_state_file = mem1.last_state_file
        mem2.last_task = 0
        mem2.last_checksum = payload["checksum"]
        mem2.last_file_sha256 = mem1.last_file_sha256
        mem2.last_param_names = payload["param_names"]
        mem2.last_state_tensors = payload["n_state_tensors"]
        assert mem2.restore(opt2, 1) is True

        restored = mem2._state_from_optimizer(opt2)
        assert state_checksum(restored) == payload["checksum"]
        for name, p in b2.named_parameters():
            assert "momentum_buffer" in opt2.state[p], name
            assert opt2.state[p]["momentum_buffer"].shape == p.shape
        # Head parameters are deliberately absent from the memory.
        for p in h2.parameters():
            assert p not in opt2.state
        assert len(restored) == n_params

        # The optimizer must remain the same class and hyper-parameters.
        assert isinstance(opt2, torch.optim.SGD)
        assert opt2.param_groups[0]["momentum"] == 0.9
        assert opt2.param_groups[0]["lr"] == 0.1

        # Audit is a write-only lifecycle record with checksums and shapes.
        with open(audit, encoding="utf-8") as fh:
            recs = [json.loads(line) for line in fh if line.strip()]
        events = [r["event"] for r in recs]
        assert events.count("start") == 2
        assert events.count("save") == 1
        assert events.count("restore") == 1
        saves = [r for r in recs if r["event"] == "save"]
        restores = [r for r in recs if r["event"] == "restore"]
        assert saves[0]["task"] == 0 and saves[0]["n_state_params"] == n_params
        assert restores[0]["task"] == 1 and restores[0]["from_task"] == 0
        for r in saves + restores:
            assert r["n_state_tensors"] == n_params
            assert r["state_checksum"]
            assert all(s["shape"] for s in r["tensor_specs"])

    print("IUSM_CPU_TEST=PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
