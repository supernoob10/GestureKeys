
# Finger-Track Chaos Keyboard Challenge

A playful fullscreen desktop typing game where you steer the cursor with a single finger on your webcam, hold steady over any key to click, and watch all 26 letter keys shuffle positions after every single click.

## Project Overview

- **Project Name:** Finger-Track Chaos Keyboard Challenge
- **Short Description:** A fullscreen Tkinter + OpenCV webcam typing challenge that maps your pointing fingertip directly from camera dimensions to screen coordinates, triggers clicks when you hold steady over a target, and scrambles the keyboard layout on every keystroke.
- **Problem:** Normal keyboards stay completely still and wait neatly for your fingers—far too predictable.
- **Intended User:** Friends daring each other, streamers, and casual players looking for a hilarious touch-free reflex challenge.

## Features

- **Camera-Dimension Finger Tracking (`app/finger_mouse.py`):** Uses YCrCb + HSV skin segmentation (with automatic face exclusion) to track your raised fingertip inside an active camera frame zone and map it directly to screen coordinates and the OS mouse cursor.
- **Auto-Brightness Calibration (`app/logic.py`, `app/finger_mouse.py`):** Before segmentation, each frame is normalized to a target mean luma (`brightness_target`, default 115) via clamped gamma — plus CLAHE on LAB lightness and median denoise on dark/bright frames — using a temporally smoothed luma estimate, so tracking stays solid in both dark and bright rooms. The live `DARK/NORMAL/BRIGHT luma … gamma …` readout is shown on the camera overlay; set `Config(auto_brightness=False)` to restore fixed-threshold detection.
- **Hold-to-Click Indicator (`app/logic.py`, `app/window.py`):** Shows a live `TRACKING → HOLDING (n/12) → FINGER CLICK! → COOLDOWN` progress meter both in the app header and on the camera overlay.
- **Integrated Side Camera & Focus Map (`app/window.py`):** Displays the live webcam feed, fingertip camera coordinates, mapped screen target, mouse position, and a real-time **Screen Focus Map** beside the fullscreen keyboard.
- **Shuffling Chaos Keyboard & Word Challenges:** Every click or hold-click scrambles all 26 letter keys (`Shuffle Chaos ON` toggle) while tracking progress on challenge words (`CHAOS`, `FINGER`, `PYTHON`, `SCRAMBLE`, `HACKATHON`, `POINT`, `TRACK`), picking a random word each round.
- **Custom Word Lists (`words.txt`, `app/words.py`):** Edit the bundled `words.txt` (one word per line, or comma/space separated) to play your own words. The desktop app auto-loads it from the working directory, accepts `--words FILE`, and has an in-app **Load Words** button; the web edition reads `vercel/words.txt` or the `WORDS_FILE` environment variable.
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
git clone https://github.com/supernoob10/GestureKeys.git
cd GestureKeys

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python check_setup.py
```

## Running the Project

### 1. Launch the Fullscreen Desktop App (Default)

```bash
python -m app.main
```

The app auto-loads `words.txt` from the current directory when present. To use a different list:

```bash
python -m app.main --words my_words.txt
```

You can also edit `words.txt` and click **Load Words** inside the running app to switch lists without restarting.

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

## Custom Challenge Words

You are not limited to the seven default words — play your own list:

1. Edit `words.txt` in the project root. Put one word per line, or separate words with commas, spaces, or semicolons. Words are upper-cased and cleaned automatically.

   ```text
   PANCAKE
   ROBOT, LASER; PIXEL
   ```

2. Launch the desktop app with `python -m app.main` — `words.txt` in the working directory is auto-loaded.
3. To use a different file, run `python -m app.main --words my_words.txt`, or click **Load Words** inside the running app to pick a file at any time.

For the web edition, edit `vercel/words.txt` (auto-loaded) or set `WORDS_FILE=/path/to/words.txt`; the active list is exposed at `GET /api/words`. Each round picks a random word from the list, avoiding an immediate repeat.

## Usage Instructions

1. Run `python -m app.main` to open the fullscreen **Finger-Track Chaos Keyboard Challenge**.
2. Click **Start Finger Control** to activate your webcam in the right-hand panel.
3. Raise a single finger inside the blue tracking rectangle on the camera feed to move the cursor across the screen.
4. Hold your finger steady over any letter, **SPACE**, or **BACKSPACE** key until the indicator bar fills (`HOLDING` → `FINGER CLICK!`).
5. Try to complete the target word shown above the keyboard while the keys shuffle after every click!
6. Press **F11** or **Esc** (or click **Exit Fullscreen (F11)**) to switch between fullscreen and windowed mode.

## Testing

All pure game, mapping, and state-machine logic lives in `app/logic.py` (no I/O) and is verified alongside the Tkinter window, synthetic OpenCV finger detection, and Flask endpoints:

```bash
python -m pytest -v
```

**Test Results:** 36 passed / 36 executed (`AC-01` through `AC-07` plus helper, Flask endpoint, and Vercel tests).

## Project Structure

```
├── app/
│   ├── __init__.py
│   ├── logic.py          # Pure functions & Config dataclass (no I/O)
│   ├── words.py          # Text-file challenge-word loader (I/O layer)
│   ├── finger_mouse.py   # OpenCV fingertip tracker & mouse controller
│   ├── window.py         # Fullscreen Tkinter UI + embedded camera panel
│   └── main.py           # CLI entry point (desktop default, --web for Flask)
├── tests/
│   └── test_app.py       # Automated pytest suite mapped to SPEC.md
├── AGENTS.md             # Canonical project conventions
├── CLAUDE.md             # Mirror of AGENTS.md
├── PURPOSE.md            # Problem, intended user, and purpose (<150 words)
├── SPEC.md               # Given/When/Then acceptance criteria & test matrix
├── words.txt             # Editable challenge word list (one word per line)
├── check_setup.py        # Environment & dependency verification script
└── requirements.txt      # Pinned exact package versions
```

## Team Members and Contributions

to be added.

## AI Usage Disclosure

OpenMausBot (Juniper) and OpenCode assisted with implementing pure tracking/scoring logic in `app/logic.py`, OpenCV fingertip detection in `app/finger_mouse.py`, the fullscreen Tkinter interface in `app/window.py`, `PURPOSE.md`, `SPEC.md`, `README.md`, and the `pytest` suite in `tests/test_app.py`. All generated code was verified by running `check_setup.py`, executing the automated `pytest` test suite, and testing the live fullscreen application.
