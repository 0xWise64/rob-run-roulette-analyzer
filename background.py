"""Reads the watched patch straight from the game's window.

Screen capture only sees what is on top. To keep reading while the game is
behind other windows (after Alt+Tab) or while the analyzer bar itself covers
the spot, a helper window parked outside the monitor hosts a live DWM
thumbnail of just that patch of the game window, and the helper's own picture
is taken with PrintWindow. Nothing extra is shown on screen and no other
window's content is ever touched.

The game window must exist and must not be minimized.
"""
from __future__ import annotations

import ctypes
import tkinter as tk
from ctypes import wintypes

import numpy as np

import reader as R

_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32
_dwm = ctypes.windll.dwmapi


class _THUMB_PROPS(ctypes.Structure):
    _fields_ = [("dwFlags", wintypes.DWORD), ("rcDestination", wintypes.RECT), ("rcSource", wintypes.RECT),
                ("opacity", ctypes.c_ubyte), ("fVisible", wintypes.BOOL), ("fSourceClientAreaOnly", wintypes.BOOL)]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsWindow.argtypes = [wintypes.HWND]
_user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
_user32.PrintWindow.restype = wintypes.BOOL
_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                             ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
_dwm.DwmRegisterThumbnail.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.POINTER(wintypes.HANDLE)]
_dwm.DwmRegisterThumbnail.restype = ctypes.c_long
_dwm.DwmUpdateThumbnailProperties.argtypes = [wintypes.HANDLE, ctypes.POINTER(_THUMB_PROPS)]
_dwm.DwmUpdateThumbnailProperties.restype = ctypes.c_long
_dwm.DwmUnregisterThumbnail.argtypes = [wintypes.HANDLE]
_dwm.DwmUnregisterThumbnail.restype = ctypes.c_long

W, H = R.SIZE, R.PATCH_H


def print_window(hwnd, width: int, height: int) -> np.ndarray | None:
    """Picture (BGR) of one of our own windows as the compositor draws it.

    Unlike a screen capture this never contains anything else that happens to
    be on screen, and it works for windows parked outside the monitor.
    """
    hdc = _user32.GetDC(hwnd)
    mem = _gdi32.CreateCompatibleDC(hdc)
    bmp = _gdi32.CreateCompatibleBitmap(hdc, width, height)
    old = _gdi32.SelectObject(mem, bmp)
    ok = _user32.PrintWindow(hwnd, mem, 2)             # PW_RENDERFULLCONTENT
    bmi = _BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
    bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = width, -height, 1, 32
    buf = ctypes.create_string_buffer(width * height * 4)
    _gdi32.GetDIBits(mem, bmp, 0, height, buf, ctypes.byref(bmi), 0)
    _gdi32.SelectObject(mem, old)
    _gdi32.DeleteObject(bmp)
    _gdi32.DeleteDC(mem)
    _user32.ReleaseDC(hwnd, hdc)
    if not ok:
        return None
    return np.frombuffer(buf, np.uint8).reshape(height, width, 4)[:, :, :3].copy()


class BackgroundView:
    """Off-screen helper showing two live pieces of the game window:

    the watched patch (countdown and result diamond) in its top-left corner,
    and the player's chip tray below it.
    """

    WIDTH = max(W, R.TRAY_W)
    HEIGHT = H + R.TRAY_H

    def __init__(self, parent: tk.Misc) -> None:
        self.top = tk.Toplevel(parent)
        self.top.overrideredirect(True)
        self.top.configure(bg="black")
        self._park()
        self.top.update_idletasks()
        self.top.update()
        self.hwnd = _user32.GetAncestor(self.top.winfo_id(), 2)      # GA_ROOT
        self.game = None
        self.thumbs: list = []
        self.ready = False          # read by the monitor thread
        self.state = "closed"       # closed | minimized | ok | error

    def _park(self) -> None:
        """Keep the helper outside every monitor."""
        x = _user32.GetSystemMetrics(76) + _user32.GetSystemMetrics(78) + 400   # right of the virtual screen
        self.top.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+0")

    def _drop(self) -> None:
        self.ready = False
        for thumb in self.thumbs:
            _dwm.DwmUnregisterThumbnail(thumb)
        self.thumbs = []
        self.game = None

    def ensure(self) -> None:
        """Call about once a second from the UI thread: follow the game window."""
        game = _user32.FindWindowW("UnityWndClass", R.GAME_TITLE)
        if not game:
            self._drop()
            self.state = "closed"
            return
        if game != self.game or len(self.thumbs) != 2:
            self._drop()
            for _ in range(2):
                thumb = wintypes.HANDLE()
                if _dwm.DwmRegisterThumbnail(self.hwnd, game, ctypes.byref(thumb)) != 0:
                    self._drop()
                    self.state = "error"
                    return
                self.thumbs.append(thumb)
            self.game = game
        rc = wintypes.RECT()
        _user32.GetClientRect(game, ctypes.byref(rc))
        if _user32.IsIconic(game) or rc.right <= 0 or rc.bottom <= 0:
            self.ready = False
            self.state = "minimized"
            return
        s = rc.bottom / R.REF_H
        cx = rc.right / 2.0
        ref_cx = 960.0                      # the tray geometry was measured on a 1920-wide frame

        def source(left, top, width, height):
            return wintypes.RECT(int(round(cx + (left - ref_cx) * s)), int(round(top * s)),
                                 int(round(cx + (left + width - ref_cx) * s)), int(round((top + height) * s)))

        pieces = ((self.thumbs[0], wintypes.RECT(0, 0, W, H),
                   source(ref_cx - R.HALF, R.PATCH_TOP, R.SIZE, R.PATCH_H)),
                  (self.thumbs[1], wintypes.RECT(0, H, R.TRAY_W, H + R.TRAY_H),
                   source(R.TRAY_LEFT, R.TRAY_TOP, R.TRAY_W, R.TRAY_H)))
        for thumb, dest, src in pieces:
            props = _THUMB_PROPS()
            props.dwFlags = 0x1 | 0x2 | 0x4 | 0x8 | 0x10   # dest, source, opacity, visible, client area only
            props.rcDestination, props.rcSource = dest, src
            props.opacity, props.fVisible, props.fSourceClientAreaOnly = 255, True, True
            if _dwm.DwmUpdateThumbnailProperties(thumb, ctypes.byref(props)) != 0:
                self._drop()                # the game window went away; register again next time
                self.state = "error"
                return
        self._park()
        self.ready = True
        self.state = "ok"

    def grab_both(self) -> tuple | None:
        """(watched patch, chip tray), both BGR at reference size; None when unreadable."""
        if not self.ready:
            return None
        img = print_window(self.hwnd, self.WIDTH, self.HEIGHT)
        if img is None:
            return None
        return img[:H, :W].copy(), img[H:H + R.TRAY_H, :R.TRAY_W].copy()

    def grab(self) -> np.ndarray | None:
        """The watched patch only."""
        both = self.grab_both()
        return None if both is None else both[0]

    def close(self) -> None:
        self._drop()
