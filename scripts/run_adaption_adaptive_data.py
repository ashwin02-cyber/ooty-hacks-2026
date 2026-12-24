"""Execute genuine Adaption AI Adaptive Data workflow with a client-side 5-credit cap.

Verified against `adaption==0.21.0`:
- Uses the exact `ColumnMapping` schema: `{"prompt": "prompt", "completion": "response"}`
  (maps the SDK `completion` role to the CSV column named `response`).
- Supports `--dry-run` to inspect `get_status()` and run `estimate=True` only (zero credits).
- Re-runs `client.datasets.adapt(..., estimate=True)` FIRST and aborts if:
  - `estimate` is not True
  - `multimodal_pricing_applied` is True
  - `estimated_credits_consumed <= 0.0` or `> 5.0`
- Passes `job_specification={"max_rows": 500, "idempotency_key": ...}` to prevent
  duplicate credit reservations on retries.
- Note: `adaption==0.21.0` exposes NO server-side `max_credits` hard cap parameter on
  `datasets.adapt()`. Spending protection is strictly client-side via the pre-flight
  `estimate=True` quote check before launching `estimate=False`.
- Polls using `TERMINAL_STATUSES = {"succeeded", "failed"}` from `adaption.lib.polling`
  so transient `awaiting_input` immediately after launch does not abort the run.
- Downloads adapted CSV via `client.datasets.download(out_dataset_id, file_format="csv")`
  and closes the `BinaryAPIResponse` stream safely.
- Never prints or logs ADAPTION_API_KEY.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from adaption import Adaption
from adaption.lib.polling import TERMINAL_STATUSES, poll_until_terminal

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "data" / "adaption_cache"
MANIFEST_PATH = CACHE_DIR / "manifest.json"
OUT_CSV = CACHE_DIR / "adapted_fireline_500.csv"

DEFAULT_DATASET_ID = "8f63f42b-6daa-41aa-9251-dfddba72576d"
HARD_CREDIT_LIMIT = 5.0
COLUMN_MAPPING = {"prompt": "prompt", "completion": "response"}
MAX_ROWS = 500


def _serialize_error_data(error_data) -> dict | str | None:
    if error_data is None:
        return None
    if hasattr(error_data, "model_dump"):
        return error_data.model_dump()
    return str(error_data)


def _save_manifest(manifest: dict, path: Path = MANIFEST_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def run_adaptive_data(
    *,
    dry_run: bool = False,
    credit_limit: float = HARD_CREDIT_LIMIT,
    manifest_path: Path = MANIFEST_PATH,
    out_csv: Path = OUT_CSV,
    client=None,
) -> int:
    if client is None:
        api_key = os.environ.get("ADAPTION_API_KEY", "").strip()
        if not api_key:
            print("ERROR: ADAPTION_API_KEY is not set in this shell.", file=sys.stderr)
            return 2
        client = Adaption(api_key=api_key)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    dataset_id = manifest.get("dataset_id") or DEFAULT_DATASET_ID

    # Step 1: Check current dataset status
    st = client.datasets.get_status(dataset_id)
    print(
        f"STATUS_BEFORE: dataset_id={dataset_id} status={st.status} "
        f"row_count={st.row_count} progress={st.progress}"
    )

    if str(st.status).lower() == "awaiting_input" and not st.row_count:
        print(
            "ABORTED: Dataset reports awaiting_input with no row_count "
            "(document preprocessing may be required before adapt()).",
            file=sys.stderr,
        )
        return 5

    # Step 2: Mandatory fresh zero-credit estimate & client-side spending guard
    est = client.datasets.adapt(
        dataset_id=dataset_id,
        column_mapping=COLUMN_MAPPING,
        training_type="instruction_dataset",
        job_specification={"max_rows": MAX_ROWS},
        estimate=True,
    )
    est_credits = float(getattr(est, "estimated_credits_consumed", None) or 0.0)
    est_minutes = getattr(est, "estimated_minutes", None)
    est_flag = bool(getattr(est, "estimate", False))
    multimodal = bool(getattr(est, "multimodal_pricing_applied", False))
    credit_mult = getattr(est, "credit_multiplier", None)
    print(
        f"ESTIMATE_CHECK: estimated_credits_consumed={est_credits} "
        f"estimated_minutes={est_minutes} estimate={est_flag} "
        f"multimodal_pricing_applied={multimodal}"
    )

    manifest.update({
        "upload_status": str(st.status),
        "rows": st.row_count if st.row_count is not None else manifest.get("rows", MAX_ROWS),
        "column_mapping": dict(COLUMN_MAPPING),
        "estimated_credits_consumed": est_credits,
        "estimated_minutes": est_minutes,
        "estimate_flag": est_flag,
        "multimodal_pricing_applied": multimodal,
        "credit_multiplier": credit_mult,
    })

    if not est_flag:
        print("ABORTED: Pre-flight estimate response did not confirm estimate=True.", file=sys.stderr)
        return 3
    if multimodal:
        print("ABORTED: Unexpected multimodal_pricing_applied=True (higher credit rate).", file=sys.stderr)
        return 3
    if est_credits > credit_limit or est_credits <= 0.0:
        print(
            f"ABORTED: Estimated credits ({est_credits}) exceeds client-side limit ({credit_limit}) or is invalid.",
            file=sys.stderr,
        )
        return 3

    if dry_run:
        manifest.update({
            "adaptation_status": "estimated_not_executed",
            "note": (
                f"Dry-run check complete via adaption==0.21.0. Dataset status is '{st.status}'. "
                f"Zero-credit quote: {est_credits} credits (~{est_minutes} min). Paid run NOT started."
            ),
        })
        _save_manifest(manifest, manifest_path)
        print(f"DRY_RUN_OK: Verified quote <= {credit_limit} credits. Paid run NOT started.")
        return 0

    # Step 3: Launch real Adaptive Data run with idempotency key
    idempotency_key = manifest.get("idempotency_key") or f"fireline-adapt-{uuid.uuid4().hex}"
    manifest["idempotency_key"] = idempotency_key
    run_resp = client.datasets.adapt(
        dataset_id=dataset_id,
        column_mapping=COLUMN_MAPPING,
        training_type="instruction_dataset",
        job_specification={"max_rows": MAX_ROWS, "idempotency_key": idempotency_key},
        estimate=False,
    )
    run_id = getattr(run_resp, "run_id", None)
    out_dataset_id = getattr(run_resp, "dataset_id", None) or dataset_id
    print(f"ADAPT_STARTED: run_id={run_id} dataset_id={out_dataset_id} idempotency_key={idempotency_key}")

    if not run_id:
        print("ERROR: adapt(estimate=False) did not return a run_id.", file=sys.stderr)
        return 4

    manifest.update({
        "adaptation_status": "running",
        "last_operation_id": run_id,
        "output_dataset_id": out_dataset_id,
        "estimate_flag": False,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "note": (
            f"Genuine Adaptive Data run launched (run_id={run_id}, "
            f"output_dataset_id={out_dataset_id}). Polling until succeeded or failed."
        ),
    })
    _save_manifest(manifest, manifest_path)

    # Step 4: Poll strictly until succeeded or failed (do NOT stop on transient awaiting_input)
    final_st = poll_until_terminal(
        client.datasets.get_status,
        out_dataset_id,
        initial_interval=2.0,
        max_interval=30.0,
        backoff_factor=2.0,
        timeout=2400.0,
        terminal_statuses=TERMINAL_STATUSES,
    )
    final_status = str(final_st.status).lower()
    print(
        f"ADAPT_FINISHED: dataset_id={final_st.dataset_id} status={final_status} "
        f"row_count={final_st.row_count} progress={final_st.progress}"
    )

    if final_status != "succeeded":
        manifest.update({
            "adaptation_status": final_status,
            "upload_status": final_status,
            "error_data": _serialize_error_data(getattr(final_st, "error_data", None)),
            "finished_at": datetime.now(timezone.utc).isoformat(),
        })
        _save_manifest(manifest, manifest_path)
        return 4

    # Step 5: Download & validate exported CSV, closing stream cleanly
    resp = client.datasets.download(out_dataset_id, file_format="csv")
    try:
        raw_bytes = resp.read()
    finally:
        close_fn = getattr(resp, "close", None)
        if callable(close_fn):
            close_fn()

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_csv.write_bytes(raw_bytes)
    with out_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = list(reader.fieldnames or [])
        exported_rows = sum(1 for _ in reader)
    print(f"EXPORT_OK: path={out_csv} rows={exported_rows} columns={cols}")

    manifest.update({
        "adaptation_status": "completed_cached",
        "upload_status": final_status,
        "exported_artifact": str(out_csv),
        "exported_rows": exported_rows,
        "exported_columns": cols,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "note": f"Genuine Adaptive Data run completed (run_id={run_id}) and cached locally for offline use.",
    })
    _save_manifest(manifest, manifest_path)
    print(f"MANIFEST_UPDATED: {manifest_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Adaption AI Adaptive Data with <=5 credit client-side guard.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check status and zero-credit estimate only; do NOT launch a paid run.",
    )
    args = parser.parse_args(argv)
    return run_adaptive_data(dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
