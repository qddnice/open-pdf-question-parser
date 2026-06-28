from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image


@dataclass(frozen=True)
class RegionSpec:
    name: str
    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class RenderResult:
    full_page_path: Path
    region_paths: dict[str, Path]


def render_page_regions(
    pdf_path: str | Path,
    page_no: int,
    output_dir: str | Path,
    dpi: int,
    regions: list[RegionSpec],
) -> RenderResult:
    if page_no < 1:
        raise ValueError("page_no is 1-based and must be greater than 0")
    if dpi <= 0:
        raise ValueError("dpi must be greater than 0")

    pdf_path = Path(pdf_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    page_id = f"page_{page_no:04d}"
    full_page_path = output_dir / f"{page_id}.png"

    with pdfium.PdfDocument(pdf_path) as document:
        if page_no > len(document):
            raise ValueError(f"page_no {page_no} exceeds PDF page count {len(document)}")

        page = document[page_no - 1]
        try:
            bitmap = page.render(scale=dpi / 72)
            image = bitmap.to_pil().convert("RGB")
        finally:
            page.close()

    image.save(full_page_path)

    region_paths: dict[str, Path] = {}
    for region in regions:
        _validate_region(region)
        left = round(image.width * region.x)
        top = round(image.height * region.y)
        right = round(image.width * (region.x + region.width))
        bottom = round(image.height * (region.y + region.height))

        cropped = image.crop((left, top, right, bottom))
        region_path = output_dir / f"{page_id}_{region.name}.png"
        cropped.save(region_path)
        region_paths[region.name] = region_path

    return RenderResult(full_page_path, region_paths)


def render_page_adaptive_columns(
    pdf_path: str | Path,
    page_no: int,
    output_dir: str | Path,
    dpi: int,
) -> RenderResult:
    if page_no < 1:
        raise ValueError("page_no is 1-based and must be greater than 0")
    if dpi <= 0:
        raise ValueError("dpi must be greater than 0")

    pdf_path = Path(pdf_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    page_id = f"page_{page_no:04d}"
    full_page_path = output_dir / f"{page_id}.png"

    with pdfium.PdfDocument(pdf_path) as document:
        if page_no > len(document):
            raise ValueError(f"page_no {page_no} exceeds PDF page count {len(document)}")

        page = document[page_no - 1]
        try:
            bitmap = page.render(scale=dpi / 72)
            image = bitmap.to_pil().convert("RGB")
        finally:
            page.close()

    image.save(full_page_path)
    separator_x = detect_vertical_separator_x(image)
    margin = max(4, round(image.width * 0.008))
    left_right = [
        ("question", (0, 0, max(1, separator_x - margin), image.height)),
        ("answer", (min(image.width - 1, separator_x + margin), 0, image.width, image.height)),
    ]

    region_paths: dict[str, Path] = {}
    for name, box in left_right:
        cropped = image.crop(box)
        region_path = output_dir / f"{page_id}_{name}.png"
        cropped.save(region_path)
        region_paths[name] = region_path

    return RenderResult(full_page_path, region_paths)


def detect_vertical_separator_x(image: Image.Image) -> int:
    grayscale = image.convert("L")
    pixels = np.array(grayscale)
    height, width = pixels.shape
    if width < 10:
        return width // 2

    y0 = int(height * 0.03)
    y1 = int(height * 0.97)
    x0 = int(width * 0.15)
    x1 = int(width * 0.85)
    non_white = pixels[y0:y1, :] < 230
    bands = np.array_split(non_white, 80, axis=0)
    band_counts = np.zeros(width, dtype=int)
    for band in bands:
        column_ink = band.sum(axis=0)
        padded = np.pad(column_ink, (1, 1), mode="constant")
        nearby_ink = padded[:-2] + padded[1:-1] + padded[2:]
        band_counts += (nearby_ink >= 2).astype(int)

    best_score = float("-inf")
    best_x = width // 2
    best_band_count = 0
    for x in range(x0, x1):
        center_ink = float(non_white[:, max(0, x - 1):min(width, x + 2)].sum())
        wide_ink = float(non_white[:, max(0, x - 25):min(width, x + 26)].sum())
        score = float(band_counts[x] * 10 - center_ink * 0.015 - wide_ink * 0.02)
        if score > best_score:
            best_score = score
            best_x = x
            best_band_count = int(band_counts[x])

    if best_band_count < 45:
        return width // 2

    return best_x


def _validate_region(region: RegionSpec) -> None:
    if not region.name:
        raise ValueError("region name is required")
    values = [region.x, region.y, region.width, region.height]
    if any(value < 0 for value in values):
        raise ValueError(f"region {region.name} contains a negative coordinate")
    if region.width <= 0 or region.height <= 0:
        raise ValueError(f"region {region.name} width and height must be greater than 0")
    if region.x + region.width > 1.0 or region.y + region.height > 1.0:
        raise ValueError(f"region {region.name} must stay inside the page")
