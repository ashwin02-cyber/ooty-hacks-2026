import json
from pathlib import Path
from backend.services.adaption_client import get_adaption_status


def test_adaption_status_missing_key_never_fabricates_success(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    status = get_adaption_status(manifest_path=tmp_path / "missing.json")
    assert status["api_key_configured"] is False
    assert status["offline_fallback_available"] is False
    assert status["adaptation_status"] == "not_executed"
    assert status["autoscientist_status"] == "not_executed"
    assert status["dataset_id"] is None
    assert "1,000" in status["credit_balance_note"]


def test_adaption_status_loads_valid_cached_manifest_offline(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("ADAPTION_API_KEY", "sk-secret-must-not-leak")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({
            "adaptation_status": "completed_cached",
            "autoscientist_status": "not_executed",
            "dataset_id": "ds-fireline-01",
            "last_operation_id": "op-123",
        }),
        encoding="utf-8",
    )
    status = get_adaption_status(manifest_path=manifest)
    assert status["api_key_configured"] is True
    assert status["offline_fallback_available"] is True
    assert status["dataset_id"] == "ds-fireline-01"
    assert status["last_operation_id"] == "op-123"
    assert "sk-secret-must-not-leak" not in json.dumps(status)


def test_adaption_status_handles_corrupt_manifest_safely(tmp_path: Path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{not valid json", encoding="utf-8")
    status = get_adaption_status(manifest_path=manifest)
    assert status["offline_fallback_available"] is False
    assert status["cache_error"] is not None


def test_adaption_status_exposes_manifest_estimate_fields(tmp_path: Path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps({
            "adaptation_status": "estimated_not_executed",
            "autoscientist_status": "not_executed",
            "dataset_id": "8f63f42b-6daa-41aa-9251-dfddba72576d",
            "upload_status": "pending",
            "rows": 500,
            "training_type": "instruction_dataset",
            "estimated_credits_consumed": 5.0,
            "estimated_minutes": 17.0,
            "estimate_flag": True,
            "contains_blind_labels": False,
        }),
        encoding="utf-8",
    )
    status = get_adaption_status(manifest_path=manifest)
    assert status["dataset_id"] == "8f63f42b-6daa-41aa-9251-dfddba72576d"
    assert status["upload_status"] == "pending"
    assert status["rows"] == 500
    assert status["estimated_credits_consumed"] == 5.0
    assert status["estimated_minutes"] == 17.0
    assert status["estimate_flag"] is True
    assert status["contains_blind_labels"] is False
