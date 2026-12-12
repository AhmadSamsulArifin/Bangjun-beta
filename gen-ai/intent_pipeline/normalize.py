"""normalize(): satu fungsi preprocessing, dipakai identik saat training & inferensi.

Prinsip: ringan. Tidak ada stopword removal, stemming, atau koreksi typo agresif.
Hanya stdlib. known_words.csv dibangun dari train (build_lexicon.py).
"""
from __future__ import annotations

import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent

# --- kamus slang / singkatan / varian Kaltim -> bentuk kanonik ---------------
# Hanya kata yang muncul di train atau umum di chat WA. Tinjau ulang bersama
# penutur lokal (lihat daftar "perlu validasi" di README_pipeline.md).
SLANG = {
    # negasi
    "gk": "ga", "gak": "ga", "ngga": "ga", "nggak": "ga", "enggak": "ga",
    "engga": "ga", "tdk": "ga", "tak": "ga", "ndak": "ga", "kada": "ga",
    "nda": "ga", "g": "ga",
    # keinginan (Banjar/Kaltim)
    "handak": "mau", "hendak": "mau", "pengen": "mau", "pingin": "mau",
    "mo": "mau",
    # penguat
    "banar": "banget", "bgt": "banget", "bngt": "banget", "bnget": "banget",
    "pisan": "banget",
    # singkatan umum
    "yg": "yang", "dgn": "dengan", "dg": "dengan", "utk": "untuk",
    "bs": "bisa", "bsa": "bisa", "sy": "saya", "aq": "saya", "gw": "saya",
    "gue": "saya", "sm": "sama", "tp": "tapi", "tpi": "tapi", "krn": "karena",
    "karna": "karena", "jg": "juga", "lbh": "lebih", "udh": "udah",
    "sdh": "sudah", "blm": "belum", "blum": "belum", "dtg": "datang",
    "brp": "berapa", "berapaa": "berapa", "beapa": "berapa",
    "gmn": "gimana", "gimna": "gimana", "gmna": "gimana",
    "kalo": "kalau", "klo": "kalau", "kl": "kalau",
    "pake": "pakai", "psn": "pesan", "pesen": "pesan", "pesenan": "pesanan",
    "msn": "masih", "mksh": "makasih", "makasi": "makasih", "thx": "makasih",
    "thanks": "makasih", "trims": "makasih", "tq": "makasih",
    "dmn": "di mana", "dimana": "di mana", "kmn": "ke mana",
    "knp": "kenapa", "kenapaa": "kenapa", "jgn": "jangan",
    "org": "orang", "bnyk": "banyak", "skrg": "sekarang", "sktr": "sekitar",
    "dpt": "dapat", "dapet": "dapat", "cepet": "cepat", "deket": "dekat",
    "tgl": "tanggal", "jam2": "jam", "hr": "hari", "hri": "hari",
    "wkt": "waktu", "bgmn": "bagaimana", "emg": "memang", "emang": "memang",
    "sdkt": "sedikit", "dikit": "sedikit", "bnr": "benar",
    # sapaan / panggilan -> bentuk tunggal
    "bg": "bang", "bng": "bang", "abang": "bang", "bro": "bang",
    "kk": "kak", "kakak": "kak", "mba": "kak", "mbak": "kak",
    "adm": "admin",
    # nama menu / ejaan variasi
    "saus": "saos", "sauce": "saos", "bbq": "barbeque",
    "nasgor": "nasi goreng",
    "reserve": "reservasi", "booking": "reservasi", "bookig": "reservasi",
    "whatsapp": "wa", "wassap": "wa", "whatsap": "wa",
    "gmaps": "maps", "gmap": "maps", "loc": "lokasi",
    "grab": "grabfood", "gofood": "grabfood", "shopeefood": "grabfood",
}

# kata hasil pemetaan yang sudah multi-kata: tidak diproses ulang
_PHRASE_FIX = [
    (re.compile(r"\bpok[\s\-]?pok\b"), "pokpok"),
    (re.compile(r"\bbang[\s\-]?jades\b"), "bangjades"),
    (re.compile(r"\bbang[\s\-]?jun\b"), "bangjun"),
    (re.compile(r"\bmix[\s\-]?platter\b"), "mix platter"),
    (re.compile(r"\bgrab[\s\-]?food\b"), "grabfood"),
    (re.compile(r"\btake[\s\-]?away\b"), "takeaway"),
]

# emoji -> token teks (sinyal kuat utk ulasan). Emoji lain -> ":emoji:"
EMOJI = {
    "😡": "marah", "🤬": "marah", "😠": "marah", "👿": "marah", "😤": "marah",
    "😍": "suka", "🥰": "suka", "😘": "suka", "❤": "suka", "❤️": "suka",
    "😋": "enak", "🤤": "enak", "😊": "senang", "😁": "senang", "😀": "senang",
    "👍": "jempol", "👏": "jempol", "🔥": "mantap", "💯": "mantap",
    "😂": "ketawa", "🤣": "ketawa", "😅": "ketawa",
    "😢": "sedih", "😭": "sedih", "😞": "sedih", "😔": "sedih", "🥲": "sedih",
    "🙏": "mohon", "👎": "jelek", "🤢": "jijik", "🤮": "jijik",
    "🙄": "kesal", "😒": "kesal", "😑": "kesal",
}
_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u2764\u2705\u274C]\ufe0f?")

# --- pola ---------------------------------------------------------------
_URL = re.compile(r"(?:https?://|www\.)\S+|\b\S+\.(?:com|id|co\.id|me|link)/\S*", re.I)
_TEL = re.compile(r"(?<!\d)(?:\+?62|0)[\s\-]?8\d(?:[\s\-]?\d){7,11}(?!\d)")
_MENTION = re.compile(r"@\w+")
_RED2 = re.compile(r"\b([a-z]+)\s?2\b")             # "kecil2" -> "kecil kecil"
_RB = re.compile(r"(\d+)\s?(?:rb|ribu|k)\b")        # "15k" -> "15 ribu"
_TIME = re.compile(r"\b(\d{1,2})[.:](\d{2})\b")     # "10.00" -> "10:00"
_REPEAT = re.compile(r"([a-z])\1{2,}")
_PUNCT_KEEP = re.compile(r"[^\w\s?!:<>/]", re.U)
_SPACE = re.compile(r"\s+")
_MULTI_Q = re.compile(r"\?[?!\s]*\?[?!\s]*")
_MULTI_E = re.compile(r"!{2,}")


@lru_cache(maxsize=1)
def _known() -> dict[str, int]:
    p = HERE / "known_words.csv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8", newline="") as f:
        return {r["token"]: int(r["freq"]) for r in csv.DictReader(f)}


def _squeeze(tok: str) -> str:
    """Huruf berulang: max 2 dulu; jika bentuk tunggalnya kata yang lebih
    sering di train, pakai bentuk tunggal ('mauu' -> 'mau', 'maaf' tetap)."""
    if tok.startswith("<") or not tok.isalpha():
        return tok
    known = _known()
    t = _REPEAT.sub(r"\1\1", tok)
    if known.get(t, 0) >= 3 and known.get(tok, 0) >= known.get(t, 0):
        return t
    single = re.sub(r"([a-z])\1+", r"\1", t)
    if single != t and known.get(single, 0) > known.get(t, 0):
        return single
    return t


def _emoji(m: re.Match) -> str:
    ch = m.group(0).replace("\ufe0f", "")
    return f" :{EMOJI.get(ch, EMOJI.get(m.group(0), 'emoji'))}: "


def normalize(text: str | None) -> str:
    """Teks mentah -> teks bersih. Deterministik, idempotent."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", str(text))
    t = t.replace("\u200b", "").replace("\ufeff", "")
    t = _EMOJI_RE.sub(_emoji, t)
    t = t.lower()
    t = _URL.sub(" <url> ", t)
    t = _TEL.sub(" <tel> ", t)
    t = _MENTION.sub(" ", t)
    t = _RB.sub(r"\1 ribu", t)
    t = _TIME.sub(r"\1:\2", t)
    t = _RED2.sub(r"\1 \1", t)
    # tanda baca: simpan ? ! dan : (untuk jam & :emoji:); selain itu jadi spasi
    t = _PUNCT_KEEP.sub(" ", t.replace("-", " "))
    t = _MULTI_Q.sub("? ", t)
    t = _MULTI_E.sub("!", t)
    t = re.sub(r"([?!])", r" \1 ", t)
    for pat, rep in _PHRASE_FIX:
        t = pat.sub(rep, t)
    out = []
    for tok in _SPACE.split(t.strip()):
        if not tok:
            continue
        if tok.startswith(":") and tok.endswith(":") or tok.startswith("<"):
            out.append(tok)
            continue
        tok = tok.strip(":")
        if tok.isalpha():
            tok = _squeeze(tok)
        out.append(SLANG.get(tok, tok))
    t = " ".join(out)
    t = re.sub(r"\s+([?!])", r"\1", t)
    t = re.sub(r"([?!])(?=\S)", r"\1 ", t)
    return _SPACE.sub(" ", t).strip()


# --- guard rules (dipakai sebelum model) ---------------------------------
_ONLY_NONWORD = re.compile(r"^[\s?!:<>]*$")


def guard(raw: str | None, normalized: str | None = None) -> str | None:
    """Kembalikan alasan jika pesan tak perlu masuk model (-> 'lainnya'), else None."""
    if raw is None or not str(raw).strip():
        return "kosong"
    n = normalized if normalized is not None else normalize(raw)
    if _ONLY_NONWORD.match(n):
        return "tanpa_teks"
    if re.fullmatch(r"(:\w+:\s?)+", n):
        return "hanya_emoji"
    if len(str(raw)) > 1000:
        return "terlalu_panjang"
    return None


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.argv[1:]:
        print(normalize(line))
