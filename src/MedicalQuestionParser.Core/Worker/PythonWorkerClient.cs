using System.Text.Json;
using System.Text.Json.Serialization;

namespace MedicalQuestionParser.Core.Worker;

public sealed record PythonWorkerOptions(string PythonExecutable, string ModuleName);

public sealed record WorkerPdfInfo(
    string Path,
    string FileName,
    long FileSize,
    int PageCount,
    bool HasTextLayer,
    string PdfType);

public sealed record WorkerDeviceSelection(string Mode, bool Fallback, string Reason);

public sealed record WorkerOcrPageResult(string OcrJsonPath, int LineCount);

public sealed record WorkerBatchResult(
    string SummaryPath,
    string AllQuestionsPath,
    int PageCount,
    int TotalQuestions);

public sealed record WorkerBatchProgress(
    int ProcessedPages,
    int PageCount,
    int TotalQuestions,
    int CacheHits,
    int PageNo,
    int PageQuestionCount,
    bool OcrCacheHit);

public sealed record WorkerExportResult(
    int QuestionCount,
    string OutputDirectory,
    string WordPath,
    string ExcelPath);

public sealed class PythonWorkerClient(PythonWorkerOptions options, IProcessRunner processRunner)
{
    private static readonly IReadOnlyDictionary<string, string> PythonUtf8Environment =
        new Dictionary<string, string>
        {
            ["PYTHONIOENCODING"] = "utf-8",
            ["PYTHONUTF8"] = "1"
        };

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    public async Task<WorkerPdfInfo> InspectPdfAsync(string pdfPath, CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(pdfPath);

        var request = new ProcessRequest(
            options.PythonExecutable,
            $"-m {options.ModuleName} inspect-pdf {Quote(pdfPath)}",
            EnvironmentVariables: PythonUtf8Environment);

        var result = await processRunner.RunAsync(request, cancellationToken);
        if (result.ExitCode != 0)
        {
            throw new InvalidOperationException($"Worker inspect-pdf failed: {result.StandardError}");
        }

        var dto = JsonSerializer.Deserialize<PdfInfoDto>(ExtractJsonObject(result.StandardOutput), JsonOptions)
            ?? throw new InvalidOperationException("Worker inspect-pdf returned empty JSON.");

        return new WorkerPdfInfo(
            dto.Path,
            dto.FileName,
            dto.FileSize,
            dto.PageCount,
            dto.HasTextLayer,
            dto.PdfType);
    }

    public async Task<WorkerDeviceSelection> SelectDeviceAsync(string mode, CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(mode);

        var request = new ProcessRequest(
            options.PythonExecutable,
            $"-m {options.ModuleName} select-device --mode {mode}",
            EnvironmentVariables: PythonUtf8Environment);

        var result = await processRunner.RunAsync(request, cancellationToken);
        if (result.ExitCode != 0)
        {
            throw new InvalidOperationException($"Worker select-device failed: {result.StandardError}");
        }

        var dto = JsonSerializer.Deserialize<DeviceSelectionDto>(ExtractJsonObject(result.StandardOutput), JsonOptions)
            ?? throw new InvalidOperationException("Worker select-device returned empty JSON.");

        return new WorkerDeviceSelection(dto.Mode, dto.Fallback, dto.Reason);
    }

    public async Task<WorkerOcrPageResult> OcrPageAsync(
        string pdfPath,
        int pageNo,
        int dpi,
        string outputDirectory,
        string engine,
        CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(pdfPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputDirectory);
        ArgumentException.ThrowIfNullOrWhiteSpace(engine);
        if (pageNo < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(pageNo), "Page number is 1-based.");
        }
        if (dpi <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(dpi), "DPI must be greater than 0.");
        }

        var request = new ProcessRequest(
            options.PythonExecutable,
            $"-m {options.ModuleName} ocr-page {Quote(pdfPath)} --page {pageNo} --dpi {dpi} --output {Quote(outputDirectory)} --engine {engine}",
            EnvironmentVariables: PythonUtf8Environment);

        var result = await processRunner.RunAsync(request, cancellationToken);
        if (result.ExitCode != 0)
        {
            throw new InvalidOperationException($"Worker ocr-page failed: {result.StandardError}");
        }

        var dto = JsonSerializer.Deserialize<OcrPageDto>(ExtractJsonObject(result.StandardOutput), JsonOptions)
            ?? throw new InvalidOperationException("Worker ocr-page returned empty JSON.");

        return new WorkerOcrPageResult(dto.OcrJsonPath, dto.LineCount);
    }

    public async Task<WorkerBatchResult> ProcessPagesAsync(
        string pdfPath,
        string pageRange,
        int dpi,
        string outputDirectory,
        string engine,
        bool reuseCache,
        CancellationToken cancellationToken)
    {
        return await ProcessPagesAsync(
            pdfPath,
            pageRange,
            dpi,
            outputDirectory,
            engine,
            reuseCache,
            progress: null,
            cancellationToken);
    }

    public async Task<WorkerBatchResult> ProcessPagesAsync(
        string pdfPath,
        string pageRange,
        int dpi,
        string outputDirectory,
        string engine,
        bool reuseCache,
        IProgress<WorkerBatchProgress>? progress,
        CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(pdfPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(pageRange);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputDirectory);
        ArgumentException.ThrowIfNullOrWhiteSpace(engine);
        if (dpi <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(dpi), "DPI must be greater than 0.");
        }

        var reuseCacheArgument = reuseCache ? " --reuse-cache" : string.Empty;
        var progressArgument = progress is not null ? " --progress-jsonl" : string.Empty;
        var request = new ProcessRequest(
            options.PythonExecutable,
            $"-m {options.ModuleName} process-pages {Quote(pdfPath)} --pages {pageRange} --dpi {dpi} --output {Quote(outputDirectory)} --engine {engine}{reuseCacheArgument}{progressArgument}",
            EnvironmentVariables: PythonUtf8Environment);

        var result = progress is not null && processRunner is IStreamingProcessRunner streamingProcessRunner
            ? await streamingProcessRunner.RunAsync(
                request,
                line =>
                {
                    TryReportProgress(line, progress);
                    return Task.CompletedTask;
                },
                cancellationToken)
            : await processRunner.RunAsync(request, cancellationToken);
        if (result.ExitCode != 0)
        {
            throw new InvalidOperationException($"Worker process-pages failed: {result.StandardError}");
        }

        var dto = JsonSerializer.Deserialize<BatchResultDto>(ExtractJsonObject(result.StandardOutput), JsonOptions)
            ?? throw new InvalidOperationException("Worker process-pages returned empty JSON.");

        return new WorkerBatchResult(
            dto.SummaryPath,
            dto.AllQuestionsPath,
            dto.PageCount,
            dto.TotalQuestions);
    }

    public async Task<WorkerExportResult> ExportQuestionsAsync(
        string allQuestionsPath,
        string outputDirectory,
        CancellationToken cancellationToken)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(allQuestionsPath);
        ArgumentException.ThrowIfNullOrWhiteSpace(outputDirectory);

        var request = new ProcessRequest(
            options.PythonExecutable,
            $"-m {options.ModuleName} export {Quote(allQuestionsPath)} --output {Quote(outputDirectory)}",
            EnvironmentVariables: PythonUtf8Environment);

        var result = await processRunner.RunAsync(request, cancellationToken);
        if (result.ExitCode != 0)
        {
            throw new InvalidOperationException($"Worker export failed: {result.StandardError}");
        }

        var dto = JsonSerializer.Deserialize<ExportResultDto>(ExtractJsonObject(result.StandardOutput), JsonOptions)
            ?? throw new InvalidOperationException("Worker export returned empty JSON.");

        return new WorkerExportResult(dto.QuestionCount, dto.OutputDirectory, dto.WordPath, dto.ExcelPath);
    }

    private static string Quote(string value)
    {
        return $"\"{value.Replace("\"", "\\\"", StringComparison.Ordinal)}\"";
    }

    private static string ExtractJsonObject(string stdout)
    {
        var lines = stdout.Split(
            ['\r', '\n'],
            StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        for (var index = lines.Length - 1; index >= 0; index--)
        {
            if (!lines[index].StartsWith('{') || !lines[index].EndsWith('}'))
            {
                continue;
            }

            try
            {
                using var _ = JsonDocument.Parse(lines[index]);
                return lines[index];
            }
            catch (JsonException)
            {
            }
        }

        var start = stdout.IndexOf('{', StringComparison.Ordinal);
        var end = stdout.LastIndexOf('}');
        if (start < 0 || end < start)
        {
            throw new InvalidOperationException($"Worker did not return a JSON object. Output: {stdout}");
        }

        return stdout[start..(end + 1)];
    }

    private static void TryReportProgress(string line, IProgress<WorkerBatchProgress> progress)
    {
        var trimmed = line.Trim();
        if (!trimmed.StartsWith('{') || !trimmed.EndsWith('}'))
        {
            return;
        }

        try
        {
            var dto = JsonSerializer.Deserialize<BatchProgressDto>(trimmed, JsonOptions);
            if (dto?.Event != "page_processed")
            {
                return;
            }

            progress.Report(
                new WorkerBatchProgress(
                    dto.ProcessedPages,
                    dto.PageCount,
                    dto.TotalQuestions,
                    dto.CacheHits,
                    dto.PageNo,
                    dto.PageQuestionCount,
                    dto.OcrCacheHit));
        }
        catch (JsonException)
        {
            // Native libraries may write diagnostic text to stdout; ignore non-progress JSON.
        }
    }

    private sealed record PdfInfoDto(
        [property: JsonPropertyName("path")] string Path,
        [property: JsonPropertyName("file_name")] string FileName,
        [property: JsonPropertyName("file_size")] long FileSize,
        [property: JsonPropertyName("page_count")] int PageCount,
        [property: JsonPropertyName("has_text_layer")] bool HasTextLayer,
        [property: JsonPropertyName("pdf_type")] string PdfType);

    private sealed record DeviceSelectionDto(
        [property: JsonPropertyName("mode")] string Mode,
        [property: JsonPropertyName("fallback")] bool Fallback,
        [property: JsonPropertyName("reason")] string Reason);

    private sealed record OcrPageDto(
        [property: JsonPropertyName("ocr_json_path")] string OcrJsonPath,
        [property: JsonPropertyName("line_count")] int LineCount);

    private sealed record BatchResultDto(
        [property: JsonPropertyName("summary_path")] string SummaryPath,
        [property: JsonPropertyName("all_questions_path")] string AllQuestionsPath,
        [property: JsonPropertyName("page_count")] int PageCount,
        [property: JsonPropertyName("total_questions")] int TotalQuestions);

    private sealed record BatchProgressDto(
        [property: JsonPropertyName("event")] string Event,
        [property: JsonPropertyName("processed_pages")] int ProcessedPages,
        [property: JsonPropertyName("page_count")] int PageCount,
        [property: JsonPropertyName("total_questions")] int TotalQuestions,
        [property: JsonPropertyName("cache_hits")] int CacheHits,
        [property: JsonPropertyName("page_no")] int PageNo,
        [property: JsonPropertyName("page_question_count")] int PageQuestionCount,
        [property: JsonPropertyName("ocr_cache_hit")] bool OcrCacheHit);

    private sealed record ExportResultDto(
        [property: JsonPropertyName("question_count")] int QuestionCount,
        [property: JsonPropertyName("output_dir")] string OutputDirectory,
        [property: JsonPropertyName("word_path")] string WordPath,
        [property: JsonPropertyName("excel_path")] string ExcelPath);
}
