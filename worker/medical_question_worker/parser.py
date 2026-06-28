from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


SECTION_PATTERN = re.compile(r"^第[一二三四五六七八九十百]+节\s+.+$")
QUESTION_TYPE_PATTERN = re.compile(r"^【(.+?型题)】$")
QUESTION_PATTERN = re.compile(r"^\s*(\d+)[\.、]\s*(.*)$")
OPTION_PATTERN = re.compile(r"^\s*([A-E])[\.、]\s*(.*)$")
ANSWER_WITH_NO_PATTERN = re.compile(r"^\s*(\d+)[\.、]?\s*(?:【答案】|答案)?\s*([A-E])\s*$")
ANSWER_MARKER_PATTERN = re.compile(r"【答案】\s*([A-E])|答案\s*([A-E])")


@dataclass
class QuestionDraft:
    section: str = ""
    question_type: str = ""
    question_no: int = 0
    stem_parts: list[str] = field(default_factory=list)
    options: list[dict[str, Any]] = field(default_factory=list)
    source_page_start: int = 0
    source_page_end: int = 0


@dataclass
class AnswerDraft:
    question_no: int
    answer: str = ""
    analysis_parts: list[str] = field(default_factory=list)
    knowledge_point_parts: list[str] = field(default_factory=list)


@dataclass
class QuestionParseResult:
    questions: list[QuestionDraft]
    leading_options: list[dict[str, Any]]


def parse_ocr_payload(payload: dict[str, Any]) -> dict[str, Any]:
    page_no = int(payload["page_no"])
    question_lines, answer_lines = _select_question_answer_lines(payload.get("regions", {}))
    question_result = _parse_questions(question_lines, page_no)
    questions = question_result.questions
    answers = _parse_answers(answer_lines)
    answer_by_no = {answer.question_no: answer for answer in answers}

    question_payloads = []
    for question in questions:
        answer = answer_by_no.get(question.question_no)
        question_payloads.append(_question_to_payload(question, answer))

    return {
        "document_id": payload.get("document_id", ""),
        "page_no": page_no,
        "question_count": len(question_payloads),
        "leading_options": question_result.leading_options,
        "questions": question_payloads,
    }


def _select_question_answer_lines(regions: dict[str, list[dict[str, Any]]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    question_lines = regions.get("question", [])
    answer_lines = regions.get("answer", [])
    if not question_lines and "left" in regions:
        question_lines = regions.get("left", [])
    if not answer_lines and "right" in regions:
        answer_lines = regions.get("right", [])

    question_score = _question_region_score(question_lines)
    answer_region_question_score = _question_region_score(answer_lines)
    answer_score = _answer_region_score(answer_lines)
    question_region_answer_score = _answer_region_score(question_lines)

    if question_region_answer_score > answer_score and answer_region_question_score > question_score:
        return answer_lines, question_lines

    return question_lines, answer_lines


def _question_region_score(lines: list[dict[str, Any]]) -> int:
    score = 0
    for line in lines:
        text = str(line.get("text", "")).strip()
        if not text or ANSWER_WITH_NO_PATTERN.match(text) or "【答案】" in text:
            continue
        if QUESTION_PATTERN.match(text):
            score += 4
        if OPTION_PATTERN.match(text):
            score += 2
        if QUESTION_TYPE_PATTERN.match(text) or SECTION_PATTERN.match(text):
            score += 2
    return score


def _answer_region_score(lines: list[dict[str, Any]]) -> int:
    score = 0
    for line in lines:
        text = str(line.get("text", "")).strip()
        if ANSWER_WITH_NO_PATTERN.match(text):
            score += 5
        elif "【答案】" in text:
            score += 3
        elif text.startswith("【解析】") or text.startswith("【考点】"):
            score += 2
    return score


def _parse_questions(lines: list[dict[str, Any]], page_no: int) -> QuestionParseResult:
    section = ""
    question_type = ""
    questions: list[QuestionDraft] = []
    leading_options: list[dict[str, Any]] = []
    current: QuestionDraft | None = None
    current_option: dict[str, Any] | None = None

    for line in sorted(lines, key=lambda item: item.get("line_order", 0)):
        text = str(line.get("text", "")).strip()
        if not text or _is_page_artifact(text):
            continue

        if SECTION_PATTERN.match(text):
            section = text
            current_option = None
            continue

        type_match = QUESTION_TYPE_PATTERN.match(text)
        if type_match:
            question_type = type_match.group(1)
            current_option = None
            continue

        question_match = QUESTION_PATTERN.match(text)
        if question_match:
            current = QuestionDraft(
                section=section,
                question_type=question_type,
                question_no=int(question_match.group(1)),
                stem_parts=[question_match.group(2).strip()],
                source_page_start=page_no,
                source_page_end=page_no,
            )
            questions.append(current)
            current_option = None
            continue

        option_match = OPTION_PATTERN.match(text)
        if option_match:
            option = {
                "option_key": option_match.group(1),
                "option_text": option_match.group(2).strip(),
                "option_order": len(current.options) + 1 if current is not None else len(leading_options) + 1,
            }
            if current is None:
                leading_options.append(option)
            else:
                current.options.append(option)
            current_option = option
            continue

        if current_option is not None:
            current_option["option_text"] = f"{current_option['option_text']} {text}".strip()
            continue

        if current is not None:
            current.stem_parts.append(text)

    return QuestionParseResult(questions, leading_options)


def _parse_answers(lines: list[dict[str, Any]]) -> list[AnswerDraft]:
    answers: list[AnswerDraft] = []
    current: AnswerDraft | None = None
    current_field = "analysis"

    for line in _filter_answer_region_spillover(sorted(lines, key=lambda item: item.get("line_order", 0))):
        text = str(line.get("text", "")).strip()
        if not text:
            continue

        no_match = ANSWER_WITH_NO_PATTERN.match(text)
        if no_match:
            current = AnswerDraft(question_no=int(no_match.group(1)), answer=no_match.group(2))
            answers.append(current)
            current_field = "analysis"
            continue

        marker_match = ANSWER_MARKER_PATTERN.search(text)
        if marker_match and current is not None:
            current.answer = marker_match.group(1) or marker_match.group(2)
            continue

        if text.startswith("【解析】") and current is not None:
            current_field = "analysis"
            current.analysis_parts.append(text.removeprefix("【解析】").strip())
            continue

        if text.startswith("【考点】") and current is not None:
            current_field = "knowledge_point"
            current.knowledge_point_parts.append(text.removeprefix("【考点】").strip())
            continue

        if current is not None:
            if current_field == "knowledge_point":
                current.knowledge_point_parts.append(text)
            else:
                current.analysis_parts.append(text)

    return answers


def _filter_answer_region_spillover(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    marker_left_edges = [
        float(line.get("x1", 0) or 0)
        for line in lines
        if ANSWER_WITH_NO_PATTERN.match(str(line.get("text", "")).strip())
    ]
    if not marker_left_edges:
        return [line for line in lines if not _is_standalone_noise(str(line.get("text", "")).strip())]

    answer_left = min(marker_left_edges)
    if answer_left < 80:
        return [line for line in lines if not _is_standalone_noise(str(line.get("text", "")).strip())]

    filtered = []
    for line in lines:
        text = str(line.get("text", "")).strip()
        if _is_standalone_noise(text):
            continue
        if ANSWER_WITH_NO_PATTERN.match(text):
            filtered.append(line)
            continue

        x1 = float(line.get("x1", 0) or 0)
        x2 = float(line.get("x2", 0) or 0)
        if x1 < answer_left - 20 and x2 < answer_left + 5:
            continue

        filtered.append(line)

    return filtered


def _is_standalone_noise(text: str) -> bool:
    return bool(re.fullmatch(r"\d{1,2}|[IlⅠ|]", text))


def _is_page_artifact(text: str) -> bool:
    return bool(re.fullmatch(r"[一\-—]|\d{1,3}|[一\-—]\s*\d+\s*[一\-—]?|\d+\s*[一\-—]", text))


def _question_to_payload(question: QuestionDraft, answer: AnswerDraft | None) -> dict[str, Any]:
    review_reasons = []
    option_keys = {option["option_key"] for option in question.options}
    if option_keys != {"A", "B", "C", "D", "E"}:
        review_reasons.append("missing_options")
    if answer is None:
        review_reasons.append("missing_answer")

    return {
        "section": question.section,
        "question_type": question.question_type,
        "question_no": question.question_no,
        "stem": " ".join(part for part in question.stem_parts if part).strip(),
        "options": question.options,
        "answer": _answer_to_payload(answer),
        "source_page_start": question.source_page_start,
        "source_page_end": question.source_page_end,
        "review_status": "needs_review" if review_reasons else "pending",
        "review_reasons": review_reasons,
    }


def _answer_to_payload(answer: AnswerDraft | None) -> dict[str, Any] | None:
    if answer is None:
        return None

    return {
        "answer": answer.answer,
        "analysis": " ".join(part for part in answer.analysis_parts if part).strip(),
        "knowledge_point": " ".join(part for part in answer.knowledge_point_parts if part).strip(),
        "match_strategy": "same_page_question_no",
    }
