# CLAUDE.md

> **This file mirrors [`AGENTS.md`](AGENTS.md), which is the canonical source of
> project conventions.** If the two ever disagree, **AGENTS.md wins.** Update
> `AGENTS.md` first, then propagate changes here.

## Quick Orientation

This repo is a team's **Mini Hackathon** entry: a working prototype for the
problem in `PURPOSE.md`, verified against `SPEC.md`, documented in `README.md`,
pitched in ≤5 slides. The six-stage workflow (Purpose → Spec → Plan → Build →
Review → Pitch) is in [`docs/WORKFLOW.md`](docs/WORKFLOW.md).

Before making changes, read `PURPOSE.md`, `SPEC.md`, and `AGENTS.md`.

## Tech Stack

- **Python 3.10+**, **Tkinter**, **OpenCV**, **PyAutoGUI**, **Flask**, **pytest** — see `requirements.txt` (pinned).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python check_setup.py
```

## Build / Test / Run

```bash
python -m pytest              # full suite — every AC needs a passing test
python -m pytest -k ac01      # focused run per criterion
python -m app.main            # Launch fullscreen desktop app
python -m app.main --web      # Flask companion on http://127.0.0.1:5000
python -m app.main --web --port 5001
```

## Conventions (summary — see AGENTS.md for the full text)

- **Separate I/O from logic:** `app/main.py` owns requests/rendering;
  `app/logic.py` is pure functions with no Flask or I/O. Tunables live in a
  `Config` dataclass.
- **Spec-driven:** implement one Given/When/Then criterion at a time, test
  first, and keep the verification table in `SPEC.md` updated.
- **Dependencies:** pin exact versions; never commit `.env`, keys, model
  weights, or large files.
- **Agent rules:** read PURPOSE/SPEC first, challenge scope, review all
  generated code, disclose AI usage in the README before submitting.
