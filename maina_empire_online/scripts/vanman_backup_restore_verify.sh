#!/usr/bin/env bash
set -euo pipefail

: "${SOURCE_DATABASE_URL:?SOURCE_DATABASE_URL is required}"
: "${RESTORE_DATABASE_URL:?RESTORE_DATABASE_URL is required}"
: "${BACKUP_FILE:?BACKUP_FILE is required}"

source_db="$(python -c 'import os,urllib.parse; print(urllib.parse.urlparse(os.environ["SOURCE_DATABASE_URL"]).path.rsplit("/",1)[-1].split("?",1)[0].lower())')"
restore_db="$(python -c 'import os,urllib.parse; print(urllib.parse.urlparse(os.environ["RESTORE_DATABASE_URL"]).path.rsplit("/",1)[-1].split("?",1)[0].lower())')"

case "$source_db" in
  *test*|*ci*|*integration*) ;;
  *) echo "Refusing backup: source database name must identify a disposable test/CI database." >&2; exit 2 ;;
esac
case "$restore_db" in
  *test*|*ci*|*integration*|*restore*) ;;
  *) echo "Refusing restore: target database name must identify a disposable test/restore database." >&2; exit 2 ;;
esac
if [[ "$source_db" == "$restore_db" ]]; then
  echo "Refusing restore: source and target databases must be different." >&2
  exit 2
fi

mkdir -p "$(dirname "$BACKUP_FILE")"
pg_dump --format=custom --no-owner --no-privileges --file "$BACKUP_FILE" "$SOURCE_DATABASE_URL"
test -s "$BACKUP_FILE"
pg_restore --clean --if-exists --no-owner --no-privileges --dbname "$RESTORE_DATABASE_URL" "$BACKUP_FILE"
echo "Disposable PostgreSQL backup and separate-database restore completed."
