"""CLI entry point to verify the Panchnama audit trace hash chain."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from backend.trace.store import DEFAULT_DB_PATH, TraceStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify the Panchnama SQLite hash-chained audit trace store."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the SQLite trace database.",
    )
    args = parser.parse_args(argv)

    store = TraceStore(db_path=args.db)
    result = store.verify_chain()
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0 if result.valid else 1


if __name__ == "__main__":
    sys.exit(main())
