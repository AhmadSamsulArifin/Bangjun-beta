"""Utilitas Operasional Live Kedai Bangjun (Status Buka–Tutup Zona Waktu WITA).

Menghitung secara deterministik apakah Kedai Bangjun sedang BUKA atau TUTUP
berdasarkan waktu server zona Asia/Makassar (WITA) dan jadwal resmi pada
bangjun_intent_dataset/knowledge_base/info_kedai.json.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .config import GEN_AI_DIR

DEFAULT_INFO_KEDAI_PATH = GEN_AI_DIR / "bangjun_intent_dataset" / "knowledge_base" / "info_kedai.json"

_WITA_FALLBACK_TZ = timezone(timedelta(hours=8), name="WITA")

# Jadwal resmi fallback (sinkron dengan bangjun_intent_dataset/knowledge_base/info_kedai.json)
DEFAULT_OPERATING_HOURS: dict[str, dict[str, str]] = {
    "senin": {"buka": "08:00", "tutup": "21:00"},
    "selasa": {"buka": "08:00", "tutup": "21:00"},
    "rabu": {"buka": "07:00", "tutup": "22:00"},
    "kamis": {"buka": "08:00", "tutup": "22:00"},
    "jumat": {"buka": "09:00", "tutup": "21:00"},
    "sabtu": {"buka": "08:00", "tutup": "21:00"},
    "minggu": {"buka": "08:00", "tutup": "23:59"},
}

DAY_KEYS: tuple[str, ...] = (
    "senin",
    "selasa",
    "rabu",
    "kamis",
    "jumat",
    "sabtu",
    "minggu",
)

DAY_DISPLAY: dict[str, str] = {
    "senin": "Senin",
    "selasa": "Selasa",
    "rabu": "Rabu",
    "kamis": "Kamis",
    "jumat": "Jumat",
    "sabtu": "Sabtu",
    "minggu": "Minggu",
}


def get_wita_tz() -> ZoneInfo | timezone:
    """Kembalikan objek tzinfo Asia/Makassar (fallback UTC+8 WITA bila tzdata tidak ada)."""
    try:
        return ZoneInfo("Asia/Makassar")
    except ZoneInfoNotFoundError:
        return _WITA_FALLBACK_TZ


@lru_cache(maxsize=4)
def load_operating_hours(info_path: Path = DEFAULT_INFO_KEDAI_PATH) -> dict[str, dict[str, str]]:
    """Muat jadwal operasional resmi dari info_kedai.json (dengan fallback aman)."""
    try:
        if info_path.exists():
            data = json.loads(info_path.read_text(encoding="utf-8"))
            jam = data.get("jam_operasional")
            if isinstance(jam, dict) and all(k in jam for k in DAY_KEYS):
                return {
                    k: {
                        "buka": str(jam[k]["buka"]).strip(),
                        "tutup": str(jam[k]["tutup"]).strip(),
                    }
                    for k in DAY_KEYS
                }
    except Exception:
        pass
    return {k: dict(v) for k, v in DEFAULT_OPERATING_HOURS.items()}


def _parse_hhmm_to_minutes(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return hour * 60 + minute


def compute_live_store_status(
    now: datetime | None = None,
    schedule: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Hitung status buka/tutup live Kedai Bangjun pada zona waktu Asia/Makassar (WITA)."""
    wita_tz = get_wita_tz()
    if now is None:
        now_wita = datetime.now(wita_tz)
    elif now.tzinfo is None:
        now_wita = now.replace(tzinfo=wita_tz)
    else:
        now_wita = now.astimezone(wita_tz)

    hours_map = schedule if schedule is not None else load_operating_hours()
    weekday_idx = now_wita.weekday()  # 0=Senin .. 6=Minggu
    today_key = DAY_KEYS[weekday_idx]
    today_display = DAY_DISPLAY[today_key]
    today_cfg = hours_map[today_key]
    open_str = today_cfg["buka"]
    close_str = today_cfg["tutup"]

    open_min = _parse_hhmm_to_minutes(open_str)
    close_min = _parse_hhmm_to_minutes(close_str)
    now_min = now_wita.hour * 60 + now_wita.minute

    current_time_str = now_wita.strftime("%H:%M")
    current_date_str = now_wita.strftime("%Y-%m-%d")
    today_hours_wita = f"{open_str}-{close_str} WITA"

    is_open = open_min <= now_min < close_min

    if is_open:
        minutes_until_close = close_min - now_min
        summary_text = (
            f"Saat ini ({today_display}, {current_time_str} WITA) Kedai Bangjun sedang BUKA "
            f"sampai pukul {close_str} WITA."
        )
        return {
            "timezone": "Asia/Makassar (WITA)",
            "current_date_wita": current_date_str,
            "current_time_wita": current_time_str,
            "current_day": today_display,
            "is_open": True,
            "status_label": "BUKA",
            "today_open_time": open_str,
            "today_close_time": close_str,
            "today_hours_wita": today_hours_wita,
            "minutes_until_close": minutes_until_close,
            "next_open_day": None,
            "next_open_time_wita": None,
            "summary_text": summary_text,
        }

    # Kedai sedang TUTUP: tentukan jadwal buka berikutnya (hari ini vs besok)
    if now_min < open_min:
        next_day_label = f"hari ini ({today_display})"
        next_open_time = f"{open_str} WITA"
    else:
        next_key = DAY_KEYS[(weekday_idx + 1) % 7]
        next_display = DAY_DISPLAY[next_key]
        next_open_str = hours_map[next_key]["buka"]
        next_day_label = f"besok ({next_display})"
        next_open_time = f"{next_open_str} WITA"

    summary_text = (
        f"Saat ini ({today_display}, {current_time_str} WITA) Kedai Bangjun sedang TUTUP. "
        f"Kedai akan buka lagi {next_day_label} pukul {next_open_time}."
    )
    return {
        "timezone": "Asia/Makassar (WITA)",
        "current_date_wita": current_date_str,
        "current_time_wita": current_time_str,
        "current_day": today_display,
        "is_open": False,
        "status_label": "TUTUP",
        "today_open_time": open_str,
        "today_close_time": close_str,
        "today_hours_wita": today_hours_wita,
        "minutes_until_close": 0,
        "next_open_day": next_day_label,
        "next_open_time_wita": next_open_time,
        "summary_text": summary_text,
    }


def get_live_store_status_wita() -> dict[str, Any]:
    """Cek apakah Kedai Bangjun sedang buka atau tutup saat ini berdasarkan waktu server Asia/Makassar (WITA).

    Gunakan tool ini setiap kali pelanggan bertanya apakah kedai sedang buka sekarang, masih buka,
    sudah tutup, buka lagi jam berapa, atau sebelum menjawab pertanyaan kesibukan dapur saat ini.
    """
    return compute_live_store_status()
