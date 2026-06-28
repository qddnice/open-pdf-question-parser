using MedicalQuestionParser.Core.Ocr;

namespace MedicalQuestionParser.Core.Tests;

public sealed class OcrModeSelectorTests
{
    [Fact]
    public void Select_CpuRequest_AlwaysUsesCpu()
    {
        var selector = new OcrModeSelector(new StubGpuProbe(true));

        var result = selector.Select(OcrModeRequest.Cpu);

        Assert.Equal(OcrExecutionMode.Cpu, result.Mode);
        Assert.False(result.RequiresFallback);
    }

    [Fact]
    public void Select_AutoRequest_UsesGpuWhenProbePasses()
    {
        var selector = new OcrModeSelector(new StubGpuProbe(true));

        var result = selector.Select(OcrModeRequest.Auto);

        Assert.Equal(OcrExecutionMode.Gpu, result.Mode);
        Assert.False(result.RequiresFallback);
    }

    [Fact]
    public void Select_AutoRequest_FallsBackToCpuWhenProbeFails()
    {
        var selector = new OcrModeSelector(new StubGpuProbe(false, "nvidia-smi missing"));

        var result = selector.Select(OcrModeRequest.Auto);

        Assert.Equal(OcrExecutionMode.Cpu, result.Mode);
        Assert.True(result.RequiresFallback);
        Assert.Contains("nvidia-smi missing", result.Reason);
    }

    private sealed class StubGpuProbe(bool available, string reason = "ok") : IGpuProbe
    {
        public GpuProbeResult Probe() => new(available, reason);
    }
}
