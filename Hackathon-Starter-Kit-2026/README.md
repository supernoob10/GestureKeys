# Hackathon Starter Pack

Everything a team needs to go from zero to submitted: planning templates,
agent conventions, a runnable app skeleton, and a test suite that already
passes. Fork it (or copy it) and start at [`PURPOSE.md`](PURPOSE.md).

> **Teams:** this README is the *pack guide*. Before you submit, replace it
> with your project's README using [`templates/PROJECT-README.md`](templates/PROJECT-README.md)
> — judges read the root `README.md` as your project documentation.

## What's inside

| Path | Purpose |
|---|---|
| [`PURPOSE.md`](PURPOSE.md) | **Deliverable.** The silly problem, intended user, why — under 150 words. |
| [`SPEC.md`](SPEC.md) | **Deliverable.** 3–5 testable acceptance criteria (Given/When/Then) + out-of-scope. |
| [`SUBMISSION-CHECKLIST.md`](SUBMISSION-CHECKLIST.md) | Everything required before the deadline. |
| [`templates/PROJECT-README.md`](templates/PROJECT-README.md) | Project README template — copy over `README.md` at submission. |
| [`app/`](app/) | Starter Flask app: `main.py` (I/O) + `logic.py` (pure, testable). Replace with your app. |
| [`tests/`](tests/) | pytest suite proving the skeleton works — extend it per acceptance criterion. |
| [`AGENTS.md`](AGENTS.md) / [`CLAUDE.md`](CLAUDE.md) | Conventions for whatever AI agent your team uses. |
| [`.kiro/`](.kiro/) | Kiro context: steering files auto-loaded + `hackathon-builder` skill. Works with `kiro-cli` from the repo root. |
| [`docs/WORKFLOW.md`](docs/WORKFLOW.md) | The six hackathon stages in detail. |
| [`docs/PROMPTING.md`](docs/PROMPTING.md) | How to prompt your agent so it builds what you specified. |
| [`docs/PRESENTATION.md`](docs/PRESENTATION.md) | The 5-slide pitch plan and demo tips. |
| [`check_setup.py`](check_setup.py) | Verifies Python, deps, port — run before you start. |

## Prerequisites

| Requirement | Description |
|---|---|
| **GitHub Account** | Required for your team's project repository. |
| **Git** | Version control and collaboration. |
| **Python 3.10+** | With `venv` support. |
| **AI Coding Agent** | Kiro, Claude, Codex, Cursor, Copilot, or similar — see [`.kiro/`](.kiro/) if you use Kiro. |
| **Device** | A laptop capable of running your dev tools during the hackathon. |

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python check_setup.py              # expect all ✓
python -m pytest                   # starter tests pass
python -m app.main                 # starter app → http://127.0.0.1:5000
```

## The workflow in one breath

**Purpose → Spec → Plan → Build → Review → Pitch.** Fill `PURPOSE.md` and
`SPEC.md` first, get your agent to plan against the spec, build one acceptance
criterion at a time with tests, then pitch in five slides. Details:
[`docs/WORKFLOW.md`](docs/WORKFLOW.md).

## Ground rules that keep you out of trouble

- **At least two automated tests must pass** — the skeleton already gives you
  eight; map every acceptance criterion to a test in `SPEC.md`.
- **No secrets in the repo.** `.env`, keys, and tokens are git-ignored — keep
  them that way.
- **Disclose AI usage** in the project README before submitting.
- **Commit early and often**, and push before the deadline — the repository
  must be accessible to judges.

## Judging at a glance (100 pts)

| Criteria | Points |
|---|---:|
| Understanding of the Problem | 20 |
| Impact and Usefulness | 20 |
| Technical Execution | 20 |
| Usability | 15 |
| Privacy and Responsibility | 15 |
| Originality and Presentation | 10 |

Full criteria and the submission form details are in the official kit README
and [`SUBMISSION-CHECKLIST.md`](SUBMISSION-CHECKLIST.md).

---

**Built and maintained by the Computer Science Society.**

*Code, Create, and Connect.*
