"""Entry point for the MarkItDown GUI.

With no arguments it launches the graphical interface. A small headless mode
(``--selftest`` / ``--convert``) is provided so the *packaged* binary can be
smoke-tested from the command line and from CI without clicking the UI.
"""

from __future__ import annotations

import sys
from typing import List, Optional


def _print_usage() -> None:
    print(
        "Uso:\n"
        "  MarkItDown                 avvia l'interfaccia grafica\n"
        "  MarkItDown --selftest F…   converte i file F e riporta l'esito (per test)\n"
        "  MarkItDown --version       mostra la versione",
    )


def _selftest(paths: List[str]) -> int:
    """Convert each path and report success. Exit code 0 == all OK."""
    from .converter import MarkItDownConverter

    if not paths:
        print("Nessun file fornito a --selftest.", file=sys.stderr)
        return 2

    converter = MarkItDownConverter()
    failures = 0
    for path in paths:
        result = converter.convert_file(path)
        if result.ok:
            preview = result.markdown.strip().splitlines()[:5]
            print(f"[OK] {path} ({len(result.markdown)} caratteri)")
            for line in preview:
                print(f"    | {line}")
        else:
            failures += 1
            print(f"[FAIL] {path}: {result.error}", file=sys.stderr)

    print("SELFTEST OK" if failures == 0 else f"SELFTEST FAILED ({failures} errori)")
    return 1 if failures else 0


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if args and args[0] in ("-h", "--help"):
        _print_usage()
        return 0
    if args and args[0] in ("-v", "--version"):
        from .version import get_version

        print(get_version())
        return 0
    if args and args[0] in ("--selftest", "--convert"):
        return _selftest(args[1:])

    from .app import run

    return run()


if __name__ == "__main__":
    raise SystemExit(main())
