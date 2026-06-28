using System.Diagnostics;
using System.Text;

namespace MedicalQuestionParser.Core.Worker;

public sealed record ProcessRequest(
    string FileName,
    string Arguments,
    string? WorkingDirectory = null,
    IReadOnlyDictionary<string, string>? EnvironmentVariables = null);

public sealed record ProcessResult(int ExitCode, string StandardOutput, string StandardError);

public interface IProcessRunner
{
    Task<ProcessResult> RunAsync(ProcessRequest request, CancellationToken cancellationToken);
}

public interface IStreamingProcessRunner : IProcessRunner
{
    Task<ProcessResult> RunAsync(
        ProcessRequest request,
        Func<string, Task> standardOutputLineReceived,
        CancellationToken cancellationToken);
}

public sealed class ProcessRunner : IStreamingProcessRunner
{
    public async Task<ProcessResult> RunAsync(ProcessRequest request, CancellationToken cancellationToken)
    {
        return await RunAsync(request, _ => Task.CompletedTask, cancellationToken);
    }

    public async Task<ProcessResult> RunAsync(
        ProcessRequest request,
        Func<string, Task> standardOutputLineReceived,
        CancellationToken cancellationToken)
    {
        var startInfo = new ProcessStartInfo
        {
            FileName = request.FileName,
            Arguments = request.Arguments,
            WorkingDirectory = request.WorkingDirectory ?? Environment.CurrentDirectory,
            UseShellExecute = false,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = true,
            StandardOutputEncoding = System.Text.Encoding.UTF8,
            StandardErrorEncoding = System.Text.Encoding.UTF8
        };

        if (request.EnvironmentVariables is not null)
        {
            foreach (var item in request.EnvironmentVariables)
            {
                startInfo.Environment[item.Key] = item.Value;
            }
        }

        using var process = Process.Start(startInfo)
            ?? throw new InvalidOperationException($"Failed to start process: {request.FileName}");

        var stdout = new StringBuilder();
        var stdoutTask = Task.Run(async () =>
        {
            while (await process.StandardOutput.ReadLineAsync(cancellationToken) is { } line)
            {
                stdout.AppendLine(line);
                await standardOutputLineReceived(line);
            }
        }, cancellationToken);
        var stderrTask = process.StandardError.ReadToEndAsync(cancellationToken);

        await process.WaitForExitAsync(cancellationToken);
        await stdoutTask;

        return new ProcessResult(
            process.ExitCode,
            stdout.ToString(),
            await stderrTask);
    }
}
