"""Online SQLite backup helper using Python's standard-library sqlite3 module."""

import sqlite3
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        print("Usage: backup_sqlite.py <source_db> <dest_db>", file=sys.stderr)
        sys.exit(2)

    src_path = Path(sys.argv[1]).resolve()
    dst_path = Path(sys.argv[2]).resolve()
    if not src_path.is_file():
        print(f"Source database not found: {src_path}", file=sys.stderr)
        sys.exit(1)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(src_path)) as src, sqlite3.connect(str(dst_path)) as dst:
        src.backup(dst)
    print(f"Backed up {src_path} -> {dst_path}")


if __name__ == "__main__":
    main()
