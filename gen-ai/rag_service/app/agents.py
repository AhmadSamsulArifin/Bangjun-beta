"""Orkestrasi Multi-Agent Google ADK + Server googleapis/mcp-toolbox untuk Bangjun Bot."""
from __future__ import annotations

import asyncio
import logging
import re
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from google.adk.agents import Agent
from google.adk.runners import InMemoryRunner
from google.genai import types
from toolbox_adk import ToolboxToolset

from . import operational, prompts
from .config import RAG_SERVICE_DIR, Settings, sync_pg_env_from_database_url

logger = logging.getLogger("bangjun.rag.agents")

TOOLS_YAML_PATH = RAG_SERVICE_DIR / "mcp" / "tools.yaml"
LOCAL_WIN_TOOLBOX = RAG_SERVICE_DIR / "bin" / "toolbox.exe"
LOCAL_NIX_TOOLBOX = RAG_SERVICE_DIR / "bin" / "toolbox"


class UpstreamAiError(RuntimeError):
    """Galat terkontrol saat LLM API atau MCP Toolbox tidak tersedia / kuota habis."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.status_code = status_code


def _is_tcp_open(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _clean_plain_text_for_ui(text: str) -> str:
    """Bersihkan sisa pemformatan Markdown (**bold**, `code`) agar rapi di <span> ChatBot.jsx."""
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^\)]+)\)", r"\1 (\2)", cleaned)
    return cleaned.strip()


class McpToolboxProcessManager:
    """Pengelola proses lokal binary googleapis/mcp-toolbox."""

    def __init__(self, settings: Settings, tools_file: Path = TOOLS_YAML_PATH) -> None:
        self.settings = settings
        self.tools_file = tools_file
        parsed = urlparse(settings.mcp_toolbox_url)
        self.host = parsed.hostname or "127.0.0.1"
        self.port = parsed.port or 5000
        self._proc: subprocess.Popen[bytes] | None = None

    def is_reachable(self) -> bool:
        return _is_tcp_open(self.host, self.port, timeout=0.5)

    def resolve_binary(self) -> str | None:
        if LOCAL_WIN_TOOLBOX.exists():
            return str(LOCAL_WIN_TOOLBOX)
        if LOCAL_NIX_TOOLBOX.exists():
            return str(LOCAL_NIX_TOOLBOX)
        return shutil.which("toolbox")

    def ensure_started(self, wait_seconds: float = 6.0) -> bool:
        """Jalankan binary toolbox jika belum aktif dan konfigurasi mengizinkan."""
        if self.is_reachable():
            return True
        if not self.settings.auto_start_mcp_toolbox:
            return False
        if not self.settings.google_api_key or self.settings.google_api_key == "your_gemini_api_key_here":
            logger.warning("GOOGLE_API_KEY belum diisi; lewati auto-start MCP Toolbox.")
            return False

        binary = self.resolve_binary()
        if not binary:
            logger.warning("Binary googleapis/mcp-toolbox tidak ditemukan di bin/ atau PATH.")
            return False

        sync_pg_env_from_database_url(self.settings.database_url)
        cmd = [
            binary,
            "--config",
            str(self.tools_file),
            "--address",
            self.host,
            "--port",
            str(self.port),
        ]
        logger.info("Menjalankan MCP Toolbox: %s", " ".join(cmd))
        self._proc = subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        deadline = time.monotonic() + wait_seconds
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                err_out = b""
                if self._proc.stderr:
                    err_out = self._proc.stderr.read()
                logger.error(
                    "MCP Toolbox berhenti lebih awal (exit=%s): %s",
                    self._proc.returncode,
                    err_out.decode("utf-8", errors="replace"),
                )
                self._proc = None
                return False
            if self.is_reachable():
                logger.info("MCP Toolbox siap di %s:%s", self.host, self.port)
                return True
            time.sleep(0.25)

        logger.warning("MCP Toolbox belum merespons dalam %.1fs.", wait_seconds)
        return self.is_reachable()

    def stop(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            logger.info("Menghentikan proses MCP Toolbox...")
            self._proc.terminate()
            try:
                self._proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None


class BangjunAdkService:
    """Layanan eksekusi MenuAgent dan StoreInfoAgent berbasis Google ADK + ToolboxToolset."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.toolbox_manager = McpToolboxProcessManager(settings)
        self._menu_runner: InMemoryRunner | None = None
        self._store_runner: InMemoryRunner | None = None
        self._menu_toolset: ToolboxToolset | None = None
        self._store_toolset: ToolboxToolset | None = None

    def _ensure_runners(self) -> None:
        if self._menu_runner is not None and self._store_runner is not None:
            return

        gen_cfg = types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=420,
        )

        self._menu_toolset = ToolboxToolset(
            server_url=self.settings.mcp_toolbox_url,
            toolset_name="menu_toolset",
        )
        self._store_toolset = ToolboxToolset(
            server_url=self.settings.mcp_toolbox_url,
            toolset_name="store_toolset",
        )

        menu_agent = Agent(
            name="bangjun_menu_agent",
            description="Spesialis informasi menu, harga, ketersediaan, 11 varian saus, best seller transaksi, dan budget builder Kedai Bangjun.",
            model=self.settings.gemini_model,
            instruction=prompts.build_menu_agent_instruction(self.settings.owner_whatsapp_display),
            tools=[self._menu_toolset],
            generate_content_config=gen_cfg,
        )
        store_agent = Agent(
            name="bangjun_store_agent",
            description="Spesialis status buka/tutup live WITA, kesibukan dapur real-time, jam operasional, lokasi, pembayaran, fasilitas, dan FAQ Kedai Bangjun.",
            model=self.settings.gemini_model,
            instruction=prompts.build_store_agent_instruction(self.settings.owner_whatsapp_display),
            tools=[self._store_toolset, operational.get_live_store_status_wita],
            generate_content_config=gen_cfg,
        )

        self._menu_runner = InMemoryRunner(agent=menu_agent, app_name="bangjun_menu_app")
        self._store_runner = InMemoryRunner(agent=store_agent, app_name="bangjun_store_app")

    async def _run_once(
        self,
        runner: InMemoryRunner,
        user_message: str,
    ) -> str:
        user_id = "bangjun_customer"
        session_id = str(uuid.uuid4())
        await runner.session_service.create_session(
            app_name=runner.app_name,
            user_id=user_id,
            session_id=session_id,
        )
        content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)],
        )

        final_chunks: list[str] = []
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                for part in event.content.parts:
                    if getattr(part, "text", None):
                        final_chunks.append(part.text)

        answer = _clean_plain_text_for_ui(" ".join(final_chunks))
        if not answer:
            raise UpstreamAiError("Model tidak menghasilkan teks jawaban.", status_code=503)
        return answer

    async def ask(
        self,
        target: Literal["menu_agent", "store_agent"],
        user_message: str,
    ) -> str:
        if not self.settings.google_api_key or self.settings.google_api_key == "your_gemini_api_key_here":
            raise UpstreamAiError(
                "Kredensial GOOGLE_API_KEY belum dikonfigurasi pada layanan Gen AI.",
                status_code=503,
            )

        if not self.toolbox_manager.is_reachable():
            started = await asyncio.to_thread(self.toolbox_manager.ensure_started)
            if not started:
                raise UpstreamAiError(
                    "Server MCP Toolbox belum aktif atau tidak terjangkau.",
                    status_code=503,
                )

        self._ensure_runners()
        runner = self._menu_runner if target == "menu_agent" else self._store_runner
        assert runner is not None

        try:
            return await asyncio.wait_for(
                self._run_once(runner, user_message),
                timeout=self.settings.agent_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            logger.warning("Eksekusi ADK Agent (%s) melebihi batas %.1fs.", target, self.settings.agent_timeout_seconds)
            raise UpstreamAiError(
                "Layanan AI membutuhkan waktu terlalu lama untuk merespons.",
                status_code=504,
            ) from exc
        except UpstreamAiError:
            raise
        except Exception as exc:
            logger.exception("Kegagalan saat menjalankan ADK Agent (%s): %s", target, exc)
            raise UpstreamAiError(
                "Layanan AI generatif sedang mengalami gangguan atau batas kuota tercapai.",
                status_code=503,
            ) from exc

    async def aclose(self) -> None:
        for toolset in (self._menu_toolset, self._store_toolset):
            if toolset is not None and hasattr(toolset, "close"):
                try:
                    res = toolset.close()
                    if asyncio.iscoroutine(res):
                        await res
                except Exception:
                    pass
        await asyncio.to_thread(self.toolbox_manager.stop)
