from medical_question_worker.device import GpuProbeResult, select_ocr_device


def test_auto_selects_gpu_when_probe_passes():
    result = select_ocr_device("auto", lambda: GpuProbeResult(True, "RTX 3060"))

    assert result.mode == "gpu"
    assert result.fallback is False
    assert "RTX 3060" in result.reason


def test_auto_falls_back_to_cpu_when_probe_fails():
    result = select_ocr_device("auto", lambda: GpuProbeResult(False, "nvidia-smi missing"))

    assert result.mode == "cpu"
    assert result.fallback is True
    assert "nvidia-smi missing" in result.reason


def test_cpu_request_never_probes_gpu():
    called = False

    def probe():
        nonlocal called
        called = True
        return GpuProbeResult(True, "unused")

    result = select_ocr_device("cpu", probe)

    assert result.mode == "cpu"
    assert result.fallback is False
    assert called is False
