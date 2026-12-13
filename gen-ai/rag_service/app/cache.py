"""In-Memory Tiered TTL + LRU Cache untuk Jawaban Populer Bangjun Bot.

Tujuan:
- Menjawab pertanyaan menu/saus/lokasi/FAQ yang berulang dalam < 100 ms (0 panggilan Gemini).
- Menggunakan kebijakan TTL berjenjang:
  * standard     (default 10 menit / 600s): daftar menu, harga, 11 saus, alamat, pembayaran, FAQ.
  * dynamic_menu (default  5 menit / 300s): best seller berbasis transaksi & budget builder.
  * bypass       (tidak pernah di-cache)  : status buka/tutup live WITA, kesibukan dapur real-time,
                                            dan pengecekan stok live.
"""
from __future__ import annotations

import re
import sys
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal

HERE = Path(__file__).resolve().parent
GEN_AI_DIR = HERE.parent.parent
INTENT_PIPELINE_DIR = GEN_AI_DIR / "intent_pipeline"

if str(INTENT_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(INTENT_PIPELINE_DIR))

try:
    from normalize import normalize as _normalize_text  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - fallback defensif
    def _normalize_text(text: str | None) -> str:
        return re.sub(r"\s+", " ", (text or "").lower()).strip()


CachePolicy = Literal["bypass", "dynamic_menu", "standard"]

# Pertanyaan real-time yang TIDAK BOLEH di-cache (wajib selalu data live)
_LIVE_OPEN_BYPASS_RE = re.compile(
    r"\b(sekarang|skrg|saat\s+ini|jam\s+segini|hari\s+ini|malam\s+ini|pagi\s+ini|siang\s+ini|sore\s+ini|lagi|masih|udah|sudah)\b"
    r".*\b(buka|tutup|operasional|open|close)\b"
    r"|\b(buka|tutup|operasional)\b.*\b(sekarang|skrg|saat\s+ini|jam\s+segini|hari\s+ini|lagi|nggak|gak|ga|tidak)\b"
    r"|\bbuka\s+lagi\b",
    re.IGNORECASE,
)

_KITCHEN_LIVE_BYPASS_RE = re.compile(
    r"\b(lagi\s+(rame|ramai|padat|sibuk|antri|antre|penuh))\b"
    r"|\b(rame|ramai|padat)\s*(nggak|gak|ga|tidak|kah)?\b"
    r"|\b(antre|antri|antrean|antrian)\b"
    r"|\bdapur\b.*\b(sibuk|rame|ramai|padat|lama|antre|antri)\b"
    r"|\bmasak(?:nya)?\s+(lama|cepet|cepat|berapa\s+lama)\b"
    r"|\b(estimasi|perkiraan)\s+(masak|tunggu|nunggu|antre|antri)\b"
    r"|\bnunggu\s+berapa\s+lama\b",
    re.IGNORECASE,
)

_LIVE_STOCK_BYPASS_RE = re.compile(
    r"\b(stok|stock|ready|sold\s+out|habis|abis|kosong)\b"
    r"|\bmasih\s+(ada|tersedia)\b",
    re.IGNORECASE,
)

# Pertanyaan menu dinamis (best seller & budget builder): TTL lebih singkat (5 menit default)
_DYNAMIC_MENU_RE = re.compile(
    r"\b(best\s*seller|terlaris|paling\s+laris|paling\s+laku|paling\s+banyak\s+dipesan|top\s+menu)\b"
    r"|\b(budget|bajet|paket\s+hemat|hemat\s+mahasiswa)\b"
    r"|\b(punya|uang|duit|modal|saldo|kantong)\b.*(\brp\.?\s*\d+|\d+\s*(ribu|rb|k)\b)",
    re.IGNORECASE,
)

_PUNCT_STRIP_RE = re.compile(r"[?!.,;:]+")
_SPACE_RE = re.compile(r"\s+")


def canonicalize_cache_key(message: str) -> str:
    """Normalisasi teks menjadi key kanonik agar variasi tanda baca/slang mengenai cache yang sama."""
    norm = _normalize_text(message)
    cleaned = _PUNCT_STRIP_RE.sub(" ", norm)
    return _SPACE_RE.sub(" ", cleaned).strip()


def classify_cache_policy(raw_message: str, normalized_text: str | None = None) -> CachePolicy:
    """Tentukan kebijakan cache berdasarkan volatilitas pertanyaan pelanggan."""
    norm = normalized_text if normalized_text is not None else _normalize_text(raw_message)
    combined = f"{raw_message} {norm}".strip()

    if (
        _LIVE_OPEN_BYPASS_RE.search(combined)
        or _KITCHEN_LIVE_BYPASS_RE.search(combined)
        or _LIVE_STOCK_BYPASS_RE.search(combined)
    ):
        return "bypass"

    if _DYNAMIC_MENU_RE.search(combined):
        return "dynamic_menu"

    return "standard"


@dataclass(frozen=True)
class CachedAnswer:
    intent: str
    confidence: float
    answer: str
    escalate: bool
    policy: CachePolicy
    created_at: float
    expires_at: float


class PopularAnswerCache:
    """Cache in-memory thread-safe berbasis LRU + Tiered TTL."""

    def __init__(
        self,
        enabled: bool = True,
        ttl_seconds: int = 600,
        dynamic_menu_ttl_seconds: int = 300,
        max_entries: int = 256,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.enabled = enabled
        self.ttl_seconds = max(0, int(ttl_seconds))
        self.dynamic_menu_ttl_seconds = max(0, int(dynamic_menu_ttl_seconds))
        self.max_entries = max(1, int(max_entries))
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._store: OrderedDict[str, CachedAnswer] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._bypasses = 0

    def _ttl_for_policy(self, policy: CachePolicy) -> int:
        if policy == "bypass":
            return 0
        if policy == "dynamic_menu":
            return self.dynamic_menu_ttl_seconds
        return self.ttl_seconds

    def get(self, message: str) -> tuple[CachedAnswer | None, CachePolicy]:
        """Ambil jawaban dari cache. Mengembalikan (CachedAnswer | None, policy)."""
        policy = classify_cache_policy(message)
        if not self.enabled or policy == "bypass":
            with self._lock:
                self._bypasses += 1
            return None, "bypass"

        key = canonicalize_cache_key(message)
        if not key:
            with self._lock:
                self._bypasses += 1
            return None, "bypass"

        now = self._clock()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None, policy
            if now >= entry.expires_at:
                del self._store[key]
                self._misses += 1
                return None, policy
            self._store.move_to_end(key)
            self._hits += 1
            return entry, entry.policy

    def set(
        self,
        message: str,
        *,
        intent: str,
        confidence: float,
        answer: str,
        escalate: bool = False,
        normalized_text: str | None = None,
    ) -> CachePolicy:
        """Simpan jawaban ke cache bila memenuhi syarat kebijakan."""
        if not self.enabled or escalate or not answer.strip():
            return "bypass"

        policy = classify_cache_policy(message, normalized_text=normalized_text)
        ttl = self._ttl_for_policy(policy)
        if ttl <= 0:
            return "bypass"

        key = canonicalize_cache_key(message)
        if not key:
            return "bypass"

        now = self._clock()
        entry = CachedAnswer(
            intent=intent,
            confidence=confidence,
            answer=answer,
            escalate=escalate,
            policy=policy,
            created_at=now,
            expires_at=now + ttl,
        )
        with self._lock:
            self._store[key] = entry
            self._store.move_to_end(key)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)
        return policy

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> dict[str, Any]:
        now = self._clock()
        with self._lock:
            expired_keys = [k for k, v in self._store.items() if now >= v.expires_at]
            for k in expired_keys:
                del self._store[k]
            return {
                "enabled": self.enabled,
                "entries": len(self._store),
                "max_entries": self.max_entries,
                "ttl_seconds": self.ttl_seconds,
                "dynamic_menu_ttl_seconds": self.dynamic_menu_ttl_seconds,
                "hits": self._hits,
                "misses": self._misses,
                "bypasses": self._bypasses,
            }
