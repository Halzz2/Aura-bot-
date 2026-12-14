import os
import psycopg
from psycopg.rows import dict_row


def conectar():
    url = os.getenv("DATABASE_URL")

    if not url:
        raise RuntimeError("No está configurada DATABASE_URL")

    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)

    return psycopg.connect(
        url,
        row_factory=dict_row
    )