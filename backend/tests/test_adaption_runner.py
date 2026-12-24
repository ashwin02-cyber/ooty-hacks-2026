"""Unit tests for scripts/run_adaption_adaptive_data.py contract safety (zero live credits)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from scripts import run_adaption_adaptive_data as runner


class _FakeBinaryResponse:
    def __init__(self, payload: bytes):
        self._payload = payload
        self.closed = False

    def read(self) -> bytes:
        return self._payload

    def close(self) -> None:
        self.closed = True


class _FakeDatasets:
    def __init__(self, statuses, est_resp, run_resp=None, csv_bytes=b"prompt,response\nhi,ok\n"):
        self.statuses = list(statuses)
        self.est_resp = est_resp
        self.run_resp = run_resp
        self.csv_bytes = csv_bytes
        self.adapt_calls = []
        self.download_calls = []
        self.last_response = None

    def get_status(self, dataset_id: str):
        if len(self.statuses) > 1:
            return self.statuses.pop(0)
        return self.statuses[0]

    def adapt(self, **kwargs):
        self.adapt_calls.append(kwargs)
        return self.est_resp if kwargs.get("estimate") else self.run_resp

    def download(self, dataset_id: str, **kwargs):
        self.download_calls.append((dataset_id, kwargs))
        self.last_response = _FakeBinaryResponse(self.csv_bytes)
        return self.last_response


def test_dry_run_uses_completion_key_and_never_starts_paid_run(tmp_path: Path):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps({"dataset_id": "ds-123"}), encoding="utf-8")
    ds = _FakeDatasets(
        statuses=[SimpleNamespace(dataset_id="ds-123", status="awaiting_input", row_count=500, progress=None)],
        est_resp=SimpleNamespace(
            estimated_credits_consumed=5.0,
            estimated_minutes=17.0,
            estimate=True,
            multimodal_pricing_applied=False,
            credit_multiplier=None,
        ),
    )
    client = SimpleNamespace(datasets=ds)

    rc = runner.run_adaptive_data(
        dry_run=True,
        manifest_path=manifest_path,
        out_csv=tmp_path / "out.csv",
        client=client,
    )
    assert rc == 0
    assert len(ds.adapt_calls) == 1
    assert ds.adapt_calls[0]["estimate"] is True
    assert ds.adapt_calls[0]["column_mapping"] == {"prompt": "prompt", "completion": "response"}
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["adaptation_status"] == "estimated_not_executed"
    assert saved["upload_status"] == "awaiting_input"
    assert saved["column_mapping"] == {"prompt": "prompt", "completion": "response"}


def test_aborts_if_estimate_exceeds_credit_limit_or_multimodal(tmp_path: Path):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps({"dataset_id": "ds-123"}), encoding="utf-8")
    ds = _FakeDatasets(
        statuses=[SimpleNamespace(dataset_id="ds-123", status="awaiting_input", row_count=500, progress=None)],
        est_resp=SimpleNamespace(
            estimated_credits_consumed=6.0,
            estimated_minutes=20.0,
            estimate=True,
            multimodal_pricing_applied=False,
            credit_multiplier=None,
        ),
    )
    rc = runner.run_adaptive_data(
        dry_run=False,
        manifest_path=manifest_path,
        out_csv=tmp_path / "out.csv",
        client=SimpleNamespace(datasets=ds),
    )
    assert rc == 3
    assert len(ds.adapt_calls) == 1  # Never called estimate=False

    ds_mm = _FakeDatasets(
        statuses=[SimpleNamespace(dataset_id="ds-123", status="awaiting_input", row_count=500, progress=None)],
        est_resp=SimpleNamespace(
            estimated_credits_consumed=5.0,
            estimated_minutes=17.0,
            estimate=True,
            multimodal_pricing_applied=True,
            credit_multiplier=10.0,
        ),
    )
    rc_mm = runner.run_adaptive_data(
        dry_run=False,
        manifest_path=manifest_path,
        out_csv=tmp_path / "out.csv",
        client=SimpleNamespace(datasets=ds_mm),
    )
    assert rc_mm == 3
    assert len(ds_mm.adapt_calls) == 1


def test_paid_flow_waits_past_transient_awaiting_input_and_closes_download(tmp_path: Path, monkeypatch):
    import adaption.lib.polling as polling_mod
    monkeypatch.setattr(polling_mod.time, "sleep", lambda _s: None)
    manifest_path = tmp_path / "manifest.json"
    out_csv = tmp_path / "adapted.csv"
    manifest_path.write_text(json.dumps({"dataset_id": "ds-in"}), encoding="utf-8")
    ds = _FakeDatasets(
        statuses=[
            SimpleNamespace(dataset_id="ds-in", status="awaiting_input", row_count=500, progress=None),
            # Transient awaiting_input immediately after launch MUST NOT abort polling
            SimpleNamespace(dataset_id="ds-out", status="awaiting_input", row_count=500, progress=None),
            SimpleNamespace(dataset_id="ds-out", status="succeeded", row_count=500, progress=None),
        ],
        est_resp=SimpleNamespace(
            estimated_credits_consumed=5.0,
            estimated_minutes=17.0,
            estimate=True,
            multimodal_pricing_applied=False,
            credit_multiplier=None,
        ),
        run_resp=SimpleNamespace(run_id="run-999", dataset_id="ds-out"),
        csv_bytes=b"prompt,response\nq1,a1\nq2,a2\n",
    )

    rc = runner.run_adaptive_data(
        dry_run=False,
        manifest_path=manifest_path,
        out_csv=out_csv,
        client=SimpleNamespace(datasets=ds),
    )
    assert rc == 0
    assert len(ds.adapt_calls) == 2
    assert ds.adapt_calls[1]["estimate"] is False
    assert ds.adapt_calls[1]["column_mapping"] == {"prompt": "prompt", "completion": "response"}
    assert "idempotency_key" in ds.adapt_calls[1]["job_specification"]
    assert ds.download_calls == [("ds-out", {"file_format": "csv"})]
    assert ds.last_response.closed is True
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["adaptation_status"] == "completed_cached"
    assert saved["last_operation_id"] == "run-999"
    assert saved["output_dataset_id"] == "ds-out"
    assert saved["exported_rows"] == 2
