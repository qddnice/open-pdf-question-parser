namespace MedicalQuestionParser.Core.Layout;

public static class DefaultLayoutProfiles
{
    public static IReadOnlyList<LayoutProfile> Create()
    {
        return
        [
            new(
                "left_question_right_answer",
                "Left question area, right answer area",
                new RelativeRegion(0.0m, 0.0m, 0.5m, 1.0m),
                new RelativeRegion(0.5m, 0.0m, 0.5m, 1.0m),
                @"^\s*\d+[\.、]",
                @"^\s*[A-E][\.、]",
                @"(?:【答案】|答案)\s*([A-E])|^\s*\d+[\.、]\s*([A-E])",
                AllowCrossPageMatch: true,
                LowConfidenceThreshold: 0.80m,
                IsDefault: true),
            new(
                "question_pages_then_answer_pages",
                "Question pages followed by answer pages",
                new RelativeRegion(0.0m, 0.0m, 1.0m, 1.0m),
                new RelativeRegion(0.0m, 0.0m, 1.0m, 1.0m),
                @"^\s*\d+[\.、]",
                @"^\s*[A-E][\.、]",
                @"(?:【答案】|答案)\s*([A-E])|^\s*\d+[\.、]\s*([A-E])",
                AllowCrossPageMatch: true,
                LowConfidenceThreshold: 0.80m,
                IsDefault: false),
            new(
                "inline_answer",
                "Answer follows each question",
                new RelativeRegion(0.0m, 0.0m, 1.0m, 1.0m),
                new RelativeRegion(0.0m, 0.0m, 1.0m, 1.0m),
                @"^\s*\d+[\.、]",
                @"^\s*[A-E][\.、]",
                @"(?:【答案】|答案)\s*([A-E])",
                AllowCrossPageMatch: false,
                LowConfidenceThreshold: 0.80m,
                IsDefault: false),
            new(
                "question_only",
                "Question only",
                new RelativeRegion(0.0m, 0.0m, 1.0m, 1.0m),
                new RelativeRegion(0.0m, 0.0m, 0.0m, 0.0m),
                @"^\s*\d+[\.、]",
                @"^\s*[A-E][\.、]",
                string.Empty,
                AllowCrossPageMatch: false,
                LowConfidenceThreshold: 0.80m,
                IsDefault: false)
        ];
    }
}
