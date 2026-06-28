namespace MedicalQuestionParser.Core.Ocr;

public enum OcrModeRequest
{
    Auto,
    Cpu,
    Gpu
}

public enum OcrExecutionMode
{
    Cpu,
    Gpu
}

public sealed record GpuProbeResult(bool IsAvailable, string Reason);

public interface IGpuProbe
{
    GpuProbeResult Probe();
}

public sealed record OcrModeSelection(
    OcrExecutionMode Mode,
    bool RequiresFallback,
    string Reason);

public sealed class OcrModeSelector(IGpuProbe gpuProbe)
{
    public OcrModeSelection Select(OcrModeRequest request)
    {
        if (request == OcrModeRequest.Cpu)
        {
            return new OcrModeSelection(OcrExecutionMode.Cpu, RequiresFallback: false, "CPU requested");
        }

        var probe = gpuProbe.Probe();
        if (probe.IsAvailable)
        {
            return new OcrModeSelection(OcrExecutionMode.Gpu, RequiresFallback: false, probe.Reason);
        }

        if (request == OcrModeRequest.Gpu)
        {
            return new OcrModeSelection(OcrExecutionMode.Cpu, RequiresFallback: true, $"GPU requested but unavailable: {probe.Reason}");
        }

        return new OcrModeSelection(OcrExecutionMode.Cpu, RequiresFallback: true, $"Auto GPU fallback: {probe.Reason}");
    }
}
