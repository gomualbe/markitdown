"""Version helpers for the MarkItDown GUI.

The GUI does not have a version of its own: it simply mirrors the version of the
bundled ``markitdown`` library so the two never drift apart.
"""

from __future__ import annotations

APP_NAME = "MarkItDown"


def get_version() -> str:
    """Return the bundled markitdown version, or a fallback if unavailable."""
    try:
        from markitdown import __version__

        return __version__
    except Exception:  # pragma: no cover - defensive, should never happen
        return "0.0.0"
