"""Thin wrapper around the MarkItDown library.

All the heavy lifting lives in ``markitdown``; this module only adds a small,
GUI-friendly surface: a reusable engine, a structured per-file result, and
human-readable error messages. No conversion logic is duplicated here.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional


# Extensions advertised in the file picker. MarkItDown sniffs the actual content,
# so this list is only for convenience/filtering in the open dialog.
SUPPORTED_EXTENSIONS: List[str] = [
    ".pdf",
    ".docx", ".doc",
    ".pptx", ".ppt",
    ".xlsx", ".xls",
    ".csv", ".tsv",
    ".json", ".xml", ".rss", ".atom",
    ".html", ".htm",
    ".epub",
    ".zip",
    ".msg",
    ".txt", ".md", ".markdown",
    ".ipynb",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif", ".webp", ".heic",
    ".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac",
]


@dataclass
class ConversionResult:
    """Outcome of converting a single source file."""

    source: str
    markdown: str = ""
    title: Optional[str] = None
    error: Optional[str] = None
    output_path: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None

    @property
    def name(self) -> str:
        return os.path.basename(self.source)


def _format_error(exc: Exception) -> str:
    """Turn an exception into a message a non-technical user can understand."""
    try:
        from markitdown import (
            MissingDependencyException,
            UnsupportedFormatException,
        )
    except Exception:  # pragma: no cover
        MissingDependencyException = UnsupportedFormatException = ()  # type: ignore

    if MissingDependencyException and isinstance(exc, MissingDependencyException):
        return (
            "Manca un componente necessario per questo tipo di file.\n"
            f"Dettagli tecnici: {exc}"
        )
    if UnsupportedFormatException and isinstance(exc, UnsupportedFormatException):
        return (
            "Questo formato non è supportato e non può essere convertito.\n"
            f"Dettagli tecnici: {exc}"
        )
    return f"{type(exc).__name__}: {exc}"


class MarkItDownConverter:
    """Lazily-initialised, reusable MarkItDown engine."""

    def __init__(self) -> None:
        self._engine = None

    def _get_engine(self):
        if self._engine is None:
            # Imported lazily so the GUI window can appear before the (somewhat
            # heavy) magika model is loaded on first conversion.
            from markitdown import MarkItDown

            self._engine = MarkItDown(enable_plugins=False)
        return self._engine

    def convert_file(
        self, path: str, *, keep_data_uris: bool = False
    ) -> ConversionResult:
        """Convert one file and never raise: failures come back in ``.error``."""
        try:
            result = self._get_engine().convert(path, keep_data_uris=keep_data_uris)
            return ConversionResult(
                source=path,
                markdown=result.markdown or "",
                title=result.title,
            )
        except Exception as exc:  # noqa: BLE001 - we deliberately surface everything
            return ConversionResult(source=path, error=_format_error(exc))
