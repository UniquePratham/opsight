"""Raster-level evidence validation.

The DOM re-derivation proves that a fact *exists* in the rendered page. It does not prove
that the fact is *legible in the screenshot*. An element can be present in the DOM, have a
non-degenerate bounding box, and still be unreadable: clipped by an ancestor, painted at
2px, hidden behind an overlay, or rendered in a colour that vanishes against its background.

This module closes that gap. It crops each evidence region out of the actual PNG and checks
what a reader would actually see:

* the region lies inside the image
* the region has a usable size
* the crop contains rendered content rather than flat background
* the crop has enough contrast to read
* the crop is not clipped at the image edge

The checks are deliberately conservative. A region that fails is reported as
``needs_review`` rather than ``invalid``, because a raster heuristic is weaker evidence than
the DOM check and must not silently reject a task the oracle can still answer.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from ..schemas import EvidenceRegion

# A region smaller than this cannot contain a readable value at any realistic resolution.
MIN_REGION_PX = 6
# Below this standard deviation the crop is effectively flat, so nothing is painted in it.
MIN_CONTENT_STDDEV = 3.0
# Below this luminance range the crop is too low-contrast to read reliably.
MIN_CONTRAST_RANGE = 24.0
# A region this close to the image edge is at risk of being clipped.
EDGE_MARGIN_PX = 1


@dataclass(frozen=True)
class RegionCheck:
    """The result of inspecting one evidence region in the raster."""

    element_id: str
    passed: bool
    needs_review: bool
    reasons: list[str] = field(default_factory=list)
    width_px: int = 0
    height_px: int = 0
    content_stddev: float = 0.0
    contrast_range: float = 0.0
    crop_sha256: str = ""

    def as_dict(self) -> dict:
        return {
            "element_id": self.element_id,
            "passed": self.passed,
            "needs_review": self.needs_review,
            "reasons": list(self.reasons),
            "width_px": self.width_px,
            "height_px": self.height_px,
            "content_stddev": round(self.content_stddev, 2),
            "contrast_range": round(self.contrast_range, 2),
            "crop_sha256": self.crop_sha256,
        }


@dataclass(frozen=True)
class RasterReport:
    """Raster validation for one task's evidence."""

    task_id: str
    image_path: str
    image_width: int
    image_height: int
    regions: list[RegionCheck]

    @property
    def passed(self) -> bool:
        return all(region.passed for region in self.regions)

    @property
    def needs_review(self) -> bool:
        return any(region.needs_review for region in self.regions)

    def as_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "image_path": self.image_path,
            "image_width": self.image_width,
            "image_height": self.image_height,
            "passed": self.passed,
            "needs_review": self.needs_review,
            "regions": [region.as_dict() for region in self.regions],
        }


def _crop(image: Image.Image, bbox: tuple[float, float, float, float]) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """Crop a normalized bounding box out of the image, clamped to its bounds."""
    width, height = image.size
    x0 = int(round(bbox[0] * width))
    y0 = int(round(bbox[1] * height))
    x1 = int(round(bbox[2] * width))
    y1 = int(round(bbox[3] * height))
    x0, x1 = max(0, min(x0, width)), max(0, min(x1, width))
    y0, y1 = max(0, min(y0, height)), max(0, min(y1, height))
    return image.crop((x0, y0, x1, y1)), (x0, y0, x1, y1)


def check_region(
    image: Image.Image,
    region: EvidenceRegion,
    *,
    save_crop_to: Path | None = None,
) -> RegionCheck:
    """Inspect one evidence region in the raster."""
    reasons: list[str] = []
    needs_review = False

    width, height = image.size
    bbox = region.bbox_normalized

    # 1. The region must lie inside the image.
    if bbox[0] < 0 or bbox[1] < 0 or bbox[2] > 1 or bbox[3] > 1:
        reasons.append("region extends outside the image")
        needs_review = True

    crop, (x0, y0, x1, y1) = _crop(image, bbox)
    crop_w, crop_h = crop.size

    # 2. The region must have a usable size.
    if crop_w < MIN_REGION_PX or crop_h < MIN_REGION_PX:
        reasons.append(f"region is {crop_w}x{crop_h}px, below the {MIN_REGION_PX}px minimum")
        needs_review = True

    # 3. The region must not be clipped at the image edge.
    if x0 <= EDGE_MARGIN_PX or y0 <= EDGE_MARGIN_PX or x1 >= width - EDGE_MARGIN_PX or y1 >= height - EDGE_MARGIN_PX:
        reasons.append("region touches the image edge and may be clipped")
        needs_review = True

    # 4. The crop must contain rendered content rather than flat background.
    grey = np.asarray(crop.convert("L"), dtype=float)
    stddev = float(grey.std()) if grey.size else 0.0
    contrast = float(grey.max() - grey.min()) if grey.size else 0.0

    if stddev < MIN_CONTENT_STDDEV:
        reasons.append(f"crop is flat (stddev {stddev:.1f}), so nothing is painted in it")
        needs_review = True

    # 5. The crop must have enough contrast to read.
    if contrast < MIN_CONTRAST_RANGE:
        reasons.append(f"crop contrast is {contrast:.0f}, below the {MIN_CONTRAST_RANGE:.0f} minimum")
        needs_review = True

    digest = hashlib.sha256(crop.tobytes()).hexdigest()[:16]
    if save_crop_to is not None:
        save_crop_to.parent.mkdir(parents=True, exist_ok=True)
        crop.save(save_crop_to)

    return RegionCheck(
        element_id=region.element_id,
        passed=not reasons,
        needs_review=needs_review,
        reasons=reasons,
        width_px=crop_w,
        height_px=crop_h,
        content_stddev=stddev,
        contrast_range=contrast,
        crop_sha256=digest,
    )


def validate_raster(
    task_id: str,
    image_path: Path,
    regions: list[EvidenceRegion],
    *,
    crop_dir: Path | None = None,
) -> RasterReport:
    """Run the raster checks over every evidence region of one task.

    Crops are written to ``crop_dir`` when supplied, so a reviewer can inspect exactly what
    the check saw rather than trusting the verdict.
    """
    with Image.open(image_path) as opened:
        image = opened.convert("RGB")
        checks: list[RegionCheck] = []
        for region in regions:
            destination = None
            if crop_dir is not None:
                safe = region.element_id.replace("/", "_")
                destination = crop_dir / f"{task_id}__{safe}.png"
            checks.append(check_region(image, region, save_crop_to=destination))

        return RasterReport(
            task_id=task_id,
            image_path=str(image_path),
            image_width=image.size[0],
            image_height=image.size[1],
            regions=checks,
        )
