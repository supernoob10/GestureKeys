# GestureKeys: An Interactive Keyboard and Mouse Control System

A playful fullscreen desktop typing game where you steer the cursor with a single finger on your webcam, hold steady over any key to click, and watch all 26 letter keys shuffle positions after every single click.

## Project Overview

- **Project Name:** GestureKeys
- **Short Description:** A fullscreen Tkinter + OpenCV webcam typing challenge that maps your pointing fingertip directly from camera dimensions to screen coordinates, triggers clicks when you hold steady over a target, and scrambles the keyboard layout on every keystroke.
- **Problem:** Normal keyboards stay completely still and wait neatly for your fingers—far too predictable.
- **Intended User:** Friends daring each other, streamers, and casual players looking for a hilarious touch-free reflex challenge.
- **Team:** CMD Engine
- **How You Select:** Hold to select. Hold your fingertip steady over a key until the indicator fills. No pinch gesture is needed.

## Features

- **Camera-Dimension Finger Tracking (`app/finger_mouse.py`):** Uses YCrCb + HSV skin segmentation (with automatic face exclusion) to track your raised fingertip inside an active camera frame zone and map it directly to screen coordinates and the OS mouse cursor.
- **Hold-to-Click Indicator (`app/logic.py`, `app/window.py`):** Shows a live `TRACKING → HOLDING (n/12) → FINGER CLICK! → COOLDOWN` progress meter both in the app header and on the camera overlay.
- **Integrated Side Camera & Focus Map (`app/window.py`):** Displays the live webcam feed, fingertip camera coordinates, mapped screen target, mouse position, and a real-time **Screen Focus Map** beside the fullscreen keyboard.
- **Shuffling Chaos Keyboard & Word Challenges:** Every click or hold-click scrambles all 26 letter keys (`Shuffle Chaos ON` toggle) while tracking progress on challenge words (`CHAOS`, `FINGER`, `PYTHON`, `SCRAMBLE`, `HACKATHON`, `POINT`, `TRACK`).
- **Flask Web Companion (`app/main.py --web`):** Optional local web server (`http://127.0.0.1:5000`) providing a letter-scrambling companion API (`/api/chaos`, `/api/stats`).

## Technologies Used

- **Language:** Python 3.10+ (tested on Python 3.14.7)
- **Desktop GUI:** Tkinter (standard library)
- **Computer Vision & Input:** `opencv-python==4.14.0.94`, `pyautogui==0.9.54`
- **Web Companion:** `flask==3.1.3`
- **Testing:** `pytest==9.1.1`
- **AI Coding Agents:** OpenMausBot (Juniper) & OpenCode

## Setup Instructions

### Prerequisites

- Python 3.10 or newer with `venv` and Tkinter support
- A connected webcam (for finger control; mouse clicks also work without a camera)
- Git

### Installation

```bash
git clone <your-repository-url>
cd Hackathon-Starter-Kit-2026

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python check_setup.py
```

## Running the Project

### 1. Launch the Fullscreen Desktop App (Default)

```bash
python -m app.main
```

*(Equivalent: `python -m app.window`)*

### 2. Launch the Standalone Finger Tracker Window (Optional)

```bash
python -m app.finger_mouse --camera 0
```

### 3. Launch the Flask Web Companion (Optional)

```bash
python -m app.main --web
# Custom port:
python -m app.main --web --port 5001
```

Then open `http://127.0.0.1:5000` in your browser.

## Usage Instructions

1. Run `python -m app.main` to open the fullscreen **GestureKeys** app.
2. Click **Start Finger Control** to activate your webcam in the right-hand panel.
3. Raise a single finger inside the blue tracking rectangle on the camera feed to move the cursor across the screen.
4. Hold your finger steady over any letter, **SPACE**, or **BACKSPACE** key until the indicator bar fills (`HOLDING` → `FINGER CLICK!`).
5. Try to complete the target word shown above the keyboard while the keys shuffle after every click!
6. Press **F11** or **Esc** (or click **Exit Fullscreen (F11)**) to switch between fullscreen and windowed mode.

## Why It Was Made

- **Fun:** Makes computer use more fun and interactive.
- **Alternative:** Provides another way to control a computer besides a physical mouse and keyboard.
- **New ways:** Helps users control the cursor with hand movements. Hold to select, with no pinching required.

## Impact

- **Who benefits:** People who have difficulty using a traditional mouse or keyboard, and users who want to try hands-free or touch-free computer control.
- **How silly is acceptable?** The shuffling keyboard makes typing fun and unpredictable. Moving your hand and holding steady to select makes computer control more interactive.
- **With more time:** Improve hand-tracking accuracy and responsiveness, and add more hand gestures and customizable keyboard layouts.

## Testing

All pure game, mapping, and state-machine logic lives in `app/logic.py` (no I/O) and is verified alongside the Tkinter window, synthetic OpenCV finger detection, and Flask endpoints:

```bash
python -m pytest -v
```

**Test Results:** 15 passed / 15 executed (`AC-01` through `AC-05` plus helper and Flask endpoint tests).

## Project Structure

```
├── app/
│   ├── __init__.py
│   ├── logic.py          # Pure functions & Config dataclass (no I/O)
│   ├── finger_mouse.py   # OpenCV fingertip tracker & mouse controller
│   ├── window.py         # Fullscreen Tkinter UI + embedded camera panel
│   ├── eye_mouse.py      # Earlier eye-gaze prototype (kept for reference)
│   └── main.py           # CLI entry point (desktop default, --web for Flask)
├── tests/
│   └── test_app.py       # Automated pytest suite mapped to SPEC.md
├── PURPOSE.md            # Problem, intended user, and purpose (<150 words)
├── SPEC.md               # Given/When/Then acceptance criteria & test matrix
├── check_setup.py        # Environment & dependency verification script
└── requirements.txt      # Pinned exact package versions
```

## Team Members and Contributions

| Team Member | Role | Contribution |
|---|---|---|
| Jabez | Vibe Coder | Building the app with AI coding agents |
| Siah | Vibe Coder | Building the app with AI coding agents |
| Jaymar | Presenter | Presenting the project |
| Ranson | Presenter | Presenting the project |
| Angelo | Presentation Maker | Creating the slide deck |

## AI Usage Disclosure

OpenMausBot (Juniper) and OpenCode assisted with implementing pure tracking/scoring logic in `app/logic.py`, OpenCV fingertip detection in `app/finger_mouse.py`, the fullscreen Tkinter interface in `app/window.py`, `PURPOSE.md`, `SPEC.md`, `README.md`, and the `pytest` suite in `tests/test_app.py`. All generated code was verified by running `check_setup.py`, executing the automated `pytest` test suite, and testing the live fullscreen application.
