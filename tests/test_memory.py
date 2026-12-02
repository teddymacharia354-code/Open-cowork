from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor

import pytest

import memory


def test_json_memory_persists_state_and_history(tmp_path):
    backend = memory.JsonMemoryBackend(tmp_path / "memory.json")
    first = memory.Memory.__new__(memory.Memory)
    first.backend = backend
    first.backend_warning = None
    first.data = {"cwd": None, "recent_tools": [], "notes": []}
    first.set("cwd", str(tmp_path))
    first.set("last_repo", "/workspace/project")
    first.record_tool("git_status")
    first.add_note("remember this")

    second = memory.Memory.__new__(memory.Memory)
    second.backend = memory.JsonMemoryBackend(tmp_path / "memory.json")
    second.backend_warning = None
    second.data = {}
    second.load()

    assert second.get("cwd") == str(tmp_path)
    assert second.get("last_repo") == "/workspace/project"
    assert second.recent_history("tool")[0]["payload"]["name"] == "git_status"
    assert second.recent_history("note")[0]["payload"]["text"] == "remember this"


@pytest.mark.skipif(not os.environ.get("TEST_MEMORY_DATABASE_URL"), reason="PostgreSQL integration URL not configured")
def test_postgres_concurrent_sessions_preserve_independent_keys_and_events():
    import uuid

    dsn = os.environ["TEST_MEMORY_DATABASE_URL"]
    namespace = "test-" + uuid.uuid4().hex
    backends = [memory.PostgresMemoryBackend(dsn, namespace) for _ in range(8)]
    sessions = []
    for backend in backends:
        session = memory.Memory.__new__(memory.Memory)
        session.backend = backend
        session.backend_warning = None
        session.data = {"cwd": None, "recent_tools": [], "notes": []}
        session.load()
        sessions.append(session)

    def write(index: int) -> None:
        session = sessions[index % len(sessions)]
        session.set(f"key-{index}", {"value": index})
        session.record_tool(f"tool-{index}")

    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(write, range(64)))

        loaded = backends[0].load()
        events = backends[0].recent_history("tool", 100)
        assert len([key for key in loaded if key.startswith("key-")]) == 64
        assert len(events) == 64
        assert {row["payload"]["name"] for row in events} == {f"tool-{i}" for i in range(64)}
    finally:
        with backends[0]._connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM memory_kv WHERE namespace = %s", (namespace,))
                cur.execute("DELETE FROM memory_history WHERE namespace = %s", (namespace,))



def test_postgres_memory_reads_updates_from_another_session():
    class SharedBackend(memory.MemoryBackend):
        shared = True
        state = {}

        def load(self):
            return dict(self.state)

        def save(self, data):
            self.state.update(data)

        def append_history(self, kind, payload):
            return None

        def recent_history(self, kind=None, limit=20):
            return []

        def close(self):
            return None

    first = memory.Memory.__new__(memory.Memory)
    first.backend = SharedBackend()
    first.backend_warning = None
    first.data = {"last_repo": None}

    second = memory.Memory.__new__(memory.Memory)
    second.backend = SharedBackend()
    second.backend_warning = None
    second.data = {"last_repo": None}

    first.set("last_repo", "/workspace/project")
    assert second.get("last_repo") == "/workspace/project"
