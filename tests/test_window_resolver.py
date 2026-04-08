# tests/test_window_resolver.py
from unittest.mock import patch, MagicMock
from src.window_resolver import WindowResolver


def test_returns_zero_for_desktop(monkeypatch):
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=1), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=1), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Program Manager"):
        assert resolver.resolve(100, 100) == 0


def test_returns_zero_for_taskbar(monkeypatch):
    resolver = WindowResolver(excluded_titles=[])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=2), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=2), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value=""):
        assert resolver.resolve(100, 100) == 0


def test_returns_zero_for_null_hwnd():
    resolver = WindowResolver(excluded_titles=[])
    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=0):
        assert resolver.resolve(100, 100) == 0


def test_returns_hwnd_for_normal_window():
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=42), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=42), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Visual Studio Code"):
        assert resolver.resolve(500, 300) == 42


def test_excludes_title_match():
    resolver = WindowResolver(excluded_titles=["Task Manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=99), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=99), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="Windows Task Manager"):
        assert resolver.resolve(500, 300) == 0


def test_exclusion_is_case_insensitive():
    resolver = WindowResolver(excluded_titles=["task manager"])

    with patch("src.window_resolver.win32gui.WindowFromPoint", return_value=99), \
         patch("src.window_resolver.win32gui.GetAncestor", return_value=99), \
         patch("src.window_resolver.win32gui.GetWindowText", return_value="TASK MANAGER"):
        assert resolver.resolve(500, 300) == 0
