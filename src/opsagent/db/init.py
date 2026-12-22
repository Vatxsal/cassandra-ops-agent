"""Apply db/schema.cql. Run with ``python -m opsagent.db.init``."""

from __future__ import annotations

import re
from pathlib import Path

from ..logging_setup import setup_logging
from .session import open_session

_SCHEMA_PATH = Path(__file__).resolve().parents[3] / "db" / "schema.cql"
_CREATE_RE = re.compile(
    r"CREATE\s+(TABLE|KEYSPACE)\s+IF\s+NOT\s+EXISTS\s+([^\s(]+)",
    re.IGNORECASE,
)


def _strip_comments(text: str) -> str:
    """Drop ``--`` comments (whole-line and trailing)."""
    lines = []
    for line in text.splitlines():
        marker = line.find("--")
        lines.append(line if marker == -1 else line[:marker])
    return "\n".join(lines)


def _split_statements(text: str) -> list[str]:
    return [chunk.strip() for chunk in _strip_comments(text).split(";") if chunk.strip()]


def main() -> None:
    setup_logging()
    statements = _split_statements(_SCHEMA_PATH.read_text(encoding="utf-8"))
    session = open_session(keyspace=None)
    try:
        for statement in statements:
            session.execute(statement)
            match = _CREATE_RE.match(statement)
            if match is not None:
                kind, name = match.group(1).upper(), match.group(2)
                print(f"verified {kind.lower()} {name}")
    finally:
        session.shutdown()
    print(f"applied {len(statements)} statement(s) from {_SCHEMA_PATH}")


if __name__ == "__main__":
    main()
