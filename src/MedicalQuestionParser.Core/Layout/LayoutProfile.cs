namespace MedicalQuestionParser.Core.Layout;

public sealed record RelativeRegion(decimal X, decimal Y, decimal Width, decimal Height);

public sealed record LayoutProfile(
    string Id,
    string DisplayName,
    RelativeRegion QuestionRegion,
    RelativeRegion AnswerRegion,
    string QuestionNumberPattern,
    string OptionPattern,
    string AnswerPattern,
    bool AllowCrossPageMatch,
    decimal LowConfidenceThreshold,
    bool IsDefault);
