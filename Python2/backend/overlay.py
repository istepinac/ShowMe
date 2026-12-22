"""Draws the caption into the picture, scaled to any camera resolution.

The text is drawn with Pillow, because OpenCV fonts have no č, ć, đ, š, ž.
"""
from __future__ import annotations

from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BOX_COLOR = (100, 200, 50)   # BGR, same green as before
MAX_LINES = 2


@lru_cache(maxsize=4)
def _font(size: int) -> ImageFont.FreeTypeFont:
    # DejaVu Sans comes with matplotlib (which MediaPipe installs anyway), so it is on every computer.
    matplotlib_dir = Path(find_spec("matplotlib").submodule_search_locations[0])
    return ImageFont.truetype(str(matplotlib_dir / "mpl-data" / "fonts" / "ttf" / "DejaVuSans.ttf"), size)


def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Split into lines that fit; only the newest MAX_LINES are kept."""
    lines: list[str] = []
    for word in text.split():
        if lines and font.getlength(f"{lines[-1]} {word}") <= max_width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines[-MAX_LINES:]


def draw_caption(image: np.ndarray, text: str) -> np.ndarray:
    """Draw `text` centred near the bottom. Modifies and returns `image`."""
    h, w = image.shape[:2]
    scale = h / 720
    pad = max(4, round(10 * scale))
    font = _font(max(8, round(30 * scale)))
    lines = wrap(text, font, round(0.9 * w))
    if not lines:
        return image

    ascent, descent = font.getmetrics()
    line_height = ascent + descent
    text_width = max(round(font.getlength(line)) for line in lines)
    bottom = h - round(0.05 * h)
    y1, y2 = max(0, bottom - line_height * len(lines) - 2 * pad), bottom
    x1, x2 = max(0, (w - text_width) // 2 - pad), min(w, (w + text_width) // 2 + pad)

    roi = image[y1:y2, x1:x2]    # only this part is converted, so a big picture costs nothing extra
    box = Image.fromarray((roi // 2 + np.array(BOX_COLOR, np.uint8) // 2).astype(np.uint8))
    draw = ImageDraw.Draw(box)
    for i, line in enumerate(lines):
        x = (box.width - font.getlength(line)) / 2
        draw.text((x, pad + i * line_height), line, font=font, fill=(0, 0, 0))
    roi[:] = np.asarray(box)
    return image
