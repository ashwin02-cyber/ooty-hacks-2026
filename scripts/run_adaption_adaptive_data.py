"""Execute genuine Adaption AI Adaptive Data workflow with a hard 5-credit cap.

Verified against `adaption==0.21.0`:
- Re-runs `client.datasets.adapt(..., estimate=True)` FIRST and aborts if
  `estimated_credits_consumed > 5.0`.
- Calls `client.datasets.adapt(..., estimate=False)` to launch adaptation on
  existing uploaded dataset `8f63f42b-6daa-41aa-9251-dfddba72576d`.
- Polls `client.datasets.wait_for_completion(dataset_id)` safely.
- Downloads adapted CSV via `client.datasets.download(dataset_id, file_format="csv")`.
- Saves verified metadata to `data/adaption_cache/manifest.json`.
- Never prints or logs ADAPTION_API_KEY.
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
CACHE_DIR = ROOT / "data" / "adaption_cache"
MANIFEST_PATH = CACHE_DIR / "manifest.json"
OUT_CSV = CACHE_DIR / "adapted_fireline_500.csv"

DEFAULT_DATASET_ID = "8f63f42b-6daa-41aa-9251-dfddba72576d"
HARD_CREDIT_LIMIT = 5.0


def main() -> int:
    api_key = os.environ.get("ADAPTION_API_KEY", "").strip()
    if not api_key:
        print("ERROR: ADAPTION_API_KEY is not set in this shell.", file=sys.stderr)
        return 2

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else {}
    dataset_id = manifest.get("dataset_id") or DEFAULT_DATASET_ID

    client = Adaption(api_key=api_key)

    # Step 1: Check current dataset status
    st = client.datasets.get_status(dataset_id)
    print(f"STATUS_BEFORE: dataset_id={dataset_id} status={st.status} row_count={st.row_count} progress={st.progress}")

    # Step 2: Mandatory fresh zero-credit estimate & hard 5-credit guard
    est = client.datasets.adapt(
        dataset_id=dataset_id,
        column_mapping={"prompt": "prompt", "response": "response"},
        training_type="instruction_dataset",
        job_specification={"max_rows": 500},
        estimate=True,
    )
    est_credits = float(getattr(est, "estimated_credits_consumed", None) or 0.0)
    est_minutes = getattr(est, "estimated_minutes", None)
    print(f"ESTIMATE_CHECK: estimated_credits_consumed={est_credits} estimated_minutes={est_minutes}")
    if est_credits > HARD_CREDIT_LIMIT or est_credits <= 0.0:
        print(
            f"ABORTED: Estimated credits ({est_credits}) exceeds hard limit ({HARD_CREDIT_LIMIT}) or is invalid.",
            file=sys.stderr,
        )
        return 3

    # Step 3: Launch real Adaptive Data run (authorised <= 5 credits)
    run_resp = client.datasets.adapt(
        dataset_id=dataset_id,
        column_mapping={"prompt": "prompt", "response": "response"},
        training_type="instruction_dataset",
        job_specification={"max_rows": 500},
        estimate=False,
    )
    run_id = getattr(run_resp, "run_id", None)
    out_dataset_id = getattr(run_resp, "dataset_id", None) or dataset_id
    print(f"ADAPT_STARTED: run_id={run_id} dataset_id={out_dataset_id}")

    # Update manifest immediately with in-progress real operation ID
    manifest.update({
        "adaptation_status": "processing",
        "last_operation_id": run_id,
        "output_dataset_id": out_dataset_id,
        "estimated_credits_consumed": est_credits,
        "estimated_minutes": est_minutes,
        "estimate_flag": False,
        "started_at": datetime.now(timezone.utc).isoformat(),
    })
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Step 4: Poll until completion (max 40 min)
    final_st = client.datasets.wait_for_completion(out_dataset_id, timeout=2400.0)
    print(
        f"ADAPT_FINISHED: dataset_id={final_st.dataset_id} status={final_st.status} "
        f"row_count={final_st.row_count} progress={final_st.progress}"
    )

    if str(final_st.status).lower() not in {"completed", "complete", "ready", "succeeded"}:
        manifest.update({
            "adaptation_status": str(final_st.status),
            "error_data": str(getattr(final_st, "error_data", None)),
            "finished_at": datetime.now(timezone.utc).isoformat(),
        })
        MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return 4

    # Step 5: Download & validate exported CSV
    resp = client.datasets.download(out_dataset_id, file_format="csv")
    raw_bytes = resp.read()
    OUT_CSV.write_bytes(raw_bytes)
    with OUT_CSV.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = list(reader.fieldnames or [])
        exported_rows = sum(1 for _ in reader)
    print(f"EXPORT_OK: path={OUT_CSV} rows={exported_rows} columns={cols}")

    manifest.update({
        "adaptation_status": "completed_cached",
        "upload_status": str(final_st.status),
        "exported_artifact": str(OUT_CSV),
        "exported_rows": exported_rows,
        "exported_columns": cols,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "note": f"Genuine Adaptive Data run completed (run_id={run_id}) and cached locally for offline use.",
    })
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"MANIFEST_UPDATED: {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
