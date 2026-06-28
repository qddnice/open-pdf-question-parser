from pathlib import Path

import json
import pytest

from medical_question_worker.cli import main


ROOT_DIR = Path(__file__).resolve().parents[2]
SAMPLE_PDF = ROOT_DIR / "检验医学科分册  2020.11.pdf"


@pytest.mark.skipif(not SAMPLE_PDF.exists(), reason="sample PDF is not present")
def test_ocr_page_command_with_fake_engine_writes_ocr_json(tmp_path, capsys):
    exit_code = main(
        [
            "ocr-page",
            str(SAMPLE_PDF),
            "--page",
            "1",
            "--dpi",
            "120",
            "--output",
            str(tmp_path),
            "--engine",
            "fake",
        ]
    )

    output = json.loads(capsys.readouterr().out)
    ocr_json = Path(output["ocr_json_path"])
    payload = json.loads(ocr_json.read_text(encoding="utf-8"))

    assert exit_code == 0
    assert ocr_json.exists()
    assert payload["page_no"] == 1
    assert set(payload["regions"].keys()) == {"question", "answer"}
    assert payload["line_count"] == 2
