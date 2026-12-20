"""Flask web application for Finger-Track Chaos Keyboard Challenge (Vercel-ready).

Run locally inside ``vercel/``:

    python web_app.py
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from logic import (
    DEFAULT_CHALLENGE_WORDS,
    QWERTY_LETTERS,
    Config,
    check_word_progress,
    parse_challenge_words,
    process_key_input,
    shuffle_keyboard_keys,
    summarize_chaos,
)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_WORDS_FILENAME = "words.txt"


def resolve_challenge_words() -> tuple[str, ...]:
    """Load challenge words from ``WORDS_FILE`` or ``words.txt`` next to this module.

    Falls back to ``DEFAULT_CHALLENGE_WORDS`` when no file is configured, the
    file is unreadable, or it contains no usable words.
    """
    path = os.environ.get("WORDS_FILE")
    if not path:
        candidate = BASE_DIR / DEFAULT_WORDS_FILENAME
        path = str(candidate) if candidate.is_file() else None
    if not path:
        return DEFAULT_CHALLENGE_WORDS
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_CHALLENGE_WORDS
    return parse_challenge_words(text)


def create_app(config: Config | None = None) -> Flask:
    """Create and configure the Flask WSGI application."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        static_url_path="/static",
    )
    cfg = config or Config()
    challenge_words = resolve_challenge_words()
    counts = {"total": 0, "scrambled": 0}

    @app.get("/")
    @app.get("/api/index")
    def index():
        return render_template(
            "index.html",
            challenge_words=list(challenge_words),
            qwerty_letters=list(QWERTY_LETTERS),
            config=cfg.to_dict(),
        )

    @app.get("/api/words")
    def words():
        return jsonify({"words": list(challenge_words)})

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "gesturekeys-vercel"})

    @app.get("/api/config")
    def get_config():
        return jsonify(
            {
                "config": cfg.to_dict(),
                "challenge_words": list(DEFAULT_CHALLENGE_WORDS),
                "qwerty_letters": list(QWERTY_LETTERS),
            }
        )

    @app.post("/api/chaos")
    def chaos():
        data = request.get_json(silent=True) or {}
        ch = data.get("char")
        if not isinstance(ch, str) or len(ch) != 1:
            return jsonify({"error": "char must be a single character"}), 400
        chaos_flag = bool(data.get("chaos_enabled", cfg.chaos_enabled))
        out, was_scrambled = process_key_input(ch, chaos_enabled=chaos_flag, config=cfg)
        counts["total"] += 1
        if was_scrambled:
            counts["scrambled"] += 1
        return jsonify({"input": ch, "output": out, "scrambled": was_scrambled})

    @app.post("/api/shuffle")
    def shuffle():
        data = request.get_json(silent=True) or {}
        keys = data.get("keys")
        chaos_flag = bool(data.get("chaos_enabled", True))
        if isinstance(keys, list) and all(isinstance(k, str) and len(k) == 1 for k in keys) and keys:
            source_keys = keys
        else:
            source_keys = list(QWERTY_LETTERS)

        next_keys = shuffle_keyboard_keys(source_keys) if chaos_flag else list(QWERTY_LETTERS)
        return jsonify({"keys": next_keys, "shuffled": chaos_flag})

    @app.post("/api/progress")
    def progress():
        data = request.get_json(silent=True) or {}
        typed = str(data.get("typed_text", ""))
        target = str(data.get("target_word", challenge_words[0]))
        return jsonify(check_word_progress(typed, target))

    @app.route("/api/stats", methods=["GET", "POST"])
    def stats():
        if request.method == "POST":
            data = request.get_json(silent=True) or {}
            total = data.get("total_chars", counts["total"])
            scrambled = data.get("scrambled_chars", counts["scrambled"])
            try:
                return jsonify(summarize_chaos(int(total), int(scrambled)))
            except (TypeError, ValueError):
                return jsonify({"error": "total_chars and scrambled_chars must be integers"}), 400
        return jsonify(summarize_chaos(counts["total"], counts["scrambled"]))

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=True)
