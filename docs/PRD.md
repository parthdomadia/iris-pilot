# iris-pilot — Product Requirements Document

**Version:** 1.0  
**Date:** 2026-04-07  
**Status:** Approved  

---

## 1. Overview

**iris-pilot** is a Windows desktop utility that automatically gives keyboard focus to whichever window the user is looking at, detected via a standard webcam and gaze estimation. It eliminates the need to click windows to activate them when working across multiple monitors.

### Problem Statement
Power users working across two monitors (one horizontal, one vertical) constantly click windows to switch focus. This interrupts flow, especially when reading content on one screen while typing on another. The act of clicking is a context switch tax.

### Goal
Zero-click window focus: look at a window for a brief moment, it becomes the active keyboard target — without raising or re-ordering windows.

---

## 2. Users

**Primary user:** Developer / knowledge worker with:
- Two monitors (one landscape, one portrait)
- A webcam (Razer or similar 1080p USB webcam)
- Windows 10/11
- Frequent multi-window workflows (IDE + browser + terminal + docs simultaneously)

---

## 3. Core Features

### 3.1 Gaze-Based Window Focus

| Property | Value |
|---|---|
| Detection method | MediaPipe Face Mesh — iris landmark relative position |
| Calibration | 9-point gaze calibration wizard (one-time, re-runnable) |
| Mapping | OpenCV homography (RANSAC) from iris positions → virtual screen XY |
| Multi-monitor | Supported via Windows virtual screen coordinate space |
| Focus action | Keyboard focus only — no Z-order change, no window raise |
| Win32 mechanism | `AttachThreadInput` + `SetFocus` |

**Behavior:**
1. System runs in the background, processing webcam frames at ~30fps.
2. For each frame, gaze is estimated and mapped to a screen coordinate.
3. `WindowFromPoint` resolves which top-level window is at that coordinate.
4. A dwell timer tracks continuous gaze on the same window.
5. When dwell threshold is reached, keyboard focus is silently transferred.

### 3.2 Dwell Timer

| Property | Value |
|---|---|
| Default dwell time | 400ms |
| Configurable | Yes (`config.toml`) |
| Jitter dead-zone | 50px — sub-pixel gaze noise does not reset the timer |
| Excluded targets | Taskbar, desktop, iris-pilot tray window |

The dwell timer resets only when gaze moves to a **different window**, not when gaze jitters within the same window region.

### 3.3 OK Sign Toggle

The user can pause and resume iris-pilot by holding the **OK hand sign** (scuba diving OK — thumb and index finger forming a circle, three remaining fingers extended) in view of the webcam.

| Property | Value |
|---|---|
| Detection method | MediaPipe Hands (21 landmarks) |
| OK sign criteria | Thumb tip (4) to index tip (8) distance < 40px normalized; middle/ring/pinky tips above their MCP joints |
| Hold duration | 1 second continuous |
| Toggle effect | Pause → Resume or Resume → Pause |
| Visual feedback | System tray icon changes: green (active) ↔ grey (paused) |

When paused:
- Webcam still runs (gesture detection stays active to allow resume)
- No focus events are fired
- CPU usage drops (gaze estimation suspended)

### 3.4 Calibration Wizard

| Property | Value |
|---|---|
| Trigger | Tray menu → "Calibrate" or first-launch auto-prompt |
| Points | 9 (3×3 grid spanning full virtual desktop including both monitors) |
| Per-point dwell | 1.5 seconds |
| Algorithm | `cv2.findHomography` with RANSAC |
| Output | `calibration.json` in app data directory |
| Re-calibration | Any time from tray menu |

The wizard displays a full-screen dark overlay with a white dot that moves through each calibration point in sequence. Audio cue (beep) confirms each recorded point.

### 3.5 System Tray

| Control | Action |
|---|---|
| Left click | Toggle pause/resume |
| Right click | Menu: Calibrate / Settings / About / Quit |
| Icon | Green eye = active, grey eye = paused |
| Tooltip | "iris-pilot — active" or "iris-pilot — paused" |

### 3.6 Configuration

File: `config.toml` (hot-reloaded on save — no restart required)

```toml
[gaze]
dwell_ms = 400          # Time gaze must stay on a window before focus fires
dead_zone_px = 50       # Gaze jitter radius that does not reset the dwell timer
webcam_index = 0        # OpenCV camera index

[gesture]
ok_hold_ms = 1000       # How long OK sign must be held to toggle
thumb_index_threshold = 40  # Normalized distance for thumb-index proximity

[app]
start_paused = false    # Start in paused state
calibration_file = "calibration.json"

[excluded_windows]
# Window titles to never auto-focus (partial match, case-insensitive)
titles = ["Task Manager", "iris-pilot"]
```

---

## 4. Architecture

```
Webcam (OpenCV, 30fps)
    │
    ├──► Face Mesh (MediaPipe)  ──► Gaze Estimator  ──► Screen XY (virtual coords)
    │                                                          │
    └──► Hands (MediaPipe)      ──► Gesture Detector ──► Toggle State
                                                               │
                                              ┌────────────────┘
                                              ▼
                                    Window Resolver
                                    (Win32: WindowFromPoint → GetAncestor)
                                              │
                                       Dwell Timer
                                       (400ms, 50px dead-zone)
                                              │
                                    Focus Controller
                                    (Win32: AttachThreadInput + SetFocus)
                                              │
                                      System Tray UI
                                      (pystray + Pillow)
```

### Module Breakdown

| Module | Responsibility |
|---|---|
| `main.py` | Entry point, wires all components, starts frame loop |
| `src/capture.py` | OpenCV webcam frame acquisition |
| `src/gaze.py` | MediaPipe Face Mesh → iris landmarks → screen XY via homography |
| `src/gesture.py` | MediaPipe Hands → OK sign detection + hold timer |
| `src/calibration.py` | 9-point calibration wizard, writes `calibration.json` |
| `src/window_resolver.py` | Win32 `WindowFromPoint` → top-level HWND, exclusion filter |
| `src/dwell_timer.py` | Dwell tracking, dead-zone logic, focus event emission |
| `src/focus_controller.py` | Win32 `AttachThreadInput` + `SetFocus` |
| `src/tray.py` | `pystray` tray icon, menu, icon state |

---

## 5. Tech Stack

| Component | Library | Version |
|---|---|---|
| Gaze + gesture CV | `mediapipe` | ≥ 0.10 |
| Webcam capture | `opencv-python` | ≥ 4.9 |
| Win32 window control | `pywin32` | ≥ 306 |
| System tray | `pystray` + `Pillow` | latest |
| Homography math | `numpy` | ≥ 1.26 |
| Config | `tomllib` (stdlib Python 3.11+) | built-in |
| Packaging | `PyInstaller` | ≥ 6.x |

---

## 6. Non-Functional Requirements

| Requirement | Target |
|---|---|
| CPU usage (active) | < 15% on a modern CPU (MediaPipe is optimized) |
| Gaze-to-focus latency | < 500ms end-to-end (400ms dwell + ~80ms inference) |
| Webcam resolution | Works at 720p minimum; 1080p preferred |
| Privacy | All processing is local — no data leaves the machine, no cloud calls |
| Startup | Launches to tray in < 3 seconds |
| Crash safety | Uncaught exceptions log to `iris-pilot.log` and restart the frame loop |

---

## 7. Out of Scope (v1.0)

- macOS / Linux support
- Eye tracking hardware (Tobii, Gazepoint) — webcam only
- Per-application dwell time overrides
- Gaze scroll (scrolling content by looking near edges)
- Multiple webcam support
- GPU inference acceleration

---

## 8. Feasibility Summary

| Risk | Severity | Mitigation |
|---|---|---|
| Webcam gaze accuracy (~1-3 inch error) | Medium | 400ms dwell + 50px dead-zone absorbs noise; calibration improves accuracy |
| Win32 focus-steal protection | Low | `AttachThreadInput` trick is well-documented and reliable |
| MediaPipe CPU load | Low | Face Mesh + Hands combined run at ~30fps on modern CPUs |
| Head movement throwing off calibration | Medium | Calibration re-run any time; future: head-pose compensation |
| Vertical monitor coordinate mapping | Low | Windows virtual screen handles portrait monitors natively |

**Verdict: Fully feasible as a personal productivity tool.** Gaze accuracy won't be surgical (it's a webcam, not a Tobii), but it's precise enough to distinguish between windows that aren't extremely narrow.

---

## 9. Success Criteria

- User can work across 2 monitors without clicking to focus windows
- Focus switches correctly ≥ 90% of the time in normal use
- OK sign toggle works reliably within 1.5 seconds of forming the gesture
- Calibration takes < 2 minutes and doesn't need to be repeated more than once per session
- App uses < 15% CPU and is invisible when working correctly
