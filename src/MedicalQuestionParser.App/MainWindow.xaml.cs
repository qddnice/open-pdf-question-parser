using System.IO;
using System.Diagnostics;
using System.Text.Json;
using System.Windows;
using System.Windows.Input;
using MedicalQuestionParser.Core.Processing;
using MedicalQuestionParser.Core.Worker;
using Microsoft.Win32;

namespace MedicalQuestionParser.App;

public partial class MainWindow : Window
{
    private readonly PythonWorkerClient _workerClient;
    private string? _selectedPdfPath;
    private string? _lastBatchOutputDirectory;
    private string? _lastAllQuestionsPath;
    private string? _lastProcessedPageRangeArgument;
    private int _lastPdfPageCount;

    public MainWindow()
    {
        InitializeComponent();
        var pythonExecutable = WorkerPathLocator.FindPythonExecutable();
        _workerClient = new PythonWorkerClient(
            new PythonWorkerOptions(pythonExecutable, "medical_question_worker.cli"),
            new ProcessRunner());
        WorkerValue.Text = pythonExecutable;
    }

    private void SelectPdfButton_Click(object sender, RoutedEventArgs e)
    {
        var dialog = new OpenFileDialog
        {
            Title = "选择扫描版 PDF",
            Filter = "PDF 文件 (*.pdf)|*.pdf",
            CheckFileExists = true,
            Multiselect = false
        };

        if (dialog.ShowDialog(this) != true)
        {
            return;
        }

        _selectedPdfPath = dialog.FileName;
        SelectedPdfText.Text = _selectedPdfPath;
        InspectButton.IsEnabled = true;
        ProcessPagesButton.IsEnabled = true;
        OpenOutputButton.IsEnabled = false;
        ExportButton.IsEnabled = true;
        _lastBatchOutputDirectory = null;
        _lastAllQuestionsPath = null;
        _lastProcessedPageRangeArgument = null;
        _lastPdfPageCount = 0;
        BatchPageCountValue.Text = "-";
        BatchQuestionCountValue.Text = "-";
        BatchCacheHitValue.Text = "-";
        BatchOutputValue.Text = "-";
        WordOutputValue.Text = "-";
        ExcelOutputValue.Text = "-";
        StatusText.Text = "已选择 PDF，点击“检测文档”读取页数、文本层和 OCR 设备。";
    }

    private async void ProcessPagesButton_Click(object sender, RoutedEventArgs e)
    {
        if (string.IsNullOrWhiteSpace(_selectedPdfPath))
        {
            return;
        }

        SetBusy(true, "正在批量处理。首次运行会加载 PaddleOCR，20 页样本可能需要数分钟；复用缓存时会明显更快。");

        try
        {
            await RunBatchProcessingAsync();
        }
        catch (Exception ex)
        {
            StatusText.Text = $"批量处理失败：{ex.Message}";
        }
        finally
        {
            SetBusy(false);
        }
    }

    private async void ExportButton_Click(object sender, RoutedEventArgs e)
    {
        if (string.IsNullOrWhiteSpace(_selectedPdfPath))
        {
            return;
        }

        SetBusy(true, "正在导出 Word 和 Excel。导出只复用结构化 JSON，不会重新 OCR。");

        try
        {
            if (string.IsNullOrWhiteSpace(_lastAllQuestionsPath) || !File.Exists(_lastAllQuestionsPath))
            {
                StatusText.Text = "未发现批量结果，正在先自动批量处理当前页码范围...";
                await RunBatchProcessingAsync();
            }
            else
            {
                var requestedRange = await ResolveSelectedPageRangeAsync();
                if (_lastProcessedPageRangeArgument != requestedRange.ToWorkerArgument())
                {
                    StatusText.Text = "页码范围已变化，正在先按当前范围重新批量处理...";
                    await RunBatchProcessingAsync();
                }
            }

            if (string.IsNullOrWhiteSpace(_lastAllQuestionsPath) || !File.Exists(_lastAllQuestionsPath))
            {
                throw new InvalidOperationException("批量处理未生成 all_questions.json。");
            }

            var outputDirectory = Path.Combine(
                Path.GetDirectoryName(_lastAllQuestionsPath) ?? Environment.CurrentDirectory,
                "exports");

            var result = await _workerClient.ExportQuestionsAsync(
                _lastAllQuestionsPath,
                outputDirectory,
                CancellationToken.None);

            _lastBatchOutputDirectory = result.OutputDirectory;
            WordOutputValue.Text = result.WordPath;
            ExcelOutputValue.Text = result.ExcelPath;
            StatusText.Text = $"导出完成：{result.QuestionCount:N0} 题，Word 和 Excel 已写入 exports 目录。";
            OpenDirectory(result.OutputDirectory);
        }
        catch (Exception ex)
        {
            StatusText.Text = $"导出失败：{ex.Message}";
        }
        finally
        {
            SetBusy(false);
        }
    }

    private void OpenOutputButton_Click(object sender, RoutedEventArgs e)
    {
        if (string.IsNullOrWhiteSpace(_lastBatchOutputDirectory) || !Directory.Exists(_lastBatchOutputDirectory))
        {
            StatusText.Text = "批量输出目录不存在，请先完成批量处理。";
            return;
        }

        OpenDirectory(_lastBatchOutputDirectory);
    }

    private async void InspectButton_Click(object sender, RoutedEventArgs e)
    {
        if (string.IsNullOrWhiteSpace(_selectedPdfPath))
        {
            return;
        }

        SetBusy(true, "正在检测 PDF 和 OCR 设备...");

        try
        {
            var selectedMode = ((System.Windows.Controls.ComboBoxItem)OcrModeComboBox.SelectedItem).Tag?.ToString() ?? "auto";
            var pdfTask = _workerClient.InspectPdfAsync(_selectedPdfPath, CancellationToken.None);
            var deviceTask = _workerClient.SelectDeviceAsync(selectedMode, CancellationToken.None);

            await Task.WhenAll(pdfTask, deviceTask);

            var pdfInfo = await pdfTask;
            var device = await deviceTask;

            ApplyPdfInfo(pdfInfo);
            DeviceValue.Text = device.Fallback
                ? $"{device.Mode.ToUpperInvariant()}，已回退：{device.Reason}"
                : $"{device.Mode.ToUpperInvariant()}，{device.Reason}";
            StatusText.Text = "检测完成。下一阶段会接入页面渲染、分区 OCR、SQLite 入库和导出。";
        }
        catch (Exception ex)
        {
            StatusText.Text = $"检测失败：{ex.Message}";
        }
        finally
        {
            SetBusy(false);
        }
    }

    private void SetBusy(bool isBusy, string? message = null)
    {
        SelectPdfButton.IsEnabled = !isBusy;
        InspectButton.IsEnabled = !isBusy && !string.IsNullOrWhiteSpace(_selectedPdfPath);
        ProcessPagesButton.IsEnabled = !isBusy && !string.IsNullOrWhiteSpace(_selectedPdfPath);
        ExportButton.IsEnabled = !isBusy && !string.IsNullOrWhiteSpace(_selectedPdfPath);
        OpenOutputButton.IsEnabled = !isBusy
            && !string.IsNullOrWhiteSpace(_lastBatchOutputDirectory)
            && Directory.Exists(_lastBatchOutputDirectory);
        OcrModeComboBox.IsEnabled = !isBusy;
        PageStartTextBox.IsEnabled = !isBusy;
        PageEndTextBox.IsEnabled = !isBusy;
        ReuseCacheCheckBox.IsEnabled = !isBusy;
        if (message is not null)
        {
            StatusText.Text = message;
        }
    }

    private async Task RunBatchProcessingAsync()
    {
        if (string.IsNullOrWhiteSpace(_selectedPdfPath))
        {
            throw new InvalidOperationException("请先选择 PDF。");
        }

        var pageRange = await ResolveSelectedPageRangeAsync();
        var pageRangeArgument = pageRange.ToWorkerArgument();
        var outputDirectory = Path.Combine(
            Environment.CurrentDirectory,
            "artifacts",
            $"batch-{pageRange.ToOutputSuffix()}");

        BatchPageCountValue.Text = "0";
        BatchQuestionCountValue.Text = "0";
        BatchCacheHitValue.Text = "0";
        BatchOutputValue.Text = outputDirectory;

        var progress = new Progress<WorkerBatchProgress>(item =>
        {
            BatchPageCountValue.Text = $"{item.ProcessedPages:N0}/{item.PageCount:N0}";
            BatchQuestionCountValue.Text = item.TotalQuestions.ToString("N0");
            BatchCacheHitValue.Text = item.CacheHits.ToString("N0");
            StatusText.Text = $"正在处理第 {item.PageNo:N0} 页：已完成 {item.ProcessedPages:N0}/{item.PageCount:N0} 页，累计 {item.TotalQuestions:N0} 题，缓存命中 {item.CacheHits:N0} 页。";
        });

        var result = await _workerClient.ProcessPagesAsync(
            _selectedPdfPath,
            pageRangeArgument,
            dpi: 120,
            outputDirectory,
            engine: "paddle",
            reuseCache: ReuseCacheCheckBox.IsChecked == true,
            progress: progress,
            cancellationToken: CancellationToken.None);

        var cacheHits = await ReadCacheHitCountAsync(result.SummaryPath);

        _lastBatchOutputDirectory = outputDirectory;
        _lastAllQuestionsPath = result.AllQuestionsPath;
        _lastProcessedPageRangeArgument = pageRangeArgument;
        BatchPageCountValue.Text = $"{result.PageCount:N0}/{result.PageCount:N0}";
        BatchQuestionCountValue.Text = result.TotalQuestions.ToString("N0");
        BatchCacheHitValue.Text = cacheHits.ToString("N0");
        BatchOutputValue.Text = outputDirectory;
        WordOutputValue.Text = "-";
        ExcelOutputValue.Text = "-";
        StatusText.Text = $"批量处理完成：{result.PageCount:N0} 页，{result.TotalQuestions:N0} 题，缓存命中 {cacheHits:N0} 页。";
    }

    private async Task<PageRangeSelection> ResolveSelectedPageRangeAsync()
    {
        var totalPages = await EnsurePdfPageCountAsync();
        return PageRangeSelectionParser.Parse(
            PageStartTextBox.Text,
            PageEndTextBox.Text,
            totalPages);
    }

    private async Task<int> EnsurePdfPageCountAsync()
    {
        if (_lastPdfPageCount > 0)
        {
            return _lastPdfPageCount;
        }

        if (string.IsNullOrWhiteSpace(_selectedPdfPath))
        {
            throw new InvalidOperationException("请先选择 PDF。");
        }

        StatusText.Text = "正在读取 PDF 页数...";
        var pdfInfo = await _workerClient.InspectPdfAsync(_selectedPdfPath, CancellationToken.None);
        ApplyPdfInfo(pdfInfo);
        return _lastPdfPageCount;
    }

    private void ApplyPdfInfo(WorkerPdfInfo pdfInfo)
    {
        _lastPdfPageCount = pdfInfo.PageCount;
        FileNameValue.Text = pdfInfo.FileName;
        PageCountValue.Text = pdfInfo.PageCount.ToString("N0");
        FileSizeValue.Text = FormatFileSize(pdfInfo.FileSize);
        PdfTypeValue.Text = pdfInfo.HasTextLayer
            ? $"{pdfInfo.PdfType}，有文本层"
            : $"{pdfInfo.PdfType}，扫描图 PDF";
    }

    private static void OpenDirectory(string directory)
    {
        if (!Directory.Exists(directory))
        {
            return;
        }

        Process.Start(new ProcessStartInfo
        {
            FileName = directory,
            UseShellExecute = true
        });
    }

    private void NumericTextBox_PreviewTextInput(object sender, TextCompositionEventArgs e)
    {
        e.Handled = !e.Text.All(char.IsDigit);
    }

    private void NumericTextBox_Pasting(object sender, DataObjectPastingEventArgs e)
    {
        if (!e.DataObject.GetDataPresent(DataFormats.Text))
        {
            e.CancelCommand();
            return;
        }

        var text = e.DataObject.GetData(DataFormats.Text) as string;
        if (string.IsNullOrEmpty(text) || !text.All(char.IsDigit))
        {
            e.CancelCommand();
        }
    }

    private static string FormatFileSize(long bytes)
    {
        var mb = bytes / 1024d / 1024d;
        return $"{mb:N1} MB";
    }

    private static async Task<int> ReadCacheHitCountAsync(string summaryPath)
    {
        await using var stream = File.OpenRead(summaryPath);
        using var document = await JsonDocument.ParseAsync(stream);
        if (!document.RootElement.TryGetProperty("pages", out var pages) || pages.ValueKind != JsonValueKind.Array)
        {
            return 0;
        }

        var count = 0;
        foreach (var page in pages.EnumerateArray())
        {
            if (page.TryGetProperty("ocr_cache_hit", out var cacheHit) && cacheHit.GetBoolean())
            {
                count++;
            }
        }

        return count;
    }

}

internal static class WorkerPathLocator
{
    public static string FindPythonExecutable()
    {
        var environmentOverride = Environment.GetEnvironmentVariable("MQP_PYTHON");
        if (!string.IsNullOrWhiteSpace(environmentOverride) && File.Exists(environmentOverride))
        {
            return environmentOverride;
        }

        foreach (var start in new[] { AppContext.BaseDirectory, Environment.CurrentDirectory })
        {
            var directory = new DirectoryInfo(start);
            while (directory is not null)
            {
                var candidate = Path.Combine(directory.FullName, ".venv", "Scripts", "python.exe");
                if (File.Exists(candidate))
                {
                    return candidate;
                }

                directory = directory.Parent;
            }
        }

        return "python";
    }
}
