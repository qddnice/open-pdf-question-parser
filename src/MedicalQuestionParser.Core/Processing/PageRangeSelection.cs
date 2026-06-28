namespace MedicalQuestionParser.Core.Processing;

public sealed record PageRangeSelection(int StartPage, int EndPage)
{
    public string ToWorkerArgument()
    {
        return StartPage == EndPage
            ? StartPage.ToString()
            : $"{StartPage}-{EndPage}";
    }

    public string ToOutputSuffix()
    {
        return StartPage == EndPage
            ? StartPage.ToString()
            : $"{StartPage}-{EndPage}";
    }
}

public static class PageRangeSelectionParser
{
    public static PageRangeSelection Parse(string? startText, string? endText, int totalPages)
    {
        if (totalPages < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(totalPages), "PDF 页数必须大于 0。");
        }

        var startPage = ParseOptionalPage(startText, defaultValue: 1, "起始页");
        var endPage = ParseOptionalPage(endText, defaultValue: totalPages, "结束页");

        if (startPage < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(startText), "起始页必须大于等于 1。");
        }

        if (endPage > totalPages)
        {
            throw new ArgumentOutOfRangeException(nameof(endText), $"结束页不能超过 PDF 总页数 {totalPages}。");
        }

        if (startPage > endPage)
        {
            throw new ArgumentException("起始页不能大于结束页。");
        }

        return new PageRangeSelection(startPage, endPage);
    }

    private static int ParseOptionalPage(string? text, int defaultValue, string fieldName)
    {
        var value = text?.Trim();
        if (string.IsNullOrWhiteSpace(value))
        {
            return defaultValue;
        }

        if (!value.All(char.IsDigit))
        {
            throw new ArgumentException($"{fieldName}只能输入数字。");
        }

        return int.Parse(value);
    }
}
