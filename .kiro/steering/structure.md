# Project structure

```
GestureKeys/
├── .kiro/steering/         This folder: Kiro reads these automatically
├── .kiro/skills/           Agent skills (e.g. hackathon-builder)
├── README.md               Project README
├── AGENTS.md               Canonical coding conventions
├── CLAUDE.md               Mirror of AGENTS.md
├── PURPOSE.md              Deliverable: problem, user, why (<150 words)
├── SPEC.md                 Deliverable: acceptance criteria + verification table
├── SUBMISSION-CHECKLIST.md Deliverables checklist
├── requirements.txt        ALL pinned dependencies
├── check_setup.py          Environment sanity check
├── app/                    THE APPLICATION
│   ├── __init__.py
│   ├── main.py             CLI entry point (desktop default, --web for Flask)
│   ├── logic.py            Pure functions & Config: all decisions, no I/O
│   ├── finger_mouse.py     OpenCV fingertip tracker & mouse controller
│   ├── window.py           Fullscreen Tkinter UI + embedded camera panel
│   └── eye_mouse.py        Earlier eye-gaze prototype (kept for reference)
├── tests/                  pytest suite — one test path per acceptance criterion
│   └── test_app.py
├── templates/
│   └── PROJECT-README.md   Project README template (copy over README.md)
└── docs/
    ├── WORKFLOW.md         The six hackathon stages
    ├── PROMPTING.md        How to prompt the agent effectively
    └── PRESENTATION.md     5-slide pitch guide
```

## Where to work

- Building the app: `app/` and `tests/` — keep the logic/I/O split.
- Filling deliverables: `PURPOSE.md`, `SPEC.md`, project `README.md`.
- Updating conventions: `AGENTS.md` first, then propagate to `CLAUDE.md` and
  the steering files here.

## Naming conventions

- Python: PEP 8, type hints on public signatures, docstrings on modules/classes.
- Tests: `test_*.py` in `tests/`, named so the acceptance criterion is obvious
  (e.g. `test_ac02_rejects_empty_input`).
- Criteria IDs (`AC-01` …) appear in test names, commit messages, and the
  `SPEC.md` verification table.
