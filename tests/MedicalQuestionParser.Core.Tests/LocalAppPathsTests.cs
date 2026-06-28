using MedicalQuestionParser.Core.Storage;

namespace MedicalQuestionParser.Core.Tests;

public sealed class LocalAppPathsTests
{
    [Fact]
    public void ForBaseDirectory_UsesMedicalQuestionParserSubdirectories()
    {
        var basePath = Path.Combine("C:", "Users", "tester", "AppData", "Local");

        var paths = LocalAppPaths.ForBaseDirectory(basePath);

        Assert.Equal(Path.Combine(basePath, "MedicalQuestionParser", "data"), paths.DataDirectory);
        Assert.Equal(Path.Combine(basePath, "MedicalQuestionParser", "cache"), paths.CacheDirectory);
        Assert.Equal(Path.Combine(basePath, "MedicalQuestionParser", "logs"), paths.LogDirectory);
    }
}
