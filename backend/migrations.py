import argparse
import os
from pathlib import Path
import sqlite3
import sys

MIGRATIONS_DIR = Path(__file__).resolve().parent / 'migrations'


def _split_sql(script: str) -> list[str]:
    """Split a SQL script into statements, respecting quotes and comments."""
    statements = []
    buf = []
    state = 'normal'
    i = 0
    n = len(script)
    while i < n:
        ch = script[i]
        nxt = script[i + 1] if i + 1 < n else ''
        if state == 'normal':
            if ch == "'":
                state = 'single'
                buf.append(ch)
            elif ch == '"':
                state = 'double'
                buf.append(ch)
            elif ch == '`':
                state = 'backtick'
                buf.append(ch)
            elif ch == '[':
                state = 'bracket'
                buf.append(ch)
            elif ch == '-' and nxt == '-':
                state = 'line_comment'
                buf.append(ch + nxt)
                i += 1
            elif ch == '/' and nxt == '*':
                state = 'block_comment'
                buf.append(ch + nxt)
                i += 1
            elif ch == ';':
                statement = ''.join(buf).strip()
                if statement:
                    statements.append(statement)
                buf = []
            else:
                buf.append(ch)
        elif state == 'single':
            buf.append(ch)
            if ch == "'":
                if nxt == "'":
                    buf.append(nxt)
                    i += 1
                else:
                    state = 'normal'
        elif state == 'double':
            buf.append(ch)
            if ch == '"':
                if nxt == '"':
                    buf.append(nxt)
                    i += 1
                else:
                    state = 'normal'
        elif state == 'backtick':
            buf.append(ch)
            if ch == '`':
                if nxt == '`':
                    buf.append(nxt)
                    i += 1
                else:
                    state = 'normal'
        elif state == 'bracket':
            buf.append(ch)
            if ch == ']':
                state = 'normal'
        elif state == 'line_comment':
            buf.append(ch)
            if ch == '\n':
                state = 'normal'
        elif state == 'block_comment':
            buf.append(ch)
            if ch == '*' and nxt == '/':
                buf.append(nxt)
                i += 1
                state = 'normal'
        i += 1
    remainder = ''.join(buf).strip()
    if remainder:
        statements.append(remainder)
    return statements


def _discover_migrations(migrations_dir: Path) -> list[tuple[int, Path]]:
    if not migrations_dir.is_dir():
        raise RuntimeError(f'Migrations directory not found: {migrations_dir}')
    migrations = []
    for path in sorted(migrations_dir.glob('*.sql')):
        prefix = path.name.split('_', 1)[0]
        if not prefix.isdigit():
            raise RuntimeError(
                f'Invalid migration filename {path.name!r}; '
                'expected NNNN_description.sql')
        migrations.append((int(prefix), path))
    migrations.sort(key=lambda item: item[0])
    if not migrations:
        raise RuntimeError(f'No migrations found in {migrations_dir}')
    for expected, (version, path) in enumerate(migrations, start=1):
        if version != expected:
            raise RuntimeError(
                'Migration versions must be contiguous starting at 1; '
                f'expected {expected}, found {path.name}')
    return migrations


def apply_migrations(
        db_path: str | Path,
        migrations_dir: str | Path = MIGRATIONS_DIR) -> int:
    """Apply pending SQL migrations and return the final schema version."""
    migrations_dir = Path(migrations_dir)
    migrations = _discover_migrations(migrations_dir)
    conn = sqlite3.connect(str(db_path), isolation_level=None)
    try:
        conn.execute('PRAGMA busy_timeout=5000')
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA journal_mode=WAL')
        final_version = 0
        for version, path in migrations:
            conn.execute('BEGIN IMMEDIATE')
            try:
                current = int(
                    conn.execute('PRAGMA user_version').fetchone()[0])
                if current > len(migrations):
                    raise RuntimeError(
                        f'Database schema version {current} is newer than '
                        f'the latest supported version {len(migrations)}')
                if version <= current:
                    conn.execute('ROLLBACK')
                    final_version = current
                    continue
                if version != current + 1:
                    raise RuntimeError(
                        f'Database schema version {current} cannot apply '
                        f'migration {path.name}')
                for statement in _split_sql(
                        path.read_text(encoding='utf-8')):
                    conn.execute(statement)
                conn.execute(f'PRAGMA user_version = {version}')
                conn.execute('COMMIT')
                final_version = version
            except BaseException:
                if conn.in_transaction:
                    conn.execute('ROLLBACK')
                raise
        return final_version
    finally:
        conn.close()


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        description='Apply pending SQLite schema migrations.')
    parser.add_argument(
        'db_path',
        nargs='?',
        default=os.environ.get('SQLITE_DB_PATH', 'grammar_quiz.sqlite3'),
        help='path to the SQLite database (defaults to SQLITE_DB_PATH)',
    )
    args = parser.parse_args(argv)
    version = apply_migrations(args.db_path)
    print(f'Database {args.db_path} is at schema version {version}.')


if __name__ == '__main__':
    main(sys.argv[1:])
