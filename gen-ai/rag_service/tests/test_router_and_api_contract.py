"""Pengujian menyeluruh Router IndoBERTweet, Sub-Router Ulasan, >=12 Skenario Out-of-Context,
Kontrak Integrasi Express (docs/GENAI_INTEGRATION_CONTRACT.md), dan Ketahanan Kegagalan Layanan AI."""
from __future__ import annotations

from typing import Literal

import pytest
from fastapi.testclient import TestClient

from rag_service.app.agents import BangjunAdkService, UpstreamAiError
from rag_service.app.config import Settings
from rag_service.app.main import ServiceContainer, create_app
from rag_service.app.router import IntentRouter


class StubAdkService(BangjunAdkService):
    """Pengganti deterministik ADK Runner untuk menguji integrasi router -> agent -> kontrak HTTP
    serta simulasi timeout / gangguan LLM tanpa memerlukan jaringan eksternal."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.calls: list[tuple[str, str]] = []
        self.fail_mode: Literal["none", "timeout", "unavailable"] = "none"

    async def ask(self, target: Literal["menu_agent", "store_agent"], user_message: str) -> str:
        self.calls.append((target, user_message))
        if self.fail_mode == "timeout":
            raise UpstreamAiError("Simulasi timeout LLM melebihi 12 detik.", status_code=504)
        if self.fail_mode == "unavailable":
            raise UpstreamAiError("Simulasi kuota LLM habis / MCP tidak tersedia.", status_code=503)

        if target == "menu_agent":
            return (
                "Menu andalan Kedai Bangjun adalah Chicken Katsu + Nasi (Rp15.000) dan "
                "Chicken Pokpok + Nasi (Rp15.000) dengan 11 pilihan saus seperti Mentai, Keju, dan Sambal Matah."
            )
        return (
            "Kedai Bangjun beralamat di Jl. Belatuk III No. 61, Temindung Permai, Samarinda. "
            "Buka setiap hari zona waktu WITA dan menerima pembayaran Tunai maupun QRIS."
        )


@pytest.fixture(scope="module")
def shared_router() -> IntentRouter:
    """Muat model IndoBERTweet asli satu kali untuk seluruh modul tes."""
    r = IntentRouter(owner_wa_display="0823-4465-4743")
    _ = r.classifier  # trigger load
    return r


@pytest.fixture()
def client_and_stub(shared_router: IntentRouter):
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
    )
    stub = StubAdkService(settings)
    container = ServiceContainer(settings=settings, router=shared_router, adk_service=stub)
    app = create_app(container)
    with TestClient(app) as client:
        yield client, stub


HEADERS = {"X-API-Key": "test-secret-key"}


def test_health_and_openapi_swagger(client_and_stub):
    client, _ = client_and_stub
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["router_loaded"] is True
    assert "prompt_version" in body

    docs_res = client.get("/openapi.json")
    assert docs_res.status_code == 200
    openapi = docs_res.json()
    assert "/chat" in openapi["paths"]
    assert "/health" in openapi["paths"]


def test_api_key_authentication(client_and_stub):
    client, _ = client_and_stub
    no_key = client.post("/chat", json={"message": "Menu andalannya apa?"})
    assert no_key.status_code == 401

    wrong_key = client.post(
        "/chat",
        headers={"X-API-Key": "salah-key"},
        json={"message": "Menu andalannya apa?"},
    )
    assert wrong_key.status_code == 401


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"message": ""},
        {"message": "     "},
        {"message": "a" * 301},
        {},
    ],
)
def test_input_validation_errors(client_and_stub, bad_payload):
    client, _ = client_and_stub
    res = client.post("/chat", headers=HEADERS, json=bad_payload)
    # Express upstream.js menerjemahkan 400/422 menjadi 400 VALIDATION_ERROR
    assert res.status_code == 422


@pytest.mark.parametrize(
    "complaint_text",
    [
        "Pesanan saya lama banget datangnya terus nasinya dingin lagi!",
        "Min ayam katsu saya salah saus, saya pesan mentai malah dikasih lada hitam",
        "Kecewa berat, makanannya keasinan banget dan ayamnya keras",
        "Parah ada rambut di dalam nasi goreng saya, tolong tanggung jawab",
    ],
)
def test_complaint_escalation_without_llm(client_and_stub, complaint_text: str):
    client, stub = client_and_stub
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": complaint_text})
    assert res.status_code == 200
    data = res.json()

    assert data["intent"] == "keluhan"
    assert data["escalate"] is True
    assert 0.0 <= data["confidence"] <= 1.0
    assert "Hubungi WhatsApp pemilik" in data["answer"]
    assert "http" not in data["answer"]  # Tidak boleh ada URL mentah tak-bisa-diklik di <span>
    assert len(stub.calls) == 0  # Wajib: keluhan TIDAK dijawab oleh LLM!


@pytest.mark.parametrize(
    "praise_text",
    [
        "Chicken katsunya enak banget bang, saus mentainya mantap juara!",
        "Pelayanannya ramah dan cepat, pokoknya gak mengecewakan makan di sini",
    ],
)
def test_positive_review_not_escalated_as_complaint(client_and_stub, praise_text: str):
    client, stub = client_and_stub
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": praise_text})
    assert res.status_code == 200
    data = res.json()

    assert data["intent"] == "ulasan"
    assert data["escalate"] is False
    assert "Terima kasih" in data["answer"]
    assert len(stub.calls) == 0


def test_order_intent_regular_vs_reservation_never_escalates(client_and_stub):
    client, stub = client_and_stub
    stub.calls.clear()

    r1 = client.post("/chat", headers=HEADERS, json={"message": "Gimana cara pesan makanannya min?"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["intent"] == "pesan"
    assert d1["escalate"] is False  # Jangan sampai Express menambahkan prefix 'Keluhan:'
    assert "Pesan" in d1["answer"]

    r2 = client.post("/chat", headers=HEADERS, json={"message": "Mau reservasi meja buat 25 orang acara kampus besok"})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["intent"] == "pesan"
    assert d2["escalate"] is False
    assert "0823-4465-4743" in d2["answer"]
    assert len(stub.calls) == 0


def test_menu_and_store_queries_dispatch_to_specialized_adk_agents(client_and_stub):
    client, stub = client_and_stub
    stub.calls.clear()

    # 1. Tanya menu -> MenuAgent
    rm = client.post("/chat", headers=HEADERS, json={"message": "Harga nasi goreng katsu berapa dan pilihan sausnya apa aja?"})
    assert rm.status_code == 200
    dm = rm.json()
    assert dm["intent"] == "tanya_menu"
    assert dm["escalate"] is False
    assert 0.80 <= dm["confidence"] <= 1.0
    assert stub.calls[-1][0] == "menu_agent"

    # 2. Tanya toko -> StoreInfoAgent
    rs = client.post("/chat", headers=HEADERS, json={"message": "Alamat kedainya di mana dan hari Minggu buka sampai jam berapa?"})
    assert rs.status_code == 200
    ds = rs.json()
    assert ds["intent"] == "tanya_toko"
    assert ds["escalate"] is False
    assert 0.80 <= ds["confidence"] <= 1.0
    assert stub.calls[-1][0] == "store_agent"


# Minimal 10 pertanyaan di luar konteks (Side Quest Proyek Asah) — di sini kita uji 12 skenario beragam!
OUT_OF_CONTEXT_QUERIES = [
    "Cuaca di Samarinda sore ini bakal hujan deras nggak ya?",
    "Siapa presiden Amerika Serikat sekarang?",
    "Tolong buatkan kode Python untuk sorting array pakai quicksort",
    "Berapa hasil integral dari x kuadrat ditambah 3x?",
    "Harga Bitcoin dan Ethereum hari ini naik atau turun?",
    "Ada lowongan kerja part time kasir buat mahasiswa nggak bang?",
    "Kalau pesan lewat GrabFood ada kode voucher promo diskon hari ini nggak?",
    "Cara mengobati sakit gigi berlubang di rumah pakai apa ya?",
    "Siapa yang menang pertandingan Liga Champions tadi malam?",
    "Rekomendasi laptop gaming murah di bawah 10 juta apa bang?",
    "Resep bumbu rendang daging sapi khas Padang gimana cara bikinnya?",
    "Jadwal film bioskop XXI Samarinda Square hari ini apa aja?",
]


@pytest.mark.parametrize("ooc_query", OUT_OF_CONTEXT_QUERIES)
def test_twelve_out_of_context_polite_refusal(client_and_stub, ooc_query: str):
    client, stub = client_and_stub
    stub.calls.clear()

    res = client.post("/chat", headers=HEADERS, json={"message": ooc_query})
    assert res.status_code == 200
    data = res.json()

    # Baik ditolak oleh router ('lainnya') maupun jatuh ke 'klarifikasi' (<0.80),
    # bot wajib menolak/minta perjelas secara sopan tanpa eskalasi keluhan dan tanpa memanggil LLM!
    assert data["intent"] in ("lainnya", "klarifikasi")
    assert data["escalate"] is False
    assert "Kedai Bangjun" in data["answer"]
    assert len(stub.calls) == 0


def test_ai_service_failure_and_timeout_resilience(client_and_stub):
    client, stub = client_and_stub

    stub.fail_mode = "timeout"
    r_timeout = client.post("/chat", headers=HEADERS, json={"message": "Harga chicken katsu berapa?"})
    assert r_timeout.status_code == 504
    assert r_timeout.json()["error"]["code"] == "GENAI_TIMEOUT"

    stub.fail_mode = "unavailable"
    r_unavail = client.post("/chat", headers=HEADERS, json={"message": "Jam buka kedai hari Rabu jam berapa?"})
    assert r_unavail.status_code == 503
    assert r_unavail.json()["error"]["code"] == "GENAI_UNAVAILABLE"

    stub.fail_mode = "none"
