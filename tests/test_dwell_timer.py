import time
import pytest
from src.dwell_timer import DwellTimer


def test_no_fire_before_dwell():
    fired = []
    t = DwellTimer(dwell_ms=200, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.05)
    t.update(hwnd=1, x=100, y=100)
    assert fired == []


def test_fires_after_dwell():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    assert fired == [1]


def test_fires_only_once_per_window():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=1, x=100, y=100)
    assert fired == [1]


def test_resets_on_window_change():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.15)
    t.update(hwnd=2, x=200, y=200)  # window changed — reset
    time.sleep(0.05)
    t.update(hwnd=2, x=200, y=200)
    assert fired == []  # not enough dwell on window 2 yet


def test_small_movement_does_not_reset():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.06)
    t.update(hwnd=1, x=110, y=105)  # 14px move — within dead zone
    time.sleep(0.06)
    t.update(hwnd=1, x=110, y=105)
    assert fired == [1]


def test_large_movement_resets_dwell():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=1, x=100, y=100)
    time.sleep(0.06)
    t.update(hwnd=1, x=200, y=100)  # 100px move — outside dead zone
    time.sleep(0.06)
    t.update(hwnd=1, x=200, y=100)
    assert fired == []  # timer was reset, not enough dwell


def test_hwnd_zero_never_fires():
    fired = []
    t = DwellTimer(dwell_ms=100, dead_zone_px=50, on_focus=fired.append)
    t.update(hwnd=0, x=0, y=0)
    time.sleep(0.15)
    t.update(hwnd=0, x=0, y=0)
    assert fired == []
