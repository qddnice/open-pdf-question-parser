import json
from pathlib import Path

from medical_question_worker.cli import main


def test_parse_ocr_command_writes_structured_questions_json(tmp_path, capsys):
    ocr_json = tmp_path / "page_0012_ocr.json"
    ocr_json.write_text(
        json.dumps(
            {
                "document_id": "sample",
                "page_no": 12,
                "regions": {
                    "question": [
                        line("第一节 绪论", 1),
                        line("【A1 型题】", 2),
                        line("1. 关于临床生物化学的作用中，错误的是", 3),
                        line("A. 机制研究", 4),
                        line("B. 诊断", 5),
                        line("C. 治疗", 6),
                        line("D. 预防", 7),
                        line("E. 药物代谢", 8),
                    ],
                    "answer": [
                        line("1. C", 1),
                        line("【解析】解析文本", 2),
                        line("【考点】考点文本", 3),
                    ],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    exit_code = main(["parse-ocr", str(ocr_json), "--output", str(tmp_path)])

    output = json.loads(capsys.readouterr().out)
    structured_path = Path(output["questions_json_path"])
    payload = json.loads(structured_path.read_text(encoding="utf-8"))

    assert exit_code == 0
    assert structured_path.name == "page_0012_questions.json"
    assert payload["question_count"] == 1
    assert payload["questions"][0]["answer"]["answer"] == "C"


def line(text: str, order: int) -> dict:
    return {
        "text": text,
        "confidence": 0.99,
        "line_order": order,
    }
