"""Zero-credit Adaption AI authentication, upload, and estimate script.

Verified against `adaption==0.21.0`:
- `client.datasets.list(limit=5)` returns `SyncCursor[DatasetListResponse]`
  with fields `datasets: List[DatasetListResponse]` and `next_cursor: Optional[str]`.
- `client.datasets.upload_file(...)` returns `UploadCompleteByIDResponse`
  with fields `dataset_id` and `status`.
- `client.datasets.adapt(..., estimate=True)` returns `DatasetAdaptResponse`
  with fields `run_id`, `dataset_id`, `estimated_minutes`,
  `estimated_credits_consumed`, `estimate`, `blueprint`,
  `multimodal_pricing_applied`, `credit_multiplier`.

STRICT SAFETY:
- Reads ADAPTION_API_KEY exclusively from environment (never prints or logs it).
- Calls `client.datasets.adapt(..., estimate=True)` ONLY — never starts paid jobs.
- Saves real metadata to `data/adaption_cache/manifest.json` so the dashboard
  displays genuine dataset ID and estimate details.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from adaption import Adaption

ROOT = Path(__file__).resolve().parents[1]
PREPARED_CSV = ROOT / "data" / "adaption_prepared" / "fireline_adaptive_data_prepared.csv"
CACHE_MANIFEST = ROOT / "data" / "adaption_cache" / "manifest.json"


def _verify_prepared_csv(csv_path: Path) -> int:
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = set(reader.fieldnames or [])
        if not {"prompt", "response"}.issubset(cols):
            raise ValueError(f"Prepared CSV missing required prompt/response columns: {cols}")
        row_count = sum(1 for _ in reader)
    return row_count


def main() -> int:
    api_key = os.environ.get("ADAPTION_API_KEY", "").strip()
    if not api_key:
        print("ERROR: ADAPTION_API_KEY is not set in the environment.", file=sys.stderr)
        print(
            "Set it locally in this terminal (do NOT paste in chat): $env:ADAPTION_API_KEY = '<your-key>'",
            file=sys.stderr,
        )
        return 2

    if not PREPARED_CSV.exists():
        print(f"ERROR: Prepared dataset missing: {PREPARED_CSV}", file=sys.stderr)
        return 2

    row_count = _verify_prepared_csv(PREPARED_CSV)
    print(f"CSV_OK: path={PREPARED_CSV} rows={row_count} columns=prompt,response")

    client = Adaption(api_key=api_key)

    # Phase 1: Verify authentication via SyncCursor (.datasets / .next_cursor)
    existing = client.datasets.list(limit=5)
    page_items = list(getattr(existing, "datasets", None) or [])
    has_more = bool(getattr(existing, "next_cursor", None))
    print(f"AUTH_OK: Listed existing datasets (page_items={len(page_items)}, has_more={has_more})")

    # Phase 2: Upload prepared CSV (no adaptation started)
    upload_resp = client.datasets.upload_file(
        PREPARED_CSV,
        name="fireline-wildfire-multi-region-500-stratified",
    )
    dataset_id = getattr(upload_resp, "dataset_id", None)
    upload_status = getattr(upload_resp, "status", "uploaded")
    uploaded_at = datetime.now(timezone.utc).isoformat()
    print(f"UPLOAD_OK: dataset_id={dataset_id} status={upload_status}")

    # Phase 3: Zero-credit estimation ONLY (exact ColumnMapping schema: completion, not response)
    estimate_resp = client.datasets.adapt(
        dataset_id=dataset_id,
        column_mapping={"prompt": "prompt", "completion": "response"},
        training_type="instruction_dataset",
        job_specification={"max_rows": row_count},
        estimate=True,
    )
    est_credits = getattr(estimate_resp, "estimated_credits_consumed", None)
    est_minutes = getattr(estimate_resp, "estimated_minutes", None)
    est_flag = getattr(estimate_resp, "estimate", None)
    credit_mult = getattr(estimate_resp, "credit_multiplier", None)
    multimodal = getattr(estimate_resp, "multimodal_pricing_applied", None)
    print(
        f"ESTIMATE_OK: estimated_credits_consumed={est_credits} "
        f"estimated_minutes={est_minutes} estimate_flag={est_flag} "
        f"credit_multiplier={credit_mult}"
    )

    manifest = {
        "adaptation_status": "estimated_not_executed",
        "autoscientist_status": "not_executed",
        "dataset_id": dataset_id,
        "upload_status": upload_status,
        "uploaded_at": uploaded_at,
        "last_operation_id": None,
        "estimated_credits_consumed": est_credits,
        "estimated_minutes": est_minutes,
        "estimate_flag": est_flag,
        "credit_multiplier": credit_mult,
        "multimodal_pricing_applied": multimodal,
        "source_prepared_csv": str(PREPARED_CSV),
        "rows": row_count,
        "training_type": "instruction_dataset",
        "column_mapping": {"prompt": "prompt", "completion": "response"},
        "contains_blind_labels": False,
        "note": "Zero-credit estimate completed via adaption==0.21.0. Paid adaptation NOT started.",
    }
    CACHE_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    CACHE_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"MANIFEST_SAVED: {CACHE_MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
