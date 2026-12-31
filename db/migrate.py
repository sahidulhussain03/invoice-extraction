"""Apply pending SQL migrations: run `python -m db.migrate` from the project folder."""

from pathlib import Path

from db.connection import connect

MIGRATIONS = Path(__file__).parent / "migrations"


def migrate() -> list[str]:
    applied_now = []
    with connect(direct=True) as conn:
        # Autocommit so that each migration commits or rolls back on its own.
        conn.autocommit = True
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        applied = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name in applied:
                continue
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
            applied_now.append(path.name)
    return applied_now


if __name__ == "__main__":
    names = migrate()
    for name in names:
        print(f"applied {name}")
    if not names:
        print("nothing to apply")
