namespace MedicalQuestionParser.Core.Storage;

public sealed record LocalAppPaths(
    string DataDirectory,
    string CacheDirectory,
    string LogDirectory)
{
    private const string AppDirectoryName = "MedicalQuestionParser";

    public static LocalAppPaths ForCurrentUser()
    {
        var baseDirectory = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        return ForBaseDirectory(baseDirectory);
    }

    public static LocalAppPaths ForBaseDirectory(string baseDirectory)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(baseDirectory);

        var root = Path.Combine(baseDirectory, AppDirectoryName);
        return new LocalAppPaths(
            Path.Combine(root, "data"),
            Path.Combine(root, "cache"),
            Path.Combine(root, "logs"));
    }
}
