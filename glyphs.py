"""Digit glyph handling shared by the screen reader and the model trainer.

A glyph is a binary mask of one digit. It is deskewed (so italic and upright
fonts look alike), scaled into a 32x32 box and described with HOG features;
a small neural network (weights in digits.npz) turns those into digit
probabilities. Inference is plain numpy, so the app needs no ML library.
"""
from __future__ import annotations

import os

import cv2
import numpy as np

BOX = 32          # normalised glyph canvas
INNER = 24        # longest glyph side inside the canvas
_HOG = cv2.HOGDescriptor((BOX, BOX), (16, 16), (8, 8), (8, 8), 9)
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "digits.npz")


def normalize_glyph(mask: np.ndarray) -> np.ndarray | None:
    """Binary glyph mask (any size) -> deskewed, centred 32x32 uint8 image."""
    mask = (mask > 0).astype(np.uint8) * 255
    ys, xs = np.nonzero(mask)
    if len(xs) < 8:
        return None
    mask = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = mask.shape
    # Work at a comfortable resolution so thin strokes survive the warps.
    scale = 64.0 / h
    big = cv2.resize(mask, (max(1, int(round(w * scale))), 64), interpolation=cv2.INTER_LINEAR)
    h, w = big.shape
    m = cv2.moments(big)
    if abs(m["mu02"]) > 1e-3:
        skew = m["mu11"] / m["mu02"]
        skew = float(np.clip(skew, -0.6, 0.6))
        pad = int(abs(skew) * h) + 2
        canvas = cv2.copyMakeBorder(big, 0, 0, pad, pad, cv2.BORDER_CONSTANT, value=0)
        mat = np.float32([[1, skew, -0.5 * h * skew], [0, 1, 0]])
        big = cv2.warpAffine(canvas, mat, (canvas.shape[1], h),
                             flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR)
    ys, xs = np.nonzero(big > 96)
    if len(xs) < 8:
        return None
    big = big[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = big.shape
    f = INNER / max(h, w)
    nh, nw = max(1, int(round(h * f))), max(1, int(round(w * f)))
    small = cv2.resize(big, (nw, nh), interpolation=cv2.INTER_AREA)
    out = np.zeros((BOX, BOX), np.uint8)
    y0, x0 = (BOX - nh) // 2, (BOX - nw) // 2
    out[y0:y0 + nh, x0:x0 + nw] = small
    return out


def features(norm: np.ndarray) -> np.ndarray:
    return _HOG.compute(norm).reshape(-1).astype(np.float32)


class DigitModel:
    """One-hidden-layer network exported from the trainer."""

    def __init__(self, path: str = MODEL_PATH) -> None:
        data = np.load(path)
        self.mean, self.std = data["mean"], data["std"]
        self.w1, self.b1, self.w2, self.b2 = data["w1"], data["b1"], data["w2"], data["b2"]

    def predict_proba(self, feats: np.ndarray) -> np.ndarray:
        x = (np.atleast_2d(feats) - self.mean) / self.std
        hidden = np.maximum(0.0, x @ self.w1 + self.b1)
        logits = hidden @ self.w2 + self.b2
        logits -= logits.max(axis=1, keepdims=True)
        p = np.exp(logits)
        return p / p.sum(axis=1, keepdims=True)

    def classify(self, mask: np.ndarray) -> np.ndarray | None:
        """Probabilities over digits 0-9 for one glyph mask, or None if unusable."""
        norm = normalize_glyph(mask)
        if norm is None:
            return None
        return self.predict_proba(features(norm))[0]


def connected_glyphs(mask: np.ndarray, min_h: int, max_h: int, min_area: int = 20):
    """Connected components that could be digits, left to right.

    Returns a list of (x, y, w, h, component_mask).
    """
    n, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if not (min_h <= h <= max_h) or area < min_area:
            continue
        if w > h * 1.15:          # digits are never wider than tall
            continue
        out.append((int(x), int(y), int(w), int(h), (labels[y:y + h, x:x + w] == i).astype(np.uint8) * 255))
    out.sort(key=lambda g: g[0] + g[2] / 2.0)
    return out
