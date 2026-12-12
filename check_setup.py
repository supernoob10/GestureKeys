#!/usr/bin/env python3
"""Run this to verify your environment is ready for the hackathon.

    python check_setup.py

It checks the Python version, that dependencies import, and that port 5000 is
free for the optional Flask companion. Takes a few seconds.
"""

import socket
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PASS = "OK"
FAIL = "FAIL"
WARN = "WARN"
errors = []


def check(label, condition, fix=""):
    if condition:
        print(f"  [{PASS}] {label}")
    else:
        print(f"  [{FAIL}] {label}")
        if fix:
            print(f"         Fix: {fix}")
        errors.append(label)


def warn(label, message):
    print(f"  [{WARN}] {label}: {message}")


print("\nChecking your setup...\n")

# Python version
major, minor = sys.version_info[:2]
check(
    f"Python {major}.{minor} (need 3.10 or newer)",
    major == 3 and minor >= 10,
    "Install Python 3.12: https://www.python.org/downloads/\n"
    "         Then: python -m venv .venv && .venv\\Scripts\\activate",
)

# Virtualenv sanity
in_venv = sys.prefix != sys.base_prefix
check(
    "Running inside a virtualenv (.venv)",
    in_venv,
    "python -m venv .venv && .venv\\Scripts\\activate",
)

# Core imports
for package, module in [
    ("flask", "flask"),
    ("pytest", "pytest"),
    ("opencv-python", "cv2"),
    ("pyautogui", "pyautogui"),
]:
    try:
        __import__(module)
        check(f"{package} installed", True)
    except ImportError:
        check(
            f"{package} installed",
            False,
            "pip install -r requirements.txt",
        )

# Port 5000 free (Flask dev server default for this starter)
sock = socket.socket()
try:
    sock.bind(("127.0.0.1", 5000))
    check("Port 5000 free for the dev server", True)
except OSError:
    check(
        "Port 5000 free for the dev server",
        False,
        "Stop the other server, or run on another port: python -m app.main --web --port 5001",
    )
finally:
    sock.close()

# Secrets hygiene: warn (not fail) if a real .env exists with content
env_file = Path(".env")
if env_file.exists() and env_file.read_text().strip():
    warn(".env", "exists and is git-ignored — make sure it never gets committed")

print()
if errors:
    print(f"  {len(errors)} issue(s) to fix before you start.\n")
else:
    print("  All good! You're ready to build.\n")
    print("  Next steps:")
    print("    1. python -m pytest          # verify all acceptance tests pass")
    print("    2. python -m app.main        # launch Finger-Track Chaos Keyboard")
    print("    3. python -m app.main --web  # Flask companion on http://127.0.0.1:5000")
    print()

sys.exit(1 if errors else 0)
