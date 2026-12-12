# AGENTS.md

> **Canonical source of project conventions.** This file is the single source of
> truth for how humans and AI agents should work in this repository. Other agent
> guidance files (e.g. `CLAUDE.md`) mirror this document — if they disagree,
> **AGENTS.md wins**. Update this file first, then propagate.

## Project Purpose

This repository is a team's entry for the **Mini Hackathon**. The deliverable is
a working prototype that solves the silly problem described in `PURPOSE.md`,
verified against the acceptance criteria in `SPEC.md`, documented in `README.md`,
and presented in ≤5 slides. You have hours, not weeks — scope accordingly.

## Hackathon Workflow

Work the six stages in order. Do not skip ahead to code before the spec exists.

1. **Purpose** — fill in `PURPOSE.md` (under 150 words). Done when your team can
   say who has the problem and why it is worth solving.
2. **Spec** — fill in `SPEC.md`: 3–5 acceptance criteria in Given/When/Then.
   Done when every criterion is testable by an automated test.
3. **Plan** — ask your agent for an implementation plan mapped to the criteria.
   Review it and challenge at least one suggestion before approving.
4. **Build** — one acceptance criterion at a time, test first, commit as you go.
5. **Review** — have the code reviewed, fix important issues, finish `README.md`.
6. **Pitch** — 2-minute pitch + 1-minute Q&A covering Problem, Solution, Demo,
   Impact, Team (see `docs/PRESENTATION.md`).

## Tech Stack

- **Language:** Python 3.10+
- **Desktop GUI & Vision:** Tkinter (standard library), `opencv-python`, `pyautogui`
- **Web layer:** Flask (WSGI-native; optional web companion via `--web`)
- **Testing:** `pytest` — every acceptance criterion needs a passing test
- **Dependencies:** pinned exact versions in `requirements.txt`

## Directory Layout

```
GestureKeys/
├── AGENTS.md              # Canonical conventions (this file)
├── CLAUDE.md              # Mirror of AGENTS.md
├── README.md              # Project README
├── PURPOSE.md             # Deliverable: problem, user, why (<150 words)
├── SPEC.md                # Deliverable: 3–5 Given/When/Then criteria
├── SUBMISSION-CHECKLIST.md
├── requirements.txt       # Pinned dependencies
├── check_setup.py         # Environment sanity check
├── app/                   # Your application
│   ├── __init__.py
│   ├── main.py            # CLI entry point (desktop default, --web for Flask)
│   ├── logic.py           # Pure functions & Config: all decisions, no I/O
│   ├── finger_mouse.py    # OpenCV fingertip tracker & mouse controller
│   ├── window.py          # Fullscreen Tkinter UI + embedded camera panel
│   └── eye_mouse.py       # Earlier eye-gaze prototype (kept for reference)
├── tests/                 # pytest suite — must cover every AC
└── docs/
    ├── WORKFLOW.md        # The six stages in detail
    ├── PROMPTING.md       # How to prompt your agent effectively
    └── PRESENTATION.md    # 5-slide pitch guide
```

Keep this layout in sync with the actual tree as the project grows.

## Coding Style

- Follow **PEP 8**. Prefer `black`/`ruff` if your team uses them.
- **Separate I/O from logic.** `main.py` handles requests and rendering;
  `logic.py` takes values and returns values — no Flask, no `request`, no
  file/network access inside it. This is what makes criteria testable.
- Type hints on public function signatures; docstrings on modules and public
  functions.
- Keep functions small and single-purpose; no hidden global state.
- Put tunables (thresholds, limits, windows) in one `Config` dataclass, not
  inline magic numbers.

## Dependency Management

- All runtime dependencies live in `requirements.txt`, **pinned to exact
  versions**. When you add one: pin it, verify it installs, and note why.
- Develop inside a virtual environment:

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate        # Windows: .venv\Scripts\activate
  pip install -r requirements.txt
  python check_setup.py
  ```

- Do **not** commit `.env` files, API keys, tokens, or personal data — ever.
  Use environment variables and document required vars in `README.md`.

## Testing

- Tests live in `tests/`, named `test_*.py`.
- **Every acceptance criterion in `SPEC.md` must map to at least one passing
  test.** Update the verification table in `SPEC.md` as you go — judges check it.
- Test pure logic directly; use Flask's `test_client` for routes (see
  `tests/test_app.py`). Never depend on a real server, browser, or external API
  in unit tests — mock those boundaries.
- Keep the suite green before every commit.

  ```bash
  python -m pytest          # full suite
  python -m pytest -k ac01  # focused run while building one criterion
  ```

## Running the App

```bash
python -m app.main              # Launch fullscreen desktop app
python -m app.main --web        # Flask companion on http://127.0.0.1:5000
python -m app.main --web --port 5001  # if 5000 is taken
```

The starter binds to `127.0.0.1` only — keep it that way unless you have a
reason and a plan for auth.

## Handling Secrets & Large Files

- Secrets go in `.env` (git-ignored). Provide `.env.example` with placeholder
  names if your app needs config.
- Model weights, datasets, generated media, and anything large go in git-ignored
  paths (`models/`, `data/`, `outputs/`). Reference them by configurable path,
  never commit them.

## Working Agreements for Agents

- Read `PURPOSE.md` and `SPEC.md` before writing code. If they are empty or
  contradictory, stop and help the team fill them in first.
- Implement **one acceptance criterion at a time**: write its failing test,
  implement, watch it pass, commit. Do not build ahead of the spec.
- Challenge, don't obey: when asked for a plan, propose the simplest thing that
  satisfies the criteria and flag scope you think is too big for the timebox.
- Review generated code before it is committed — you are responsible for
  explaining every line the team ships.
- Record uncertainty under **Open Questions** in `SPEC.md` instead of inventing
  requirements.
- Keep `README.md`, `SPEC.md`, and this file consistent when conventions change.
- Disclose AI-tool usage in `README.md` → AI Usage Disclosure before submitting.
