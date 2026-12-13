"""Compatibility entrypoint re-exporting ``app`` and ``create_app`` from ``web_app``."""

from __future__ import annotations

import os

from web_app import app, create_app  # noqa: F401

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=True)
