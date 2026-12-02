"""Configuration loading and runtime paths for Open Co-Work."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_DIR = ROOT
XDG_DATA_HOME = Path(
    os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")
).expanduser()
ENV_FILE = ROOT / ".env" if (ROOT / ".env").exists() else Path.cwd() / ".env"


def _resolve_data_dir() -> Path:
    configured = os.environ.get("OPEN_COWORK_DATA_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    if (ROOT / ".git").exists() or (ROOT / ".open-cowork").exists():
        return ROOT / ".open-cowork"
    return XDG_DATA_HOME / "open-cowork"


DATA_DIR = _resolve_data_dir()
LOG_DIR = DATA_DIR / "logs"
AUDIT_LOG = LOG_DIR / "audit.log"


def refresh_paths() -> None:
    """Re-resolve environment-dependent paths after loading the .env file."""
    global DATA_DIR, LOG_DIR, AUDIT_LOG
    DATA_DIR = _resolve_data_dir()
    LOG_DIR = DATA_DIR / "logs"
    AUDIT_LOG = LOG_DIR / "audit.log"

DEFAULT_ORDER = "groq,gemini,cerebras,ollama,openrouter"


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:]
        key, _, val = line.partition("=")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        out[key.strip()] = val
    return out


def load_env(path: Path = ENV_FILE) -> bool:
    if not path.exists():
        return False
    for key, val in _parse_env_file(path).items():
        if val != "" and key not in os.environ:
            os.environ[key] = val
    refresh_paths()
    return True


def _bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None or val.strip() == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def _list(name: str, default: str) -> tuple[str, ...]:
    raw = os.environ.get(name, "").strip() or default
    return tuple(item.strip().lower() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Config:
    llm_order: tuple[str, ...]
    llm_primary: str
    complexity_routing: bool
    llm_timeout: float
    llm_local_timeout: float
    cooldown_seconds: float
    health_ttl: float
    openrouter_allow_paid: bool
    git_username: str
    git_token: str
    git_save_plaintext: bool
    git_cred_hosts: tuple[str, ...]
    disk_threshold: float
    mem_threshold: float
    watch_interval: float
    memory_backend: str
    memory_database_url: str
    memory_namespace: str

    def __repr__(self) -> str:
        return (
            f"Config(order={self.llm_order}, primary={self.llm_primary!r}, "
            f"memory={self.memory_backend!r}, ...)"
        )


def get_config() -> Config:
    return Config(
        llm_order=_list("LLM_ORDER", DEFAULT_ORDER),
        llm_primary=os.environ.get("LLM_PRIMARY", "").strip().lower(),
        complexity_routing=_bool("LLM_COMPLEXITY_ROUTING", True),
        llm_timeout=_float("LLM_TIMEOUT", 5.0),
        llm_local_timeout=_float("LLM_LOCAL_TIMEOUT", 120.0),
        cooldown_seconds=_float("LLM_COOLDOWN", 30.0),
        health_ttl=_float("LLM_HEALTH_TTL", 60.0),
        openrouter_allow_paid=_bool("OPENROUTER_ALLOW_PAID", False),
        git_username=os.environ.get("GIT_USERNAME", "").strip(),
        git_token=os.environ.get("GIT_TOKEN", "").strip(),
        git_save_plaintext=_bool("GIT_SAVE_PLAINTEXT", False),
        git_cred_hosts=_list("GIT_CRED_HOSTS", "github.com,gitlab.com,bitbucket.org"),
        disk_threshold=_float("WATCH_DISK_PCT", 90.0),
        mem_threshold=_float("WATCH_MEM_PCT", 90.0),
        watch_interval=_float("WATCH_INTERVAL", 60.0),
        memory_backend=os.environ.get("MEMORY_BACKEND", "json").strip().lower() or "json",
        memory_database_url=os.environ.get("MEMORY_DATABASE_URL", "").strip(),
        memory_namespace=os.environ.get("MEMORY_NAMESPACE", "").strip(),
    )
