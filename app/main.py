"""Flask entry point — all I/O lives here, none of the decisions.

Run from the repository root:

    python -m app.main            # http://127.0.0.1:5000
    python -m app.main --port 5001
"""

from __future__ import annotations

import argparse
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request

from .logic import Config, process_key_input, summarize_chaos

PAGE = """<!doctype html>
<html><head><title>Chaos Keyboard Typer</title>
<style>body{font-family:system-ui;max-width:36rem;margin:3rem auto;padding:0 1rem}
textarea{width:100%;height:10rem;font-family:monospace;font-size:1rem;padding:.5rem}</style>
</head><body>
<h1>Chaos Keyboard Typer</h1>
<p>Web companion. For the desktop window interface, run <code>python -m app.window</code>.</p>
<textarea id="box" placeholder="Type here..."></textarea>
<p id="stats"></p>
<script>
const box = document.getElementById('box');
box.addEventListener('keydown', async (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1) return;
  if (!/[a-zA-Z]/.test(e.key)) return;
  e.preventDefault();
  const r = await fetch('/api/chaos', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({char: e.key})});
  const j = await r.json();
  box.setRangeText(j.output, box.selectionStart, box.selectionEnd, 'end');
  const s = await (await fetch('/api/stats')).json();
  document.getElementById('stats').textContent =
    `Typed: ${s.total_chars}, Scrambled: ${s.scrambled_chars} (${s.chaos_percent}%)`;
});
</script>
</body></html>"""


def create_app(config: Config | None = None) -> Flask:
    """Application factory. Tests use this; ``main`` below wires the server."""
    app = Flask(__name__)
    cfg = config or Config()
    counts = {"total": 0, "scrambled": 0}

    @app.get("/")
    def index():
        return render_template_string(PAGE)

    @app.post("/api/chaos")
    def chaos():
        data = request.get_json(silent=True) or {}
        ch = data.get("char")
        if not isinstance(ch, str) or len(ch) != 1:
            return jsonify({"error": "char must be a single character"}), 400
        out, was_scrambled = process_key_input(ch, chaos_enabled=cfg.chaos_enabled, config=cfg)
        counts["total"] += 1
        if was_scrambled:
            counts["scrambled"] += 1
        return jsonify({"input": ch, "output": out, "scrambled": was_scrambled})

    @app.get("/api/stats")
    def stats():
        return jsonify(summarize_chaos(counts["total"], counts["scrambled"]))

    return app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Chaos Keyboard Typer")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--web", action="store_true", help="Run the Flask web companion instead of the desktop window")
    parser.add_argument(
        "--words",
        metavar="FILE",
        help="Load challenge words from a text file (one word per line, or comma/space separated)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.web:
        create_app().run(host=args.host, port=args.port, debug=True)
        return

    from .words import DEFAULT_WORDS_FILENAME, load_challenge_words

    words_path = args.words
    if words_path is None and Path(DEFAULT_WORDS_FILENAME).is_file():
        words_path = DEFAULT_WORDS_FILENAME

    challenge_words = None
    if words_path:
        try:
            challenge_words = load_challenge_words(words_path)
        except OSError as exc:
            raise SystemExit(f"Could not read words file '{words_path}': {exc}")

    from .window import launch_window

    launch_window(challenge_words=challenge_words)


if __name__ == "__main__":
    main()
