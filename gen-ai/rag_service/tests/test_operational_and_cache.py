"""Pengujian Smart Operational Assistant:
1. Status Buka-Tutup Live zona waktu Asia/Makassar (WITA) lintas hari & timezone.
2. Tiered TTL + LRU PopularAnswerCache (canonical key, bypass real-time, expiry, LRU, latensi < 100 ms).
3. Routing Smart Operational Guardrails (budget builder, best seller, kesibukan dapur, keamanan keluhan & OOC).
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Literal

import pytest
from fastapi.testclient import TestClient

from rag_service.app.agents import BangjunAdkService, UpstreamAiError
from rag_service.app.cache import PopularAnswerCache, canonicalize_cache_key, classify_cache_policy
from rag_service.app.config import Settings
from rag_service.app.main import ServiceContainer, create_app
from rag_service.app.operational import (
    compute_live_store_status,
    get_live_store_status_wita,
    get_wita_tz,
)
from rag_service.app.router import IntentRouter

HEADERS = {"X-API-Key": "test-secret-key"}


# ==============================================================================
# 1. Status Buka-Tutup Live (WITA / Asia/Makassar)
# ==============================================================================


def test_live_store_status_wita_boundaries_all_days():
    wita = get_wita_tz()

    # Senin 07:30 WITA -> sebelum buka (buka hari ini 08:00)
    s_mon_early = compute_live_store_status(datetime(2026, 4, 6, 7, 30, tzinfo=wita))
    assert s_mon_early["is_open"] is False
    assert s_mon_early["status_label"] == "TUTUP"
    assert s_mon_early["current_day"] == "Senin"
    assert s_mon_early["next_open_day"] == "hari ini (Senin)"
    assert s_mon_early["next_open_time_wita"] == "08:00 WITA"
    assert "sedang TUTUP" in s_mon_early["summary_text"]

    # Senin 08:00 WITA -> tepat jam buka
    s_mon_open = compute_live_store_status(datetime(2026, 4, 6, 8, 0, tzinfo=wita))
    assert s_mon_open["is_open"] is True
    assert s_mon_open["status_label"] == "BUKA"
    assert s_mon_open["today_close_time"] == "21:00"

    # Senin 20:59 WITA -> masih buka (1 menit lagi tutup)
    s_mon_almost = compute_live_store_status(datetime(2026, 4, 6, 20, 59, tzinfo=wita))
    assert s_mon_almost["is_open"] is True
    assert s_mon_almost["minutes_until_close"] == 1

    # Senin 21:00 WITA -> sudah tutup, buka lagi besok (Selasa) 08:00
    s_mon_closed = compute_live_store_status(datetime(2026, 4, 6, 21, 0, tzinfo=wita))
    assert s_mon_closed["is_open"] is False
    assert s_mon_closed["next_open_day"] == "besok (Selasa)"
    assert s_mon_closed["next_open_time_wita"] == "08:00 WITA"

    # Selasa 21:30 WITA -> tutup, buka besok (Rabu) pukul 07:00 WITA (Rabu buka lebih pagi)
    s_tue_late = compute_live_store_status(datetime(2026, 4, 7, 21, 30, tzinfo=wita))
    assert s_tue_late["is_open"] is False
    assert s_tue_late["next_open_day"] == "besok (Rabu)"
    assert s_tue_late["next_open_time_wita"] == "07:00 WITA"

    # Kamis 22:15 WITA -> tutup, buka besok (Jumat) pukul 09:00 WITA
    s_thu_late = compute_live_store_status(datetime(2026, 4, 9, 22, 15, tzinfo=wita))
    assert s_thu_late["is_open"] is False
    assert s_thu_late["next_open_day"] == "besok (Jumat)"
    assert s_thu_late["next_open_time_wita"] == "09:00 WITA"

    # Minggu 23:55 WITA -> masih buka sampai 23:59 WITA
    s_sun_open = compute_live_store_status(datetime(2026, 4, 12, 23, 55, tzinfo=wita))
    assert s_sun_open["is_open"] is True
    assert s_sun_open["today_close_time"] == "23:59"

    # Minggu 23:59 WITA -> tutup, buka besok (Senin) pukul 08:00 WITA
    s_sun_closed = compute_live_store_status(datetime(2026, 4, 12, 23, 59, tzinfo=wita))
    assert s_sun_closed["is_open"] is False
    assert s_sun_closed["next_open_day"] == "besok (Senin)"
    assert s_sun_closed["next_open_time_wita"] == "08:00 WITA"


def test_live_store_status_converts_utc_and_wib_to_wita():
    # Senin 2026-04-06 00:30 UTC == 08:30 WITA -> BUKA
    utc_dt = datetime(2026, 4, 6, 0, 30, tzinfo=timezone.utc)
    res_utc = compute_live_store_status(utc_dt)
    assert res_utc["current_time_wita"] == "08:30"
    assert res_utc["is_open"] is True

    # Senin 2026-04-06 20:30 WIB (UTC+7) == 21:30 WITA -> TUTUP
    wib_tz = timezone(timedelta(hours=7))
    wib_dt = datetime(2026, 4, 6, 20, 30, tzinfo=wib_tz)
    res_wib = compute_live_store_status(wib_dt)
    assert res_wib["current_time_wita"] == "21:30"
    assert res_wib["is_open"] is False

    # Pemanggilan tool ADK langsung tanpa argumen harus selalu valid
    live = get_live_store_status_wita()
    assert live["timezone"] == "Asia/Makassar (WITA)"
    assert live["status_label"] in ("BUKA", "TUTUP")
    assert "Kedai Bangjun" in live["summary_text"]


# ==============================================================================
# 2. Tiered TTL + LRU Cache Unit Tests
# ==============================================================================


def test_cache_canonical_key_and_policy_classification():
    assert canonicalize_cache_key("Harga Nasgor Katsu brp???") == canonicalize_cache_key(
        "harga nasi goreng katsu berapa"
    )

    # Real-time volatile -> BYPASS
    for q in [
        "Sekarang Kedai Bangjun lagi buka nggak?",
        "Kedai masih buka jam segini?",
        "Buka lagi jam berapa?",
        "Lagi rame nggak di kedai?",
        "Masaknya lama nggak sekarang?",
        "Antrean dapur lagi padat ga?",
        "Chicken katsu masih ready atau habis?",
    ]:
        assert classify_cache_policy(q) == "bypass", f"Seharusnya bypass: {q}"

    # Dynamic menu -> dynamic_menu (TTL 5 menit)
    for q in [
        "Menu best seller bulan ini apa?",
        "Menu paling laris apa bang?",
        "Punya Rp25.000 buat kenyang + camilan",
        "Budget 20rb dapat apa aja?",
        "Rekomendasi paket hemat mahasiswa",
    ]:
        assert classify_cache_policy(q) == "dynamic_menu", f"Seharusnya dynamic_menu: {q}"

    # Static / semi-static menu & FAQ -> standard (TTL 10 menit)
    for q in [
        "Pilihan saus ada apa saja?",
        "Alamat Kedai Bangjun di mana?",
        "Bayarnya bisa pakai QRIS nggak?",
        "Harga nasi goreng katsu berapa?",
        "Jam buka hari Minggu jam berapa?",
    ]:
        assert classify_cache_policy(q) == "standard", f"Seharusnya standard: {q}"


def test_cache_tiered_ttl_expiry_and_lru_eviction():
    now_box = [1000.0]
    cache = PopularAnswerCache(
        enabled=True,
        ttl_seconds=600,
        dynamic_menu_ttl_seconds=300,
        max_entries=2,
        clock=lambda: now_box[0],
    )

    # Simpan 1 entry standard (TTL 600s) & 1 entry dynamic_menu (TTL 300s)
    p1 = cache.set("Pilihan saus ada apa saja?", intent="tanya_menu", confidence=0.96, answer="Ada 11 saus.")
    p2 = cache.set("Menu best seller apa?", intent="tanya_menu", confidence=0.94, answer="Chicken Katsu + Nasi.")
    assert p1 == "standard"
    assert p2 == "dynamic_menu"

    # Di t + 299s keduanya masih valid
    now_box[0] = 1299.0
    hit_dyn, _ = cache.get("menu best seller apa??")
    assert hit_dyn is not None and hit_dyn.answer == "Chicken Katsu + Nasi."

    # Di t + 300s entry dynamic_menu kedaluwarsa, sedangkan standard masih hidup
    now_box[0] = 1300.0
    miss_dyn, _ = cache.get("Menu best seller apa?")
    assert miss_dyn is None
    hit_std, _ = cache.get("pilihan saus ada apa saja")
    assert hit_std is not None and hit_std.answer == "Ada 11 saus."

    # Di t + 600s entry standard ikut kedaluwarsa
    now_box[0] = 1600.0
    miss_std, _ = cache.get("Pilihan saus ada apa saja?")
    assert miss_std is None

    # Uji LRU eviction (max_entries = 2)
    cache.set("Alamat kedainya di mana?", intent="tanya_toko", confidence=0.95, answer="Jl. Belatuk III.")
    cache.set("Bisa bayar QRIS?", intent="tanya_toko", confidence=0.95, answer="Bisa tunai & QRIS.")
    # Akses entry pertama agar menjadi Most Recently Used
    assert cache.get("Alamat kedainya di mana?")[0] is not None
    # Tambah entry ketiga -> harus mengusir "Bisa bayar QRIS?"
    cache.set("Daftar menu mie apa saja?", intent="tanya_menu", confidence=0.95, answer="Mie Bangjades dll.")
    assert cache.get("Alamat kedainya di mana?")[0] is not None
    assert cache.get("Bisa bayar QRIS?")[0] is None
    assert cache.get("Daftar menu mie apa saja?")[0] is not None

    # Eskalasi keluhan & query real-time TIDAK boleh pernah disimpan ke cache
    assert cache.set("Sekarang buka nggak?", intent="tanya_toko", confidence=0.98, answer="Buka") == "bypass"
    assert cache.set("Keluhan saya", intent="keluhan", confidence=0.98, answer="Hubungi WA", escalate=True) == "bypass"


# ==============================================================================
# 3. End-to-End FastAPI Integration: Cache Latency < 100 ms + Routing Guardrails
# ==============================================================================


class OperationalStubAdkService(BangjunAdkService):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.calls: list[tuple[str, str]] = []
        self.fail_mode: Literal["none", "timeout", "unavailable"] = "none"

    async def ask(self, target: Literal["menu_agent", "store_agent"], user_message: str) -> str:
        self.calls.append((target, user_message))
        if self.fail_mode == "timeout":
            raise UpstreamAiError("Simulasi timeout.", status_code=504)
        if self.fail_mode == "unavailable":
            raise UpstreamAiError("Simulasi unavailable.", status_code=503)
        if target == "menu_agent":
            return "Rekomendasi paket Rp25.000: Chicken Katsu + Nasi (Rp15.000) + Nugget (Rp10.000) pas Rp25.000."
        return "Saat ini Kedai Bangjun sedang buka dan kondisi dapur normal (2 pesanan aktif, estimasi 10-15 menit)."


@pytest.fixture(scope="module")
def shared_router() -> IntentRouter:
    r = IntentRouter(owner_wa_display="0823-4465-4743")
    _ = r.classifier
    return r


@pytest.fixture()
def api_client(shared_router: IntentRouter):
    settings = Settings(
        genai_api_key="test-secret-key",
        google_api_key="dummy-key-for-stub",
        gemini_model="gemini-2.5-flash",
        gemini_embedding_model="gemini-embedding-001",
        database_url="",
        mcp_toolbox_url="http://127.0.0.1:5000",
        auto_start_mcp_toolbox=False,
        agent_timeout_seconds=12.0,
        owner_whatsapp_display="0823-4465-4743",
        cache_enabled=True,
        cache_ttl_seconds=600,
        cache_dynamic_menu_ttl_seconds=300,
        cache_max_entries=128,
    )
    stub = OperationalStubAdkService(settings)
    container = ServiceContainer(settings=settings, router=shared_router, adk_service=stub)
    app = create_app(container)
    with TestClient(app) as client:
        yield client, stub


def test_popular_query_cache_hit_latency_under_100ms(api_client):
    client, stub = api_client
    stub.calls.clear()

    # Request 1 -> MISS, memanggil agent
    r1 = client.post("/chat", headers=HEADERS, json={"message": "Pilihan saus ada apa saja?"})
    assert r1.status_code == 200
    assert r1.headers["X-Cache"] == "MISS"
    assert r1.headers["X-Cache-Policy"] == "standard"
    assert len(stub.calls) == 1

    # Request 2 (variasi huruf besar & tanda tanya) -> HIT, 0 panggilan agent, latensi < 100 ms
    t0 = time.perf_counter()
    r2 = client.post("/chat", headers=HEADERS, json={"message": "PILIHAN SAUS ADA APA SAJA???"})
    wall_ms = (time.perf_counter() - t0) * 1000.0
    assert r2.status_code == 200
    assert r2.headers["X-Cache"] == "HIT"
    assert r2.json() == r1.json()
    assert len(stub.calls) == 1
    assert float(r2.headers["X-Response-Time-Ms"]) < 100.0
    assert wall_ms < 100.0

    # /health melaporkan metrik cache secara transparan
    h = client.get("/health").json()
    assert h["cache_enabled"] is True
    assert h["cache_entries"] >= 1
    assert h["cache_hits"] >= 1


def test_realtime_queries_always_bypass_cache(api_client):
    client, stub = api_client
    stub.calls.clear()

    # Status buka/tutup live WITA -> BYPASS setiap kali
    for _ in range(2):
        res = client.post("/chat", headers=HEADERS, json={"message": "Sekarang Kedai Bangjun lagi buka nggak?"})
        assert res.status_code == 200
        assert res.headers["X-Cache"] == "BYPASS"
        assert res.json()["intent"] == "tanya_toko"
        assert res.json()["escalate"] is False
    assert len(stub.calls) == 2

    # Kesibukan dapur real-time -> BYPASS setiap kali
    for _ in range(2):
        res = client.post("/chat", headers=HEADERS, json={"message": "Lagi rame nggak? Masaknya lama nggak?"})
        assert res.status_code == 200
        assert res.headers["X-Cache"] == "BYPASS"
        assert res.json()["intent"] == "tanya_toko"
        assert res.json()["escalate"] is False
    assert len(stub.calls) == 4


def test_errors_are_never_cached(api_client):
    client, stub = api_client
    stub.calls.clear()

    stub.fail_mode = "unavailable"
    r_fail = client.post("/chat", headers=HEADERS, json={"message": "Harga chicken katsu berapa?"})
    assert r_fail.status_code == 503
    assert r_fail.headers["X-Cache"] == "BYPASS"

    stub.fail_mode = "none"
    r_ok = client.post("/chat", headers=HEADERS, json={"message": "Harga chicken katsu berapa?"})
    assert r_ok.status_code == 200
    assert r_ok.headers["X-Cache"] == "MISS"
    assert len(stub.calls) == 2


@pytest.mark.parametrize(
    "budget_query",
    [
        "punya Rp25.000 buat kenyang + camilan",
        "budget 25rb dapat apa aja?",
        "uang 20 ribu bisa beli makan sama cemilan?",
        "rekomendasi paket hemat dong",
        "paket hemat buat mahasiswa",
        "budget 30 ribu dapet apa?",
    ],
)
def test_budget_builder_queries_route_to_menu_agent(api_client, budget_query: str):
    client, stub = api_client
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": budget_query})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "tanya_menu"
    assert data["escalate"] is False
    assert stub.calls[-1][0] == "menu_agent"
    assert res.headers["X-Cache-Policy"] == "dynamic_menu"


@pytest.mark.parametrize(
    "kitchen_query",
    [
        "lagi rame nggak?",
        "masaknya lama nggak?",
        "dapur lagi sibuk?",
        "antrean dapur lagi padat ga?",
        "estimasi nunggu berapa lama kalau pesan sekarang?",
    ],
)
def test_kitchen_busyness_queries_route_to_store_agent_never_escalate(api_client, kitchen_query: str):
    client, stub = api_client
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": kitchen_query})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "tanya_toko"
    assert data["escalate"] is False
    assert stub.calls[-1][0] == "store_agent"
    assert res.headers["X-Cache"] == "BYPASS"


@pytest.mark.parametrize(
    "complaint_query",
    [
        "Pesanan saya lama banget datangnya!",
        "Udah nunggu lama banget pesanan saya belum datang",
    ],
)
def test_real_slow_order_complaints_still_escalate(api_client, complaint_query: str):
    client, stub = api_client
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": complaint_query})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "keluhan"
    assert data["escalate"] is True
    assert len(stub.calls) == 0


def test_non_food_price_ooc_not_hijacked_by_budget_builder(api_client):
    client, stub = api_client
    stub.calls.clear()

    res = client.post(
        "/chat",
        headers=HEADERS,
        json={"message": "Rekomendasi laptop gaming murah di bawah 10 juta apa bang?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] in ("lainnya", "klarifikasi")
    assert data["escalate"] is False
    assert len(stub.calls) == 0
