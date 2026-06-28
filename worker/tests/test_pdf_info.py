from pathlib import Path

import pytest

from medical_question_worker.pdf_info import inspect_pdf


ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_PDF = ROOT_DIR / "检验医学科分册  2020.11.pdf"


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="sample PDF is not present")
def test_inspect_pdf_reads_sample_page_count_and_marks_scanned():
    info = inspect_pdf(SAMPLE_PDF)

    assert info.page_count == 592
    assert info.file_size == 120382083
    assert info.has_text_layer is False
    assert info.pdf_type == "scanned"
