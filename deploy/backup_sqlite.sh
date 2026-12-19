#!/usr/bin/env bash
# Nightly safe SQLite backup using Python's stdlib sqlite3 online backup API.
# Keeps the newest 7 snapshots.
#
# Cron example (runs daily at 03:15 UTC):
#   15 3 * * * /opt/pingpulse/deploy/backup_sqlite.sh >> /var/log/pingpulse-backup.log 2>&1

set -euo pipefail

SQLITE_PATH="${SQLITE_PATH:-/var/lib/pingpulse/db.sqlite3}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/pingpulse}"
KEEP_COUNT="${KEEP_COUNT:-7}"

if [[ ! -f "$SQLITE_PATH" ]]; then
  echo "[$(date -u +%FT%TZ)] SQLite DB not found at $SQLITE_PATH" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
DEST="$BACKUP_DIR/db-${STAMP}.sqlite3"

python3 - "$SQLITE_PATH" "$DEST" <<'PY'
import sqlite3, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
with sqlite3.connect(src_path) as src, sqlite3.connect(dst_path) as dst:
    src.backup(dst)
PY

chmod 600 "$DEST"
echo "[$(date -u +%FT%TZ)] Backed up SQLite -> $DEST"

# Retain only the newest KEEP_COUNT backups
mapfile -t OLD_FILES < <(ls -1t "$BACKUP_DIR"/db-*.sqlite3 2>/dev/null | tail -n +$((KEEP_COUNT + 1)))
if (( ${#OLD_FILES[@]} > 0 )); then
  rm -f "${OLD_FILES[@]}"
  echo "[$(date -u +%FT%TZ)] Pruned ${#OLD_FILES[@]} old backup(s)"
fi
