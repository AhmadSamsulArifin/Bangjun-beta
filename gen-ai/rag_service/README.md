# Bangjun Bot — Layanan Chatbot RAG (`google-adk` + `googleapis/mcp-toolbox`)

Layanan REST API Gen AI untuk **Bangjun Digital Hub** (Capstone Project Asah 2026 — Tim **A26-CS167**).

## 1. Arsitektur Layanan

```text
Express Backend (POST /api/v1/chat, Timeout 15s)
   │  POST /chat  +  Header: X-API-Key
   ▼
FastAPI Service (rag_service/app/main.py)
   ├─ 0. PopularAnswerCache (In-Memory LRU + Tiered TTL: 10m FAQ/menu, 5m best-seller/budget, BYPASS real-time)
   ├─ 1. Guard & Calibrated IndoBERTweet Router + Smart Operational Guardrails (intent_pipeline/classify.py, T=1.3474, thr=0.80)
   │     ├─ tanya_menu  ──► MenuAgent (google-adk) ──────┐
   │     ├─ tanya_toko  ──► StoreInfoAgent (google-adk) ─┼─► ToolboxToolset (toolbox-adk) + Live WITA Clock Tool
   │     ├─ ulasan      ──► Sub-Router Ulasan:           │        │
   │     │                    ├─ Komplain -> intent="keluhan", escalate=true (WA tombol UI)
   │     │                    └─ Pujian   -> intent="ulasan",  escalate=false
   │     ├─ pesan       ──► Panduan menu "Pesan" di web / WA reservasi (escalate=false)
   │     ├─ klarifikasi ──► Minta perjelas pertanyaan (< 0.80, escalate=false)
   │     └─ lainnya     ──► Sapaan ramah / Penolakan sopan Out-of-Context (escalate=false)
   ▼
MCP Toolbox Server (googleapis/mcp-toolbox v1.0, mcp/tools.yaml)
   ├─ Embedded Semantic Search (embeddedBy: gemini-embedding-001, 768-dim)
   ├─ Hybrid Read-Only SQL (rag_kb_chunks + live menu_items)
   ├─ Best Seller Transaksi 7-30 Hari (order_items + orders paid + available=true)
   ├─ Budget Builder Deterministik (kombinasi menu utama + camilan <= budget)
   └─ Kesibukan Dapur Real-Time (orders hari ini WITA berstatus baru/diproses)
   ▼
PostgreSQL (Neon Serverless pgvector / PostgreSQL 13+ Lokal)
```

## 2. Cara Menjalankan Secara Lokal

### Prasyarat
- Python 3.12+ dengan paket pada `rag_service/requirements.txt` terinstal.
- PostgreSQL aktif (Neon Serverless PostgreSQL atau PostgreSQL lokal).
- API Key Gemini dari Google AI Studio (`GOOGLE_API_KEY`).

### Langkah 1 — Konfigurasi `.env`
Salin `rag_service/.env.example` menjadi `rag_service/.env`, lalu isi `GOOGLE_API_KEY`, `DATABASE_URL`, dan `GENAI_API_KEY` (samakan dengan `GENAI_API_KEY` pada `backend/.env`).

### Langkah 2 — Ingest Knowledge Base ke PostgreSQL
Jalankan dari folder `Bangjun-beta/gen-ai`:
```powershell
$env:PYTHONPATH="."
python -m rag_service.kb.ingest
```
*(Untuk menguji pembuatan tabel & sanitasi 48 dokumen KB tanpa memotong kuota Gemini API, tambahkan flag `--mock-embeddings` atau `--dry-run`).*

### Langkah 3 — Jalankan Server FastAPI (+ Auto-Start MCP Toolbox)
Jika binary `toolbox.exe` sudah berada di `rag_service/bin/toolbox.exe` (atau `toolbox` ada di `PATH`) dan `AUTO_START_MCP_TOOLBOX=true`, FastAPI akan otomatis menyalakan server `mcp-toolbox` di `127.0.0.1:5000`:
```powershell
$env:PYTHONPATH="."
python -m uvicorn rag_service.app.main:app --host 0.0.0.0 --port 8000
```
- **Swagger UI Interaktif:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`
- **Endpoint Kontrak Backend:** `POST http://localhost:8000/chat`

## 3. Pengujian Otomatis (`pytest`)

Dari folder `Bangjun-beta/gen-ai`:
```powershell
$env:PYTHONPATH="."
python -m pytest rag_service/tests -v
```

## 4. Deployment Online (Hugging Face Spaces Docker / Cloud Run)

Build image menggunakan konteks folder `Bangjun-beta/gen-ai/`:
```bash
docker build -f rag_service/Dockerfile -t bangjun-rag-service .
docker run -p 7860:7860 --env-file rag_service/.env bangjun-rag-service
```

## 5. Sumber Data, Model, & Library
- **Dataset Intent & Knowledge Base:** Data sintetis buatan tim A26-CS167 (`bangjun_intent_dataset/`, seed 42) — **bukan** pesan pelanggan asli, ditambah katalog menu resmi atas izin pemilik Kedai Bangjun.
- **Model Klasifikasi Intent:** `indolem/indobertweet-base-uncased` (fine-tuned + temperature scaling `T=1.3474`, ambang `0.80`).
- **Framework Agent & MCP:** `google-adk`, `toolbox-adk`, dan `googleapis/mcp-toolbox` v1.0.0.
- **Model Generatif & Embedding:** Google Gemini API (`gemini-2.5-flash` & `gemini-embedding-001`, 768 dimensi).
- **Versi Prompt Terstruktur:** `PROMPT_VERSION = 1.2.0` (`rag_service/app/prompts.py`).
