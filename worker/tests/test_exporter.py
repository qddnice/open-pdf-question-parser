import json
from pathlib import Path
from zipfile import ZipFile

from medical_question_worker.exporter import export_questions


def test_export_questions_writes_editable_word_and_excel(tmp_path):
    source = tmp_path / "all_questions.json"
    source.write_text(json.dumps(sample_payload(), ensure_ascii=False), encoding="utf-8")

    result = export_questions(source, tmp_path / "exports", formats=["word", "excel"])

    assert result["question_count"] == 1
    assert Path(result["word_path"]).exists()
    assert Path(result["excel_path"]).exists()

    with ZipFile(result["word_path"]) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    assert "检验医学题库解析导出" in document_xml
    assert "第一节 绪论" in document_xml
    assert "答案：A" in document_xml

    from openpyxl import load_workbook

    workbook = load_workbook(result["excel_path"])
    sheet = workbook["题目"]
    assert [cell.value for cell in sheet[1]] == [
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
    assert sheet["A2"].value == "第一节 绪论"
    assert sheet["C2"].value == 1
    assert sheet["J2"].value == "A"


def sample_payload() -> dict:
    return {
        "document_id": "样本文档",
        "page_count": 1,
        "processed_pages": [6],
        "question_count": 1,
        "questions": [
            {
                "section": "第一节 绪论",
                "question_type": "A1 型题",
                "question_no": 1,
                "stem": "关于临床生物化学的作用中，错误的是",
                "options": [
                    {"option_key": "A", "option_text": "阐明疾病生化基础", "option_order": 1},
                    {"option_key": "B", "option_text": "辅助疾病诊断", "option_order": 2},
                    {"option_key": "C", "option_text": "指导疾病治疗", "option_order": 3},
                    {"option_key": "D", "option_text": "判断疾病预后", "option_order": 4},
                    {"option_key": "E", "option_text": "替代临床诊断", "option_order": 5},
                ],
                "answer": {
                    "answer": "A",
                    "analysis": "解析内容",
                    "knowledge_point": "考点内容",
                    "match_strategy": "same_page_question_no",
                },
                "source_page_start": 6,
                "source_page_end": 6,
                "review_status": "pending",
                "review_reasons": [],
            }
        ],
    }
