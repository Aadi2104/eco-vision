"""
app/utils/image_utils.py
────────────────────────
Low-level image manipulation helpers used by the vegetation service.

All functions operate on NumPy arrays (OpenCV BGR format) and are
designed to be pure / side-effect-free so they are easy to unit-test.
"""

from __future__ import annotations

import cv2
import numpy as np


def bgr_to_float(image: np.ndarray) -> np.ndarray:
    """Convert a uint8 BGR image to float32 with channels in [0, 1]."""
    return image.astype(np.float32) / 255.0


def compute_exg(image: np.ndarray) -> np.ndarray:
    """Compute the Excess Green Index for each pixel.

    ExG = 2·G − R − B   (channels normalised to [0, 1])

    Returns a 2-D float32 array of the same spatial dimensions.
    Values range roughly −1 → +1; positive values indicate vegetation.
    """
    img_f = bgr_to_float(image)
    b = img_f[:, :, 0]
    g = img_f[:, :, 1]
    r = img_f[:, :, 2]
    exg = 2.0 * g - r - b
    return exg.astype(np.float32)


def threshold_exg(exg: np.ndarray, threshold: float) -> np.ndarray:
    """Binarise an ExG map: pixels above threshold → 255, rest → 0.

    Returns a uint8 mask suitable for contour detection.
    """
    mask = (exg > threshold).astype(np.uint8) * 255
    return mask


def clean_mask(mask: np.ndarray, kernel_size: int = 5) -> np.ndarray:
    """Apply morphological opening then closing to remove noise."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)
    return closed


def find_vegetation_contours(
    mask: np.ndarray, min_area: int = 500
) -> list[np.ndarray]:
    """Return external contours whose area exceeds *min_area* pixels²."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [c for c in contours if cv2.contourArea(c) >= min_area]


def encode_image_to_bytes(image: np.ndarray, ext: str = ".jpg") -> bytes:
    """Encode a NumPy image array to a JPEG/PNG byte string."""
    success, buf = cv2.imencode(ext, image)
    if not success:
        raise ValueError(f"cv2.imencode failed for extension '{ext}'")
    return buf.tobytes()


def resize_for_api(image: np.ndarray, max_side: int = 800) -> np.ndarray:
    """Downscale *image* so its longest side ≤ *max_side* (aspect-preserved)."""
    h, w = image.shape[:2]
    if max(h, w) <= max_side:
        return image
    scale = max_side / max(h, w)
    new_w, new_h = int(w * scale), int(h * scale)
    return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
