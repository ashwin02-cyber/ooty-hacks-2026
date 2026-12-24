"""Adaption AI integration readiness & offline cached-artifact loader.

Honest status reporting only:
- Never logs, exposes, or returns `ADAPTION_API_KEY`.
- Never fabricates API execution, credit consumption, dataset IDs, or model runs.
- Preserves full offline operation when no API key or SDK is present.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
from typing import Any

DEFAULT_CACHE_MANIFEST = (
    Path(__file__).resolve().parents[2] / "data" / "adaption_cache" / "manifest.json"
)


def get_adaption_status(manifest_path: Path | None = None) -> dict[str, Any]:
    """Return honest, secret-free Adaption AI SDK/API/cache status."""
    api_key_configured = bool(os.environ.get("ADAPTION_API_KEY", "").strip())
    sdk_installed = importlib.util.find_spec("adaption") is not None

    cache_file = manifest_path or DEFAULT_CACHE_MANIFEST
    offline_cache_available = False
    cached_manifest: dict[str, Any] | None = None
    cache_error: str | None = None

    if cache_file.exists():
        try:
            parsed = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                offline_cache_available = True
                cached_manifest = parsed
        except (OSError, json.JSONDecodeError) as exc:
            cache_error = f"Invalid cached manifest: {exc}"

    if not sdk_installed:
        connection_status = "sdk_not_installed"
    elif not api_key_configured:
        connection_status = "api_key_missing"
    else:
        connection_status = "ready_not_executed"

    exported_artifact = (
        cached_manifest.get("exported_artifact") if cached_manifest else None
    )
    artifact_exists = False
    artifact_bytes: int | None = None
    if isinstance(exported_artifact, str) and exported_artifact.strip():
        artifact_path = Path(exported_artifact)
        if artifact_path.is_file():
            artifact_exists = True
            try:
                artifact_bytes = artifact_path.stat().st_size
            except OSError:
                artifact_bytes = None

    return {
        "provider": "Adaption AI",
        "docs_url": "https://docs.adaptionlabs.ai/",
        "sdk_package": "adaption",
        "sdk_installed": sdk_installed,
        "api_key_configured": api_key_configured,
        "connection_status": connection_status,
        "credit_balance_note": (
            "User reported 1,000 credits via Ooty Hacks referral link; "
            "additional 1,250 participant allocation is NOT yet verified."
        ),
        "adaptation_status": (
            cached_manifest.get("adaptation_status", "not_executed")
            if cached_manifest
            else "not_executed"
        ),
        "autoscientist_status": (
            cached_manifest.get("autoscientist_status", "not_executed")
            if cached_manifest
            else "not_executed"
        ),
        "dataset_id": cached_manifest.get("dataset_id") if cached_manifest else None,
        "upload_status": cached_manifest.get("upload_status") if cached_manifest else None,
        "uploaded_at": cached_manifest.get("uploaded_at") if cached_manifest else None,
        "rows": cached_manifest.get("rows") if cached_manifest else None,
        "training_type": cached_manifest.get("training_type") if cached_manifest else None,
        "estimated_credits_consumed": (
            cached_manifest.get("estimated_credits_consumed") if cached_manifest else None
        ),
        "estimated_minutes": (
            cached_manifest.get("estimated_minutes") if cached_manifest else None
        ),
        "estimate_flag": cached_manifest.get("estimate_flag") if cached_manifest else None,
        "contains_blind_labels": (
            cached_manifest.get("contains_blind_labels") if cached_manifest else None
        ),
        "last_operation_id": (
            cached_manifest.get("last_operation_id") if cached_manifest else None
        ),
        "output_dataset_id": (
            cached_manifest.get("output_dataset_id") if cached_manifest else None
        ),
        "exported_artifact": exported_artifact,
        "artifact_exists": artifact_exists,
        "artifact_bytes": artifact_bytes,
        "exported_rows": (
            cached_manifest.get("exported_rows") if cached_manifest else None
        ),
        "exported_columns": (
            cached_manifest.get("exported_columns") if cached_manifest else None
        ),
        "started_at": (
            cached_manifest.get("started_at") if cached_manifest else None
        ),
        "finished_at": (
            cached_manifest.get("finished_at") if cached_manifest else None
        ),
        "offline_fallback_available": offline_cache_available,
        "cache_manifest_path": str(cache_file),
        "cache_error": cache_error,
        "note": (
            cached_manifest.get("note")
            if cached_manifest and cached_manifest.get("note")
            else (
                "No Adaption API calls are fabricated. Install `pip install adaption` and set "
                "`ADAPTION_API_KEY` locally in the environment to execute genuine Adaptive Data "
                "or AutoScientist workflows."
            )
        ),
    }
