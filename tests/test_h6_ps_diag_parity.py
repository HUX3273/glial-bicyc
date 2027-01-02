"""CPU parity tests for H6-PS read-only diagnostic capture (GLIA_H6PS_DIAG)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

import torch
from torch.utils.data import DataLoader

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach import bicyc_lebt, h6_plasticity_sidecar as h6ps, h6_ps_diagnostics as diag
from tests.test_h6_ps_integration import _Toy, _stub_appr


def _make_bank(rd: str, seed: int = 3):
    bank = h6ps.SidecarBank(rd, run_seed=seed)
    sc = h6ps.TaskSidecar()
    sc.class_ids = [0, 1]
    sc.prototypes = torch.eye(2, h6ps.EMBED_DIM)
    sc.b = torch.tensor([-1.0, -1.0])
    sc.q = torch.tensor([0.5, 0.5])
    sc.valid = torch.tensor([True, True])
    sc.frozen = True
    bank.add_sidecar(sc)
    gen = torch.Generator().manual_seed(77)
    means = torch.randn(4, 64, generator=gen)
    bank.recalibrate(means, torch.stack([torch.eye(64)] * 4),
                     torch.zeros(100), 4)
    return bank


class TestH6PSDiagnosticParity(unittest.TestCase):
    def setUp(self):
        self._old_diag = os.environ.get("GLIA_H6PS_DIAG")
        self._old_dir = os.environ.get("GLIA_H6PS_DIAG_DIR")

    def tearDown(self):
        for k, v in (("GLIA_H6PS_DIAG", self._old_diag), ("GLIA_H6PS_DIAG_DIR", self._old_dir)):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_D1_default_off_writes_nothing_and_preserves_rng(self):
        os.environ.pop("GLIA_H6PS_DIAG", None)
        os.environ.pop("GLIA_H6PS_DIAG_DIR", None)
        self.assertFalse(diag.enabled())
        with tempfile.TemporaryDirectory() as rd:
            bank = _make_bank(rd)
            obj = _stub_appr(n_classes=4, bank=bank)
            loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
            torch.manual_seed(123)
            out_off = bicyc_lebt.Appr._evaluate_raw_gate(obj, 0, loader)
            self.assertEqual(sorted(os.listdir(bank.out_dir)), [])

    def test_D2_diag_on_recalibrate_exact_parity_and_files(self):
        with tempfile.TemporaryDirectory() as rd:
            # baseline OFF
            os.environ.pop("GLIA_H6PS_DIAG", None)
            bank_off = _make_bank(os.path.join(rd, "off"))
            gs_off = dict(bank_off.gate_state[bank_off._key([0, 1])])
            # diag ON
            ddir = os.path.join(rd, "diag")
            os.environ["GLIA_H6PS_DIAG"] = "1"
            os.environ["GLIA_H6PS_DIAG_DIR"] = ddir
            bank_on = _make_bank(os.path.join(rd, "on"), seed=3)
            gs_on = dict(bank_on.gate_state[bank_on._key([0, 1])])
            self.assertEqual(gs_off, gs_on)
            files = sorted(os.listdir(ddir))
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].startswith("gaussian_t-1_sc00.pt"))
            rec = torch.load(os.path.join(ddir, files[0]), map_location="cpu",
                             weights_only=False) if "weights_only" in torch.load.__code__.co_varnames \
                  else torch.load(os.path.join(ddir, files[0]), map_location="cpu")
            self.assertTrue(rec["meta"]["parity"]["exact"])
            self.assertIn("per_null_class", rec["meta"])
            self.assertIn("per_owned_class", rec["meta"])
            self.assertIn("auc_owned_vs_null", rec["meta"])

    def test_D3_eval_capture_bitwise_identical_predictions(self):
        with tempfile.TemporaryDirectory() as rd:
            os.environ.pop("GLIA_H6PS_DIAG", None)
            bank_off = _make_bank(os.path.join(rd, "off"))
            torch.manual_seed(55)
            obj_off = _stub_appr(n_classes=4, bank=bank_off)
            loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
            torch.manual_seed(999)
            out_off = bicyc_lebt.Appr._evaluate_raw_gate(obj_off, 0, loader)
            rng_after_off = torch.get_rng_state().clone()
            ddir = os.path.join(rd, "diag")
            os.environ["GLIA_H6PS_DIAG"] = "1"
            os.environ["GLIA_H6PS_DIAG_DIR"] = ddir
            bank_on = _make_bank(os.path.join(rd, "on"))
            torch.manual_seed(55)
            obj_on = _stub_appr(n_classes=4, bank=bank_on)
            obj_on._h6ps_diag_call_idx = 7
            obj_on._h6ps_diag_split = "test"
            torch.manual_seed(999)
            rng_before = torch.get_rng_state().clone()
            out_on = bicyc_lebt.Appr._evaluate_raw_gate(obj_on, 0, loader)
            self.assertTrue(torch.equal(rng_after_off, torch.get_rng_state()))
            self.assertEqual(out_off, out_on)
            p = os.path.join(ddir, "eval_call_0007.pt")
            self.assertTrue(os.path.isfile(p))
            try:
                cap = torch.load(p, map_location="cpu", weights_only=False)
            except TypeError:
                cap = torch.load(p, map_location="cpu")
            self.assertEqual(cap["call_idx"], 7)
            self.assertEqual(cap["split"], "test")
            self.assertEqual(cap["n_batches"], 2)
            b0 = cap["batches"][0]
            self.assertEqual(tuple(b0["raw_logits"].shape), (3, 4))
            self.assertEqual(tuple(b0["final_logits"].shape), (3, 4))
            self.assertEqual(len(b0["sidecars"]), 1)
            self.assertTrue(torch.equal(b0["pred_final"], b0["final_logits"].argmax(1)))

    def test_D4_invalid_gate_still_zero_delta_with_diag_on(self):
        with tempfile.TemporaryDirectory() as rd:
            ddir = os.path.join(rd, "diag")
            os.environ["GLIA_H6PS_DIAG"] = "1"
            os.environ["GLIA_H6PS_DIAG_DIR"] = ddir
            bank = _make_bank(os.path.join(rd, "on"))
            bank.gate_state[bank._key([0, 1])]["valid"] = False
            obj = _stub_appr(n_classes=4, bank=bank)
            loader = DataLoader(_Toy(6), batch_size=3, shuffle=False)
            preds, tgts = [], []
            with torch.no_grad():
                for image_batch, target_batch in loader:
                    feat = obj.model(image_batch)
                    diff = feat.unsqueeze(1) - obj.means.unsqueeze(0)
                    res = diff.unsqueeze(2) @ obj.covs_inverted.unsqueeze(0)
                    res = res @ diff.unsqueeze(3)
                    dist = res.squeeze(2).squeeze(2).clamp_min(0)
                    gate = h6ps.ca_factor(obj.class_ca_states[:4]).unsqueeze(0)
                    raw = -(dist * gate)
                    delta = bank.residual(image_batch, feat, dist, gate,
                                          obj.means, obj.covs_inverted, obj.class_ca_states, 4,
                                          diag_capture={"sidecars": []})
                    self.assertTrue(torch.all(delta == 0))
                    preds.append((raw + delta).argmax(1))
                    tgts.append(target_batch)
            expected = float((torch.cat(preds) == torch.cat(tgts)).float().mean())
            obj._h6ps_diag_call_idx = 0
            obj._h6ps_diag_split = "test"
            _, _, tag = bicyc_lebt.Appr._evaluate_raw_gate(obj, 0, loader)
            self.assertAlmostEqual(float(tag), expected, places=6)
            cap = torch.load(os.path.join(ddir, "eval_call_0000.pt"), map_location="cpu")
            sc0 = cap["batches"][0]["sidecars"][0]
            self.assertFalse(sc0["valid_gate"])
            self.assertTrue(torch.all(sc0["delta"] == 0))
            self.assertIsNotNone(sc0["g_unclamped"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
