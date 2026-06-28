from __future__ import annotations

from dataclasses import dataclass, asdict
import json
from pathlib import Path
from typing import Callable, Protocol


CURRENT_LAYOUT_VERSION = "adaptive_columns_v2"


@dataclass(frozen=True)
class OcrLine:
    text: str
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float


class OcrEngine(Protocol):
    def recognize(self, image_path: Path) -> list[OcrLine]:
        """Return OCR lines for a single region image."""


@dataclass(frozen=True)
class OcrPageRequest:
    document_id: str
    page_no: int
    region_images: dict[str, Path]
    output_dir: Path


@dataclass(frozen=True)
class OcrPageResult:
    output_path: Path
    payload: dict


class FakeOcrEngine:
    def __init__(self, lines_by_image: dict[Path, list[OcrLine]] | None = None):
        self._lines_by_image = {Path(key): value for key, value in (lines_by_image or {}).items()}

    def recognize(self, image_path: Path) -> list[OcrLine]:
        image_path = Path(image_path)
        if image_path in self._lines_by_image:
            return self._lines_by_image[image_path]

        region = "答案" if "answer" in image_path.stem else "题目"
        return [
            OcrLine(
                text=f"{region}OCR占位行",
                x1=0,
                y1=0,
                x2=100,
                y2=24,
                confidence=1.0,
            )
        ]


class PaddleOcrEngine:
    def __init__(self, lang: str = "ch"):
        from paddleocr import PaddleOCR

        self._ocr = PaddleOCR(
            lang=lang,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def recognize(self, image_path: Path) -> list[OcrLine]:
        predictions = self._ocr.predict(str(image_path))
        if not predictions:
            return []

        lines: list[OcrLine] = []
        for prediction in predictions:
            payload = _prediction_to_payload(prediction)
            lines.extend(lines_from_paddle_payload(payload))
        return lines


def lines_from_paddle_payload(payload: dict) -> list[OcrLine]:
    texts = payload.get("rec_texts")
    scores = payload.get("rec_scores")
    boxes = payload.get("rec_boxes")
    if texts is None:
        texts = []
    if scores is None:
        scores = []
    if boxes is None:
        boxes = []

    lines: list[OcrLine] = []
    for index, text in enumerate(texts):
        score = float(scores[index]) if index < len(scores) else 0.0
        box = boxes[index] if index < len(boxes) else [0, 0, 0, 0]
        lines.append(
            OcrLine(
                text=str(text),
                x1=float(box[0]),
                y1=float(box[1]),
                x2=float(box[2]),
                y2=float(box[3]),
                confidence=score,
            )
        )
    return lines


def _prediction_to_payload(prediction) -> dict:
    if isinstance(prediction, dict):
        return prediction

    json_payload = getattr(prediction, "json", None)
    if isinstance(json_payload, dict):
        return json_payload.get("res", json_payload)

    if hasattr(prediction, "__getitem__"):
        return {
            "rec_texts": prediction["rec_texts"],
            "rec_scores": prediction["rec_scores"],
            "rec_boxes": prediction["rec_boxes"],
        }

        raise TypeError(f"Unsupported PaddleOCR prediction type: {type(prediction)!r}")


class LazyOcrEngine:
    def __init__(self, factory: Callable[[], OcrEngine]):
        self._factory = factory
        self._engine: OcrEngine | None = None

    def recognize(self, image_path: Path) -> list[OcrLine]:
        if self._engine is None:
            self._engine = self._factory()
        return self._engine.recognize(image_path)


def run_ocr_page(request: OcrPageRequest, engine: OcrEngine) -> OcrPageResult:
    request.output_dir.mkdir(parents=True, exist_ok=True)

    regions: dict[str, list[dict]] = {}
    line_count = 0
    for region_type, image_path in request.region_images.items():
        region_lines: list[dict] = []
        for index, line in enumerate(engine.recognize(image_path), start=1):
            line_count += 1
            line_payload = asdict(line)
            line_payload["document_id"] = request.document_id
            line_payload["page_no"] = request.page_no
            line_payload["region_type"] = region_type
            line_payload["image_path"] = str(image_path)
            line_payload["line_order"] = index
            region_lines.append(line_payload)
        regions[region_type] = region_lines

    payload = {
        "document_id": request.document_id,
        "page_no": request.page_no,
        "layout_version": CURRENT_LAYOUT_VERSION,
        "line_count": line_count,
        "regions": regions,
    }

    output_path = request.output_dir / f"page_{request.page_no:04d}_ocr.json"
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return OcrPageResult(output_path, payload)
