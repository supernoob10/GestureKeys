# The 5-Slide Pitch

Maximum **five slides**, **2-minute pitch**, **1-minute Q&A**. Judges score
Originality and Presentation on clarity and confidence — a rehearsed simple
pitch beats an ambitious messy one.

## Slide plan

| # | Slide | Content | Time |
|---|-------|---------|------|
| 1 | **Problem** | The silly problem, who has it, why it matters. One image or screenshot of the pain. | ~20s |
| 2 | **Solution** | What you built and how it works, in one sentence plus a diagram or screenshot. | ~30s |
| 3 | **Demo** | The live demo or a 15-second clip. Show the acceptance criteria passing, not just the happy path. | ~40s |
| 4 | **Impact** | Who benefits, how silly is acceptable, what you'd add with more time. | ~20s |
| 5 | **Team** | Names, roles, one line each on what they contributed. | ~10s |

That leaves ~20 seconds of breathing room. Rehearse with a timer — going over
5:00 loses presentation points fast.

## Demo tips

- **Rehearse the exact click-path.** Judges' laptops have different
  resolutions, fonts, and Wi-Fi. Prefer localhost over hosted deploys.
- **Have a fallback.** A screen recording of the demo covers webcam failures,
  dead Wi-Fi, and "it worked yesterday" moments.
- **Show the tests.** `python -m pytest` output on screen is cheap credibility
  for the Technical Execution criterion.
- **Bind to 127.0.0.1, not 0.0.0.0.** No auth on a hackathon prototype means
  anyone on the network can poke at it.

## Q&A prep

Expect questions on:

- "Why did you choose this stack?" — have a one-line answer per major choice.
- "Walk me through how the agent wrote this." — you must explain the code;
  that's a judging criterion.
- "What would you build next?" — the out-of-scope list in `SPEC.md` is your
  answer, written in advance.
- "What did the AI get wrong?" — have a real example ready; it demonstrates
  review, which is scored.

## AI disclosure

The rules require listing the main tools used, including AI tools. Put it in
the README's AI Usage Disclosure *and* mention it if asked — hiding it is worse
than disclosing it.
