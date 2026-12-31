import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def database_url(direct: bool = False) -> str:
    # Migrations need Neon's direct URL; the pooled one does not keep session state.
    names = ("DATABASE_URL_UNPOOLED", "DATABASE_URL") if direct else ("DATABASE_URL",)
    for name in names:
        if os.environ.get(name):
            return os.environ[name]
    raise RuntimeError(f"{' or '.join(names)} is not set")


def connect(direct: bool = False) -> psycopg.Connection:
    # Server-side prepared statements are unsafe behind Neon's pooler (PgBouncer).
    return psycopg.connect(database_url(direct), prepare_threshold=None)
