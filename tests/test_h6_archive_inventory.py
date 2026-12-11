import importlib.util
import json
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "FSCCL76" / "audit_h6_archive_artifacts.py"
SPEC = importlib.util.spec_from_file_location("h6_archive_inventory", MODULE)
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


def test_scan_detects_state_adapter_and_checkpoint_files_without_mutation(tmp_path):
    archive = tmp_path / "archive"
    run = archive / "P1_H6_seed0"
    (run / "audit").mkdir(parents=True)
    (run / "audit" / "prototype_state_task2.pt").write_bytes(b"not deserialized")
    (run / "audit" / "adapter_transport.json").write_text('{"adapter": true}')
    (run / "checkpoints").mkdir()
    (run / "checkpoints" / "model_best.pth").write_bytes(b"not deserialized")
    before = sorted(str(p.relative_to(archive)) for p in archive.rglob("*"))
    item = MOD.scan_run(
        {"protocol": "P1", "method": "H6", "seed": 0, "run_dir": str(run)},
        [archive],
    )
    after = sorted(str(p.relative_to(archive)) for p in archive.rglob("*"))
    assert item["exists"] is True
    assert item["allowed_root"] == str(archive)
    assert item["file_count"] == 3
    assert item["matches"]["prototype_or_state"]
    assert item["matches"]["adapter_or_distiller"]
    assert item["matches"]["checkpoint_or_weights"]
    assert before == after


def test_scan_accepts_second_authorized_smoke_root(tmp_path):
    validation = tmp_path / "validation"
    smoke = tmp_path / "smoke"
    run = smoke / "P3_H6_smoke"
    run.mkdir(parents=True)
    item = MOD.scan_run(
        {"protocol": "P3", "method": "H6", "seed": 0, "run_dir": str(run)},
        [validation, smoke],
    )
    assert item["exists"] is True
    assert item["allowed_root"] == str(smoke)


def test_scan_refuses_run_outside_authorized_roots(tmp_path):
    archive = tmp_path / "archive"
    outside = tmp_path / "outside"
    archive.mkdir()
    outside.mkdir()
    item = MOD.scan_run(
        {"protocol": "P2", "method": "H6", "seed": 1, "run_dir": str(outside)},
        [archive],
    )
    assert item["exists"] is True
    assert item["allowed_root"] is None
    assert "run_dir_outside_all_authorized_roots_refused" in item["errors"]
    assert item["file_count"] == 0


def test_scan_reports_missing_run(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    item = MOD.scan_run(
        {"protocol": "P3", "method": "H6", "seed": 2,
         "run_dir": str(archive / "missing")},
        [archive],
    )
    assert item["exists"] is False
    assert "run_dir_missing" in item["errors"]


def test_small_file_hash_is_deterministic(tmp_path):
    p = tmp_path / "meta.json"
    p.write_text(json.dumps({"ok": True}))
    assert MOD.sha256_small(p) == MOD.sha256_small(p)
