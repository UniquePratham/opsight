"""Raster-level evidence validation.

The DOM check proves a fact exists in the page. These tests prove the raster check catches
the cases where it exists but cannot be read: clipped, tiny, flat, or low-contrast.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from opsight.schemas import EvidenceRegion
from opsight.validation.raster import (
    MIN_CONTRAST_RANGE,
    MIN_REGION_PX,
    check_region,
    validate_raster,
)


def _image(tmp_path: Path, *, background: int = 255, draw_text: bool = True) -> Path:
    """A 400x200 image with a striped block, so a crop contains real internal contrast.

    A solid block would have zero standard deviation and be indistinguishable from blank
    background, which is exactly the failure mode the check is meant to catch.
    """
    path = tmp_path / "image.png"
    image = Image.new("RGB", (400, 200), (background, background, background))
    if draw_text:
        draw = ImageDraw.Draw(image)
        # Alternating dark and light bars inside the region a test crops.
        for index, x in enumerate(range(40, 160, 8)):
            shade = 20 if index % 2 == 0 else 235
            draw.rectangle((x, 60, x + 4, 100), fill=(shade, shade, shade))
        draw.rectangle((200, 60, 320, 100), fill=(90, 90, 90))
    image.save(path)
    return path


def _region(element_id: str, bbox: tuple[float, float, float, float]) -> EvidenceRegion:
    return EvidenceRegion(element_id=element_id, bbox_normalized=bbox, description="test")


def test_a_region_with_content_passes(tmp_path):
    path = _image(tmp_path)
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        check = check_region(image, _region("equip-P-204-temperature", (0.10, 0.30, 0.40, 0.50)))

    assert check.passed is True
    assert check.needs_review is False
    assert check.reasons == []
    assert check.width_px > MIN_REGION_PX
    assert check.contrast_range >= MIN_CONTRAST_RANGE


def test_a_tiny_region_needs_review(tmp_path):
    path = _image(tmp_path)
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        check = check_region(image, _region("tiny", (0.5, 0.5, 0.502, 0.502)))

    assert check.passed is False
    assert check.needs_review is True
    assert any("below the" in reason for reason in check.reasons)


def test_a_flat_region_needs_review(tmp_path):
    """A crop of blank background contains nothing, so nothing is legible in it."""
    path = _image(tmp_path, draw_text=False)
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        check = check_region(image, _region("blank", (0.10, 0.10, 0.40, 0.30)))

    assert check.passed is False
    assert check.needs_review is True
    assert any("flat" in reason for reason in check.reasons)


def test_a_low_contrast_region_needs_review(tmp_path):
    """A near-white value on white is present in the DOM but unreadable in the raster."""
    path = tmp_path / "lowcontrast.png"
    image = Image.new("RGB", (400, 200), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 60, 160, 100), fill=(248, 248, 248))
    image.save(path)

    with Image.open(path) as opened:
        check = check_region(opened.convert("RGB"), _region("faint", (0.10, 0.30, 0.40, 0.50)))

    assert check.passed is False
    assert check.needs_review is True
    assert any("contrast" in reason for reason in check.reasons)


def test_a_region_outside_the_image_needs_review(tmp_path):
    path = _image(tmp_path)
    with Image.open(path) as opened:
        check = check_region(opened.convert("RGB"), _region("outside", (0.9, 0.9, 1.3, 1.3)))

    assert check.passed is False
    assert check.needs_review is True
    assert any("outside the image" in reason for reason in check.reasons)


def test_a_region_at_the_edge_is_flagged(tmp_path):
    path = _image(tmp_path)
    with Image.open(path) as opened:
        check = check_region(opened.convert("RGB"), _region("edge", (0.0, 0.0, 0.2, 0.2)))

    assert any("edge" in reason for reason in check.reasons)


def test_crops_are_saved_for_inspection(tmp_path):
    """A reviewer must be able to see exactly what the check saw."""
    path = _image(tmp_path)
    crop_dir = tmp_path / "crops"
    report = validate_raster(
        "OPS-0001-T01",
        path,
        [_region("equip-P-204-temperature", (0.10, 0.30, 0.40, 0.50))],
        crop_dir=crop_dir,
    )

    assert report.passed is True
    saved = list(crop_dir.glob("*.png"))
    assert len(saved) == 1
    assert "equip-P-204-temperature" in saved[0].name
    assert saved[0].stat().st_size > 0


def test_report_aggregates_region_verdicts(tmp_path):
    path = _image(tmp_path)
    report = validate_raster(
        "OPS-0001-T01",
        path,
        [
            _region("good", (0.10, 0.30, 0.40, 0.50)),
            _region("tiny", (0.5, 0.5, 0.502, 0.502)),
        ],
    )

    assert report.passed is False
    assert report.needs_review is True
    assert len(report.regions) == 2
    payload = report.as_dict()
    assert payload["task_id"] == "OPS-0001-T01"
    assert payload["image_width"] == 400
    assert len(payload["regions"]) == 2


def test_crop_hash_is_stable(tmp_path):
    """The same region of the same image must hash identically, so a crop is auditable."""
    path = _image(tmp_path)
    region = _region("stable", (0.10, 0.30, 0.40, 0.50))
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        first = check_region(image, region)
        second = check_region(image, region)

    assert first.crop_sha256 == second.crop_sha256
    assert len(first.crop_sha256) == 16
