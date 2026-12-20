"""Challenge-word loading from text files.

Parsing decisions live in :mod:`app.logic`; this module is the thin I/O layer
that reads a file off disk and hands its text to ``parse_challenge_words``.
"""

from __future__ import annotations

from pathlib import Path

from .logic import DEFAULT_CHALLENGE_WORDS, parse_challenge_words

DEFAULT_WORDS_FILENAME = "words.txt"


def load_challenge_words(
    path: str | Path | None = None,
    fallback: tuple[str, ...] = DEFAULT_CHALLENGE_WORDS,
) -> tuple[str, ...]:
    """Load challenge words from a text file, or return ``fallback`` if ``path`` is None.

    The file may contain words separated by newlines, spaces, commas, or
    semicolons. A missing or unreadable file raises ``OSError`` so the caller
    can tell the player instead of silently reverting to the defaults.
    """
    if path is None:
        return tuple(fallback)
    text = Path(path).read_text(encoding="utf-8")
    return parse_challenge_words(text, fallback=fallback)
