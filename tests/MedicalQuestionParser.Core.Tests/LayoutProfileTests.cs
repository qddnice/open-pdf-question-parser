using MedicalQuestionParser.Core.Layout;

namespace MedicalQuestionParser.Core.Tests;

public sealed class LayoutProfileTests
{
    [Fact]
    public void DefaultProfiles_ContainRequiredProfilesAndLeftRightDefault()
    {
        var profiles = DefaultLayoutProfiles.Create();

        Assert.Contains(profiles, p => p.Id == "left_question_right_answer" && p.IsDefault);
        Assert.Contains(profiles, p => p.Id == "question_pages_then_answer_pages");
        Assert.Contains(profiles, p => p.Id == "inline_answer");
        Assert.Contains(profiles, p => p.Id == "question_only");

        var leftRight = Assert.Single(profiles.Where(p => p.Id == "left_question_right_answer"));
        Assert.Equal(0.0m, leftRight.QuestionRegion.X);
        Assert.Equal(0.5m, leftRight.QuestionRegion.Width);
        Assert.Equal(0.5m, leftRight.AnswerRegion.X);
        Assert.Equal(0.5m, leftRight.AnswerRegion.Width);
        Assert.True(leftRight.AllowCrossPageMatch);
        Assert.Equal(0.80m, leftRight.LowConfidenceThreshold);
    }
}
