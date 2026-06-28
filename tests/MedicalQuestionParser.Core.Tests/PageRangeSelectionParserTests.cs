using MedicalQuestionParser.Core.Processing;

namespace MedicalQuestionParser.Core.Tests;

public sealed class PageRangeSelectionParserTests
{
    [Fact]
    public void Parse_UsesDefaultStartAndEndWhenBlank()
    {
        var result = PageRangeSelectionParser.Parse("", "", totalPages: 592);

        Assert.Equal(1, result.StartPage);
        Assert.Equal(592, result.EndPage);
        Assert.Equal("1-592", result.ToWorkerArgument());
    }

    [Fact]
    public void Parse_UsesProvidedStartAndEnd()
    {
        var result = PageRangeSelectionParser.Parse("18", "19", totalPages: 592);

        Assert.Equal(18, result.StartPage);
        Assert.Equal(19, result.EndPage);
        Assert.Equal("18-19", result.ToOutputSuffix());
    }

    [Fact]
    public void Parse_RejectsNonDigits()
    {
        var error = Assert.Throws<ArgumentException>(() =>
            PageRangeSelectionParser.Parse("18a", "19", totalPages: 592));

        Assert.Contains("只能输入数字", error.Message);
    }

    [Fact]
    public void Parse_RejectsStartAfterEnd()
    {
        var error = Assert.Throws<ArgumentException>(() =>
            PageRangeSelectionParser.Parse("20", "19", totalPages: 592));

        Assert.Contains("起始页不能大于结束页", error.Message);
    }

    [Fact]
    public void Parse_RejectsEndAfterTotalPages()
    {
        var error = Assert.Throws<ArgumentOutOfRangeException>(() =>
            PageRangeSelectionParser.Parse("1", "593", totalPages: 592));

        Assert.Contains("不能超过 PDF 总页数", error.Message);
    }
}
