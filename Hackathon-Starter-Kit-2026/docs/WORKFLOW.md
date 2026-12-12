# The Hackathon Workflow

Six stages, in order. Each stage has an exit condition — do not move on until it
is met. The whole arc is designed so your AI agent builds what you specified,
not what it guesses you wanted.

## 1. Purpose (15 min)

Fill in [`PURPOSE.md`](../PURPOSE.md). The bar is low on ambition and high on
clarity:

- Name a silly or everyday problem.
- Name who has it.
- Say why *your team* wants to solve it.

**Done when:** every member can repeat the purpose statement in one breath.

## 2. Spec (20 min)

Fill in [`SPEC.md`](../SPEC.md) with **3–5 acceptance criteria** in
Given/When/Then format, plus an out-of-scope list.

A good criterion is falsifiable: "Given a user on the landing page, when they
submit an empty form, then they see a validation error" — not "the form works
well".

**Done when:** for every criterion you can name the test that would prove it.

## 3. Plan (15 min)

Ask your agent for an implementation plan **mapped to the criteria**:

> Read PURPOSE.md and SPEC.md. Propose an implementation plan with one task per
> acceptance criterion, ordered so each task ends with a passing test. Flag
> anything in the spec you think is too big for the timebox.

Review it. Challenge at least one suggestion — the point of the exercise is
practicing review, not rubber-stamping.

**Done when:** the plan covers every AC and the team agrees on the cut line.

## 4. Build (the bulk of the time)

One criterion at a time:

1. Ask the agent to write the failing test for the criterion.
2. Ask it to implement the smallest change that passes.
3. Run `python -m pytest` — green before committing.
4. Commit with a message naming the criterion (`AC-02: reject empty input`).

When the agent produces something that flickers, drifts, or "works but feels
wrong", describe the **symptom**, not the code — see
[`PROMPTING.md`](PROMPTING.md).

**Done when:** every AC in `SPEC.md` is implemented and its test passes.

## 5. Review (30 min)

- Re-read every diff the agent wrote. You must be able to explain it.
- Check `SPEC.md`'s verification table — every row should be Yes.
- Run `python check_setup.py` fresh, then the full test suite.
- Scan `git log` and the repo for secrets before pushing.
- Finish the project `README.md` (template:
  [`templates/PROJECT-README.md`](../templates/PROJECT-README.md)) and fill in
  the AI Usage Disclosure.

**Done when:** checklist section A is fully ticked.

## 6. Pitch (last hour)

Five slides max, covering Problem → Solution → Demo → Impact → Team. Practice
the 2-minute pitch and prepare for 1 minute of Q&A. Every member should speak.
See [`PRESENTATION.md`](PRESENTATION.md).

**Done when:** you have rehearsed once out loud and the slides link works.
