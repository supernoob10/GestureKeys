"""Tests for the Vercel-ready Flask web app and pure game logic.

Run from the repository root:

    python -m pytest vercel/tests/test_vercel_app.py -v
"""

from __future__ import annotations

import importlib
import json
import random
import string
import sys
from pathlib import Path

import pytest

VERCEL_DIR = Path(__file__).resolve().parent.parent
if str(VERCEL_DIR) not in sys.path:
    sys.path.insert(0, str(VERCEL_DIR))

from web_app import create_app, resolve_challenge_words  # noqa: E402
from logic import (  # noqa: E402
    DEFAULT_CHALLENGE_WORDS,
    QWERTY_LETTERS,
    Config,
    check_word_progress,
    map_finger_to_screen,
    parse_challenge_words,
    pick_challenge_word,
    shuffle_keyboard_keys,
    update_dwell_click_detector,
)


@pytest.fixture
def client():
    flask_app = create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as test_client:
        yield test_client


def test_vercel_api_entrypoint_exports_flask_app():
    module = importlib.import_module("api.index")
    assert module.app is not None
    assert module.app.name == "web_app"


def test_vercel_config_and_requirements_exist():
    req_text = (VERCEL_DIR / "requirements.txt").read_text(encoding="utf-8")
    assert "flask==" in req_text
    assert "opencv-python" not in req_text
    assert "pyautogui" not in req_text

    vercel_cfg = json.loads((VERCEL_DIR / "vercel.json").read_text(encoding="utf-8"))
    assert "$schema" in vercel_cfg


def test_index_and_static_assets(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Finger-Track Chaos Keyboard" in resp.data

    css_resp = client.get("/static/styles.css")
    assert css_resp.status_code == 200
    assert b"--bg:" in css_resp.data

    js_resp = client.get("/static/app.js")
    assert js_resp.status_code == 200
    assert b"getUserMedia" in js_resp.data


def test_health_and_config_endpoints(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    payload = cfg.get_json()
    assert payload["challenge_words"][0] == "CHAOS"
    assert len(payload["qwerty_letters"]) == 26


def test_chaos_and_stats_endpoints(client):
    resp = client.post("/api/chaos", json={"char": "a"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["scrambled"] is True
    assert data["output"] in string.ascii_lowercase
    assert data["output"] != "a"

    assert client.post("/api/chaos", json={"char": "ab"}).status_code == 400

    stats = client.get("/api/stats").get_json()
    assert stats == {"total_chars": 1, "scrambled_chars": 1, "chaos_percent": 100.0}

    custom = client.post("/api/stats", json={"total_chars": 4, "scrambled_chars": 3})
    assert custom.status_code == 200
    assert custom.get_json()["chaos_percent"] == 75.0


def test_shuffle_and_progress_endpoints(client):
    shuf = client.post("/api/shuffle", json={"chaos_enabled": True})
    assert shuf.status_code == 200
    keys = shuf.get_json()["keys"]
    assert set(keys) == set(QWERTY_LETTERS)

    reset = client.post("/api/shuffle", json={"chaos_enabled": False})
    assert reset.status_code == 200
    assert reset.get_json()["keys"] == list(QWERTY_LETTERS)

    prog = client.post("/api/progress", json={"typed_text": "chaos", "target_word": "CHAOS"})
    assert prog.status_code == 200
    assert prog.get_json() == {
        "typed": "CHAOS",
        "target": "CHAOS",
        "matched_prefix": 5,
        "completed": True,
    }


def test_parse_challenge_words_and_random_pick():
    assert parse_challenge_words("alpha, BETA; beta gamma") == ("ALPHA", "BETA", "GAMMA")
    assert parse_challenge_words("!!!") == DEFAULT_CHALLENGE_WORDS

    assert pick_challenge_word(("A", "B"), rng=random.Random(1), avoid="A") == "B"
    assert pick_challenge_word((), rng=random.Random(1)) == ""


def test_words_file_overrides_challenge_words(tmp_path, monkeypatch):
    words_file = tmp_path / "words.txt"
    words_file.write_text("CUSTOM\nWORDS\n", encoding="utf-8")

    monkeypatch.setenv("WORDS_FILE", str(words_file))
    assert resolve_challenge_words() == ("CUSTOM", "WORDS")

    monkeypatch.setenv("WORDS_FILE", str(tmp_path / "missing.txt"))
    assert resolve_challenge_words() == DEFAULT_CHALLENGE_WORDS

    monkeypatch.delenv("WORDS_FILE")
    assert resolve_challenge_words() == DEFAULT_CHALLENGE_WORDS


def test_words_endpoint_and_initial_state(client):
    resp = client.get("/api/words")
    assert resp.status_code == 200
    assert resp.get_json()["words"] == list(DEFAULT_CHALLENGE_WORDS)

    page = client.get("/")
    assert b"challengeWords" in page.data


def test_pure_logic_functions():
    cfg = Config(finger_margin_x=0.1, finger_margin_y=0.1)
    assert map_finger_to_screen(16, 12, 160, 120, 1280, 720, cfg) == (0, 0)
    assert map_finger_to_screen(144, 108, 160, 120, 1280, 720, cfg) == (1279, 719)

    dwell_cfg = Config(finger_dwell_frames=2, finger_dwell_radius_px=20, finger_cooldown_frames=3)
    clicked, anchor, hold, cooldown = update_dwell_click_detector((100, 100), None, 0, 0, dwell_cfg)
    assert (clicked, hold, cooldown) == (False, 1, 0)
    clicked, anchor, hold, cooldown = update_dwell_click_detector((105, 102), anchor, hold, cooldown, dwell_cfg)
    assert (clicked, hold, cooldown) == (True, 0, 3)

    shuffled = shuffle_keyboard_keys(QWERTY_LETTERS, rng=random.Random(7))
    assert set(shuffled) == set(QWERTY_LETTERS)
    assert check_word_progress("CH", "CHAOS")["matched_prefix"] == 2
