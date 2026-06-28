from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Callable

from .ocr import CURRENT_LAYOUT_VERSION, OcrEngine, OcrPageRequest, run_ocr_page
from .parser import parse_ocr_payload


RenderPage = Callable[[Path, int, Path, int], dict[str, Path]]
ProgressCallback = Callable[[dict], None]


@dataclass(frozen=True)
class BatchPageRequest:
    pdf_path: Path
    pages: list[int]
    output_dir: Path
    dpi: int
    reuse_cache: bool
    document_id: str


@dataclass(frozen=True)
class BatchPageResult:
    page_no: int
    ocr_cache_hit: bool
    ocr_json_path: Path
    questions_json_path: Path
    question_count: int


@dataclass(frozen=True)
class BatchResult:
    summary_path: Path
    all_questions_path: Path
    pages: list[BatchPageResult]


def process_pages(
    request: BatchPageRequest,
    render_page: RenderPage,
    engine: OcrEngine,
    progress_callback: ProgressCallback | None = None,
) -> BatchResult:
    if not request.pages:
        raise ValueError("pages must not be empty")
    if any(page < 1 for page in request.pages):
        raise ValueError("page numbers are 1-based")

    request.output_dir.mkdir(parents=True, exist_ok=True)

    page_results: list[BatchPageResult] = []
    page_payloads: list[dict] = []
    all_questions: list[dict] = []
    for page_no in request.pages:
        ocr_json_path = request.output_dir / f"page_{page_no:04d}_ocr.json"
        cache_hit = request.reuse_cache and _is_ocr_cache_usable(ocr_json_path)

        if not cache_hit:
            region_images = render_page(request.pdf_path, page_no, request.output_dir, request.dpi)
            ocr_result = run_ocr_page(
                OcrPageRequest(
                    document_id=request.document_id,
                    page_no=page_no,
                    region_images=region_images,
                    output_dir=request.output_dir,
                ),
                engine,
            )
            ocr_json_path = ocr_result.output_path

        ocr_payload = json.loads(ocr_json_path.read_text(encoding="utf-8"))
        questions_payload = parse_ocr_payload(ocr_payload)
        _merge_leading_options(all_questions, questions_payload)
        page_payloads.append(questions_payload)
        questions_json_path = request.output_dir / f"page_{page_no:04d}_questions.json"

        questions = questions_payload["questions"]
        all_questions.extend(questions)
        page_result = BatchPageResult(
            page_no=page_no,
            ocr_cache_hit=cache_hit,
            ocr_json_path=ocr_json_path,
            questions_json_path=questions_json_path,
            question_count=len(questions),
        )
        page_results.append(page_result)

        if progress_callback is not None:
            progress_callback(
                {
                    "event": "page_processed",
                    "page_no": page_no,
                    "processed_pages": len(page_results),
                    "page_count": len(request.pages),
                    "total_questions": len(all_questions),
                    "cache_hits": sum(1 for page in page_results if page.ocr_cache_hit),
                    "page_question_count": page_result.question_count,
                    "ocr_cache_hit": page_result.ocr_cache_hit,
                }
            )

    for questions_payload in page_payloads:
        page_no = int(questions_payload["page_no"])
        questions_json_path = request.output_dir / f"page_{page_no:04d}_questions.json"
        questions_json_path.write_text(
            json.dumps(questions_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    all_questions_path = request.output_dir / "all_questions.json"
    all_questions_path.write_text(
        json.dumps(
            {
                "document_id": request.document_id,
                "page_count": len(request.pages),
                "processed_pages": request.pages,
                "question_count": len(all_questions),
                "questions": all_questions,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    summary_path = request.output_dir / "batch_summary.json"
    summary_path.write_text(
        json.dumps(_summary_payload(request, page_results), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return BatchResult(summary_path, all_questions_path, page_results)


def _is_ocr_cache_usable(path: Path) -> bool:
    if not path.exists():
        return False

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False

    return payload.get("layout_version") == CURRENT_LAYOUT_VERSION


def _merge_leading_options(previous_questions: list[dict], current_payload: dict) -> None:
    leading_options = current_payload.get("leading_options") or []
    if not leading_options or not previous_questions:
        return

    previous = previous_questions[-1]
    existing_keys = {option.get("option_key") for option in previous.get("options", [])}
    if existing_keys >= {"A", "B", "C", "D", "E"}:
        return

    appended = False
    for option in leading_options:
        option_key = option.get("option_key")
        if option_key in existing_keys:
            continue
        previous.setdefault("options", []).append(
            {
                "option_key": option_key,
                "option_text": option.get("option_text", ""),
                "option_order": len(previous.get("options", [])) + 1,
            }
        )
        existing_keys.add(option_key)
        appended = True

    if appended:
        previous["source_page_end"] = current_payload.get("page_no", previous.get("source_page_end"))
        _refresh_review_status(previous)


def _refresh_review_status(question: dict) -> None:
    review_reasons = []
    option_keys = {option.get("option_key") for option in question.get("options", [])}
    if option_keys != {"A", "B", "C", "D", "E"}:
        review_reasons.append("missing_options")
    if question.get("answer") is None:
        review_reasons.append("missing_answer")

    question["review_reasons"] = review_reasons
    question["review_status"] = "needs_review" if review_reasons else "pending"


def _summary_payload(request: BatchPageRequest, page_results: list[BatchPageResult]) -> dict:
    return {
        "document_id": request.document_id,
        "pdf_path": str(request.pdf_path),
        "output_dir": str(request.output_dir),
        "page_count": len(request.pages),
        "processed_pages": request.pages,
        "total_questions": sum(page.question_count for page in page_results),
        "pages": [
            {
                "page_no": page.page_no,
                "ocr_cache_hit": page.ocr_cache_hit,
                "ocr_json_path": str(page.ocr_json_path),
                "questions_json_path": str(page.questions_json_path),
                "question_count": page.question_count,
            }
            for page in page_results
        ],
    }
