"""NVIDIA GPU and PyTorch CUDA computation tests."""

from __future__ import annotations

import gc
import torch


def test_cuda_available_and_rtx_2050_detected() -> None:
    assert torch.cuda.is_available(), "CUDA must be available on the RTX 2050 machine"
    assert torch.version.cuda is not None
    assert torch.cuda.device_count() >= 1
    assert "RTX 2050" in torch.cuda.get_device_name(0)


def test_cuda_tensor_operation_and_cleanup() -> None:
    assert torch.cuda.is_available()
    torch.cuda.init()
    a = torch.randn(512, 512, device="cuda")
    b = a @ a.T
    torch.cuda.synchronize()
    assert b.device.type == "cuda"
    assert float(b.abs().sum()) > 0.0
    del a, b
    gc.collect()
    torch.cuda.empty_cache()
    assert torch.cuda.memory_allocated(0) < 16 * 1024 * 1024
