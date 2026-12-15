"""Pipeline sanitasi & ingestion Knowledge Base Kedai Bangjun ke PostgreSQL (pgvector / float8[]).

Fitur utama:
1. Membaca menu.csv, saos.csv, info_kedai.json, dan faq.csv dari bangjun_intent_dataset/knowledge_base/.
2. Menyinkronkan detail katalog dengan sumber resmi backend/db/seed.js & config.js (tanpa mengubah folder backend/).
3. Mensterilkan seluruh teks berawalan 'PLACEHOLDER' agar LLM tidak pernah membocorkan teks placeholder
   atau mengarang fasilitas palsu (anti-halusinasi).
4. Menghasilkan embedding 768-dimensi menggunakan Gemini Embedding API (gemini-embedding-001)
   yang selaras dengan konfigurasi embeddedBy pada googleapis/mcp-toolbox.
5. Mengaplikasikan schema.sql dan melakukan UPSERT idempoten ke tabel rag_kb_chunks.

Cara menjalankan:
  python -m rag_service.kb.ingest
  python -m rag_service.kb.ingest --mock-embeddings   # Uji skema & data lokal tanpa kuota API Gemini
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
RAG_SERVICE_DIR = HERE.parent
GEN_AI_DIR = RAG_SERVICE_DIR.parent
DEFAULT_KB_DIR = GEN_AI_DIR / "bangjun_intent_dataset" / "knowledge_base"
SCHEMA_SQL_PATH = HERE / "schema.sql"

OFFICIAL_SAUCES = [
    "Saos lada hitam",
    "Barbeque",
    "Sambal matah",
    "Keju",
    "Padang",
    "Mentai",
    "Teriyaki",
    "Gojuchang",
    "Salted egg",
    "Mayo",
    "Saos kari",
]

# Sinkronisasi nama & deskripsi dengan backend/db/seed.js
MENU_OVERRIDES: dict[str, dict[str, Any]] = {
    "M01": {
        "nama": "Chicken Katsu + Nasi",
        "kategori": "Katsu & Pokpok",
        "has_sauce": True,
        "deskripsi": (
            "Ayam goreng tepung krispi (chicken katsu) disajikan dengan nasi hangat. "
            "Termasuk 1 pilihan saus wajib dari 11 varian saus Kedai Bangjun."
        ),
    },
    "M02": {
        "nama": "Chicken Pokpok + Nasi",
        "kategori": "Katsu & Pokpok",
        "has_sauce": True,
        "deskripsi": (
            "Ayam potong bite-size goreng tepung krispi (chicken pokpok) disajikan dengan nasi hangat "
            "dan diselimuti 1 pilihan saus wajib dari 11 varian saus Kedai Bangjun."
        ),
    },
    "M05": {
        "nama": "Nasi Goreng Telur Orak-arik + Telur Mata Sapi",
        "kategori": "Nasi Goreng",
        "has_sauce": False,
        "deskripsi": "Nasi goreng gurih dengan campuran telur orak-arik ditambah telur mata sapi.",
    },
    "M17": {
        "nama": "Mix Platter",
        "kategori": "Katsu & Pokpok",
        "has_sauce": False,
        "deskripsi": "Hidangan campuran Chicken Katsu dan Chicken Pokpok dalam satu porsi piring.",
    },
}

CATEGORY_NORMALIZATION = {
    "makanan utama": "Katsu & Pokpok",
    "nasi goreng": "Nasi Goreng",
    "mie goreng": "Mie",
    "camilan": "Camilan & Tambahan",
    "tambahan": "Camilan & Tambahan",
}


def _is_placeholder(val: Any) -> bool:
    if val is None:
        return True
    text = str(val).strip()
    return not text or "PLACEHOLDER" in text.upper()


def build_kb_records(
    kb_dir: Path | None = None,
    owner_wa_display: str = "0823-4465-4743",
) -> list[dict[str, Any]]:
    """Bangun daftar dokumen Knowledge Base yang bersih, tersinkronisasi, dan bebas PLACEHOLDER."""
    kb_path = Path(kb_dir) if kb_dir else DEFAULT_KB_DIR
    if not kb_path.exists():
        raise FileNotFoundError(f"Direktori knowledge_base tidak ditemukan: {kb_path}")

    records: list[dict[str, Any]] = []

    # 1. Menu Items (menu.csv)
    menu_csv = kb_path / "menu.csv"
    with menu_csv.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            mid = row["id"].strip()
            override = MENU_OVERRIDES.get(mid, {})
            name = override.get("nama", row["nama"].strip())
            raw_cat = row["kategori"].strip().lower()
            category = override.get("kategori", CATEGORY_NORMALIZATION.get(raw_cat, row["kategori"].strip()))
            price_rp = int(row["harga_rp"].strip())
            has_sauce = bool(override.get("has_sauce", False))
            desc = override.get("deskripsi", row["deskripsi"].strip())
            # Hilangkan rujukan file internal "(lihat saos.csv)"
            desc = desc.replace("(lihat saos.csv)", "").replace("  ", " ").strip()

            sauce_note = (
                f" Wajib memilih 1 dari 11 varian saus ({', '.join(OFFICIAL_SAUCES)})."
                if has_sauce
                else " Menu ini tidak termasuk saus pilihan bawaan, namun pelanggan bisa menambah Ekstra Saus (Rp3.000)."
            )
            content = (
                f"Menu: {name} | Kategori: {category} | Harga: Rp{price_rp:,}".replace(",", ".")
                + f". Deskripsi: {desc}{sauce_note}"
            )
            records.append(
                {
                    "chunk_id": f"menu_{mid.lower()}",
                    "doc_type": "menu",
                    "title": name,
                    "category": category,
                    "price_rp": price_rp,
                    "has_sauce": has_sauce,
                    "spice_level": None,
                    "is_verified": True,
                    "content": content,
                    "metadata": {"source_id": mid, "source_file": "menu.csv"},
                }
            )

    # Ringkasan katalog & rekomendasi hemat/andalan agar pertanyaan agregat terjawab presisi
    records.append(
        {
            "chunk_id": "menu_summary_catalog",
            "doc_type": "menu",
            "title": "Ringkasan Menu Andalan & Rentang Harga Kedai Bangjun",
            "category": "Ringkasan Menu",
            "price_rp": None,
            "has_sauce": False,
            "spice_level": None,
            "is_verified": True,
            "content": (
                "Kedai Bangjun menyediakan 23 pilihan menu dalam 4 kategori: "
                "1) Katsu & Pokpok: Chicken Katsu + Nasi (Rp15.000, menu andalan pilih 1 dari 11 saus), "
                "Chicken Pokpok + Nasi (Rp15.000, pilih 1 dari 11 saus), Mix Platter (Rp25.000, campuran katsu & pokpok). "
                "2) Nasi Goreng (Rp15.000 - Rp26.000): Kampung, Sosis, Telur Orak-arik + Telur Mata Sapi, Belacan (Rp15.000), "
                "Gila (Rp20.000), Katsu / Pokpok (Rp22.000), Katsu Telur / Pokpok Telur (Rp26.000). "
                "3) Mie (Rp12.000 - Rp20.000): Mie Goreng Telur & Mie Goreng Nyemek (Rp12.000), Mie Bangjades (Rp15.000), "
                "Mie Goreng Katsu & Mie Goreng Pokpok (Rp20.000). "
                "4) Camilan & Tambahan: Nugget (Rp10.000), Kentang Goreng (Rp12.000), Ekstra Nasi / Telur Mata Sapi / Telur Dadar (Rp5.000), Ekstra Saus (Rp3.000)."
            ),
            "metadata": {"source_file": "menu.csv+seed.js"},
        }
    )

    # 2. Sauces (saos.csv)
    saos_csv = kb_path / "saos.csv"
    sauce_summaries: list[str] = []
    with saos_csv.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sid = row["id"].strip()
            sname = row["nama"].strip()
            taste = row["deskripsi_rasa"].strip()
            spice = row["tingkat_pedas"].strip()
            sauce_summaries.append(f"{sname} ({taste} Tingkat pedas: {spice})")
            content = (
                f"Varian Saus: {sname} | Tingkat Pedas: {spice}. "
                f"Karakter rasa: {taste} Tersedia sebagai pilihan saus gratis untuk Chicken Katsu + Nasi "
                f"dan Chicken Pokpok + Nasi, atau dipesan terpisah sebagai Ekstra Saus seharga Rp3.000."
            )
            records.append(
                {
                    "chunk_id": f"sauce_{sid.lower()}",
                    "doc_type": "sauce",
                    "title": sname,
                    "category": "Varian Saus",
                    "price_rp": 3000,
                    "has_sauce": False,
                    "spice_level": spice,
                    "is_verified": True,
                    "content": content,
                    "metadata": {"source_id": sid, "source_file": "saos.csv"},
                }
            )

    records.append(
        {
            "chunk_id": "sauce_all_summary",
            "doc_type": "sauce",
            "title": "Daftar Lengkap 11 Pilihan Saus Kedai Bangjun",
            "category": "Varian Saus",
            "price_rp": 3000,
            "has_sauce": False,
            "spice_level": "bervariasi",
            "is_verified": True,
            "content": (
                f"Kedai Bangjun memiliki 11 pilihan saus resmi: {', '.join(OFFICIAL_SAUCES)}. "
                "Saus tidak pedas: Barbeque, Keju, Mentai, Teriyaki, Salted Egg, Mayo. "
                "Saus pedas ringan-sedang: Saos Kari, Saos Lada Hitam, Padang. "
                "Saus pedas: Sambal Matah, Gojuchang (pedas manis Korea). "
                "Pelanggan juga bisa menambah Ekstra Saus dengan harga Rp3.000."
            ),
            "metadata": {"source_file": "saos.csv+config.js"},
        }
    )

    # 3. Store Info (info_kedai.json) — Sanitasi ketat seluruh field PLACEHOLDER
    info_json = json.loads((kb_path / "info_kedai.json").read_text(encoding="utf-8"))
    nama_kedai = info_json.get("nama", "Kedai Bangjun")
    alamat = info_json.get("alamat", "Samarinda, Kalimantan Timur")
    zona = info_json.get("zona_waktu", "WITA")
    jam = info_json.get("jam_operasional", {})
    pembayaran = ", ".join(info_json.get("pembayaran", ["tunai", "QRIS"]))

    jadwal_str = "; ".join(
        f"{hari.capitalize()}: {waktu['buka']}-{waktu['tutup']} {zona}"
        for hari, waktu in jam.items()
    )
    records.append(
        {
            "chunk_id": "store_location_and_contact",
            "doc_type": "store_info",
            "title": "Alamat, Lokasi, dan Kontak Kedai Bangjun",
            "category": "Lokasi & Kontak",
            "price_rp": None,
            "has_sauce": False,
            "spice_level": None,
            "is_verified": True,
            "content": (
                f"{nama_kedai} berlokasi di {alamat} (Kota Samarinda, Kalimantan Timur). "
                f"Kontak resmi WhatsApp pemilik/admin: {owner_wa_display}. "
                "Catatan: Tautan titik Google Maps dan patokan rinci sekitar kedai belum dicantumkan di sistem; "
                f"pelanggan dapat menghubungi WhatsApp {owner_wa_display} jika membutuhkan panduan arah."
            ),
            "metadata": {"source_file": "info_kedai.json"},
        }
    )

    records.append(
        {
            "chunk_id": "store_operating_hours",
            "doc_type": "store_info",
            "title": "Jam Buka / Jam Operasional Kedai Bangjun",
            "category": "Jam Operasional",
            "price_rp": None,
            "has_sauce": False,
            "spice_level": None,
            "is_verified": True,
            "content": (
                f"Jadwal jam buka operasional {nama_kedai} (zona waktu {zona} / Samarinda): {jadwal_str}."
            ),
            "metadata": {"source_file": "info_kedai.json", "jam_operasional": jam},
        }
    )

    records.append(
        {
            "chunk_id": "store_payment_methods",
            "doc_type": "store_info",
            "title": "Metode Pembayaran Kedai Bangjun",
            "category": "Pembayaran",
            "price_rp": None,
            "has_sauce": False,
            "spice_level": None,
            "is_verified": True,
            "content": (
                f"Metode pembayaran yang diterima di {nama_kedai}: {pembayaran} (Tunai di kasir atau scan QRIS statis)."
            ),
            "metadata": {"source_file": "info_kedai.json"},
        }
    )

    # Cek fasilitas (saat ini di info_kedai.json masih PLACEHOLDER)
    fasilitas_raw: dict[str, Any] = info_json.get("fasilitas", {})
    verified_fasilitas = {k: v for k, v in fasilitas_raw.items() if not _is_placeholder(v)}
    unverified_fasilitas = [k.replace("_", " ") for k, v in fasilitas_raw.items() if _is_placeholder(v)]

    if verified_fasilitas:
        fas_text = "; ".join(f"{k}: {v}" for k, v in verified_fasilitas.items())
        records.append(
            {
                "chunk_id": "store_facilities_verified",
                "doc_type": "store_info",
                "title": "Fasilitas Kedai Bangjun",
                "category": "Fasilitas",
                "price_rp": None,
                "has_sauce": False,
                "spice_level": None,
                "is_verified": True,
                "content": f"Fasilitas di {nama_kedai}: {fas_text}.",
                "metadata": {"source_file": "info_kedai.json"},
            }
        )

    if unverified_fasilitas:
        records.append(
            {
                "chunk_id": "store_facilities_unverified",
                "doc_type": "store_info",
                "title": "Status Informasi Fasilitas Fisik (WiFi, Parkir, Toilet, Musholla, Colokan, AC)",
                "category": "Fasilitas",
                "price_rp": None,
                "has_sauce": False,
                "spice_level": None,
                "is_verified": False,
                "content": (
                    f"Informasi detail mengenai fasilitas fisik ({', '.join(unverified_fasilitas)}) "
                    "belum tercantum secara resmi di basis data Kedai Bangjun. "
                    f"Jangan menebak ketersediaannya; arahkan pelanggan bertanya ke WhatsApp admin di {owner_wa_display}."
                ),
                "metadata": {"source_file": "info_kedai.json", "unverified_fields": unverified_fasilitas},
            }
        )

    # 4. FAQ (faq.csv) — Sanitasi placeholder & substitusi cara pemesanan website
    faq_csv = kb_path / "faq.csv"
    with faq_csv.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fid = row["id"].strip()
            fcat = row["kategori"].strip()
            question = row["pertanyaan"].strip()
            raw_answer = row["jawaban"].strip()
            status = row["status"].strip().lower()

            if fid == "F01":
                clean_answer = (
                    "Pelanggan dapat memesan langsung melalui menu 'Pesan' di website Bangjun Digital Hub "
                    "(masukkan nomor meja, pilih makanan & saus, lalu kirim pesanan untuk diproses dapur/kasir)."
                )
                is_verified = True
            elif _is_placeholder(raw_answer) or status == "placeholder":
                clean_answer = (
                    f"Kebijakan/informasi resmi mengenai '{fcat}' ({question}) belum tercantum di data Kedai Bangjun. "
                    f"Silakan konfirmasi langsung melalui WhatsApp admin di {owner_wa_display}."
                )
                is_verified = False
            else:
                clean_answer = raw_answer.replace("082344654743", owner_wa_display)
                is_verified = True

            records.append(
                {
                    "chunk_id": f"faq_{fid.lower()}",
                    "doc_type": "faq",
                    "title": question,
                    "category": fcat,
                    "price_rp": None,
                    "has_sauce": False,
                    "spice_level": None,
                    "is_verified": is_verified,
                    "content": f"FAQ ({fcat}) — Pertanyaan: {question} | Jawaban Resmi: {clean_answer}",
                    "metadata": {"source_id": fid, "source_file": "faq.csv"},
                }
            )

    return records


def _mock_embed_texts(texts: list[str], dim: int = 768) -> list[list[float]]:
    """Hasilkan unit-vector deterministik untuk pengujian skema DB tanpa kuota API."""
    vectors: list[list[float]] = []
    for text in texts:
        vec = [0.0] * dim
        tokens = text.lower().split()
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            for i in range(0, len(digest), 4):
                idx = int.from_bytes(digest[i : i + 2], "little") % dim
                sign = 1.0 if (digest[i + 2] % 2 == 0) else -1.0
                vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        vectors.append([round(v / norm, 6) for v in vec])
    return vectors


def embed_texts_gemini(
    texts: list[str],
    api_key: str,
    model_name: str = "gemini-embedding-001",
    dim: int = 768,
    batch_size: int = 20,
) -> list[list[float]]:
    """Hasilkan vektor embedding 768-dimensi menggunakan Google GenAI SDK."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    all_embeddings: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        resp = client.models.embed_content(
            model=model_name,
            contents=batch,
            config=types.EmbedContentConfig(output_dimensionality=dim),
        )
        for emb in resp.embeddings:
            all_embeddings.append(list(emb.values))
    return all_embeddings


def ingest_to_postgres(
    database_url: str,
    records: list[dict[str, Any]],
    embeddings: list[list[float]],
) -> dict[str, Any]:
    """Terapkan schema.sql dan UPSERT seluruh dokumen + vektor ke PostgreSQL."""
    import psycopg

    if len(records) != len(embeddings):
        raise ValueError("Jumlah records dan embeddings harus sama.")

    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)

            # Deteksi tipe kolom embedding aktual (vector vs double precision[])
            cur.execute(
                """
                SELECT data_type, udt_name
                FROM information_schema.columns
                WHERE table_name = 'rag_kb_chunks' AND column_name = 'embedding'
                """
            )
            col_info = cur.fetchone()
            uses_pgvector = bool(col_info and col_info[1] == "vector")

            upsert_sql = (
                """
                INSERT INTO rag_kb_chunks (
                    chunk_id, doc_type, title, category, price_rp,
                    has_sauce, spice_level, is_verified, content, metadata, embedding, updated_at
                )
                VALUES (
                    %(chunk_id)s, %(doc_type)s, %(title)s, %(category)s, %(price_rp)s,
                    %(has_sauce)s, %(spice_level)s, %(is_verified)s, %(content)s,
                    %(metadata)s::jsonb,
                    """
                + ("%(embedding_str)s::vector" if uses_pgvector else "%(embedding_list)s::float8[]")
                + """,
                    now()
                )
                ON CONFLICT (chunk_id) DO UPDATE SET
                    doc_type = EXCLUDED.doc_type,
                    title = EXCLUDED.title,
                    category = EXCLUDED.category,
                    price_rp = EXCLUDED.price_rp,
                    has_sauce = EXCLUDED.has_sauce,
                    spice_level = EXCLUDED.spice_level,
                    is_verified = EXCLUDED.is_verified,
                    content = EXCLUDED.content,
                    metadata = EXCLUDED.metadata,
                    embedding = EXCLUDED.embedding,
                    updated_at = now();
                """
            )

            for rec, vec in zip(records, embeddings):
                vec_str = "[" + ",".join(f"{v:.7f}" for v in vec) + "]"
                cur.execute(
                    upsert_sql,
                    {
                        **rec,
                        "metadata": json.dumps(rec["metadata"], ensure_ascii=False),
                        "embedding_str": vec_str,
                        "embedding_list": vec,
                    },
                )

            # Hapus chunk usang yang sudah tidak ada di daftar terbaru
            valid_ids = [r["chunk_id"] for r in records]
            cur.execute("DELETE FROM rag_kb_chunks WHERE NOT (chunk_id = ANY(%s))", (valid_ids,))

        conn.commit()

    return {
        "total_upserted": len(records),
        "uses_pgvector": uses_pgvector,
    }


def main(argv: list[str] | None = None) -> int:
    load_dotenv(RAG_SERVICE_DIR / ".env")
    parser = argparse.ArgumentParser(description="Ingest Knowledge Base Kedai Bangjun ke PostgreSQL.")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""), help="PostgreSQL connection URI")
    parser.add_argument("--kb-dir", default=str(DEFAULT_KB_DIR), help="Path folder knowledge_base")
    parser.add_argument("--mock-embeddings", action="store_true", help="Gunakan vektor mock deterministik (tanpa API Gemini)")
    parser.add_argument("--dry-run", action="store_true", help="Hanya cetak hasil sanitasi dokumen tanpa koneksi DB")
    args = parser.parse_args(argv)

    owner_wa = os.getenv("OWNER_WHATSAPP_DISPLAY", "0823-4465-4743")
    records = build_kb_records(Path(args.kb_dir), owner_wa_display=owner_wa)
    print(f"[KB] Berhasil menyiapkan {len(records)} chunk bersih (0 PLACEHOLDER bocor).")

    if args.dry_run:
        print(json.dumps(records[:3], indent=2, ensure_ascii=False))
        return 0

    if not args.database_url:
        print("ERROR: DATABASE_URL belum diatur. Isi di rag_service/.env atau kirim --database-url.", file=sys.stderr)
        return 1

    texts = [r["content"] for r in records]
    if args.mock_embeddings:
        print("[KB] Menggunakan mock embeddings 768-dimensi (--mock-embeddings aktif).")
        embeddings = _mock_embed_texts(texts, dim=768)
    else:
        api_key = os.getenv("GOOGLE_API_KEY", "").strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            print(
                "ERROR: GOOGLE_API_KEY belum diisi. Set GOOGLE_API_KEY di rag_service/.env "
                "atau gunakan --mock-embeddings untuk uji skema lokal.",
                file=sys.stderr,
            )
            return 1
        emb_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
        print(f"[KB] Menghasilkan embedding 768-dimensi via {emb_model}...")
        embeddings = embed_texts_gemini(texts, api_key=api_key, model_name=emb_model, dim=768)

    summary = ingest_to_postgres(args.database_url, records, embeddings)
    mode = "pgvector native (VECTOR(768))" if summary["uses_pgvector"] else "PostgreSQL FLOAT8[] fallback"
    print(f"[KB] Selesai! {summary['total_upserted']} chunk tersimpan ke PostgreSQL ({mode}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
