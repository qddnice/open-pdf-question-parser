from pathlib import Path

import pytest
from PIL import Image

from medical_question_worker.rendering import (
    RegionSpec,
    detect_vertical_separator_x,
    render_page_regions,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_PDF = ROOT_DIR / "检验医学科分册  2020.11.pdf"


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="sample PDF is not present")
def test_render_page_regions_writes_full_page_and_left_right_regions(tmp_path):
    result = render_page_regions(
        pdf_path=SAMPLE_PDF,
        page_no=1,
        output_dir=tmp_path,
        dpi=120,
        regions=[
            RegionSpec("question", 0.0, 0.0, 0.5, 1.0),
            RegionSpec("answer", 0.5, 0.0, 0.5, 1.0),
        ],
    )

    assert result.full_page_path.exists()
    assert result.region_paths["question"].exists()
    assert result.region_paths["answer"].exists()

    with Image.open(result.full_page_path) as full_page:
        assert full_page.width > 0
        assert full_page.height > 0

    with Image.open(result.region_paths["question"]) as question:
        with Image.open(result.region_paths["answer"]) as answer:
            assert abs(question.width - answer.width) <= 2
            assert question.height == answer.height


def test_detect_vertical_separator_finds_real_sample_page_columns():
    page20 = ROOT_DIR / "artifacts" / "batch-20-21" / "page_0020.png"
    page21 = ROOT_DIR / "artifacts" / "batch-20-21" / "page_0021.png"
    if not page20.exists() or not page21.exists():
        pytest.skip("sample rendered pages are not present")

    with Image.open(page20) as image:
        assert 495 <= detect_vertical_separator_x(image) <= 525

    with Image.open(page21) as image:
        assert 275 <= detect_vertical_separator_x(image) <= 295
