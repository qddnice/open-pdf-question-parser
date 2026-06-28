using MedicalQuestionParser.Core.Worker;

namespace MedicalQuestionParser.Core.Tests;

public sealed class PythonWorkerClientTests
{
    [Fact]
    public async Task InspectPdfAsync_CallsWorkerCliAndParsesJson()
    {
        var runner = new RecordingProcessRunner(
            """
            {
              "path": "D:\\sample.pdf",
              "file_name": "sample.pdf",
              "file_size": 120,
              "page_count": 592,
              "has_text_layer": false,
              "pdf_type": "scanned"
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var info = await client.InspectPdfAsync("D:\\sample.pdf", CancellationToken.None);

        Assert.Equal("sample.pdf", info.FileName);
        Assert.Equal(592, info.PageCount);
        Assert.False(info.HasTextLayer);
        Assert.Equal("scanned", info.PdfType);
        Assert.Equal("E:\\soft\\python3_12\\python.exe", runner.FileName);
        Assert.Equal("-m medical_question_worker.cli inspect-pdf \"D:\\sample.pdf\"", runner.Arguments);
        Assert.Equal("utf-8", runner.EnvironmentVariables["PYTHONIOENCODING"]);
        Assert.Equal("1", runner.EnvironmentVariables["PYTHONUTF8"]);
    }

    [Fact]
    public async Task SelectDeviceAsync_CallsWorkerCliAndParsesJson()
    {
        var runner = new RecordingProcessRunner(
            """
            {
              "mode": "gpu",
              "fallback": false,
              "reason": "NVIDIA GeForce RTX 3060"
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var selection = await client.SelectDeviceAsync("auto", CancellationToken.None);

        Assert.Equal("gpu", selection.Mode);
        Assert.False(selection.Fallback);
        Assert.Contains("RTX 3060", selection.Reason);
        Assert.Equal("-m medical_question_worker.cli select-device --mode auto", runner.Arguments);
        Assert.Equal("utf-8", runner.EnvironmentVariables["PYTHONIOENCODING"]);
        Assert.Equal("1", runner.EnvironmentVariables["PYTHONUTF8"]);
    }

    [Fact]
    public async Task OcrPageAsync_CallsWorkerCliAndParsesJson()
    {
        var runner = new RecordingProcessRunner(
            """
            {
              "ocr_json_path": "artifacts\\ocr-smoke\\page_0001_ocr.json",
              "line_count": 18
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var result = await client.OcrPageAsync("D:\\sample.pdf", 1, 120, "artifacts\\ocr-smoke", "paddle", CancellationToken.None);

        Assert.Equal("artifacts\\ocr-smoke\\page_0001_ocr.json", result.OcrJsonPath);
        Assert.Equal(18, result.LineCount);
        Assert.Equal("-m medical_question_worker.cli ocr-page \"D:\\sample.pdf\" --page 1 --dpi 120 --output \"artifacts\\ocr-smoke\" --engine paddle", runner.Arguments);
        Assert.Equal("utf-8", runner.EnvironmentVariables["PYTHONIOENCODING"]);
    }

    [Fact]
    public async Task OcrPageAsync_IgnoresNativeStdoutBeforeJson()
    {
        var runner = new RecordingProcessRunner(
            """
            ReduceMeanCheckIfOneDNNSupport
            ReduceMeanCheckIfOneDNNSupport
            {
              "ocr_json_path": "artifacts\\ocr-smoke\\page_0001_ocr.json",
              "line_count": 18
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var result = await client.OcrPageAsync("D:\\sample.pdf", 1, 120, "artifacts\\ocr-smoke", "paddle", CancellationToken.None);

        Assert.Equal("artifacts\\ocr-smoke\\page_0001_ocr.json", result.OcrJsonPath);
        Assert.Equal(18, result.LineCount);
    }

    [Fact]
    public async Task ProcessPagesAsync_CallsWorkerCliAndParsesJson()
    {
        var runner = new RecordingProcessRunner(
            """
            {
              "summary_path": "artifacts\\batch-20\\batch_summary.json",
              "all_questions_path": "artifacts\\batch-20\\all_questions.json",
              "page_count": 20,
              "total_questions": 25
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var result = await client.ProcessPagesAsync(
            "D:\\sample.pdf",
            "1-20",
            120,
            "artifacts\\batch-20",
            "paddle",
            reuseCache: true,
            CancellationToken.None);

        Assert.Equal("artifacts\\batch-20\\batch_summary.json", result.SummaryPath);
        Assert.Equal("artifacts\\batch-20\\all_questions.json", result.AllQuestionsPath);
        Assert.Equal(20, result.PageCount);
        Assert.Equal(25, result.TotalQuestions);
        Assert.Equal("-m medical_question_worker.cli process-pages \"D:\\sample.pdf\" --pages 1-20 --dpi 120 --output \"artifacts\\batch-20\" --engine paddle --reuse-cache", runner.Arguments);
        Assert.Equal("utf-8", runner.EnvironmentVariables["PYTHONIOENCODING"]);
    }

    [Fact]
    public async Task ProcessPagesAsync_ReportsProgressFromJsonLines()
    {
        var stdout = """
        {"event":"page_processed","page_no":1,"processed_pages":1,"page_count":2,"total_questions":1,"cache_hits":1,"page_question_count":1,"ocr_cache_hit":true}
        {"event":"page_processed","page_no":2,"processed_pages":2,"page_count":2,"total_questions":3,"cache_hits":1,"page_question_count":2,"ocr_cache_hit":false}
        {"summary_path":"artifacts\\batch\\batch_summary.json","all_questions_path":"artifacts\\batch\\all_questions.json","page_count":2,"total_questions":3}
        """;
        var runner = new StreamingRecordingProcessRunner(stdout);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);
        var progressEvents = new List<WorkerBatchProgress>();
        var progress = new InlineProgress<WorkerBatchProgress>(progressEvents.Add);

        var result = await client.ProcessPagesAsync(
            "D:\\sample.pdf",
            "1-2",
            120,
            "artifacts\\batch",
            "paddle",
            reuseCache: true,
            progress: progress,
            cancellationToken: CancellationToken.None);

        Assert.Equal(2, result.PageCount);
        Assert.Equal(3, result.TotalQuestions);
        Assert.Equal(2, progressEvents.Count);
        Assert.Equal(1, progressEvents[0].ProcessedPages);
        Assert.Equal(1, progressEvents[0].TotalQuestions);
        Assert.Equal(1, progressEvents[0].CacheHits);
        Assert.Equal(2, progressEvents[1].ProcessedPages);
        Assert.Equal(3, progressEvents[1].TotalQuestions);
        Assert.Equal(1, progressEvents[1].CacheHits);
        Assert.Equal("-m medical_question_worker.cli process-pages \"D:\\sample.pdf\" --pages 1-2 --dpi 120 --output \"artifacts\\batch\" --engine paddle --reuse-cache --progress-jsonl", runner.Arguments);
    }

    [Fact]
    public async Task ExportQuestionsAsync_CallsWorkerCliAndParsesJson()
    {
        var runner = new RecordingProcessRunner(
            """
            {
              "question_count": 25,
              "output_dir": "artifacts\\batch-20\\exports",
              "word_path": "artifacts\\batch-20\\exports\\questions.docx",
              "excel_path": "artifacts\\batch-20\\exports\\questions.xlsx"
            }
            """);
        var client = new PythonWorkerClient(
            new PythonWorkerOptions("E:\\soft\\python3_12\\python.exe", "medical_question_worker.cli"),
            runner);

        var result = await client.ExportQuestionsAsync(
            "artifacts\\batch-20\\all_questions.json",
            "artifacts\\batch-20\\exports",
            CancellationToken.None);

        Assert.Equal(25, result.QuestionCount);
        Assert.Equal("artifacts\\batch-20\\exports", result.OutputDirectory);
        Assert.Equal("artifacts\\batch-20\\exports\\questions.docx", result.WordPath);
        Assert.Equal("artifacts\\batch-20\\exports\\questions.xlsx", result.ExcelPath);
        Assert.Equal("-m medical_question_worker.cli export \"artifacts\\batch-20\\all_questions.json\" --output \"artifacts\\batch-20\\exports\"", runner.Arguments);
        Assert.Equal("utf-8", runner.EnvironmentVariables["PYTHONIOENCODING"]);
    }

    private sealed class RecordingProcessRunner(string stdout) : IProcessRunner
    {
        public string? FileName { get; private set; }
        public string? Arguments { get; private set; }
        public IReadOnlyDictionary<string, string> EnvironmentVariables { get; private set; } =
            new Dictionary<string, string>();

        public Task<ProcessResult> RunAsync(ProcessRequest request, CancellationToken cancellationToken)
        {
            FileName = request.FileName;
            Arguments = request.Arguments;
            EnvironmentVariables = request.EnvironmentVariables ?? new Dictionary<string, string>();
            return Task.FromResult(new ProcessResult(0, stdout, string.Empty));
        }
    }

    private sealed class StreamingRecordingProcessRunner(string stdout) : IStreamingProcessRunner
    {
        public string? Arguments { get; private set; }

        public Task<ProcessResult> RunAsync(ProcessRequest request, CancellationToken cancellationToken)
        {
            Arguments = request.Arguments;
            return Task.FromResult(new ProcessResult(0, stdout, string.Empty));
        }

        public async Task<ProcessResult> RunAsync(
            ProcessRequest request,
            Func<string, Task> standardOutputLineReceived,
            CancellationToken cancellationToken)
        {
            Arguments = request.Arguments;
            foreach (var line in stdout.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries))
            {
                await standardOutputLineReceived(line);
            }

            return new ProcessResult(0, stdout, string.Empty);
        }
    }

    private sealed class InlineProgress<T>(Action<T> onReport) : IProgress<T>
    {
        public void Report(T value)
        {
            onReport(value);
        }
    }
}
