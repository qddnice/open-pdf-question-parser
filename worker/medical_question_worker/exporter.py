from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_BREAK
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


EXCEL_HEADERS = [
    "章节",
    "题型",
    "题号",
    "题干",
    "A",
    "B",
    "C",
    "D",
    "E",
    "答案",
    "解析",
    "考点",
    "来源页",
    "校对状态",
    "复核原因",
]


def export_questions(all_questions_path: Path, output_dir: Path, formats: Iterable[str]) -> dict[str, Any]:
    payload = json.loads(all_questions_path.read_text(encoding="utf-8"))
    questions = list(payload.get("questions", []))
    document_id = str(payload.get("document_id") or all_questions_path.stem)

    output_dir.mkdir(parents=True, exist_ok=True)
    normalized_formats = {item.lower() for item in formats}
    if not normalized_formats:
        normalized_formats = {"word", "excel"}

    result: dict[str, Any] = {
        "question_count": len(questions),
        "output_dir": str(output_dir),
    }

    if "word" in normalized_formats:
        result["word_path"] = str(_export_word(document_id, questions, output_dir))
    if "excel" in normalized_formats:
        result["excel_path"] = str(_export_excel(document_id, questions, output_dir))

    return result


def _export_word(document_id: str, questions: list[dict[str, Any]], output_dir: Path) -> Path:
    document = Document()
    _configure_word_styles(document)

    document.add_heading("检验医学题库解析导出", level=0)
    subtitle = document.add_paragraph()
    subtitle.add_run(f"文档：{document_id}").bold = True
    subtitle.add_run(f"    题数：{len(questions)}")

    current_section = None
    current_type = None

    for index, question in enumerate(questions):
        section = str(question.get("section") or "未识别章节")
        question_type = str(question.get("question_type") or "未识别题型")
        if section != current_section:
            if index > 0:
                document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            document.add_heading(section, level=1)
            current_section = section
            current_type = None

        if question_type != current_type:
            document.add_heading(f"【{question_type}】", level=2)
            current_type = question_type

        document.add_paragraph(
            f"{question.get('question_no', '')}. {question.get('stem', '')}".strip(),
            style="QuestionStem",
        )
        for option in _options_by_order(question):
            document.add_paragraph(
                f"{option.get('option_key', '')}. {option.get('option_text', '')}".strip(),
                style="QuestionOption",
            )

        answer = question.get("answer") or {}
        document.add_paragraph(f"答案：{answer.get('answer', '')}", style="AnswerLine")
        analysis = str(answer.get("analysis") or "").strip()
        if analysis:
            document.add_paragraph(f"解析：{analysis}", style="AnswerLine")
        knowledge_point = str(answer.get("knowledge_point") or "").strip()
        if knowledge_point:
            document.add_paragraph(f"考点：{knowledge_point}", style="AnswerLine")

        review_status = str(question.get("review_status") or "").strip()
        if review_status:
            reasons = "，".join(str(item) for item in question.get("review_reasons", []))
            document.add_paragraph(f"校对状态：{review_status} {reasons}".strip(), style="ReviewLine")

    output_path = output_dir / "questions.docx"
    document.save(output_path)
    return output_path


def _configure_word_styles(document: Document) -> None:
    styles = document.styles
    styles["Normal"].font.name = "Microsoft YaHei"
    styles["Normal"].font.size = Pt(10.5)

    question_stem = styles.add_style("QuestionStem", WD_STYLE_TYPE.PARAGRAPH)
    question_stem.font.name = "Microsoft YaHei"
    question_stem.font.size = Pt(11)
    question_stem.font.bold = True
    question_stem.paragraph_format.space_before = Pt(8)
    question_stem.paragraph_format.space_after = Pt(4)

    question_option = styles.add_style("QuestionOption", WD_STYLE_TYPE.PARAGRAPH)
    question_option.font.name = "Microsoft YaHei"
    question_option.font.size = Pt(10.5)
    question_option.paragraph_format.left_indent = Pt(18)
    question_option.paragraph_format.space_after = Pt(2)

    answer_line = styles.add_style("AnswerLine", WD_STYLE_TYPE.PARAGRAPH)
    answer_line.font.name = "Microsoft YaHei"
    answer_line.font.size = Pt(10.5)
    answer_line.paragraph_format.left_indent = Pt(18)
    answer_line.paragraph_format.space_after = Pt(2)

    review_line = styles.add_style("ReviewLine", WD_STYLE_TYPE.PARAGRAPH)
    review_line.font.name = "Microsoft YaHei"
    review_line.font.size = Pt(9)
    review_line.font.italic = True
    review_line.paragraph_format.left_indent = Pt(18)
    review_line.paragraph_format.space_after = Pt(8)


def _export_excel(document_id: str, questions: list[dict[str, Any]], output_dir: Path) -> Path:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "题目"
    sheet.append(EXCEL_HEADERS)

    for question in questions:
        options = {str(item.get("option_key")): str(item.get("option_text") or "") for item in question.get("options", [])}
        answer = question.get("answer") or {}
        sheet.append(
            [
                question.get("section") or "",
                question.get("question_type") or "",
                question.get("question_no") or "",
                question.get("stem") or "",
                options.get("A", ""),
                options.get("B", ""),
                options.get("C", ""),
                options.get("D", ""),
                options.get("E", ""),
                answer.get("answer") or "",
                answer.get("analysis") or "",
                answer.get("knowledge_point") or "",
                _source_page_text(question),
                question.get("review_status") or "",
                "，".join(str(item) for item in question.get("review_reasons", [])),
            ]
        )

    _format_excel(sheet)
    meta = workbook.create_sheet("导出信息")
    meta.append(["文档", document_id])
    meta.append(["题数", len(questions)])
    meta.append(["说明", "题目表一题一行，可直接编辑校对。"])

    output_path = output_dir / "questions.xlsx"
    workbook.save(output_path)
    return output_path


def _format_excel(sheet) -> None:
    header_fill = PatternFill("solid", fgColor="D9EAF7")
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    widths = [18, 14, 8, 42, 26, 26, 26, 26, 26, 10, 42, 24, 12, 12, 20]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width

    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions


def _options_by_order(question: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(question.get("options", []), key=lambda item: item.get("option_order", 0))


def _source_page_text(question: dict[str, Any]) -> str:
    start = question.get("source_page_start")
    end = question.get("source_page_end")
    if start and end and start != end:
        return f"{start}-{end}"
    if start:
        return str(start)
    return ""
