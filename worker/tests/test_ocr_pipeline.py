from pathlib import Path

import numpy as np

from medical_question_worker.ocr import (
    FakeOcrEngine,
    LazyOcrEngine,
    OcrLine,
    OcrPageRequest,
    lines_from_paddle_payload,
    run_ocr_page,
)


def test_run_ocr_page_writes_standard_ocr_json(tmp_path):
    image_path = tmp_path / "page_0001_question.png"
    image_path.write_bytes(b"fake image bytes")
    engine = FakeOcrEngine(
        {
            image_path: [
                OcrLine(
                    text="1. 关于临床生物化学的作用中，错误的是",
                    x1=10,
                    y1=20,
                    x2=300,
                    y2=40,
                    confidence=0.96,
                )
            ]
        }
    )

    result = run_ocr_page(
        OcrPageRequest(
            document_id="sample",
            page_no=1,
            region_images={"question": image_path},
            output_dir=tmp_path,
        ),
        engine,
    )

    assert result.output_path == tmp_path / "page_0001_ocr.json"
    assert result.output_path.exists()
    assert result.payload["document_id"] == "sample"
    assert result.payload["page_no"] == 1
    assert result.payload["line_count"] == 1
    assert result.payload["regions"]["question"][0]["text"] == "1. 关于临床生物化学的作用中，错误的是"
    assert result.payload["regions"]["question"][0]["region_type"] == "question"
    assert result.payload["regions"]["question"][0]["line_order"] == 1


def test_lines_from_paddle_payload_uses_text_scores_and_boxes():
    lines = lines_from_paddle_payload(
        {
            "rec_texts": ["第一节 绪论", "1. 题干"],
            "rec_scores": [0.98, 0.87],
            "rec_boxes": [[10, 20, 110, 40], [12, 50, 210, 75]],
        }
    )

    assert lines == [
        OcrLine("第一节 绪论", 10, 20, 110, 40, 0.98),
        OcrLine("1. 题干", 12, 50, 210, 75, 0.87),
    ]


def test_lines_from_paddle_payload_accepts_numpy_boxes():
    lines = lines_from_paddle_payload(
        {
            "rec_texts": ["检验医学"],
            "rec_scores": [0.99],
            "rec_boxes": np.array([[1, 2, 101, 32]], dtype=np.int16),
        }
    )

    assert lines == [OcrLine("检验医学", 1, 2, 101, 32, 0.99)]


def test_lazy_ocr_engine_creates_real_engine_only_on_recognize(tmp_path):
    created = 0

    def factory():
        nonlocal created
        created += 1
        return FakeOcrEngine()

    engine = LazyOcrEngine(factory)

    assert created == 0
    engine.recognize(tmp_path / "page_0001_question.png")
    engine.recognize(tmp_path / "page_0001_answer.png")
    assert created == 1
