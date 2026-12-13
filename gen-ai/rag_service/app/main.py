"""FastAPI Entrypoint — Layanan Chatbot RAG Kedai Bangjun (Bangjun Digital Hub).

Mematuhi penuh kontrak integrasi pada docs/GENAI_INTEGRATION_CONTRACT.md:
- POST /chat
  Header: X-API-Key (opsional bila GENAI_API_KEY kosong, wajib bila GENAI_API_KEY diisi)
  Body:   {"message": "Apa menu terlaris di Kedai Bangjun?"}
  200 OK: {"intent": "tanya_menu", "confidence": 0.95, "answer": "...", "escalate": false}
- GET /health
  Pemeriksaan status model IndoBERTweet, konektivitas MCP Toolbox, dan konfigurasi Gemini.
"""
from __future__ import annotations

import asyncio
import hmac
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Response, Security, status
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, field_validator

from . import prompts
from .agents import BangjunAdkService, UpstreamAiError
from .cache import PopularAnswerCache
from .config import Settings
from .router import IntentRouter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("bangjun.rag.api")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    description="API Key internal dari Express Backend (`GENAI_API_KEY`).",
)


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        description="Pesan pertanyaan atau keluhan pelanggan Kedai Bangjun (1-300 karakter).",
        examples=["Menu andalannya apa bang?"],
    )

    @field_validator("message")
    @classmethod
    def validate_and_trim_message(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Pesan harus berupa teks string.")
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Pesan tidak boleh kosong atau hanya berisi spasi.")
        if len(trimmed) > 300:
            raise ValueError("Pesan maksimal 300 karakter.")
        return trimmed


class ChatResponse(BaseModel):
    intent: str = Field(
        ...,
        description="Label intent hasil klasifikasi router (tanya_menu, tanya_toko, keluhan, ulasan, pesan, lainnya, klarifikasi).",
        examples=["tanya_menu"],
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Skor kepercayaan terkalibrasi (0.0 - 1.0) dari model IndoBERTweet.",
        examples=[0.9642],
    )
    answer: str = Field(
        ...,
        description="Teks jawaban asisten untuk ditampilkan kepada pelanggan (plain text).",
        examples=[
            "Menu andalan Kedai Bangjun antara lain Chicken Katsu + Nasi (Rp15.000) dan Chicken Pokpok + Nasi (Rp15.000) dengan 11 pilihan saus."
        ],
    )
    escalate: bool = Field(
        default=False,
        description="Bernilai true khusus untuk keluhan pelanggan agar backend merakit tautan eskalasi WhatsApp pemilik.",
        examples=[False],
    )


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])
    router_loaded: bool = Field(..., examples=[True])
    mcp_toolbox_reachable: bool = Field(..., examples=[True])
    gemini_configured: bool = Field(..., examples=[True])
    gemini_model: str = Field(..., examples=["gemini-2.5-flash"])
    prompt_version: str = Field(..., examples=[prompts.PROMPT_VERSION])
    cache_enabled: bool = Field(default=True, examples=[True])
    cache_entries: int = Field(default=0, examples=[12])
    cache_hits: int = Field(default=0, examples=[40])
    cache_misses: int = Field(default=0, examples=[15])


class ServiceContainer:
    """State aplikasi yang dapat di-override dengan mudah pada saat automated testing."""

    def __init__(
        self,
        settings: Settings | None = None,
        router: IntentRouter | None = None,
        adk_service: BangjunAdkService | None = None,
        answer_cache: PopularAnswerCache | None = None,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.router = router or IntentRouter(owner_wa_display=self.settings.owner_whatsapp_display)
        self.adk_service = adk_service or BangjunAdkService(self.settings)
        self.answer_cache = answer_cache or PopularAnswerCache(
            enabled=self.settings.cache_enabled,
            ttl_seconds=self.settings.cache_ttl_seconds,
            dynamic_menu_ttl_seconds=self.settings.cache_dynamic_menu_ttl_seconds,
            max_entries=self.settings.cache_max_entries,
        )


def create_app(container: ServiceContainer | None = None) -> FastAPI:
    svc = container or ServiceContainer()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Warm-up IndoBERTweet saat startup agar request pertama tidak terkena cold-start lambat
        try:
            await asyncio.to_thread(lambda: svc.router.classifier)
            logger.info("Model router IndoBERTweet siap melayani request.")
        except Exception as exc:
            logger.warning("Warm-up IndoBERTweet tertunda: %s", exc)

        # Jalankan server MCP Toolbox secara otomatis jika belum menyala
        await asyncio.to_thread(svc.adk_service.toolbox_manager.ensure_started)
        yield
        await svc.adk_service.aclose()

    app = FastAPI(
        title="Bangjun Bot — Gen AI RAG Service",
        description=(
            "Layanan REST API Asisten Pelanggan Kedai Bangjun (Capstone Asah 2026 — Tim A26-CS167).\n\n"
            "Arsitektur: **IndoBERTweet Calibrated Router** → **Sub-Router Ulasan** → "
            "**Google ADK (`MenuAgent` & `StoreInfoAgent`)** → **MCP Toolbox (`googleapis/mcp-toolbox`)** → "
            "**PostgreSQL (`pgvector` + Live `menu_items`)**."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.container = svc

    def verify_api_key(x_api_key: str | None = Security(api_key_header)) -> None:
        expected = app.state.container.settings.genai_api_key
        if not expected:
            return
        if not x_api_key or not hmac.compare_digest(x_api_key, expected):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Header X-API-Key tidak valid atau tidak disertakan.",
            )

    @app.get(
        "/health",
        response_model=HealthResponse,
        tags=["System"],
        summary="Cek kesehatan model router, MCP Toolbox, dan konfigurasi LLM",
    )
    async def health_check() -> HealthResponse:
        c: ServiceContainer = app.state.container
        router_ok = c.router._classifier is not None
        if not router_ok:
            try:
                await asyncio.to_thread(lambda: c.router.classifier)
                router_ok = True
            except Exception:
                router_ok = False

        gemini_ok = bool(
            c.settings.google_api_key
            and c.settings.google_api_key != "your_gemini_api_key_here"
        )
        mcp_ok = await asyncio.to_thread(c.adk_service.toolbox_manager.is_reachable)
        c_stats = c.answer_cache.stats()
        return HealthResponse(
            status="ok" if router_ok else "degraded",
            router_loaded=router_ok,
            mcp_toolbox_reachable=mcp_ok,
            gemini_configured=gemini_ok,
            gemini_model=c.settings.gemini_model,
            prompt_version=prompts.PROMPT_VERSION,
            cache_enabled=c_stats["enabled"],
            cache_entries=c_stats["entries"],
            cache_hits=c_stats["hits"],
            cache_misses=c_stats["misses"],
        )

    @app.post(
        "/chat",
        response_model=ChatResponse,
        tags=["Chat"],
        summary="Proses pesan pelanggan Kedai Bangjun (Intent Routing + Agentic RAG + Smart Operational + Cache)",
        responses={
            401: {"description": "X-API-Key tidak valid"},
            422: {"description": "Input pesan kosong atau melebihi 300 karakter"},
            503: {"description": "Layanan LLM / MCP sedang tidak tersedia"},
            504: {"description": "Batas waktu tunggu LLM / MCP terlampaui"},
        },
    )
    async def chat_endpoint(
        payload: ChatRequest,
        response: Response,
        _auth: None = Depends(verify_api_key),
    ) -> Any:
        t0 = time.perf_counter()
        c: ServiceContainer = app.state.container

        # 0. Cek cache jawaban populer (otomatis BYPASS untuk query real-time: buka/tutup, dapur, stok)
        cached, cache_policy = c.answer_cache.get(payload.message)
        if cached is not None:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            response.headers["X-Cache"] = "HIT"
            response.headers["X-Cache-Policy"] = cached.policy
            response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
            return ChatResponse(
                intent=cached.intent,
                confidence=cached.confidence,
                answer=cached.answer,
                escalate=cached.escalate,
            )

        # 1. Klasifikasi & routing via IndoBERTweet terkalibrasi + operational guardrails
        decision = await asyncio.to_thread(c.router.route, payload.message)

        # 2. Jalur deterministik tanpa LLM (keluhan, ulasan positif, pesan, lainnya/OOC, klarifikasi)
        if decision.target == "direct_reply":
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            response.headers["X-Cache"] = "BYPASS"
            response.headers["X-Cache-Policy"] = "direct_reply"
            response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
            return ChatResponse(
                intent=decision.intent,
                confidence=decision.confidence,
                answer=decision.direct_answer or "",
                escalate=decision.escalate,
            )

        # 3. Jalur Agentic RAG via Google ADK + MCP Toolbox (tanya_menu / tanya_toko)
        try:
            answer = await c.adk_service.ask(decision.target, payload.message)
        except UpstreamAiError as exc:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return JSONResponse(
                status_code=exc.status_code,
                headers={
                    "X-Cache": "BYPASS",
                    "X-Response-Time-Ms": f"{elapsed_ms:.2f}",
                },
                content={
                    "error": {
                        "code": "GENAI_TIMEOUT" if exc.status_code == 504 else "GENAI_UNAVAILABLE",
                        "message": str(exc),
                    }
                },
            )

        # 4. Simpan ke cache berjenjang bila bukan query real-time
        stored_policy = c.answer_cache.set(
            payload.message,
            intent=decision.intent,
            confidence=decision.confidence,
            answer=answer,
            escalate=False,
            normalized_text=decision.normalized_text,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        response.headers["X-Cache"] = "BYPASS" if (cache_policy == "bypass" or stored_policy == "bypass") else "MISS"
        response.headers["X-Cache-Policy"] = stored_policy
        response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"

        return ChatResponse(
            intent=decision.intent,
            confidence=decision.confidence,
            answer=answer,
            escalate=False,
        )

    return app


app = create_app()
