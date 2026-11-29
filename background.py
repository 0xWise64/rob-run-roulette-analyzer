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
    def __init__(self, parent: tk.Misc) -> None:
        self.top = tk.Toplevel(parent)
        self.top.overrideredirect(True)
        self.top.configure(bg="black")
        self._park()
        self.top.update_idletasks()
        self.top.update()
        self.hwnd = _user32.GetAncestor(self.top.winfo_id(), 2)      # GA_ROOT
        self.game = None
        self.thumb = None
        self.ready = False          # read by the monitor thread
        self.state = "closed"       # closed | minimized | ok | error

    def _park(self) -> None:
        """Keep the helper outside every monitor."""
        x = _user32.GetSystemMetrics(76) + _user32.GetSystemMetrics(78) + 400   # right of the virtual screen
        self.top.geometry(f"{W}x{H}+{x}+0")

    def _drop(self) -> None:
        self.ready = False
        if self.thumb is not None:
            _dwm.DwmUnregisterThumbnail(self.thumb)
        self.thumb = None
        self.game = None

    def ensure(self) -> None:
        """Call about once a second from the UI thread: follow the game window."""
        game = _user32.FindWindowW("UnityWndClass", R.GAME_TITLE)
        if not game:
            self._drop()
            self.state = "closed"
            return
        if game != self.game or self.thumb is None:
            self._drop()
            thumb = wintypes.HANDLE()
            if _dwm.DwmRegisterThumbnail(self.hwnd, game, ctypes.byref(thumb)) != 0:
                self.state = "error"
                return
            self.game, self.thumb = game, thumb
        rc = wintypes.RECT()
        _user32.GetClientRect(game, ctypes.byref(rc))
        if _user32.IsIconic(game) or rc.right <= 0 or rc.bottom <= 0:
            self.ready = False
            self.state = "minimized"
            return
        s = rc.bottom / R.REF_H
        cx = rc.right / 2.0
        props = _THUMB_PROPS()
        props.dwFlags = 0x1 | 0x2 | 0x4 | 0x8 | 0x10   # dest, source, opacity, visible, client area only
        props.rcDestination = wintypes.RECT(0, 0, W, H)
        props.rcSource = wintypes.RECT(int(round(cx - R.HALF * s)), int(round(R.PATCH_TOP * s)),
                                       int(round(cx + R.HALF * s)), int(round((R.PATCH_TOP + R.PATCH_H) * s)))
        props.opacity, props.fVisible, props.fSourceClientAreaOnly = 255, True, True
        if _dwm.DwmUpdateThumbnailProperties(self.thumb, ctypes.byref(props)) != 0:
            self._drop()                # the game window went away; register again next time
            self.state = "error"
            return
        self._park()
        self.ready = True
        self.state = "ok"

    def grab(self) -> np.ndarray | None:
        """The watched patch (BGR, reference size), or None when it cannot be read."""
        if not self.ready:
            return None
        return print_window(self.hwnd, W, H)

    def close(self) -> None:
        self._drop()
