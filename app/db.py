"""Safe database access: schema introspection, SQL validation and READ-ONLY execution."""
from __future__ import annotations

import re
import sqlite3

import pandas as pd

from app import config

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|reindex|grant|revoke)\b",
    re.IGNORECASE,
)


def _connect_readonly(path: str = config.DB_PATH) -> sqlite3.Connection:
    # mode=ro: even if validation were bypassed, SQLite itself refuses writes.
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def get_schema(path: str = config.DB_PATH, sample_rows: int = 3) -> str:
    """CREATE statements + a few sample rows per table. Sample rows help the LLM
    learn value formats (date formats, status spellings, categories)."""
    con = _connect_readonly(path)
    try:
        parts = []
        tables = con.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        for name, ddl in tables:
            sample = pd.read_sql_query(f'SELECT * FROM "{name}" LIMIT {sample_rows}', con)
            parts.append(f"{ddl};\n/* sample rows from {name}:\n{sample.to_string(index=False)}\n*/")
        return "\n\n".join(parts)
    finally:
        con.close()


def strip_sql(sql: str) -> str:
    sql = re.sub(r"```(?:sql)?", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.DOTALL)
    return sql.strip().rstrip(";").strip()


def validate_sql(sql: str) -> tuple[bool, str]:
    """Allow a single read-only SELECT / WITH statement only."""
    clean = strip_sql(sql)
    if not clean:
        return False, "Empty query."
    if ";" in clean:
        return False, "Only a single SQL statement is allowed."
    if not re.match(r"^(select|with)\b", clean, re.IGNORECASE):
        return False, "Only SELECT queries are allowed."
    if m := FORBIDDEN.search(clean):
        return False, f"Forbidden keyword: {m.group(0).upper()}"
    return True, clean


def run_query(sql: str, path: str = config.DB_PATH, limit: int = config.ROW_LIMIT) -> pd.DataFrame:
    con = _connect_readonly(path)
    try:
        return pd.read_sql_query(f"SELECT * FROM ({sql}) LIMIT {int(limit)}", con)
    finally:
        con.close()
