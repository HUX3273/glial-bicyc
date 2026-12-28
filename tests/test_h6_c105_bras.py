# -*- coding: utf-8 -*-
"""C105 BRAS unit tests (CPU, no GPU, no training).

Contract coverage:
  V1  flag exists only on the H6-AR config and honours GLIA_H6_C105=0;
  V2  hypergraph_basis / consolidation / overlap reproduce the exact
      LEBTController build formulas;
  V3  new_space_router_terms reproduces the build-time M_A / P_A / W_cyc_new
      construction and P_A is symmetric with spectrum inside [floor_A, 1];
  V4  refresh_new_space_basis updates only the named controller state
      (U_new, ca_new, ov_new, M_A, P_A, W_cyc_new), bumps version, clears the
      wrap cache, and is idempotent on a repeated identical frame;
  V5  basis_overlap_stats / prototype_displacement exact on constructed
      inputs (identical basis -> zero change; analytic linear adapter);
  V6  fail-closed: degenerate / non-finite inputs return None and leave the
      controller state untouched;
  V7  telemetry record is an h6_c105_bras event with finite numeric fields;
  V8  source wiring: bicyc_lebt gates on h6_c105_bras.flag_enabled, refreshes
      before ctl.wrap(adapter, "A"), config enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c105_bras as BRAS  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _psd(dim, seed, scale=1.0):
    g = torch.Generator().manual_seed(int(seed))
    a = torch.randn(dim, dim, generator=g)
    return scale * (a @ a.T / dim + 0.5 * torch.eye(dim))


def _ctl(seed=0, S=8, k_act=3):
    g = torch.Generator().manual_seed(int(seed))
    Z0 = torch.randn(24, S, generator=g) * torch.linspace(0.5, 2.0, S)
    Z0[:, 0] = Z0[:, 0] * 3.0  # make the energy profile non-uniform
    C_slow = _psd(S, 100 + seed)
    U0, _ = BRAS.hypergraph_basis(Z0, k_act)
    terms = BRAS.new_space_router_terms(U0, Z0, C_slow, 0.15, 0.7, 1.0)
    ctl = SimpleNamespace(
        S=S, k_act=k_act, floor_A=0.15, ca_width=0.7, ov_width=1.0,
        C_slow=C_slow, U_new=U0, ca_new=terms["ca_new"], ov_new=terms["ov_new"],
        M_A=terms["M_A"], P_A=terms["P_A"], W_cyc_new=terms["W_cyc_new"],
        version=0, _wrap_cache={"stale": object()},
    )
    return ctl, Z0


class _LinAdapter(nn.Module):
    def __init__(self, dim, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(int(seed))
        self.w = nn.Parameter(torch.randn(dim, dim, generator=g) * 0.3)
        self.b = nn.Parameter(torch.randn(dim, generator=g) * 0.1)

    def forward(self, x):
        return x @ self.w.t() + self.b


class TestC105BRAS(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_boundary_router_refresh))
        self.assertFalse(bool(H6InvariantConfig().use_boundary_router_refresh))
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        old = os.environ.pop("GLIA_H6_C105", None)
        try:
            self.assertTrue(BRAS.flag_enabled(cfg))
            self.assertFalse(BRAS.flag_enabled(None))
            self.assertFalse(BRAS.flag_enabled(H6InvariantConfig()))
            os.environ["GLIA_H6_C105"] = "0"
            self.assertFalse(BRAS.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_C105", None)
            if old is not None:
                os.environ["GLIA_H6_C105"] = old

    def test_pure_ops_reference(self):
        g = torch.Generator().manual_seed(5)
        v = torch.sort(torch.rand(10, generator=g) + 0.05, descending=True).values.flip(0)
        # reference consolidation copied from LEBTController._consolidation
        s, _ = torch.sort(v, descending=True)
        cum = torch.cumsum(s, 0)
        K = int((cum < 0.9).sum().item()) + 1
        K = max(1, min(K, v.numel() - 1))
        thr = s[K - 1].clamp_min(1e-10)
        ca_ref = torch.sigmoid((torch.log(v.clamp_min(1e-12)) - torch.log(thr)) / 0.7)
        ca, K2 = BRAS.consolidation(v, width=0.7)
        self.assertEqual(K, K2)
        self.assertTrue(bool(torch.allclose(ca, ca_ref, atol=1e-7)))
        e_cur = torch.rand(10, generator=g) + 0.01
        e_ref = torch.rand(10, generator=g) + 0.01
        ov = BRAS.overlap(e_cur, e_ref, width=1.0)
        ov_ref = torch.sigmoid(
            (torch.log(e_cur.clamp_min(1e-12)) - torch.log(e_ref.clamp_min(1e-12))) / 1.0)
        self.assertTrue(bool(torch.allclose(ov, ov_ref, atol=1e-7)))

    def test_hypergraph_basis_orthonormal_and_sorted(self):
        g = torch.Generator().manual_seed(6)
        Z = torch.randn(40, 12, generator=g) * torch.linspace(0.2, 3.0, 12)
        U, e = BRAS.hypergraph_basis(Z, 4)
        self.assertEqual(tuple(U.shape), (12, 12))
        self.assertTrue(bool(torch.allclose(U.t() @ U, torch.eye(12), atol=1e-5)))
        self.assertAlmostEqual(float(e.sum()), 1.0, places=5)
        self.assertTrue(bool((e[:-1] >= e[1:] - 1e-7).all()))

    def test_router_terms_match_build_and_pa_spectrum(self):
        g = torch.Generator().manual_seed(7)
        S = 10
        Z = torch.randn(40, S, generator=g) * torch.linspace(0.3, 2.5, S)
        U, _ = BRAS.hypergraph_basis(Z, 4)
        C_slow = _psd(S, 77)
        terms = BRAS.new_space_router_terms(U, Z, C_slow, 0.15, 0.7, 1.0)
        # reference from LEBTController.build (same formulas)
        Zc = Z - Z.mean(0, keepdim=True)
        v_new = torch.diagonal(U.t() @ C_slow @ U).clamp_min(0)
        vp = v_new / v_new.sum().clamp_min(1e-8)
        e_cur = (Zc @ U).var(0)
        e_cur = e_cur / e_cur.sum().clamp_min(1e-8)
        ca_ref, _ = BRAS.consolidation(vp, width=0.7)
        ov_ref = BRAS.overlap(e_cur, vp, width=1.0)
        M_ref = 0.15 + 0.85 * ca_ref
        P_ref = (U * M_ref) @ U.t()
        W_ref = ca_ref / ca_ref.mean()
        self.assertTrue(bool(torch.allclose(terms["M_A"], M_ref, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(terms["P_A"], P_ref, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(terms["ov_new"], ov_ref, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(terms["W_cyc_new"], W_ref, atol=1e-6)))
        P = terms["P_A"]
        self.assertTrue(bool(torch.allclose(P, P.t(), atol=1e-6)))
        ev = torch.linalg.eigvalsh(P)
        self.assertGreaterEqual(float(ev.min()), 0.15 - 1e-4)
        self.assertLessEqual(float(ev.max()), 1.0 + 1e-4)

    def test_refresh_updates_named_state_and_is_idempotent(self):
        ctl, Z0 = _ctl(seed=1)
        g = torch.Generator().manual_seed(99)
        Z1 = Z0 + 0.8 * torch.randn(24, ctl.S, generator=g)
        Z1[:, 0] = Z1[:, 0] * 0.2  # move the activity geometry
        adapter = _LinAdapter(ctl.S, seed=3)
        old_means = torch.randn(6, ctl.S, generator=torch.Generator().manual_seed(4))
        st = BRAS.refresh_new_space_basis(ctl, Z1, adapter=adapter, old_means=old_means)
        self.assertIsNotNone(st)
        self.assertEqual(ctl.version, 1)
        self.assertEqual(ctl._wrap_cache, {})
        self.assertEqual(st["c105_refresh_events"], 1)
        self.assertGreater(st["c105_basis_change"], 0.0)
        self.assertGreater(st["c105_pa_delta_rel"], 0.0)
        self.assertGreater(st["c105_proto_shift"], 0.0)
        # the committed state equals a fresh recomputation on Z1
        U1, _ = BRAS.hypergraph_basis(Z1, ctl.k_act)
        terms1 = BRAS.new_space_router_terms(U1, Z1, ctl.C_slow, 0.15, 0.7, 1.0)
        self.assertTrue(bool(torch.allclose(ctl.P_A, terms1["P_A"], atol=1e-6)))
        self.assertTrue(bool(torch.allclose(ctl.M_A, terms1["M_A"], atol=1e-6)))
        # a repeated refresh on the same frame leaves the map unchanged
        st2 = BRAS.refresh_new_space_basis(ctl, Z1, adapter=adapter, old_means=old_means)
        self.assertIsNotNone(st2)
        self.assertAlmostEqual(st2["c105_basis_change"], 0.0, places=5)
        self.assertLess(st2["c105_pa_delta_rel"], 1e-5)
        self.assertLess(st2["c105_proto_shift"], 1e-5)
        self.assertEqual(ctl.version, 2)

    def test_basis_overlap_and_proto_displacement(self):
        U, _ = BRAS.hypergraph_basis(torch.randn(30, 8, generator=torch.Generator().manual_seed(2)), 3)
        same = BRAS.basis_overlap_stats(U, U)
        self.assertAlmostEqual(same["c105_basis_overlap"], 1.0, places=6)
        self.assertAlmostEqual(same["c105_basis_change"], 0.0, places=6)
        perm = torch.flip(U, dims=[1])
        perm_st = BRAS.basis_overlap_stats(U, perm)
        self.assertAlmostEqual(perm_st["c105_basis_change"], 0.0, places=6)
        # refresh basis for a different activity layout
        U2, _ = BRAS.hypergraph_basis(torch.randn(30, 8, generator=torch.Generator().manual_seed(3)), 3)
        diff = BRAS.basis_overlap_stats(U, U2)
        self.assertGreater(diff["c105_basis_change"], 0.1)
        # analytic linear-adapter displacement
        adapter = _LinAdapter(8, seed=5)
        means = torch.randn(5, 8, generator=torch.Generator().manual_seed(6))
        P1 = torch.eye(8)
        P2 = torch.eye(8) * 0.5
        got = BRAS.prototype_displacement(adapter, means, P1, P2)
        with torch.no_grad():
            disp = (adapter(means) - means) @ (P2 - P1)
            ref = float(disp.norm(dim=1).mean()) / (float(means.norm(dim=1).mean()) + 1e-8)
        self.assertAlmostEqual(got, ref, places=6)
        self.assertEqual(BRAS.prototype_displacement(adapter, means, P1, P1), 0.0)

    def test_fail_closed_degenerate_inputs(self):
        ctl, Z0 = _ctl(seed=2)
        u0, m0, p0 = ctl.U_new.clone(), ctl.M_A.clone(), ctl.P_A.clone()
        bad = Z0.clone()
        bad[0, 0] = float("nan")
        self.assertIsNone(BRAS.refresh_new_space_basis(ctl, bad))
        self.assertIsNone(BRAS.refresh_new_space_basis(ctl, Z0[:1]))
        self.assertIsNone(BRAS.refresh_new_space_basis(ctl, Z0[:, :4]))
        self.assertIsNone(BRAS.refresh_new_space_basis(SimpleNamespace(), Z0))
        self.assertTrue(bool(torch.equal(ctl.U_new, u0)))
        self.assertTrue(bool(torch.equal(ctl.M_A, m0)))
        self.assertTrue(bool(torch.equal(ctl.P_A, p0)))
        self.assertEqual(ctl.version, 0)

    def test_telemetry_record(self):
        rec = BRAS.telemetry_record({
            "c105_refresh_events": 1, "c105_basis_change": 0.25,
            "c105_basis_overlap": 0.75, "c105_pa_delta_rel": 0.1,
            "c105_trace_ratio": 1.01, "c105_proto_shift": 0.02, "c105_n_old": 50,
        }, task=7)
        self.assertEqual(rec["event"], "h6_c105_bras")
        self.assertEqual(rec["task"], 7)
        for k in ("c105_refresh_events", "c105_basis_change", "c105_pa_delta_rel",
                  "c105_proto_shift"):
            self.assertIn(k, rec)
            self.assertTrue(float(rec[k]) == float(rec[k]))

    def test_source_wiring(self):
        bc = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("h6_c105_bras.flag_enabled", bc)
        self.assertIn("h6_c105_bras.refresh_new_space_basis", bc)
        # the refresh must run before the wrapped A_g is built in _adapt_routed
        _adapt_at = bc.index("def _adapt_routed")
        self.assertGreater(bc.index("h6_c105_bras.refresh_new_space_basis"), _adapt_at)
        self.assertLess(bc.index("h6_c105_bras.refresh_new_space_basis"),
                        bc.index('A_g = ctl.wrap(adapter, "A")', _adapt_at))
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_boundary_router_refresh=True", cfg)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_boundary_router_refresh: bool = False", ops)


if __name__ == "__main__":
    unittest.main()
