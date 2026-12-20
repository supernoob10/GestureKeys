# Finger-Track Chaos Keyboard Challenge (Vercel Web Edition)

This directory is a self-contained, Vercel-ready Flask + browser-webcam version of **Finger-Track Chaos Keyboard Challenge**.

It keeps the serverless bundle lightweight (`flask==3.1.3` only — no `opencv-python`, `pyautogui`, or `tkinter`) by running webcam fingertip tracking directly in the browser via `getUserMedia` + HTML5 Canvas.

## Deploy to Vercel

### Option 1: Vercel Dashboard (Git Integration)

1. Push this repository to GitHub.
2. In Vercel, click **Add New → Project** and import your repository.
3. Set **Root Directory** to `vercel`.
4. Keep Framework Preset as **Other** (or **Flask** if detected) and click **Deploy**.

### Option 2: Vercel CLI

```bash
cd vercel
npx vercel --prod
```

## Run Locally

```bash
cd vercel
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python web_app.py
```

Open `http://127.0.0.1:5000` in your browser.

> **Note:** Browser webcam access (`getUserMedia`) works on `http://127.0.0.1` / `localhost` locally and automatically over `https://` when deployed to Vercel. You can also play anytime using mouse clicks, touch, or your physical keyboard.

## Custom Challenge Words

Edit `vercel/words.txt` (one word per line, or comma/space/semicolon separated) — it is loaded automatically at startup. On a deployed instance you can instead point `WORDS_FILE` at another readable path:

```bash
WORDS_FILE=/path/to/my_words.txt python web_app.py
```

The active list is also exposed at `GET /api/words`, and each round picks a random word from it.

## Files

- `api/index.py` — Vercel Python serverless entrypoint exporting `app`
- `web_app.py` — Flask app factory (`create_app`) and local dev server
- `logic.py` — Pure Python challenge, shuffling, word parsing, and mapping logic
- `words.txt` — Editable challenge word list (auto-loaded; `WORDS_FILE` overrides)
- `templates/index.html` — Web UI template
- `static/styles.css` — Dark-mode styling matching the desktop app
- `static/app.js` — Client-side webcam finger tracker (YCrCb+HSV skin or bright pointer), dwell-click detector, virtual finger cursor, shuffling keyboard, and radar focus map
- `requirements.txt` — Pinned web-only dependency (`flask==3.1.3`)
- `vercel.json` — Routes all requests to `/api/index`
