"""Screenshot of the original table：Trim the boxes within the table，The longest side is approximately 1000 Pixel，Create image snippets to be sent to the model（OpenAI Chat Writing style data URL）.

``page`` Opened by the caller PyMuPDF Page（We have both assembly lines and testing scripts）；This only adjusts its ``get_pixmap``，No import fitz.
Rust Decoding a single model executor image can reveal the maximum number of... 4 MB（``model_executor/policy.rs``），PNG If it's too big, exchange it JPEG.
"""
from __future__ import annotations

from typing import Any

from retainpdf_translation.llm.shared.model_wire import image_part

SCREENSHOT_LONG_SIDE = 1000
SCREENSHOT_MARGIN_PT = 3.0
# Zoom in on the small table to its longest side 1000 How much can I zoom in on a pixel?（A single character that is too large is difficult to read）
SCREENSHOT_MAX_ZOOM = 4.0
SCREENSHOT_MAX_BYTES = 3_500_000


def table_screenshot(page: Any, bbox: Any, *, long_side: int = SCREENSHOT_LONG_SIDE) -> tuple[bytes, str]:
    """Table frame（PDF point，Origin in the top-left corner）→ (Image bytes, Media type). Crop the part of the page that is larger than the frame."""
    x0, y0, x1, y1 = (float(value) for value in bbox)
    page_rect = page.rect
    clip = (
        max(float(page_rect.x0), x0 - SCREENSHOT_MARGIN_PT),
        max(float(page_rect.y0), y0 - SCREENSHOT_MARGIN_PT),
        min(float(page_rect.x1), x1 + SCREENSHOT_MARGIN_PT),
        min(float(page_rect.y1), y1 + SCREENSHOT_MARGIN_PT),
    )
    longest = max(clip[2] - clip[0], clip[3] - clip[1], 1.0)
    zoom = min(long_side / longest, SCREENSHOT_MAX_ZOOM)
    pixmap = page.get_pixmap(dpi=max(36, round(72 * zoom)), clip=clip, alpha=False)
    data = pixmap.tobytes("png")
    if len(data) <= SCREENSHOT_MAX_BYTES:
        return data, "image/png"
    return pixmap.tobytes("jpeg"), "image/jpeg"


def table_screenshot_part(page: Any, bbox: Any) -> dict[str, Any]:
    """Screenshot → Image snippets in the message（``model_wire.image_part``）."""
    data, media_type = table_screenshot(page, bbox)
    return image_part(data, media_type)


__all__ = ["SCREENSHOT_LONG_SIDE", "table_screenshot", "table_screenshot_part"]
