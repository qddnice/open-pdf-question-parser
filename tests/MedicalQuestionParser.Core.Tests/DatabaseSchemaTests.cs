using MedicalQuestionParser.Core.Storage;

namespace MedicalQuestionParser.Core.Tests;

public sealed class DatabaseSchemaTests
{
    [Theory]
    [InlineData("documents")]
    [InlineData("pages")]
    [InlineData("ocr_lines")]
    [InlineData("questions")]
    [InlineData("question_options")]
    [InlineData("question_answers")]
    [InlineData("review_logs")]
    public void CreateSql_ContainsRequiredTables(string tableName)
    {
        Assert.Contains($"CREATE TABLE IF NOT EXISTS {tableName}", DatabaseSchema.CreateSql);
    }

    [Fact]
    public void CreateSql_StoresQuestionReviewStatusAndAnswerMatchStrategy()
    {
        Assert.Contains("review_status TEXT NOT NULL", DatabaseSchema.CreateSql);
        Assert.Contains("match_strategy TEXT NOT NULL", DatabaseSchema.CreateSql);
    }
}
