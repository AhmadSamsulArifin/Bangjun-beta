"""Unit test untuk sanitasi Knowledge Base, mock vector embedding, dan validasi tools.yaml MCP Toolbox."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import yaml

from rag_service.kb.ingest import OFFICIAL_SAUCES, _mock_embed_texts, build_kb_records

RAG_DIR = Path(__file__).resolve().parents[1]
TOOLS_YAML = RAG_DIR / "mcp" / "tools.yaml"
TOOLBOX_EXE = RAG_DIR / "bin" / "toolbox.exe"


def test_kb_sanitization_no_placeholder_leaks():
    records = build_kb_records()
    # 23 menu + 1 ringkasan menu + 11 saus + 1 ringkasan saus + 4 info toko + 8 FAQ = 48 chunk
    assert len(records) == 48

    menu_records = [r for r in records if r["doc_type"] == "menu" and r["price_rp"] is not None]
    assert len(menu_records) == 23

    sauce_records = [r for r in records if r["doc_type"] == "sauce" and r["chunk_id"] != "sauce_all_summary"]
    assert len(sauce_records) == len(OFFICIAL_SAUCES) == 11

    # Pastikan tidak ada satu pun kata 'PLACEHOLDER' atau '{link_halaman_pemesanan}' yang bocor ke teks RAG
    for rec in records:
        assert "PLACEHOLDER" not in rec["title"].upper(), f"Placeholder bocor di title: {rec}"
        assert "PLACEHOLDER" not in rec["content"].upper(), f"Placeholder bocor di content: {rec}"
        assert "{link_halaman_pemesanan}" not in rec["content"]

    # Pastikan Mix Platter sudah disinkronkan dengan backend/db/seed.js
    mix_platter = next(r for r in records if r["chunk_id"] == "menu_m17")
    assert "katsu" in mix_platter["content"].lower() and "pokpok" in mix_platter["content"].lower()
    assert mix_platter["price_rp"] == 25000

    # Pastikan item yang belum dikonfirmasi owner ditandai is_verified=False secara eksplisit
    unverified_ids = {r["chunk_id"] for r in records if not r["is_verified"]}
    assert "store_facilities_unverified" in unverified_ids
    assert "faq_f05" in unverified_ids  # takeaway belum dikonfirmasi
    assert "faq_f07" in unverified_ids  # minuman belum ada daftar


def test_mock_embedding_dimensions_and_unit_norm():
    vecs = _mock_embed_texts(["Chicken Katsu Saus Mentai", "Jam buka hari Minggu"], dim=768)
    assert len(vecs) == 2
    for v in vecs:
        assert len(v) == 768
        norm = math.sqrt(sum(x * x for x in v))
        assert math.isclose(norm, 1.0, abs_tol=1e-3)


def test_mcp_tools_yaml_structure_and_binary_validation():
    docs = list(yaml.safe_load_all(TOOLS_YAML.read_text(encoding="utf-8")))
    kinds = [d["kind"] for d in docs if d]
    assert "source" in kinds
    assert "embeddingModel" in kinds
    assert kinds.count("tool") == 7
    assert kinds.count("toolset") == 2

    tools_by_name = {d["name"]: d for d in docs if d and d["kind"] == "tool"}
    toolsets = {d["name"]: d["tools"] for d in docs if d and d["kind"] == "toolset"}
    assert set(toolsets.keys()) == {"menu_toolset", "store_toolset"}
    assert set(toolsets["menu_toolset"]) == {
        "search_menu_and_sauces_semantic",
        "filter_catalog_by_price_or_category",
        "get_best_seller_menu",
        "build_budget_meal_combos",
    }
    assert set(toolsets["store_toolset"]) == {
        "get_store_operational_summary",
        "search_store_and_faq_semantic",
        "get_kitchen_busyness_realtime",
    }

    # Pastikan seluruh tool baru bersifat read-only SQL dan memenuhi filter bisnis wajib
    best_seller_sql = tools_by_name["get_best_seller_menu"]["statement"]
    assert "order_items" in best_seller_sql
    assert "m.available = TRUE" in best_seller_sql
    assert "payment_status = 'paid'" in best_seller_sql

    kitchen_sql = tools_by_name["get_kitchen_busyness_realtime"]["statement"]
    assert "('baru', 'diproses')" in kitchen_sql
    assert "Asia/Makassar" in kitchen_sql

    budget_sql = tools_by_name["build_budget_meal_combos"]["statement"]
    assert "COALESCE(m.available, TRUE) = TRUE" in budget_sql
    assert "total_price_rp" in budget_sql
    assert "remaining_budget_rp" in budget_sql

    # Validasi langsung menggunakan binary resmi googleapis/mcp-toolbox v1.0.0 jika tersedia
    if TOOLBOX_EXE.exists():
        proc = subprocess.run(
            [str(TOOLBOX_EXE), "migrate", "--config", str(TOOLS_YAML), "--dry-run"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, f"Validasi toolbox.exe gagal: {proc.stderr}\n{proc.stdout}"
