"""Router Intent Terkalibrasi (IndoBERTweet) + Sub-Router Deterministik Non-RAG.

Menjembatani modul gen-ai/intent_pipeline/classify.py dengan kontrak integrasi Express:
- tanya_menu  -> diteruskan ke MenuAgent (google-adk + MCP Toolbox)
- tanya_toko  -> diteruskan ke StoreInfoAgent (google-adk + MCP Toolbox)
- ulasan      -> dipecah oleh Sub-Router:
                 * keluhan / komplain -> intent="keluhan", escalate=True (tanpa LLM)
                 * pujian / saran     -> intent="ulasan", escalate=False (tanpa LLM)
- pesan       -> panduan pesan via website / kontak WA reservasi, escalate=False (tanpa LLM)
- lainnya     -> sapaan ramah ATAU penolakan sopan out-of-context, escalate=False (tanpa LLM)
- klarifikasi -> minta pelanggan memperjelas pesan (< threshold 0.80), escalate=False (tanpa LLM)
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from . import prompts

HERE = Path(__file__).resolve().parent
GEN_AI_DIR = HERE.parent.parent
INTENT_PIPELINE_DIR = GEN_AI_DIR / "intent_pipeline"

if str(INTENT_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(INTENT_PIPELINE_DIR))

from classify import IntentClassifier, get_classifier  # type: ignore[import-not-found]

RouteTarget = Literal["menu_agent", "store_agent", "direct_reply"]

# Leksikon & pola keluhan (Bahasa Indonesia + slang + dialek Kaltim)
_COMPLAINT_PATTERNS = [
    r"\b(komplain|keluh|keluhan|protes|kecewa|kapok|parah|zonk|buruk|jelek|payah|mengecewakan)\b",
    r"\b(lama|lambat|lelet|ngaret|kelamaan)\b",
    r"\b(dingin|basi|bau|mentah|gosong|keras|alot|lembek|benyek|hancur|ancur|tumpah|bocor)\b",
    r"\b(keasinan|kemanisan|kepedasan|kepedesan|pahit|kecut|asam|asem|anyep|hambar)\b",
    r"\b(salah|tertukar|ketukar|kurang|hilang|ketinggalan)\b",
    r"\b(kotor|jorok|rambut|lalat|kecoa|serangga|ulat|batu|plastik)\b",
    r"\b(kasar|jutek|judes|cuek|galak)\b",
    r"\b(belum|blm|ga|gak|nggak|tidak|kada)\s+(datang|dtg|sampai|nyampe|diantar|dibikin|diproses|keluar)\b",
    r"\b(ga|gak|nggak|tidak|kurang|kada)\s+(enak|ramah|bersih|matang|mateng|panas|hangat|segar|fresh|puas|sesuai|lengkap|layak)\b",
    r"\b(asin|mahal|dikit|sedikit|kecil|keras|lama)\s+(banget|bgt|banar|kali|parah|amat)\b",
    r"\bmana\s+(pesanan|orderan|makanan)\b",
]
_COMPLAINT_RE = re.compile("|".join(_COMPLAINT_PATTERNS), re.IGNORECASE)

# Pengecualian frasa positif yang mengandung kata negasi ("ga nyesel", "tidak mengecewakan")
_POSITIVE_NEGATION_RE = re.compile(
    r"\b(ga|gak|nggak|tidak|kada)\s+(nyesel|nyesal|mengecewakan|zonk|salah\s+pilih|pernah\s+gagal|pelit)\b",
    re.IGNORECASE,
)

# Pola sapaan murni (tanpa pertanyaan topik luar konteks)
_GREETING_WORDS = {
    "halo", "hai", "hi", "hello", "allo", "oi", "oy", "p", "ping",
    "assalamualaikum", "assalamu'alaikum", "salam", "permisi", "misi", "pun",
    "selamat", "pagi", "siang", "sore", "malam",
    "kak", "kakak", "bang", "bg", "min", "admin", "mas", "mbak", "bos", "jun", "bangjun",
}

# Pola reservasi / pesanan partai besar
_RESERVATION_RE = re.compile(
    r"\b(reservasi|booking|pesan\s+tempat|pesan\s+meja|acara|rapat|ultah|katering|catering|borong|partai|kotak)\b"
    r"|(\b([1-9][5-9]|[2-9][0-9]|[1-9][0-9]{2,})\s*(porsi|bungkus|kotak|box|orang|pax)\b)",
    re.IGNORECASE,
)

# Batas domain eksplisit sesuai spesifikasi README_dataset.md (promo/voucher ojol, loker, resep masakan)
_OUT_OF_SCOPE_RE = re.compile(
    r"\b(kode\s+voucher|voucher\s+promo|promo\s+diskon|lowongan\s+kerja|info\s+loker|open\s+franchise)\b"
    r"|(\b(grabfood|gofood|shopeefood)\b.*\b(promo|diskon|voucher|kode)\b)"
    r"|(\b(resep)\b.*\b(bumbu|masak|cara|bikin|membuat)\b)"
    r"|(\bcara\s+(memasak|bikin\s+bumbu|membuat\s+bumbu)\b)",
    re.IGNORECASE,
)

# Pola keluhan pesanan berat yang wajib diutamakan meskipun kalimat menyebut banyak nama menu/kata "pesan"
_STRONG_ORDER_COMPLAINT_RE = re.compile(
    r"\b(salah\s+(saus|saos|menu|pesanan|orderan|antar|kirim)|malah\s+dikasih|tertukar|ketukar)\b"
    r"|(\bada\s+(rambut|lalat|kecoa|ulat|serangga|batu|plastik)\b)",
    re.IGNORECASE,
)


def is_complaint_review(raw_text: str, normalized_text: str) -> bool:
    """Deteksi apakah pesan berlabel 'ulasan' merupakan keluhan pelanggan (wajib eskalasi)."""
    combined = f"{raw_text} {normalized_text}".strip()
    # Hilangkan frasa pujian bernegasi ("gak mengecewakan", "ga nyesel") sebelum cek keluhan
    cleaned = _POSITIVE_NEGATION_RE.sub(" ", combined)
    return bool(_COMPLAINT_RE.search(cleaned))


def is_pure_greeting(normalized_text: str) -> bool:
    """Cek apakah teks hanya berisi sapaan singkat tanpa pertanyaan topik lain."""
    tokens = re.findall(r"[a-zA-Z']+", normalized_text.lower())
    if not tokens or len(tokens) > 5:
        return False
    return all(tok in _GREETING_WORDS for tok in tokens)


def is_bulk_or_reservation(raw_text: str, normalized_text: str) -> bool:
    """Cek apakah intent 'pesan' merujuk ke reservasi meja atau pesanan jumlah besar."""
    return bool(_RESERVATION_RE.search(f"{raw_text} {normalized_text}"))


@dataclass(frozen=True)
class RouteDecision:
    target: RouteTarget
    intent: str
    raw_intent: str
    confidence: float
    escalate: bool
    normalized_text: str
    direct_answer: str | None = None
    guard_reason: str | None = None


class IntentRouter:
    """Router utama di depan Google ADK Agents."""

    def __init__(
        self,
        classifier: IntentClassifier | None = None,
        owner_wa_display: str = "0823-4465-4743",
    ) -> None:
        self._classifier = classifier
        self.owner_wa_display = owner_wa_display

    @property
    def classifier(self) -> IntentClassifier:
        if self._classifier is None:
            self._classifier = get_classifier()
        return self._classifier

    def route(self, message: str) -> RouteDecision:
        res = self.classifier.classify(message)
        intent: str = res["intent"]
        raw_intent: str = res["raw_intent"]
        confidence: float = float(res["confidence"])
        probs: dict[str, float] = res.get("probs", {}) or {}
        norm_text: str = res.get("normalized_text", "") or ""
        guard_reason: str | None = res.get("guard_reason")
        combined_text = f"{message} {norm_text}"

        # 1. Input terkena guard (hanya emoji / tanpa huruf / terlalu panjang)
        if guard_reason is not None:
            return RouteDecision(
                target="direct_reply",
                intent="lainnya",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_guard_invalid(),
                guard_reason=guard_reason,
            )

        # 2. Sapaan murni singkat ("halo min", "selamat malam kak") -> sapa balik ramah
        if is_pure_greeting(norm_text) and intent in ("lainnya", "klarifikasi"):
            return RouteDecision(
                target="direct_reply",
                intent="lainnya",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_sapaan(),
            )

        # 3. Prioritaskan recall keluhan pelanggan (Mitigasi Risiko #2 Project Plan):
        #    Kalimat komplain pesanan sering memuat nama menu + kata "saya pesan ...", sehingga
        #    probabilitas terbagi antara 'pesan'/'tanya_menu' dan 'ulasan'.
        ulasan_prob = float(probs.get("ulasan", 0.0))
        if (
            _STRONG_ORDER_COMPLAINT_RE.search(combined_text)
            or (intent == "klarifikasi" and ulasan_prob >= 0.20 and is_complaint_review(message, norm_text))
        ):
            return RouteDecision(
                target="direct_reply",
                intent="keluhan",
                raw_intent=raw_intent,
                confidence=round(max(confidence, ulasan_prob), 4),
                escalate=True,
                normalized_text=norm_text,
                direct_answer=prompts.template_keluhan(),
            )

        # 4. Penjaga batas domain eksplisit sesuai README_dataset.md (voucher ojol, loker, resep masakan)
        if _OUT_OF_SCOPE_RE.search(combined_text):
            return RouteDecision(
                target="direct_reply",
                intent="lainnya",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_out_of_context(),
            )

        # 5. Low confidence (< 0.80) -> minta klarifikasi sopan
        if intent == "klarifikasi":
            return RouteDecision(
                target="direct_reply",
                intent="klarifikasi",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_klarifikasi(),
            )

        # 5. Kelas 'ulasan' -> pecah menjadi 'keluhan' (escalate=True) vs 'ulasan' apresiasi (escalate=False)
        if intent == "ulasan":
            if is_complaint_review(message, norm_text):
                return RouteDecision(
                    target="direct_reply",
                    intent="keluhan",
                    raw_intent=raw_intent,
                    confidence=confidence,
                    escalate=True,
                    normalized_text=norm_text,
                    direct_answer=prompts.template_keluhan(),
                )
            return RouteDecision(
                target="direct_reply",
                intent="ulasan",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_apresiasi(self.owner_wa_display),
            )

        # 6. Kelas 'pesan' -> panduan pesan via web atau WA untuk reservasi/partai besar (escalate=False!)
        if intent == "pesan":
            ans = (
                prompts.template_pesan_reservasi(self.owner_wa_display)
                if is_bulk_or_reservation(message, norm_text)
                else prompts.template_pesan_reguler(self.owner_wa_display)
            )
            return RouteDecision(
                target="direct_reply",
                intent="pesan",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=ans,
            )

        # 7. Kelas 'lainnya' (di luar konteks kedai / promo ojol / lowongan) -> tolak sopan
        if intent == "lainnya":
            return RouteDecision(
                target="direct_reply",
                intent="lainnya",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
                direct_answer=prompts.template_out_of_context(),
            )

        # 8. Kelas RAG: 'tanya_menu' -> MenuAgent, 'tanya_toko' -> StoreInfoAgent
        if intent == "tanya_menu":
            return RouteDecision(
                target="menu_agent",
                intent="tanya_menu",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
            )

        if intent == "tanya_toko":
            return RouteDecision(
                target="store_agent",
                intent="tanya_toko",
                raw_intent=raw_intent,
                confidence=confidence,
                escalate=False,
                normalized_text=norm_text,
            )

        # Fallback defensif
        return RouteDecision(
            target="direct_reply",
            intent="klarifikasi",
            raw_intent=raw_intent,
            confidence=confidence,
            escalate=False,
            normalized_text=norm_text,
            direct_answer=prompts.template_klarifikasi(),
        )
