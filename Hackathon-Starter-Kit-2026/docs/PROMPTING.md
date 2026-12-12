# How to prompt your AI coding agent

The pattern that produces buildable code instead of a blob you have to argue
with. Adapted for any agent — Devin, Claude, Codex, Cursor, Copilot, Kiro.

## The shape

```
1. Context   what exists, what you're running on
2. Goal      one sentence on the behaviour you want
3. Rules     the constraints you refuse to compromise on
4. Output    the files or functions you expect back
5. Done      how you will know it works
```

You can drop parts 4–5 and still get code. You will just get code you then have
to argue with.

## Constraints worth stating up front

These are the sentences that change the shape of the output:

- **Separate I/O from logic.** "Request handling and rendering go in `main.py`;
  all decisions go in `logic.py` as pure functions that take values and return
  values — no Flask imports, no file or network access inside it."
- **Test first.** "Write the failing test for this acceptance criterion before
  implementing it."
- **One criterion at a time.** "Implement only AC-02. Do not build ahead of the
  spec."
- **Pin dependencies.** "Add any new package to requirements.txt with an exact
  version."
- **No secrets.** "Read config from environment variables; never hardcode keys."
- **Tell me what you could not verify.** Keeps the agent honest about which
  parts actually ran.

## Say what you're running on

Put hardware/environment in your first message:

> Python 3.12 in a venv, Linux laptop. Flask + pytest already installed.
> Prefer the standard library where reasonable. Pin dependency versions and
> tell me if a package needs a specific Python version.

That prevents the two most common hackathon failures: a package with no wheel
for your interpreter, and a surprise multi-gigabyte download.

## Iterate on behaviour, not code

The useful follow-ups describe what you *see*, not what you guess is wrong:

- "The list doesn't update until I refresh the page."
- "It counts two votes when I only clicked once."
- "It works on my machine but the demo laptop has no camera."

Each symptom has a standard fix and the agent will reach for it if you describe
the symptom plainly. It also gives you a regression test to keep.

## Ask for tests you can run without the app running

> Write tests that use Flask's test_client and feed values directly into
> logic.py, so the suite runs in CI and on the demo machine without a browser.

This is what makes "at least two automated tests pass" a non-event instead of a
panic.

## Review prompts

Before committing agent output:

> Review this diff against SPEC.md. List any acceptance criterion it doesn't
> cover, any secret or personal data it introduces, and anything you can't
> explain. Do not rewrite it — just report.
