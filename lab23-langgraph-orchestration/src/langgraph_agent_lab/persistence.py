"""Checkpointer adapter."""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langgraph.checkpoint.base import BaseCheckpointSaver


def build_checkpointer(
    kind: str = "memory",
    database_url: str | None = None,
) -> BaseCheckpointSaver | None:
    """Return a configured LangGraph checkpointer."""
    if kind == "none":
        return None
    if kind == "memory":
        from langgraph.checkpoint.memory import MemorySaver

        return MemorySaver()
    if kind == "sqlite":
        import sqlite3

        try:
            sqlite_module = importlib.import_module("langgraph.checkpoint.sqlite")
        except ImportError as exc:
            raise RuntimeError("Install: pip install langgraph-checkpoint-sqlite") from exc
        conn = sqlite3.connect(database_url or "checkpoints.db")
        conn.execute("PRAGMA journal_mode=WAL")
        return sqlite_module.SqliteSaver(conn=conn)
    if kind == "postgres":
        try:
            postgres_module = importlib.import_module("langgraph.checkpoint.postgres")
        except ImportError as exc:
            raise RuntimeError("Install: pip install langgraph-checkpoint-postgres") from exc
        return postgres_module.PostgresSaver.from_conn_string(database_url or "")
    raise ValueError(f"Unknown checkpointer kind: {kind}")
