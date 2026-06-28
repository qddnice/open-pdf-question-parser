from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium


@dataclass(frozen=True)
class PdfInfo:
    path: str
    file_name: str
    file_size: int
    page_count: int
    has_text_layer: bool
    pdf_type: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def inspect_pdf(path: str | Path, text_sample_pages: int = 5) -> PdfInfo:
    pdf_path = Path(path)
    if not pdf_path.exists():
        raise FileNotFoundError(str(pdf_path))
    if not pdf_path.is_file():
        raise ValueError(f"Not a file: {pdf_path}")

    with pdfium.PdfDocument(pdf_path) as document:
        page_count = len(document)
        has_text = _sample_has_text(document, min(page_count, text_sample_pages))

    if has_text and page_count > text_sample_pages:
        pdf_type = "mixed_or_text"
    elif has_text:
        pdf_type = "text"
    else:
        pdf_type = "scanned"

    return PdfInfo(
        path=str(pdf_path),
        file_name=pdf_path.name,
        file_size=pdf_path.stat().st_size,
        page_count=page_count,
        has_text_layer=has_text,
        pdf_type=pdf_type,
    )


def _sample_has_text(document: pdfium.PdfDocument, sample_pages: int) -> bool:
    for page_index in range(sample_pages):
        page = document[page_index]
        text_page = page.get_textpage()
        try:
            text = text_page.get_text_range()
        finally:
            text_page.close()
            page.close()
        if text and text.strip():
            return True
    return False
