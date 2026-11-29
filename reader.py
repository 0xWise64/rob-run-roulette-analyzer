"""Reads ROB RUN's roulette result from the screen.

When a spin ends the game shows a diamond at the top centre of the screen,
filled with the result's colour and holding the number in white. This module
captures only that small square, and only while the game window is actually
the one showing there, then turns the picture into a number.

Geometry is expressed for a 1920x1080 frame and scaled by screen height.
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

import cv2
import numpy as np

import glyphs as G
from engine import BLACK, RED

GAME_TITLE = "ROB RUN"
REF_H = 1080
CENTER_Y = 175          # diamond centre, pixels from the top at 1080p
HALF = 100              # half-size of the captured square at 1080p
SIZE = 2 * HALF
DIAMOND_R = 53          # inner (filled) diamond: |dx| + |dy| <= DIAMOND_R
PATCH_TOP = 45          # the watched patch starts above the diamond square...
PATCH_H = 230           # ...so that it also covers the betting countdown
TIMER_H = 70            # top rows of the patch that hold the countdown text

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32


def enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            _user32.SetProcessDPIAware()
        except Exception:
            pass


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.WindowFromPoint.argtypes = [wintypes.POINT]
_user32.WindowFromPoint.restype = wintypes.HWND
_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                          wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
_gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]


def screen_size() -> tuple[int, int]:
    return _user32.GetSystemMetrics(0), _user32.GetSystemMetrics(1)


def region_rect() -> tuple[int, int, int, int]:
    """(left, top, width, height) of the watched patch on the primary screen.

    The patch is the diamond square plus the strip above it that holds the
    betting countdown.
    """
    w, h = screen_size()
    s = h / REF_H
    half = int(round(HALF * s))
    return w // 2 - half, int(round(PATCH_TOP * s)), 2 * half, int(round(PATCH_H * s))


def needed_rects() -> list[tuple[int, int, int, int]]:
    """Screen rectangles (left, top, width, height) the reader really looks at:
    the countdown strip, and the diamond together with the rim tested around it."""
    w, h = screen_size()
    s = h / REF_H
    cx = w / 2.0
    r = DIAMOND_R + 19
    return [(int(cx - HALF * s), int(PATCH_TOP * s), int(2 * HALF * s), int(TIMER_H * s)),
            (int(cx - r * s), int((CENTER_Y - r) * s), int(2 * r * s), int(2 * r * s))]


def grab(left: int, top: int, width: int, height: int) -> np.ndarray:
    """Copy one screen rectangle into a BGR array."""
    hdc_screen = _user32.GetDC(None)
    hdc_mem = _gdi32.CreateCompatibleDC(hdc_screen)
    hbmp = _gdi32.CreateCompatibleBitmap(hdc_screen, width, height)
    old = _gdi32.SelectObject(hdc_mem, hbmp)
    _gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_screen, left, top, 0x00CC0020)  # SRCCOPY
    bmi = _BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
    bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = width, -height, 1, 32
    buf = ctypes.create_string_buffer(width * height * 4)
    _gdi32.GetDIBits(hdc_mem, hbmp, 0, height, buf, ctypes.byref(bmi), 0)
    _gdi32.SelectObject(hdc_mem, old)
    _gdi32.DeleteObject(hbmp)
    _gdi32.DeleteDC(hdc_mem)
    _user32.ReleaseDC(None, hdc_screen)
    return np.frombuffer(buf, np.uint8).reshape(height, width, 4)[:, :, :3].copy()


def grab_patch() -> np.ndarray:
    """The watched patch, resampled to the 1080p reference size (230 x 200)."""
    left, top, w, h = region_rect()
    img = grab(left, top, w, h)
    if w != SIZE:
        img = cv2.resize(img, (SIZE, PATCH_H), interpolation=cv2.INTER_AREA if w > SIZE else cv2.INTER_LINEAR)
    return img


def diamond_of(patch: np.ndarray) -> np.ndarray:
    top = CENTER_Y - HALF - PATCH_TOP
    return patch[top:top + SIZE]


def timer_of(patch: np.ndarray) -> np.ndarray:
    return patch[:TIMER_H]


def game_showing() -> bool:
    """True when the pixels at the diamond position belong to the game window."""
    w, h = screen_size()
    hwnd = _user32.WindowFromPoint(wintypes.POINT(w // 2, int(round(CENTER_Y * h / REF_H))))
    if not hwnd:
        return False
    root = _user32.GetAncestor(hwnd, 2) or hwnd       # GA_ROOT
    buf = ctypes.create_unicode_buffer(64)
    _user32.GetWindowTextW(root, buf, 64)
    return buf.value.strip().upper() == GAME_TITLE


# ---- picture -> number ----------------------------------------------------

_yy, _xx = np.mgrid[0:SIZE, 0:SIZE]
_DIST = np.abs(_xx - HALF) + np.abs(_yy - HALF)       # diamond ("taxicab") distance from centre
_FILL_ZONE = _DIST <= DIAMOND_R - 9
_DIGIT_ZONE = _DIST <= DIAMOND_R - 3
_OUTSIDE_RING = (_DIST >= DIAMOND_R + 6) & (_DIST <= DIAMOND_R + 16)   # just outside the diamond's edge


@dataclass
class Reading:
    present: bool               # a result diamond is on screen
    number: int | None = None   # the number, when it could be read with confidence
    confidence: float = 0.0
    color: str | None = None    # green / red / black, from the diamond's fill
    note: str = ""


def _fill_color(bgr: np.ndarray) -> str | None:
    b, g, r = (float(v) for v in bgr)
    hi, lo = max(r, g, b), min(r, g, b)
    if g > 150 and g > 1.5 * r and g > 1.5 * b:      # measured in game: about (95, 204, 66)
        return "green"
    if r > 120 and r > 1.5 * g and r > 1.5 * b:
        return "red"
    if hi < 115 or (hi < 175 and hi - lo < 45):      # dark, or a neutral grey
        return "black"
    return None


def _allowed(color: str | None):
    if color == "green":
        return {0}
    if color == "red":
        return RED
    if color == "black":
        return BLACK
    return set(range(37))


def analyze(img: np.ndarray, model: G.DigitModel) -> Reading:
    """img: 200x200 BGR picture of the diamond square."""
    mn = img.min(axis=2)
    fill_level = float(np.median(mn[_FILL_ZONE]))
    thresh = float(np.clip((fill_level + 235.0) / 2.0, 135.0, 195.0))
    white = ((mn > thresh) & _DIGIT_ZONE).astype(np.uint8) * 255

    # The diamond is one flat colour apart from the digits.
    near_white = cv2.dilate(white, np.ones((5, 5), np.uint8)) > 0
    fill_px = img[_FILL_ZONE & ~near_white]
    if len(fill_px) < 1500:
        return Reading(False, note="no fill")
    median = np.median(fill_px, axis=0)
    uniform = float(np.mean(np.abs(fill_px.astype(np.int16) - median).max(axis=1) <= 42))
    color = _fill_color(median)
    if uniform < 0.74 or color is None:
        return Reading(False, note=f"not a diamond (uniform={uniform:.2f})")
    # ...and it has an edge: just outside it the scenery shows, not more of the
    # same colour. This keeps flat walls, felt and UI panels from passing.
    ring = img[_OUTSIDE_RING].astype(np.int16)
    edge = float(np.mean(np.abs(ring - median).max(axis=1) > 45))
    if color == "black":
        # A black diamond over a dark in-game panel (e.g. the exchange screen)
        # has little contrast, but its surroundings are still clearly lighter.
        lighter = ring.max(axis=1) - float(median.max())
        has_edge = edge >= 0.5 or (float(np.mean(lighter >= 10)) >= 0.6 and float(np.median(lighter)) >= 12)
    else:
        has_edge = edge >= 0.6
    if not has_edge:
        return Reading(False, note=f"no diamond edge (edge={edge:.2f})")

    comps = [c for c in G.connected_glyphs(white, 28, 52)
             if abs(c[1] + c[3] / 2 - HALF) <= 10]
    if not comps:
        # A flat dark patch without digits is just scenery; a green/red one is
        # the diamond before its number has faded in.
        return Reading(color != "black", color=color, note="no digits")
    if len(comps) > 2:
        return Reading(True, color=color, note=f"{len(comps)} glyphs")
    left = comps[0][0]
    right = comps[-1][0] + comps[-1][2]
    if abs((left + right) / 2 - HALF) > 13:
        return Reading(color != "black", color=color, note="digits off centre")
    if len(comps) == 2:
        (x1, _, w1, h1, _), (x2, _, _, h2, _) = comps
        if min(h1, h2) / max(h1, h2) < 0.8 or x2 - (x1 + w1) > 16:
            return Reading(True, color=color, note="digit pair does not line up")

    probs = [model.classify(c[4]) for c in comps]
    if any(p is None for p in probs):
        return Reading(True, color=color, note="glyph too small")
    scores = np.zeros(37)
    if len(probs) == 1:
        scores[:10] = probs[0]
    else:
        for n in range(10, 37):
            scores[n] = probs[0][n // 10] * probs[1][n % 10]
    best = int(scores.argmax())
    allowed = _allowed(color)
    if scores[best] >= 0.80 and best in allowed:
        return Reading(True, best, float(scores[best]), color)
    # Let the fill colour settle a doubtful digit (e.g. red 3 vs black 8).
    masked = np.array([scores[n] if n in allowed else 0.0 for n in range(37)])
    pick = int(masked.argmax())
    if masked[pick] >= 0.5:
        return Reading(True, pick, float(masked[pick]), color, note="settled by colour")
    return Reading(True, color=color, note=f"unsure (best {best} at {scores[best]:.2f})")


# ---- the player's chip tray (bottom of the betting view) ----------------------
# Five slots, each a chip picture followed by how many of that chip the player
# holds. Geometry at 1920x1080; the tray picture starts at (TRAY_LEFT, TRAY_TOP).
TRAY_LEFT, TRAY_TOP, TRAY_W, TRAY_H = 690, 915, 600, 70
TRAY_SLOT0, TRAY_PITCH = 12.0, 118.4          # left edge of the first slot, distance between slots
TRAY_COUNT_X = (52, 106)                      # where the count sits inside a slot
TRAY_COUNT_Y = (13, 55)
# Value of one chip in each slot. The first three labels (1K, 5K, 25K) are
# clearly legible in the game; the last two were read as 50K and 100K.
CHIP_VALUES = (1_000, 5_000, 25_000, 50_000, 100_000)


def read_tray(img: np.ndarray, model: G.DigitModel) -> tuple | None:
    """Chip counts of the five slots from a picture of the tray, or None if unreadable.

    A slot the player has no chips in is drawn faded and counts as 0; only
    bright digits are read.
    """
    counts = []
    for i in range(5):
        left = TRAY_SLOT0 + TRAY_PITCH * i
        x0, x1 = int(round(left + TRAY_COUNT_X[0])), int(round(left + TRAY_COUNT_X[1]))
        box = img[TRAY_COUNT_Y[0]:TRAY_COUNT_Y[1], x0:x1]
        mn = box.min(axis=2)
        if int((mn > 205).sum()) < 10:
            counts.append(0)
            continue
        big = cv2.resize(mn, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        white = (big > 185).astype(np.uint8) * 255
        comps = [c for c in G.connected_glyphs(white, 36, 84) if c[1] > 2 and c[1] + c[3] < white.shape[0] - 2]
        if not comps or len(comps) > 4:
            return None
        heights = [c[3] for c in comps]
        if min(heights) / max(heights) < 0.8:
            return None
        value = 0
        for comp in comps:
            probs = model.classify(comp[4])
            if probs is None or probs.max() < 0.7:
                return None
            value = value * 10 + int(probs.argmax())
        counts.append(value)
    return tuple(counts)


def chips_value(counts) -> int:
    return sum(c * v for c, v in zip(counts, CHIP_VALUES))


def timer_present(img: np.ndarray) -> bool:
    """True when the betting countdown ("16S") is showing in the timer strip.

    Its coming and going marks the rounds, which is how a spin whose result
    could not be read gets noticed instead of silently skewing the statistics.
    """
    white = (img.min(axis=2) > 190).astype(np.uint8) * 255
    comps = G.connected_glyphs(white, 38, 58)
    if not 2 <= len(comps) <= 4:
        return False
    tops = [c[1] for c in comps]
    bottoms = [c[1] + c[3] for c in comps]
    return max(tops) - min(tops) <= 8 and max(bottoms) - min(bottoms) <= 8


# ---- readings over time -> spin results -------------------------------------

@dataclass
class Event:
    kind: str                   # "result" | "correct" | "unreadable"
    number: int | None = None
    confidence: float = 0.0


class Watcher:
    """Turns a stream of readings into one event per spin."""

    STABLE = 0.45        # seconds a number must hold before it counts
    GONE = 0.8           # seconds without a diamond before the next spin can count
    UNREADABLE = 1.6     # seconds of a visible but unreadable diamond before giving up
    REFRACTORY = 12.0    # a new result cannot follow the previous one faster than this

    def __init__(self) -> None:
        self.shown = False            # a diamond was handled and is still on screen
        self.shown_number: int | None = None
        self._cand: int | None = None
        self._cand_since = 0.0
        self._cand_conf = 0.0
        self._absent_since: float | None = None
        self._unread_since: float | None = None
        self._last_event_at = -1e9

    def feed(self, r: Reading, now: float) -> Event | None:
        if not r.present:
            self._cand = None
            self._unread_since = None
            if self._absent_since is None:
                self._absent_since = now
            if self.shown and now - self._absent_since >= self.GONE:
                self.shown = False
                self.shown_number = None
            return None
        self._absent_since = None

        if r.number is None:
            self._cand = None
            if self.shown:
                return None
            if self._unread_since is None:
                self._unread_since = now
            if (now - self._unread_since >= self.UNREADABLE
                    and now - self._last_event_at >= self.REFRACTORY):
                self.shown, self.shown_number = True, None
                self._last_event_at = now
                return Event("unreadable")
            return None
        self._unread_since = None

        if r.number != self._cand:
            self._cand, self._cand_since, self._cand_conf = r.number, now, r.confidence
            return None
        self._cand_conf = max(self._cand_conf, r.confidence)
        if now - self._cand_since < self.STABLE:
            return None
        if self.shown:
            if self.shown_number == r.number:
                return None
            # Same diamond, different stable number: the first read was wrong.
            kind = "result" if self.shown_number is None else "correct"
            self.shown_number = r.number
            return Event(kind, r.number, self._cand_conf)
        if now - self._last_event_at < self.REFRACTORY:
            return None
        self.shown, self.shown_number = True, r.number
        self._last_event_at = now
        return Event("result", r.number, self._cand_conf)


def now() -> float:
    return time.monotonic()
