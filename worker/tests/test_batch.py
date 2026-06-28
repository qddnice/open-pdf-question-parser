import json
from pathlib import Path

from medical_question_worker.batch import BatchPageRequest, process_pages
from medical_question_worker.ocr import OcrLine


def test_process_pages_reuses_ocr_cache_and_writes_batch_outputs(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"fake pdf")
    cached_ocr = tmp_path / "page_0002_ocr.json"
    cached_ocr.write_text(
        json.dumps(fake_ocr_payload(2, "2. 缓存题干"), ensure_ascii=False),
        encoding="utf-8",
    )
    renderer = FakeRenderer(tmp_path)
    engine = CountingEngine()

    result = process_pages(
        BatchPageRequest(
            pdf_path=pdf_path,
            pages=[1, 2],
            output_dir=tmp_path,
            dpi=120,
            reuse_cache=True,
            document_id="sample",
        ),
        renderer.render,
        engine,
    )

    assert engine.calls == [tmp_path / "page_0001_question.png", tmp_path / "page_0001_answer.png"]
    assert result.summary_path == tmp_path / "batch_summary.json"
    assert result.all_questions_path == tmp_path / "all_questions.json"
    assert result.summary_path.exists()
    assert result.all_questions_path.exists()
    assert (tmp_path / "page_0001_questions.json").exists()
    assert (tmp_path / "page_0002_questions.json").exists()

    summary = json.loads(result.summary_path.read_text(encoding="utf-8"))
    assert summary["page_count"] == 2
    assert summary["processed_pages"] == [1, 2]
    assert summary["total_questions"] == 2
    assert summary["pages"][0]["ocr_cache_hit"] is False
    assert summary["pages"][1]["ocr_cache_hit"] is True

    all_questions = json.loads(result.all_questions_path.read_text(encoding="utf-8"))
    assert [q["question_no"] for q in all_questions["questions"]] == [1, 2]


def test_process_pages_merges_leading_options_into_previous_page_question(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(b"fake pdf")
    (tmp_path / "page_0020_ocr.json").write_text(
        json.dumps(
            {
                "document_id": "sample",
                "page_no": 20,
                "layout_version": "adaptive_columns_v2",
                "regions": {
                    "question": [
                        line("6. 医疗机构住院病历的保存期不得少于", 1),
                        line("A. 15年", 2),
                        line("B. 20年", 3),
                    ],
                    "answer": [line("6.【答案】D", 1)],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (tmp_path / "page_0021_ocr.json").write_text(
        json.dumps(
            {
                "document_id": "sample",
                "page_no": 21,
                "layout_version": "adaptive_columns_v2",
                "regions": {
                    "question": [
                        line("C. 25年", 1),
                        line("D. 30年", 2),
                        line("E. 35年", 3),
                        line("7. 医疗机构有下列情形之一的", 4),
                        line("A. 发生重大医疗事故", 5),
                        line("B. 连续发生医疗事故", 6),
                        line("C. 连续发生原因不明事件", 7),
                        line("D. 管理混乱", 8),
                        line("E. 其他情形", 9),
                    ],
                    "answer": [line("7.【答案】B", 1)],
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = process_pages(
        BatchPageRequest(
            pdf_path=pdf_path,
            pages=[20, 21],
            output_dir=tmp_path,
            dpi=120,
            reuse_cache=True,
            document_id="sample",
        ),
        FakeRenderer(tmp_path).render,
        CountingEngine(),
    )

    all_questions = json.loads(result.all_questions_path.read_text(encoding="utf-8"))
    q6 = all_questions["questions"][0]
    q7 = all_questions["questions"][1]

    assert [option["option_key"] for option in q6["options"]] == ["A", "B", "C", "D", "E"]
    assert q6["answer"]["answer"] == "D"
    assert q6["source_page_end"] == 21
    assert q6["review_status"] == "pending"
    assert q7["question_no"] == 7
    assert q7["answer"]["answer"] == "B"


class FakeRenderer:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir

    def render(self, pdf_path: Path, page_no: int, output_dir: Path, dpi: int):
        for region in ("question", "answer"):
            image = output_dir / f"page_{page_no:04d}_{region}.png"
            image.write_bytes(b"fake image")
        return {
            "question": output_dir / f"page_{page_no:04d}_question.png",
            "answer": output_dir / f"page_{page_no:04d}_answer.png",
        }


class CountingEngine:
    def __init__(self):
        self.calls: list[Path] = []

    def recognize(self, image_path: Path) -> list[OcrLine]:
        self.calls.append(image_path)
        page_no = 1
        text = image_path.stem
        if "question" in text:
            return [
                OcrLine("1. 新题干", 0, 0, 100, 10, 0.99),
                OcrLine("A. 选项A", 0, 10, 100, 20, 0.99),
                OcrLine("B. 选项B", 0, 20, 100, 30, 0.99),
                OcrLine("C. 选项C", 0, 30, 100, 40, 0.99),
                OcrLine("D. 选项D", 0, 40, 100, 50, 0.99),
                OcrLine("E. 选项E", 0, 50, 100, 60, 0.99),
            ]
        return [OcrLine(f"{page_no}. A", 0, 0, 100, 10, 0.99)]


def fake_ocr_payload(page_no: int, stem: str) -> dict:
    return {
        "document_id": "sample",
        "page_no": page_no,
        "layout_version": "adaptive_columns_v2",
        "line_count": 7,
        "regions": {
            "question": [
                line(stem, 1),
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
        "x1": 0,
        "y1": order * 10,
        "x2": 100,
        "y2": order * 10 + 8,
        "confidence": 0.99,
        "line_order": order,
    }
