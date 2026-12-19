"""
Dynamic GPU/CPU device detection and safe VRAM cleanup utilities.
Never hardcodes 'cuda' if GPU acceleration is unavailable.
"""

from __future__ import annotations

import gc
import os

import torch


def detect_device() -> str:
    """Return 'cuda' if a CUDA-capable GPU is available and not disabled, else 'cpu'."""
    force_cpu = os.getenv("AI_FORCE_CPU", "").strip().lower() in {"1", "true", "yes"}
    if not force_cpu and torch.cuda.is_available():
        return "cuda"
    return "cpu"


def get_device_info() -> dict:
    """Return live GPU/CPU telemetry without holding extra tensors."""
    device = detect_device()
    info: dict = {
        "device": device,
        "torch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "torch_cuda_version": torch.version.cuda,
    }
    if torch.cuda.is_available():
        free_b, total_b = torch.cuda.mem_get_info(0)
        info.update(
            {
                "gpu_name": torch.cuda.get_device_name(0),
                "vram_free_mb": round(free_b / (1024 * 1024), 2),
                "vram_total_mb": round(total_b / (1024 * 1024), 2),
                "vram_allocated_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 2),
            }
        )
    return info


def is_cuda_oom(exc: BaseException) -> bool:
    """Detect PyTorch CUDA out-of-memory errors across exception types."""
    if isinstance(exc, torch.cuda.OutOfMemoryError):
        return True
    msg = str(exc).lower()
    return "out of memory" in msg and "cuda" in msg


def cleanup_gpu_memory() -> None:
    """Trigger Python GC and release unused cached CUDA blocks."""
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
