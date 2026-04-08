# src/focus_controller.py
import ctypes
import win32api
import win32con
import win32gui


def set_focus(hwnd: int) -> bool:
    """Give keyboard focus to hwnd without changing Z-order.

    Uses AttachThreadInput to bypass Windows focus-steal protection.
    Returns True on success.
    """
    if not hwnd:
        return False

    try:
        foreground_hwnd = win32gui.GetForegroundWindow()
        if foreground_hwnd == hwnd:
            return True  # already focused

        current_tid = win32api.GetCurrentThreadId()
        foreground_tid = win32api.GetWindowThreadProcessId(foreground_hwnd)[0]
        target_tid = win32api.GetWindowThreadProcessId(hwnd)[0]

        attached_fg = False
        attached_tgt = False

        try:
            if foreground_tid and foreground_tid != current_tid:
                ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, True)
                attached_fg = True

            if target_tid and target_tid != current_tid and target_tid != foreground_tid:
                ctypes.windll.user32.AttachThreadInput(current_tid, target_tid, True)
                attached_tgt = True

            ctypes.windll.user32.SetFocus(hwnd)
            return True

        finally:
            if attached_fg:
                ctypes.windll.user32.AttachThreadInput(current_tid, foreground_tid, False)
            if attached_tgt:
                ctypes.windll.user32.AttachThreadInput(current_tid, target_tid, False)

    except Exception:
        return False
