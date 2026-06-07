#!/usr/bin/env python3
"""Install the configured Bakta database if it is missing.

The script reads ``bakta.db`` from ``config/config.yaml`` by default. The
configured path is treated as the final Bakta database directory (for example,
``resources/bakta_db/db-light``), while ``bakta_db download --output`` receives
its parent directory so Bakta can create/populate that final directory.
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from pathlib import Path


def _unquote(value: str) -> str:
    value = value.strip()
    if not value:
        return value
    if value[0] in {'"', "'"} and value[-1:] == value[0]:
        return value[1:-1]
    return value


def read_bakta_db(config_path: Path) -> str:
    """Read the simple ``bakta.db`` value from a YAML config file.

    This intentionally avoids adding a dependency for the repository's current
    simple config shape. It supports a top-level ``bakta:`` section containing
    an indented ``db:`` scalar value.
    """
    try:
        lines = config_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise SystemExit(f"ERROR: could not read config {config_path}: {exc}") from exc

    in_bakta = False
    bakta_indent = 0

    for line in lines:
        content = line.split("#", 1)[0].rstrip()
        if not content.strip():
            continue

        indent = len(content) - len(content.lstrip(" "))
        stripped = content.strip()

        if indent == 0:
            in_bakta = stripped == "bakta:"
            bakta_indent = indent
            continue

        if in_bakta:
            if indent <= bakta_indent:
                in_bakta = False
                continue
            if stripped.startswith("db:"):
                value = stripped.split(":", 1)[1].strip()
                if not value:
                    raise SystemExit(f"ERROR: bakta.db is empty in {config_path}")
                return _unquote(value)

    raise SystemExit(f"ERROR: could not find bakta.db in {config_path}")


def path_is_non_empty(path: Path) -> bool:
    if not path.exists():
        return False
    if path.is_dir():
        return any(path.iterdir())
    return path.stat().st_size > 0


def infer_db_type(db_path: Path) -> str:
    for component in reversed(db_path.parts):
        lowered = component.lower()
        if "light" in lowered:
            return "light"
        if "full" in lowered:
            return "full"

    print("No 'light' or 'full' component found in Bakta DB path; defaulting to type 'light'.")
    return "light"


def build_command(db_path: Path) -> list[str]:
    db_type = infer_db_type(db_path)
    output_path = db_path.parent if db_path.parent != Path("") else Path(".")
    return ["bakta_db", "download", "--output", str(output_path), "--type", db_type]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config/config.yaml", help="Path to config YAML (default: %(default)s)")
    parser.add_argument("--dry-run", action="store_true", help="Print the bakta_db command without running it")
    parser.add_argument("--force", action="store_true", help="Run download even if the configured database path is non-empty")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config_path = Path(args.config)
    db_path = Path(read_bakta_db(config_path))

    if path_is_non_empty(db_path) and not args.force:
        print(f"Bakta database path exists and is non-empty; skipping: {db_path}")
        return 0

    command = build_command(db_path)
    printable_command = shlex.join(command)

    if args.dry_run:
        print(f"Dry run: {printable_command}")
        return 0

    print(f"Running: {printable_command}")
    subprocess.run(command, check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
