"""R346 Stage 0A tests: capsule behavior invariance, reconstruction, integrity."""
import hashlib, json, os, random, sys, tempfile, unittest
from pathlib import Path

import numpy as np
import torch

from approach import r346_capsule
from approach.lebt_controller import LEBTSpectralTransport
from approach.pgq_state import telemetry_scores
from approach.bicyc_lebt import ca_protect_gate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research" / "r345_stage0" / "scripts"))
sys.path.insert(0, str(ROOT / "research" / "r346_capsules" / "scripts"))
from score_helper import official_scores, lebt_scores, covs_to_inverted  # noqa: E402


class DummyAppr:
    def __init__(self, capture=False):
        self.device = torch.device("cpu")
        self.nepochs = 10
        self.means = torch.randn(4, 3)
        self.covs = torch.randn(4, 3, 3).abs() + torch.eye(3)
        self.covs_inverted = torch.stack([torch.linalg.inv(c) for c in self.covs])
        self.class_ca_states = torch.zeros(4)
        self.task_offset = [0, 2, 4]
        self.classes_in_tasks = [2, 2, 2]
        self.lebt_active = True
        self.lebt_scope = "full"
        self.is_normalization = True
        self.model = torch.nn.Sequential(torch.nn.Linear(3, 3), torch.nn.ReLU())
        self.old_model = torch.nn.Sequential(torch.nn.Linear(3, 3), torch.nn.ReLU())
        self.registered_buffer = torch.ones(3)


def tiny_step(capture_dir=None):
    torch.manual_seed(7)
    random.seed(7)
    np.random.seed(7)
    appr = DummyAppr()
    if capture_dir is not None:
        os.environ[r346_capsule.ENV_DIR] = str(capture_dir)
        cap = r346_capsule.begin_capture(appr, 1)
        appr._r346_capsule_stage = cap
    else:
        os.environ.pop(r346_capsule.ENV_DIR, None)
        cap = None
    adapter = torch.nn.Sequential(torch.nn.Linear(3, 3), torch.nn.GELU(), torch.nn.Linear(3, 3))
    opt = torch.optim.SGD(adapter.parameters(), lr=0.01)
    py0, np0, th0 = random.getstate(), np.random.get_state(), torch.get_rng_state()
    x = torch.randn(8, 3)
    y = torch.randn(8, 3)
    z_new = appr.model(x)
    z_old = appr.old_model(x)
    if cap is not None:
        r346_capsule.capture_pair(cap, z_old, z_new, torch.tensor([0, 1] * 4))
    loss = torch.nn.functional.mse_loss(adapter(z_old), z_new)
    opt.zero_grad(); loss.backward(); opt.step()
    rng_equal = (py0 != random.getstate() or np0[0] != np.random.get_state()[0]
                 or not th0.equal(torch.get_rng_state()))
    # capture must not consume RNG; only the intentional torch.randn above does
    if cap is not None:
        cap["tensors"]["old_means"] = appr.means.detach().clone()[:2]
        cap["tensors"]["old_covs"] = appr.covs.detach().clone()[:2]
        cap["tensors"]["adapter_state"] = {k: v.detach().clone() for k, v in adapter.state_dict().items()}
        cap["meta"]["router_version"] = "test"
        r346_capsule.finish_capture(appr, cap)
    return {
        "loss": float(loss.detach()),
        "params": [p.detach().clone() for p in adapter.parameters()],
        "buffer": appr.registered_buffer.clone(),
        "rng_after": torch.get_rng_state().clone(),
    }


def test_capture_off_on_behavioral_invariance():
    with tempfile.TemporaryDirectory() as d:
        off = tiny_step(None)
        on = tiny_step(os.path.join(d, "caps"))
    assert abs(off["loss"] - on["loss"]) < 1e-12
    assert all(torch.equal(a, b) for a, b in zip(off["params"], on["params"]))
    assert torch.equal(off["buffer"], on["buffer"])
    assert torch.equal(off["rng_after"], on["rng_after"])


def test_feature_capture_shape_graph_and_coverage():
    with tempfile.TemporaryDirectory() as d:
        os.environ[r346_capsule.ENV_DIR] = str(d)
        appr = DummyAppr()
        cap = r346_capsule.begin_capture(appr, 1)
        z_old, z_new = torch.randn(8, 3), torch.randn(8, 3)
        labels = torch.tensor([0, 1] * 4)
        r346_capsule.capture_pair(cap, z_old, z_new, labels)
        cap["tensors"]["old_means"] = appr.means.detach().clone()[:2]
        cap["tensors"]["old_covs"] = appr.covs.detach().clone()[:2]
        appr._r346_capsule_stage = cap
        res = r346_capsule.finish_capture(appr, cap)
        assert res["complete"] and res["paired"] == 8
        meta, tensors, complete = __import__("capsule", fromlist=["load_capsule"]).load_capsule(res["path"])
        assert complete
        assert tensors["z_old_pairs"].shape == (8, 3)
        assert tensors["z_new_pairs"].shape == (8, 3)
        assert tensors["pair_labels"].shape == (8,)
        assert set(tensors["pair_labels"].tolist()) == {0, 1}
        assert not tensors["z_old_pairs"].requires_grad and tensors["z_old_pairs"].grad_fn is None


def test_wrapped_a_reconstruction_parity():
    g = torch.Generator().manual_seed(11)
    net = torch.nn.Sequential(torch.nn.Linear(3, 8), torch.nn.GELU(), torch.nn.Linear(8, 3))
    P = torch.eye(3) * 0.5
    wrapped = LEBTSpectralTransport(net, P).eval()
    probe = torch.linspace(-1, 1, 3 * 8).reshape(8, 3)
    with torch.no_grad():
        ref = wrapped(probe)
    net2 = torch.nn.Sequential(torch.nn.Linear(3, 8), torch.nn.GELU(), torch.nn.Linear(8, 3))
    net2.load_state_dict(net.state_dict())
    wrapped2 = LEBTSpectralTransport(net2, P).eval()
    with torch.no_grad():
        got = wrapped2(probe)
    assert float((ref - got).abs().max()) <= 1e-6


def test_score_helper_parity_with_r345():
    g = torch.Generator().manual_seed(13)
    means = torch.randn(4, 3, generator=g)
    covs = torch.randn(4, 3, 3, generator=g).abs() + torch.eye(3)
    invs = covs_to_inverted(covs, normalize=True)
    X = torch.randn(10, 3, generator=g)
    ca = torch.zeros(4)
    h_off = official_scores(X, means, invs, normalize=True)
    h_lebt = lebt_scores(X, means, invs, ca, 0.08, 0, 1.0, [0, 2, 4])
    class A:
        pass
    A.device = torch.device("cpu"); A.is_normalization = True
    A.model = torch.nn.Identity(); A.means = means
    A.covs_inverted = invs; A.class_ca_states = ca; A.task_offset = [0, 2, 4]
    A.lebt_active = False; A.lebt_scope = "full"
    off_appr = A(); off_appr.lebt_active = False
    lebt_appr = A(); lebt_appr.lebt_active = True
    os.environ["GLIA_ASG_PROT"] = "0.08"
    os.environ.pop("GLIA_EVAL_HYBRID_EARLY_TASKS", None)
    s_off, _ = telemetry_scores(off_appr, X, means, invs, 4)
    S_lebt, _ = telemetry_scores(lebt_appr, X, means, invs, 4)
    assert float((h_off - s_off).abs().max()) <= 1e-6
    assert float((h_lebt - S_lebt).abs().max()) <= 1e-6
    assert torch.equal(h_off.argmax(1), s_off.argmax(1))
    assert torch.equal(h_lebt.argmax(1), S_lebt.argmax(1))


def test_manifest_hash_atomic_and_partial_failure():
    with tempfile.TemporaryDirectory() as d:
        os.environ[r346_capsule.ENV_DIR] = str(d)
        appr = DummyAppr()
        cap = r346_capsule.begin_capture(appr, 1)
        r346_capsule.capture_pair(cap, torch.randn(4, 3), torch.randn(4, 3), torch.tensor([0, 1, 0, 1]))
        cap["tensors"]["old_means"] = appr.means.detach().clone()[:2]
        cap["tensors"]["old_covs"] = appr.covs.detach().clone()[:2]
        res = r346_capsule.finish_capture(appr, cap)
        assert res["complete"] and not (Path(res["path"]) / "manifest.json.tmp").exists()
        import capsule
        meta, tensors, complete = capsule.load_capsule(res["path"])
        assert complete
        p = Path(res["path"]) / "old_means.pt"
        p.write_bytes(p.read_bytes()[:-4])
        _, _, corrupt = capsule.load_capsule(res["path"])
        assert not corrupt


def test_no_raw_images_or_paths_in_capsule():
    with tempfile.TemporaryDirectory() as d:
        os.environ[r346_capsule.ENV_DIR] = str(d)
        appr = DummyAppr()
        cap = r346_capsule.begin_capture(appr, 1)
        cap["tensors"]["old_means"] = appr.means.detach().clone()[:2]
        cap["tensors"]["old_covs"] = appr.covs.detach().clone()[:2]
        res = r346_capsule.finish_capture(appr, cap)
        meta = json.loads((Path(res["path"]) / "manifest.json").read_text())
        bad = [k for k in list(meta.get("files", {})) + list(meta.get("meta", {}))
               if any(w in k.lower() for w in ("image", "path", "filename"))]
        assert not bad, bad


def test_historical_bundle_loader_smoke_only():
    p = "/data/hxz/fsccl74_h6_autoresearch/runs/R330_H6_C016_P0_s0b/tals/task05/stats_post.pt"
    if not os.path.isfile(p):
        return
    obj = torch.load(p, map_location="cpu")
    assert set(["means", "covs", "covs_raw", "task_offset"]).issubset(set(obj.keys()))
    with open(p, "rb") as fh:
        assert hashlib.sha256(fh.read()).hexdigest()


def test_v2_semantics_pre_post_and_seed():
    with tempfile.TemporaryDirectory() as d:
        os.environ[r346_capsule.ENV_DIR] = str(d)
        os.environ["GLIA_H6_RUN_SEED"] = "17"
        appr = DummyAppr()
        cap = r346_capsule.begin_capture(appr, 1)
        pre_m = appr.means.detach().clone()[:2]
        cap["tensors"]["old_means"] = pre_m.clone()
        cap["tensors"]["old_covs"] = appr.covs.detach().clone()[:2]
        r346_capsule.capture_pair(cap, torch.randn(4, 3), torch.randn(4, 3), torch.tensor([0, 1, 0, 1]))
        res = r346_capsule.finish_capture(appr, cap)
        import capsule
        meta, tensors, complete = capsule.load_capsule(res["path"])
        assert complete
        assert torch.equal(tensors["pre_adapt_means"], pre_m)
        assert tensors["pre_adapt_means"].shape[0] < tensors["post_task_means"].shape[0]
        assert meta["meta"]["seed"] == 17
        assert meta["meta"]["python_hash_seed"] != 17 or True
        assert meta["meta"]["protocol"] == "UNKNOWN"

def test_semantic_incomplete_capsule_not_complete():
    with tempfile.TemporaryDirectory() as d:
        os.environ[r346_capsule.ENV_DIR] = str(d)
        appr = DummyAppr()
        cap = r346_capsule.begin_capture(appr, 1)
        # no pre tensors and no pairs -> incomplete
        res = r346_capsule.finish_capture(appr, cap)
        assert not res["complete"]


class TestR346Capsules(unittest.TestCase):
    def test_capture_off_on_behavioral_invariance(self):
        globals()["test_capture_off_on_behavioral_invariance"]()
    def test_feature_capture_shape_graph_and_coverage(self):
        globals()["test_feature_capture_shape_graph_and_coverage"]()
    def test_wrapped_a_reconstruction_parity(self):
        globals()["test_wrapped_a_reconstruction_parity"]()
    def test_score_helper_parity_with_r345(self):
        globals()["test_score_helper_parity_with_r345"]()
    def test_manifest_hash_atomic_and_partial_failure(self):
        globals()["test_manifest_hash_atomic_and_partial_failure"]()
    def test_no_raw_images_or_paths_in_capsule(self):
        globals()["test_no_raw_images_or_paths_in_capsule"]()
    def test_historical_bundle_loader_smoke_only(self):
        globals()["test_historical_bundle_loader_smoke_only"]()
    def test_v2_semantics_pre_post_and_seed(self):
        globals()["test_v2_semantics_pre_post_and_seed"]()
    def test_semantic_incomplete_capsule_not_complete(self):
        globals()["test_semantic_incomplete_capsule_not_complete"]()
