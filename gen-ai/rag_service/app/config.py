"""Konfigurasi terpusat layanan RAG Bangjun Bot."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
RAG_SERVICE_DIR = APP_DIR.parent
GEN_AI_DIR = RAG_SERVICE_DIR.parent

# Muat .env di rag_service/.env jika tersedia
load_dotenv(RAG_SERVICE_DIR / ".env")


def sync_pg_env_from_database_url(database_url: str | None = None) -> None:
    """Ekstrak PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD dari DATABASE_URL
    agar binary googleapis/mcp-toolbox dapat membaca environment variable standar."""
    url = (database_url or os.getenv("DATABASE_URL", "")).strip()
    if not url:
        return
    parsed = urlparse(url)
    if not parsed.scheme.startswith("postgres"):
        return

    if parsed.hostname:
        os.environ["PGHOST"] = parsed.hostname
    if parsed.port:
        os.environ["PGPORT"] = str(parsed.port)
    elif not os.getenv("PGPORT"):
        os.environ["PGPORT"] = "5432"

    dbname = parsed.path.lstrip("/")
    if dbname:
        os.environ["PGDATABASE"] = dbname
    if parsed.username:
        os.environ["PGUSER"] = unquote(parsed.username)
    if parsed.password is not None:
        os.environ["PGPASSWORD"] = unquote(parsed.password)

    qs = parse_qs(parsed.query)
    if "sslmode" in qs and qs["sslmode"] and not os.getenv("PGSSLMODE"):
        os.environ["PGSSLMODE"] = qs["sslmode"][0]
    elif not os.getenv("PGSSLMODE"):
        # Neon Serverless memerlukan require, localhost default disable
        host = os.environ.get("PGHOST", "127.0.0.1")
        os.environ["PGSSLMODE"] = "disable" if host in ("localhost", "127.0.0.1") else "require"


@dataclass(frozen=True)
class Settings:
    genai_api_key: str
    google_api_key: str
    gemini_model: str
    gemini_embedding_model: str
    database_url: str
    mcp_toolbox_url: str
    auto_start_mcp_toolbox: bool
    agent_timeout_seconds: float
    owner_whatsapp_display: str
    cache_enabled: bool = True
    cache_ttl_seconds: int = 600
    cache_dynamic_menu_ttl_seconds: int = 300
    cache_max_entries: int = 256

    @classmethod
    def from_env(cls) -> "Settings":
        sync_pg_env_from_database_url()
        google_key = os.getenv("GOOGLE_API_KEY", "").strip()
        if google_key and not os.getenv("GEMINI_API_KEY"):
            os.environ["GEMINI_API_KEY"] = google_key
        return cls(
            genai_api_key=os.getenv("GENAI_API_KEY", "").strip(),
            google_api_key=google_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
            gemini_embedding_model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip(),
            database_url=os.getenv("DATABASE_URL", "").strip(),
            mcp_toolbox_url=os.getenv("MCP_TOOLBOX_URL", "http://127.0.0.1:5000").strip().rstrip("/"),
            auto_start_mcp_toolbox=os.getenv("AUTO_START_MCP_TOOLBOX", "true").strip().lower() in ("1", "true", "yes"),
            agent_timeout_seconds=float(os.getenv("AGENT_TIMEOUT_SECONDS", "12.0")),
            owner_whatsapp_display=os.getenv("OWNER_WHATSAPP_DISPLAY", "0823-4465-4743").strip(),
            cache_enabled=os.getenv("CACHE_ENABLED", "true").strip().lower() in ("1", "true", "yes"),
            cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "600")),
            cache_dynamic_menu_ttl_seconds=int(os.getenv("CACHE_DYNAMIC_MENU_TTL_SECONDS", "300")),
            cache_max_entries=int(os.getenv("CACHE_MAX_ENTRIES", "256")),
        )
