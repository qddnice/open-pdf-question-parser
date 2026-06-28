from pathlib import Path

import pytest

from medical_question_worker.cli import main


ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_PDF = ROOT_DIR / "检验医学科分册  2020.11.pdf"


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="sample PDF is not present")
def test_render_page_command_writes_default_left_right_regions(tmp_path, capsys):
    exit_code = main(
        [
            "render-page",
            str(SAMPLE_PDF),
            "--page",
            "1",
            "--dpi",
            "120",
            "--output",
            str(tmp_path),
        ]
    )

    output = capsys.readouterr().out

    assert exit_code == 0
    assert "page_0001.png" in output
    assert "page_0001_question.png" in output
    assert "page_0001_answer.png" in output
    assert (tmp_path / "page_0001.png").exists()
