from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import json
from pathlib import Path
import sys

from .batch import BatchPageRequest, process_pages
from .device import select_ocr_device
from .exporter import export_questions
from .ocr import FakeOcrEngine, LazyOcrEngine, OcrPageRequest, PaddleOcrEngine, run_ocr_page
from .parser import parse_ocr_payload
from .pdf_info import inspect_pdf
from .rendering import RegionSpec, render_page_adaptive_columns, render_page_regions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="medical-question-worker")
    subparsers = parser.add_subparsers(dest="command", required=True)

    info_parser = subparsers.add_parser("inspect-pdf")
    info_parser.add_argument("pdf", type=Path)

    device_parser = subparsers.add_parser("select-device")
    device_parser.add_argument("--mode", choices=["auto", "cpu", "gpu"], default="auto")

    render_parser = subparsers.add_parser("render-page")
    render_parser.add_argument("pdf", type=Path)
    render_parser.add_argument("--page", type=int, required=True)
    render_parser.add_argument("--dpi", type=int, default=300)
    render_parser.add_argument("--output", type=Path, required=True)

    ocr_parser = subparsers.add_parser("ocr-page")
    ocr_parser.add_argument("pdf", type=Path)
    ocr_parser.add_argument("--page", type=int, required=True)
    ocr_parser.add_argument("--dpi", type=int, default=300)
    ocr_parser.add_argument("--output", type=Path, required=True)
    ocr_parser.add_argument("--engine", choices=["fake", "paddle"], default="paddle")

    parse_parser = subparsers.add_parser("parse-ocr")
    parse_parser.add_argument("ocr_json", type=Path)
    parse_parser.add_argument("--output", type=Path, required=True)

    batch_parser = subparsers.add_parser("process-pages")
    batch_parser.add_argument("pdf", type=Path)
    batch_parser.add_argument("--pages", required=True, help="Page list such as 1-20 or 1,3,5")
    batch_parser.add_argument("--dpi", type=int, default=120)
    batch_parser.add_argument("--output", type=Path, required=True)
    batch_parser.add_argument("--engine", choices=["fake", "paddle"], default="paddle")
    batch_parser.add_argument("--reuse-cache", action="store_true")
    batch_parser.add_argument("--progress-jsonl", action="store_true")

    export_parser = subparsers.add_parser("export")
    export_parser.add_argument("all_questions", type=Path)
    export_parser.add_argument("--output", type=Path, required=True)
    export_parser.add_argument(
        "--formats",
        nargs="+",
        choices=["word", "excel"],
        default=["word", "excel"],
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "inspect-pdf":
            _write_json(inspect_pdf(args.pdf).to_dict())
            return 0
        if args.command == "select-device":
            _write_json(select_ocr_device(args.mode).__dict__)
            return 0
        if args.command == "render-page":
            result = render_page_regions(
                pdf_path=args.pdf,
                page_no=args.page,
                output_dir=args.output,
                dpi=args.dpi,
                regions=[
                    RegionSpec("question", 0.0, 0.0, 0.5, 1.0),
                    RegionSpec("answer", 0.5, 0.0, 0.5, 1.0),
                ],
            )
            _write_json(
                {
                    "full_page_path": str(result.full_page_path),
                    "region_paths": {key: str(value) for key, value in result.region_paths.items()},
                }
            )
            return 0
        if args.command == "ocr-page":
            json_stream = sys.stdout
            with redirect_stdout(sys.stderr):
                render_result = render_page_regions(
                    pdf_path=args.pdf,
                    page_no=args.page,
                    output_dir=args.output,
                    dpi=args.dpi,
                    regions=[
                        RegionSpec("question", 0.0, 0.0, 0.5, 1.0),
                        RegionSpec("answer", 0.5, 0.0, 0.5, 1.0),
                    ],
                )
                ocr_result = run_ocr_page(
                    OcrPageRequest(
                        document_id=args.pdf.stem,
                        page_no=args.page,
                        region_images=render_result.region_paths,
                        output_dir=args.output,
                    ),
                    _create_ocr_engine(args.engine),
                )
            _write_json(
                {
                    "ocr_json_path": str(ocr_result.output_path),
                    "line_count": ocr_result.payload["line_count"],
                },
                stream=json_stream,
            )
            return 0
        if args.command == "parse-ocr":
            payload = json.loads(args.ocr_json.read_text(encoding="utf-8"))
            structured = parse_ocr_payload(payload)
            args.output.mkdir(parents=True, exist_ok=True)
            output_path = args.output / f"page_{structured['page_no']:04d}_questions.json"
            output_path.write_text(json.dumps(structured, ensure_ascii=False, indent=2), encoding="utf-8")
            _write_json(
                {
                    "questions_json_path": str(output_path),
                    "question_count": structured["question_count"],
                }
            )
            return 0
        if args.command == "process-pages":
            json_stream = sys.stdout
            progress_callback = _build_progress_writer(json_stream) if args.progress_jsonl else None
            with redirect_stdout(sys.stderr):
                result = process_pages(
                    BatchPageRequest(
                        pdf_path=args.pdf,
                        pages=_parse_pages(args.pages),
                        output_dir=args.output,
                        dpi=args.dpi,
                        reuse_cache=args.reuse_cache,
                        document_id=args.pdf.stem,
                    ),
                    _render_default_regions,
                    _create_ocr_engine(args.engine),
                    progress_callback,
                )
            summary = json.loads(result.summary_path.read_text(encoding="utf-8"))
            _write_json(
                {
                    "summary_path": str(result.summary_path),
                    "all_questions_path": str(result.all_questions_path),
                    "page_count": summary["page_count"],
                    "total_questions": summary["total_questions"],
                },
                stream=json_stream,
                compact=args.progress_jsonl,
            )
            return 0
        if args.command == "export":
            result = export_questions(args.all_questions, args.output, args.formats)
            _write_json(result)
            return 0
    except Exception as exc:
        _write_json({"ok": False, "error": str(exc)}, stream=sys.stderr)
        return 2

    parser.error(f"Unsupported command: {args.command}")
    return 2


def _create_ocr_engine(engine: str):
    if engine == "fake":
        return FakeOcrEngine()
    if engine == "paddle":
        return LazyOcrEngine(lambda: PaddleOcrEngine())
    raise ValueError(f"Unsupported OCR engine: {engine}")


def _render_default_regions(pdf_path: Path, page_no: int, output_dir: Path, dpi: int) -> dict[str, Path]:
    result = render_page_adaptive_columns(
        pdf_path=pdf_path,
        page_no=page_no,
        output_dir=output_dir,
        dpi=dpi,
    )
    return result.region_paths


def _parse_pages(value: str) -> list[int]:
    pages: list[int] = []
    for part in value.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            start_text, end_text = token.split("-", 1)
            start = int(start_text)
            end = int(end_text)
            if end < start:
                raise ValueError(f"Invalid page range: {token}")
            pages.extend(range(start, end + 1))
        else:
            pages.append(int(token))

    if not pages:
        raise ValueError("No pages selected")
    return pages


def _build_progress_writer(stream):
    def write_progress(payload: object) -> None:
        stream.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        stream.write("\n")
        stream.flush()

    return write_progress


def _write_json(payload: object, stream=None, compact: bool = False) -> None:
    if stream is None:
        stream = sys.stdout
    if compact:
        stream.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    else:
        stream.write(json.dumps(payload, ensure_ascii=False, indent=2))
    stream.write("\n")


if __name__ == "__main__":
    raise SystemExit(main())
