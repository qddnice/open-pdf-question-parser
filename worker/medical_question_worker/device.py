from __future__ import annotations

from dataclasses import dataclass
import subprocess


@dataclass(frozen=True)
class GpuProbeResult:
    is_available: bool
    reason: str


@dataclass(frozen=True)
class OcrDeviceSelection:
    mode: str
    fallback: bool
    reason: str


def probe_nvidia_gpu(timeout_seconds: int = 5) -> GpuProbeResult:
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError:
        return GpuProbeResult(False, "nvidia-smi missing")
    except subprocess.TimeoutExpired:
        return GpuProbeResult(False, "nvidia-smi timed out")

    output = completed.stdout.strip()
    if completed.returncode != 0:
        reason = completed.stderr.strip() or f"nvidia-smi exited with {completed.returncode}"
        return GpuProbeResult(False, reason)

    if not output:
        return GpuProbeResult(False, "nvidia-smi returned no GPU")

    first_gpu = output.splitlines()[0]
    return GpuProbeResult(True, first_gpu)


def select_ocr_device(requested: str, probe=probe_nvidia_gpu) -> OcrDeviceSelection:
    normalized = requested.lower().strip()
    if normalized not in {"auto", "cpu", "gpu"}:
        raise ValueError(f"Unsupported OCR device mode: {requested}")

    if normalized == "cpu":
        return OcrDeviceSelection("cpu", False, "CPU requested")

    probe_result = probe()
    if probe_result.is_available:
        return OcrDeviceSelection("gpu", False, probe_result.reason)

    if normalized == "gpu":
        return OcrDeviceSelection("cpu", True, f"GPU requested but unavailable: {probe_result.reason}")

    return OcrDeviceSelection("cpu", True, f"Auto GPU fallback: {probe_result.reason}")
