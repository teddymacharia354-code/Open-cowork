"""Workspace memory with JSON and optional PostgreSQL backends.

JSON is the zero-dependency default. PostgreSQL stores independent keys and
append-only activity events so concurrent agent processes do not overwrite
each other's unrelated updates.
"""
from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import config

_MAX_RECENT = 20
_MAX_HISTORY = 50
_POSTGRES_HISTORY_LIMIT = 1000


class MemoryBackend(ABC):
    shared = False

    @abstractmethod
    def load(self) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def save(self, data: dict[str, Any]) -> None:
        raise NotImplementedError

    @abstractmethod
    def append_history(self, kind: str, payload: dict[str, Any]) -> None:
        raise NotImplementedError

    @abstractmethod
    def recent_history(self, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def close(self) -> None:
        raise NotImplementedError


class JsonMemoryBackend(MemoryBackend):
    """Atomic local JSON store. Intended for a single local agent process."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config.DATA_DIR / "memory.json")

    def load(self) -> dict[str, Any]:
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def save(self, data: dict[str, Any]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    def append_history(self, kind: str, payload: dict[str, Any]) -> None:
        data = self.load()
        history = data.setdefault("_history", [])
        if not isinstance(history, list):
            history = []
        history.insert(0, {
            "kind": kind,
            "payload": payload,
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        })
        data["_history"] = history[:_MAX_HISTORY]
        self.save(data)

    def recent_history(self, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        history = self.load().get("_history", [])
        if not isinstance(history, list):
            return []
        rows = [
            row for row in history
            if isinstance(row, dict) and (kind is None or row.get("kind") == kind)
        ]
        return rows[:max(0, min(int(limit), 1000))]

    def close(self) -> None:
        return None


class PostgresMemoryBackend(MemoryBackend):
    shared = True

    """PostgreSQL store using short-lived connections and atomic per-key UPSERTs."""

    def __init__(self, dsn: str, namespace: str = "default") -> None:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL memory needs the optional psycopg dependency. "
                "Install it with: pip install '.[postgres]'"
            ) from exc
        self._psycopg = psycopg
        self._dict_row = dict_row
        self.dsn = dsn
        self.namespace = namespace or "default"
        self._ensure_schema()

    def _connection(self):
        return self._psycopg.connect(
            self.dsn,
            row_factory=self._dict_row,
            connect_timeout=3,
            application_name="open-cowork-memory",
        )

    def _ensure_schema(self) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_xact_lock(731942861)")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS memory_kv (
                        namespace TEXT NOT NULL DEFAULT 'default',
                        key TEXT NOT NULL,
                        value JSONB NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (namespace, key)
                    )
                """)
                cur.execute("""
                    ALTER TABLE memory_kv
                    ADD COLUMN IF NOT EXISTS namespace TEXT NOT NULL DEFAULT 'default'
                """)
                cur.execute("""
                    DO $migration$
                    DECLARE
                        old_pk TEXT;
                        composite_pk_exists BOOLEAN;
                    BEGIN
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_constraint c
                            WHERE c.conrelid = 'memory_kv'::regclass
                              AND c.contype = 'p'
                              AND (
                                  SELECT array_agg(a.attname ORDER BY cols.ordinality)
                                  FROM unnest(c.conkey) WITH ORDINALITY AS cols(attnum, ordinality)
                                  JOIN pg_attribute a
                                    ON a.attrelid = c.conrelid AND a.attnum = cols.attnum
                              ) = ARRAY['namespace', 'key']::name[]
                        ) INTO composite_pk_exists;
                        IF NOT composite_pk_exists THEN
                            SELECT conname INTO old_pk
                            FROM pg_constraint
                            WHERE conrelid = 'memory_kv'::regclass AND contype = 'p';
                            IF old_pk IS NOT NULL THEN
                                EXECUTE format('ALTER TABLE memory_kv DROP CONSTRAINT %I', old_pk);
                            END IF;
                            ALTER TABLE memory_kv ADD CONSTRAINT memory_kv_namespace_key_pk
                                PRIMARY KEY (namespace, key);
                        END IF;
                    END;
                    $migration$
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS memory_history (
                        id BIGSERIAL PRIMARY KEY,
                        namespace TEXT NOT NULL DEFAULT 'default',
                        kind TEXT NOT NULL,
                        payload JSONB NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
                cur.execute("""
                    ALTER TABLE memory_history
                    ADD COLUMN IF NOT EXISTS namespace TEXT NOT NULL DEFAULT 'default'
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_memory_history_namespace_kind
                    ON memory_history (namespace, kind, id DESC)
                """)

    def load(self) -> dict[str, Any]:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT key, value FROM memory_kv WHERE namespace = %s",
                    (self.namespace,),
                )
                return {row["key"]: row["value"] for row in cur.fetchall()}

    def save(self, data: dict[str, Any]) -> None:
        if not data:
            return
        with self._connection() as conn:
            with conn.cursor() as cur:
                for key, value in data.items():
                    cur.execute(
                        """
                        INSERT INTO memory_kv (namespace, key, value, updated_at)
                        VALUES (%s, %s, %s::jsonb, NOW())
                        ON CONFLICT (namespace, key) DO UPDATE
                        SET value = EXCLUDED.value, updated_at = NOW()
                        """,
                        (self.namespace, key, json.dumps(value, ensure_ascii=False)),
                    )

    def append_history(self, kind: str, payload: dict[str, Any]) -> None:
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO memory_history (namespace, kind, payload)
                    VALUES (%s, %s, %s::jsonb)
                    RETURNING id
                    """,
                    (self.namespace, kind, json.dumps(payload, ensure_ascii=False)),
                )
                row = cur.fetchone()
                event_id = row["id"] if row else 0
                if event_id and event_id % 100 == 0:
                    cur.execute(
                        """
                        WITH ranked AS (
                            SELECT id, ROW_NUMBER() OVER (
                                PARTITION BY kind ORDER BY id DESC
                            ) AS position
                            FROM memory_history
                            WHERE namespace = %s
                        )
                        DELETE FROM memory_history AS history
                        USING ranked
                        WHERE history.id = ranked.id
                          AND ranked.position > %s
                          AND history.namespace = %s
                        """,
                        (self.namespace, _POSTGRES_HISTORY_LIMIT, self.namespace),
                    )

    def recent_history(self, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(0, min(int(limit), 1000))
        with self._connection() as conn:
            with conn.cursor() as cur:
                if kind:
                    cur.execute(
                        """
                        SELECT kind, payload, created_at
                        FROM memory_history
                        WHERE namespace = %s AND kind = %s
                        ORDER BY id DESC LIMIT %s
                        """,
                        (self.namespace, kind, safe_limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT kind, payload, created_at
                        FROM memory_history
                        WHERE namespace = %s
                        ORDER BY id DESC LIMIT %s
                        """,
                        (self.namespace, safe_limit),
                    )
                return [
                    {
                        "kind": row["kind"],
                        "payload": row["payload"],
                        "at": row["created_at"].isoformat(),
                    }
                    for row in cur.fetchall()
                ]

    def close(self) -> None:
        return None


def _make_backend() -> tuple[MemoryBackend, str | None]:
    cfg = config.get_config()
    backend_name = (cfg.memory_backend or "json").strip().lower()
    if backend_name in ("postgres", "pg", "postgresql"):
        if not cfg.memory_database_url:
            error = "MEMORY_BACKEND is postgres but MEMORY_DATABASE_URL is empty."
        else:
            try:
                return PostgresMemoryBackend(
                    cfg.memory_database_url,
                    cfg.memory_namespace or "default",
                ), None
            except Exception as exc:
                error = (
                    f"PostgreSQL memory unavailable ({type(exc).__name__}: {exc}). "
                    "Using local JSON memory."
                )
        return JsonMemoryBackend(), error
    if backend_name != "json":
        return JsonMemoryBackend(), f"Unknown MEMORY_BACKEND={backend_name!r}; using JSON memory."
    return JsonMemoryBackend(), None


class Memory:
    """Workspace memory with a local JSON default and optional shared PostgreSQL."""

    def __init__(self) -> None:
        self.backend, self.backend_warning = _make_backend()
        self.data: dict[str, Any] = {
            "cwd": None,
            "last_repo": None,
            "last_deploy": None,
            "recent_tools": [],
            "notes": [],
            "session_started": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.load()

    @property
    def backend_name(self) -> str:
        return "postgres" if isinstance(self.backend, PostgresMemoryBackend) else "json"

    def _fallback(self, exc: Exception) -> None:
        if isinstance(self.backend, JsonMemoryBackend):
            return
        try:
            self.backend.close()
        except Exception:
            pass
        self.backend = JsonMemoryBackend()
        self.backend_warning = (
            f"PostgreSQL memory operation failed ({type(exc).__name__}: {exc}). "
            "This session has switched to local JSON memory."
        )
        try:
            persisted = self.backend.load()
            current = self.data
            persisted.update({
                key: value for key, value in current.items()
                if key not in persisted or value not in (None, [], {})
            })
            self.data = persisted
            self.backend.save(self.data)
        except Exception:
            pass

    def load(self) -> None:
        try:
            loaded = self.backend.load()
            if loaded:
                self.data.update(loaded)
        except Exception as exc:
            self._fallback(exc)

    def save(self) -> None:
        """Flush local JSON state; PostgreSQL mutations are persisted individually.

        Avoid writing a potentially stale in-memory snapshot over another
        session's newer PostgreSQL values.
        """
        if isinstance(self.backend, PostgresMemoryBackend):
            return
        try:
            self.backend.save(self.data)
        except Exception as exc:
            self._fallback(exc)
            self.backend.save(self.data)

    def set(self, key: str, value: Any) -> None:
        self.data[key] = value
        try:
            if isinstance(self.backend, PostgresMemoryBackend):
                # PostgreSQL persists this key independently to avoid stale
                # snapshots overwriting unrelated updates from other sessions.
                self.backend.save({key: value})
            else:
                # JSON is one document, so every write must persist the full
                # in-memory snapshot rather than replacing it with one key.
                self.backend.save(self.data)
        except Exception as exc:
            self._fallback(exc)
            self.backend.save(self.data)

    def get(self, key: str, default: Any = None) -> Any:
        # Refresh PostgreSQL state so a long-running session sees writes from
        # other sessions instead of returning its startup snapshot.
        if self.backend.shared:
            self.load()
        return self.data.get(key, default)

    def record_tool(self, name: str) -> None:
        recent = [item for item in self.data.get("recent_tools", []) if item != name]
        self.data["recent_tools"] = ([name] + recent)[:_MAX_RECENT]
        self._append_event("tool", {"name": name})
        if isinstance(self.backend, JsonMemoryBackend):
            self.save()

    def record_deploy(self, path: str, ok: bool) -> None:
        entry = {
            "path": path,
            "ok": ok,
            "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        self.set("last_deploy", entry)
        self._append_event("deploy", entry)
        if isinstance(self.backend, JsonMemoryBackend):
            self.save()

    def add_note(self, text: str) -> None:
        note = {"text": text, "at": time.strftime("%Y-%m-%d %H:%M:%S")}
        notes = list(self.data.get("notes") or [])
        notes.insert(0, note)
        self.data["notes"] = notes[:_MAX_HISTORY]
        self._append_event("note", note)
        if isinstance(self.backend, JsonMemoryBackend):
            self.save()

    def _append_event(self, kind: str, payload: dict[str, Any]) -> None:
        if isinstance(self.backend, JsonMemoryBackend):
            history = list(self.data.get("_history") or [])
            history.insert(0, {
                "kind": kind,
                "payload": payload,
                "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            })
            self.data["_history"] = history[:_MAX_HISTORY]
            return
        try:
            self.backend.append_history(kind, payload)
        except Exception as exc:
            self._fallback(exc)
            self._append_event(kind, payload)

    def recent_history(self, kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        try:
            return self.backend.recent_history(kind, limit)
        except Exception as exc:
            self._fallback(exc)
            return self.backend.recent_history(kind, limit)

    def summary(self) -> str:
        # The system prompt includes this summary repeatedly; keep shared
        # PostgreSQL-backed fields current across concurrent sessions.
        if self.backend.shared:
            self.load()
        parts: list[str] = []
        if self.data.get("last_repo"):
            parts.append(f"last repo: {self.data['last_repo']}")
        deploy = self.data.get("last_deploy")
        if deploy:
            status = "ok" if deploy.get("ok") else "failed"
            parts.append(f"last deploy: {deploy.get('path')} ({status} at {deploy.get('at')})")
        if isinstance(self.backend, PostgresMemoryBackend):
            tools = [row["payload"].get("name") for row in self.recent_history("tool", _MAX_RECENT)]
            if tools:
                parts.append(f"recent tools: {', '.join(str(name) for name in tools[:5] if name)}")
            notes = self.recent_history("note", _MAX_HISTORY)
            if notes:
                parts.append(f"notes: {len(notes)}")
        else:
            tools = self.data.get("recent_tools") or []
            if tools:
                parts.append(f"recent tools: {', '.join(tools[:5])}")
            notes = self.data.get("notes") or []
            if notes:
                parts.append(f"notes: {len(notes)}")
        parts.append(f"memory={self.backend_name}")
        return "; ".join(parts) or "none yet"

    def close(self) -> None:
        try:
            self.backend.close()
        except Exception:
            pass
