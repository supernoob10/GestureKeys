# Technology stack

## Language

Python 3.10+

## Core libraries

| Library | Version | Purpose |
|---------|---------|---------|
| flask | 3.1.3 | Optional web companion (`--web`) |
| pytest | 9.1.1 | Testing |
| opencv-python | 4.14.0.94 | Webcam capture & fingertip detection |
| pyautogui | 0.9.54 | OS mouse cursor control |

All pins live in `requirements.txt`. Add new dependencies there, pinned to
exact versions, and say why they were added.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python check_setup.py            # verifies env, deps, port 5000
```

## Architecture rule

`app/main.py` owns all I/O (Flask routes, request parsing, rendering).
`app/logic.py` is pure functions — values in, values out, no Flask, no
file/network access. Every tunable lives in the `Config` dataclass.

This split is what lets `tests/` cover every acceptance criterion without a
running server (`app.test_client` + direct `logic.py` calls).

## Secrets and large files

- `.env` is git-ignored; config comes from environment variables.
- Model weights, datasets, generated media → git-ignored paths
  (`models/`, `data/`, `outputs/`). Never commit them.
- The app binds to `127.0.0.1` by default. Do not expose `0.0.0.0` without a
  reason — there is no auth on a hackathon prototype.
