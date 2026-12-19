"""
Mission 1 (The Fireline) tabular/environmental prediction engine stub.
Intentionally avoids fabricating predictions until the official problem statement and trained artifact exist.
"""

from __future__ import annotations

from pathlib import Path

from config import FIRE_MODEL_PATH


class FireModelNotReadyError(RuntimeError):
    """Raised when no Mission 1 trained fire-risk artifact is available."""


class FireEngine:
    """Placeholder engine for Mission 1 environmental/wildfire modeling."""

    def __init__(self, model_path: Path = FIRE_MODEL_PATH) -> None:
        self.model_path = Path(model_path)

    def is_ready(self) -> bool:
        return self.model_path.exists() and self.model_path.is_file()

    def ensure_ready(self) -> None:
        if not self.is_ready():
            raise FireModelNotReadyError(
                f"No trained Mission 1 fire model found at '{self.model_path}'. "
                "Await kickoff problem statement and dataset before training."
            )
