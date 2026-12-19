"""Draws the caption into the picture, scaled to any camera resolution.

Note: OpenCV fonts cannot draw č, ć, đ, š, ž. Once the JS draws the
`caption` text itself, set DRAW_CAPTIONS = False in config.py.
"""
from __future__ import annotations

import cv2
import numpy as np

FONT = cv2.FONT_HERSHEY_SIMPLEX
BOX_COLOR = (100, 200, 50)   # BGR, same green as before
TEXT_COLOR = (0, 0, 0)


def draw_caption(image: np.ndarray, text: str) -> np.ndarray:
    """Draw `text` centred near the bottom. Modifies and returns `image`."""
    if not text:
        return image
    h, w = image.shape[:2]
    scale = h / 720
    font_scale = 1.0 * scale
    thickness = max(1, round(2 * scale))
    pad = max(4, round(10 * scale))

    (tw, th), baseline = cv2.getTextSize(text, FONT, font_scale, thickness)
    x = max(pad, (w - tw) // 2)
    y = h - round(0.08 * h)

    x1, y1 = max(0, x - pad), max(0, y - th - pad)
    x2, y2 = min(w, x + tw + pad), min(h, y + baseline + pad)
    roi = image[y1:y2, x1:x2]
    box = np.full_like(roi, BOX_COLOR)
    cv2.addWeighted(box, 0.5, roi, 0.5, 0, dst=roi)

    cv2.putText(image, text, (x, y), FONT, font_scale, TEXT_COLOR, thickness, cv2.LINE_AA)
    return image
