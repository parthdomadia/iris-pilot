# src/window_resolver.py
from typing import List

import win32con
import win32gui

# "" catches taskbar (Shell_TrayWnd) and untitled windows; class-name check would be more precise
_DESKTOP_TITLES = {"program manager", ""}


class WindowResolver:
    def __init__(self, excluded_titles: List[str]) -> None:
        self._excluded = [t.lower() for t in excluded_titles]

    def resolve(self, x: int, y: int) -> int:
        """Return top-level HWND at virtual screen coordinate (x, y), or 0 if excluded."""
        hwnd = win32gui.WindowFromPoint((x, y))
        if not hwnd:
            return 0

        # Walk up to top-level window
        hwnd = win32gui.GetAncestor(hwnd, win32con.GA_ROOT)
        if not hwnd:
            return 0

        title = win32gui.GetWindowText(hwnd).lower()

        if title in _DESKTOP_TITLES:
            return 0

        for excluded in self._excluded:
            if excluded in title:
                return 0

        return hwnd
