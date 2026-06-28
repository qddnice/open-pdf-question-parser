import json
from pathlib import Path

from medical_question_worker.cli import main


def test_process_pages_command_uses_cache_and_writes_batch_summary(tmp_path, capsys):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"fake pdf")
    (tmp_path / "page_0001_ocr.json").write_text(
        json.dumps(fake_ocr_payload(1), ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "page_0002_ocr.json").write_text(
        json.dumps(fake_ocr_payload(2), ensure_ascii=False),
        encoding="utf-8",
    )

    exit_code = main(
        [
            "process-pages",
            str(pdf),
            "--pages",
            "1-2",
            "--output",
            str(tmp_path),
            "--engine",
            "fake",
            "--reuse-cache",
        ]
    )

    output = json.loads(capsys.readouterr().out)
    summary = json.loads(Path(output["summary_path"]).read_text(encoding="utf-8"))

    assert exit_code == 0
    assert output["page_count"] == 2
    assert output["total_questions"] == 2
    assert summary["pages"][0]["ocr_cache_hit"] is True
    assert summary["pages"][1]["ocr_cache_hit"] is True
    assert (tmp_path / "all_questions.json").exists()


def test_process_pages_command_can_stream_progress_jsonl(tmp_path, capsys):
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"fake pdf")
    (tmp_path / "page_0001_ocr.json").write_text(
        json.dumps(fake_ocr_payload(1), ensure_ascii=False),
        encoding="utf-8",
    )
    (tmp_path / "page_0002_ocr.json").write_text(
        json.dumps(fake_ocr_payload(2), ensure_ascii=False),
        encoding="utf-8",
    )

    exit_code = main(
        [
            "process-pages",
            str(pdf),
            "--pages",
            "1-2",
            "--output",
            str(tmp_path),
            "--engine",
            "fake",
            "--reuse-cache",
            "--progress-jsonl",
        ]
    )

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]

    assert exit_code == 0
    assert events[0]["event"] == "page_processed"
    assert events[0]["processed_pages"] == 1
    assert events[0]["total_questions"] == 1
    assert events[0]["cache_hits"] == 1
    assert events[1]["processed_pages"] == 2
    assert events[1]["total_questions"] == 2
    assert events[1]["cache_hits"] == 2
    assert events[2]["page_count"] == 2
    assert events[2]["total_questions"] == 2


def test_export_command_writes_word_and_excel(tmp_path, capsys):
    all_questions = tmp_path / "all_questions.json"
    all_questions.write_text(
        json.dumps(
            {
                "document_id": "sample",
                "question_count": 1,
                "questions": [
                    {
                        "section": "第一节 绪论",
                        "question_type": "A1 型题",
                        "question_no": 1,
                        "stem": "题干",
                        "options": [{"option_key": "A", "option_text": "选项A", "option_order": 1}],
                        "answer": {"answer": "A", "analysis": "解析", "knowledge_point": "考点"},
                        "source_page_start": 1,
                        "source_page_end": 1,
                        "review_status": "needs_review",
                        "review_reasons": ["missing_options"],
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    exit_code = main(["export", str(all_questions), "--output", str(tmp_path / "exports")])

    output = json.loads(capsys.readouterr().out)

    assert exit_code == 0
    assert output["question_count"] == 1
    assert Path(output["word_path"]).exists()
    assert Path(output["excel_path"]).exists()


def fake_ocr_payload(page_no: int) -> dict:
    return {
        "document_id": "sample",
        "page_no": page_no,
        "layout_version": "adaptive_columns_v2",
        "line_count": 7,
        "regions": {
            "question": [
                line(f"{page_no}. 题干", 1),
                line("A. 选项A", 2),
                line("B. 选项B", 3),
                line("C. 选项C", 4),
                line("D. 选项D", 5),
                line("E. 选项E", 6),
            ],
            "answer": [line(f"{page_no}. A", 1)],
        },
    }


def line(text: str, order: int) -> dict:
    return {
        "text": text,
        "confidence": 0.99,
        "line_order": order,
    }
