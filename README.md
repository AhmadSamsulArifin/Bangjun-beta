# Bangjun Digital Hub

> **Platform pemesanan digital dan dukungan operasional untuk Kedai Bangjun**  
> Capstone Project Asah 2026 — Tim **A26-CS167**  
> Dicoding × GoTo

Bangjun Digital Hub adalah platform web yang membantu Kedai Bangjun mendigitalisasi pemesanan pelanggan, pencatatan transaksi, pemantauan antrean, dan pengambilan keputusan operasional. Sistem menghubungkan aplikasi pelanggan, dashboard staf, layanan Gen AI, dan analisis Data Science dalam satu alur.

---

## 1. Project Brief

### Latar Belakang

Kedai Bangjun merupakan UMKM kuliner/F&B di Samarinda dengan pelanggan utama mahasiswa. Berdasarkan hasil wawancara, proses pemesanan dine-in masih banyak dilakukan secara manual: pelanggan memilih menu, menyampaikan pesanan kepada kasir, lalu pesanan ditulis pada nota kertas dan diteruskan ke dapur. Nota dibuang setelah pesanan disajikan sehingga riwayat transaksi harian tidak tersimpan secara terstruktur.

Kondisi tersebut menimbulkan beberapa masalah:

- Pemilik tidak memiliki histori transaksi digital untuk mengevaluasi penjualan.
- Kebutuhan bahan baku utama, terutama beras dan ayam, masih diperkirakan secara manual.
- Stok dapat habis ketika kedai ramai sehingga berpotensi menimbulkan kehilangan penjualan.
- Pencatatan pesanan dan komunikasi kasir–dapur menambah waktu pelayanan.
- Rekapitulasi keuangan masih dilakukan secara manual pada akhir periode.

### Tujuan Produk

Bangjun Digital Hub dikembangkan untuk:

1. Mengurangi pencatatan pesanan menggunakan nota kertas.
2. Menyediakan pemesanan digital melalui website dan QR meja.
3. Mengirim pesanan ke dashboard kasir/dapur dan menyimpan transaksi ke PostgreSQL.
4. Menyediakan riwayat transaksi dan ringkasan omzet.
5. Menyediakan chatbot berbasis Gen AI/RAG untuk pertanyaan pelanggan terkait Kedai Bangjun.
6. Menyediakan prediksi kebutuhan stok beras dan ayam melalui model Data Science.
7. Menyediakan informasi yang lebih mudah dipahami untuk membantu pemilik merencanakan operasional.

### Target Pengguna

| Pengguna | Kebutuhan Utama |
|---|---|
| Pelanggan | Melihat menu, memesan dari ponsel, mengetahui status pesanan, dan memperoleh informasi menu |
| Kasir | Menerima pesanan, memverifikasi pembayaran, dan memantau transaksi |
| Dapur | Melihat antrean serta memperbarui status pengerjaan pesanan |
| Pemilik/Owner | Memantau omzet, menu terlaris, dan rekomendasi kebutuhan stok |

### Alur Produk Utama

```text
Pelanggan scan QR meja / membuka website
                  │
                  ▼
         Melihat menu dan memesan
                  │
                  ▼
          Backend Express API
                  │
         Validasi dan simpan data
                  │
                  ▼
           PostgreSQL Database
                  │
          ┌───────┴────────┐
          ▼                ▼
   Dashboard Kasir/     Data penjualan
       Dapur                 │
          │                  ▼
          │             Data Science
          │                  │
          │             Forecast stok
          │                  │
          └────────┬─────────┘
                   ▼
             Dashboard Owner

Pelanggan ──► Backend ──► Gen AI API
                              │
                       Intent Classification
                              │
                         RAG Knowledge Base
                              │
                       Jawaban / Eskalasi
```

---

## 2. Ruang Lingkup Produk

### Fitur Utama MVP

| Modul | Fitur | Deskripsi |
|---|---|---|
| Customer Platform | Digital Menu | Menampilkan daftar menu, harga, kategori, dan ketersediaan |
| Customer Platform | QR Table Ordering | Pelanggan masuk ke halaman pemesanan dengan nomor meja dari QR |
| Customer Platform | Cart & Checkout | Mengelola item, jumlah, pilihan saus, catatan, dan metode pembayaran |
| Customer Platform | Order Tracking | Menampilkan kode pesanan dan perkembangan status |
| Admin Platform | Admin Login | Autentikasi staf melalui JWT |
| Admin Platform | Order Queue | Menampilkan pesanan baru dan perubahan status secara real-time |
| Admin Platform | Payment Verification | Verifikasi pembayaran cash/QRIS secara manual |
| Admin Platform | Menu Management | Menambah, mengubah, menghapus, dan mengubah ketersediaan menu |
| Admin Platform | Business Reports | Menampilkan jumlah transaksi, omzet, dan menu terlaris |
| Gen AI | Bangjun Bot | Menjawab pertanyaan terkait menu/informasi kedai menggunakan intent classification dan RAG |
| Data Science | Stock Forecasting | Memprediksi kebutuhan stok beras dan ayam berdasarkan data penjualan |
| Data Science | Analytics Dashboard | Menampilkan insight dan rekomendasi bisnis melalui dashboard analitik |

### Batasan / Out of Scope

Fitur berikut tidak menjadi cakupan MVP sesuai Project Plan:

- Aplikasi mobile native Android/iOS.
- Integrasi langsung dengan sistem pihak ketiga seperti GrabFood.
- Payment gateway atau pembayaran e-wallet otomatis; pembayaran menggunakan cash/QRIS statis dan diverifikasi manual.
- Sistem absensi, payroll, dan manajemen lembur.
- Pencatatan biaya operasional non-bahan baku seperti sewa, listrik, dan air.
- Migrasi histori transaksi tahun-tahun sebelumnya karena arsip nota tidak tersedia.
- Chatbot yang berjalan langsung di WhatsApp/Telegram.
- Hosting LLM open-source secara lokal dan model analisis sentimen ulasan, kecuali disepakati sebagai pengembangan tambahan.

> **Catatan data dan keuangan:** Kedai Bangjun tidak memiliki arsip transaksi digital historis. Data sintetis boleh digunakan untuk pengembangan/pengujian dan wajib diberi label sebagai data sintetis. Sistem saat ini menghitung **omzet dari transaksi terbayar**, bukan laba bersih keseluruhan. Jangan menyebut omzet sebagai laba bersih tanpa data biaya yang memadai.

---

## 3. Teknologi

| Komponen | Teknologi |
|---|---|
| Frontend | React, Vite, Tailwind CSS, Axios |
| Backend | Node.js, Express.js |
| Database | PostgreSQL |
| Validasi | Joi |
| Autentikasi | JWT, bcryptjs |
| Komunikasi real-time | Server-Sent Events (SSE) |
| Gen AI Service | Python, FastAPI atau Flask, API LLM proprietary |
| RAG | Embedding model dan vector database (mis. ChromaDB/FAISS/Pinecone/Weaviate) |
| Data Science | Python, Pandas, NumPy, Scikit-learn/Statsmodels |
| Dashboard Data Science | Streamlit |
| Version Control | Git dan GitHub |

---

## 4. Struktur Repository

```text
Bangjun Digital Hub/
├── backend/
│   ├── db/
│   │   ├── migrations/
│   │   ├── schema.sql
│   │   ├── init.js
│   │   ├── seed.js
│   │   └── seed-synthetic-sales.js
│   ├── src/
│   │   ├── routes/
│   │   ├── app.js
│   │   ├── config.js
│   │   ├── db.js
│   │   ├── middleware.js
│   │   ├── server.js
│   │   └── upstream.js
│   ├── test/
│   └── README.md
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── api.js
│   │   └── AppContext.jsx
│   └── README.md
├── docs/
│   ├── API_DOCUMENTATION.md
│   ├── DATABASE_DOCUMENTATION.md
│   ├── GENAI_INTEGRATION_CONTRACT.md
│   ├── DATASCIENCE_INTEGRATION_CONTRACT.md
│   ├── FS1_CORE_DEVELOPMENT_REPORT.md
│   └── team-handover/
│       ├── FS2_SUPPORT_TASKS.md
│       └── FS3_SUPPORT_TASKS.md
└── README.md
```

---

# 5. Struktur Tim dan Pembagian Tanggung Jawab

Tim A26-CS167 terdiri dari enam anggota dengan tiga learning path: Full-Stack Developer, Next-Gen AI Engineer, dan Data Science Specialist.

| Learning Path | ID | Nama Anggota | Peran |
|---|---|---|---|
| Data Science | DS269B6Y0104 | Ahmad Qomarul Arifin | Data Science Specialist |
| Next-Gen AI Engineer | AE001B6Y1274 | Muhammad Syafiq Romadhon | AI Engineer |
| Data Science | DS269B6Y0106 | Ahmad Samsul Arifin | Data Science Specialist |
| Full-Stack | FS269B6Y1019 | Mohamad Ariel Saputra D Loi | AI Full-Stack Developer |
| Full-Stack | FS269B6Y1190 | Muhammad Irdhan Nur Faudzan | AI Full-Stack Developer |
| Full-Stack | FS269B6Y1243 | Muhammad Reffi Fadillah | AI Full-Stack Developer |

## 5.1 Full-Stack Development

Strategi kerja Full-Stack: **FS1 memegang pengembangan inti dan integrasi utama**, sementara FS2 dan FS3 membantu melalui pengujian modul serta UI refinement terbatas. Pembagian ini bertujuan menjaga konsistensi arsitektur dan menghindari pekerjaan ganda.

> Penempatan nama pada slot FS2 dan FS3 di bawah adalah usulan operasional. Konfirmasikan dengan anggota sebelum dijadikan pembagian final.

### FS1 — Core Backend, Database, dan System Integration

**PIC:** Muhammad Reffi Fadillah  
**Fokus:** Pengembangan mayoritas fondasi aplikasi dan integrasi lintas learning path.

#### Tugas Utama

- [x] Menyiapkan arsitektur frontend React/Vite dan backend Express.
- [x] Menyiapkan koneksi PostgreSQL, schema, seed, dan migration.
- [x] Mengembangkan REST API utama dengan prefix `/api/v1`.
- [x] Mengembangkan autentikasi admin menggunakan JWT dan bcryptjs.
- [x] Mengembangkan menu API dan order API.
- [x] Mengembangkan QR table ordering dan checkout.
- [x] Mengembangkan tracking pesanan berbasis UUID token.
- [x] Memisahkan status pembayaran dan status produksi pesanan.
- [x] Menyiapkan verifikasi pembayaran manual cash/QRIS.
- [x] Mengembangkan antrean pesanan dan pembaruan real-time menggunakan SSE.
- [x] Menyiapkan menu management dan business reports.
- [x] Menyiapkan backend proxy dan validasi respons layanan Gen AI.
- [x] Menyiapkan backend proxy dan validasi respons forecasting Data Science.
- [x] Mengintegrasikan halaman customer dan admin dengan API inti.
- [x] Menyusun dokumentasi API, database, dan kontrak integrasi.
- [ ] Menjalankan serta meluluskan seluruh backend integration tests menggunakan database khusus testing.
- [ ] Melakukan live integration test setelah layanan Gen AI tersedia.
- [ ] Melakukan live integration test setelah layanan Data Science tersedia.
- [ ] Menyelesaikan end-to-end testing, deployment, dan final handover.

#### Deliverables FS1

- Backend REST API dan database PostgreSQL.
- Frontend inti customer dan admin yang terhubung ke API.
- API documentation dan database documentation.
- Kontrak integrasi Gen AI dan Data Science.
- Hasil pengujian dan laporan kesiapan MVP.

### FS2 — Customer Platform Support

**PIC yang diusulkan:** Mohamad Ariel Saputra D Loi  
**Fokus:** Pengujian customer flow dan perbaikan UI ringan, bukan membangun ulang modul.

#### Tugas

- [ ] Menguji landing page dan navigasi pelanggan.
- [ ] Menguji QR meja, pemilihan meja manual, menu, kategori, dan pencarian.
- [ ] Menguji cart, pilihan saus, checkout cash/QRIS, dan pencegahan double-submit.
- [ ] Menguji halaman konfirmasi dan tracking pesanan.
- [ ] Memeriksa tampilan mobile, tablet, dan desktop.
- [ ] Melakukan UI refinement ringan berdasarkan temuan pengujian.
- [ ] Menyusun laporan QA Customer Platform beserta screenshot/bukti uji.

#### Batasan

- Tidak mengubah backend, database, API contract, atau logika transaksi tanpa persetujuan FS1.
- Bug API/backend dicatat dan diteruskan ke FS1.
- Perubahan UI harus melalui review FS1 sebelum digabung.

#### Deliverables FS2

- Checklist customer flow dengan status PASS/FAIL.
- Temuan UI/UX dan bukti screenshot.
- Pull request untuk refinement ringan jika diperlukan.
- `docs/qa/FS2_CUSTOMER_QA_REPORT.md`.

### FS3 — Admin Platform Support

**PIC yang diusulkan:** Muhammad Irdhan Nur Faudzan  
**Fokus:** Pengujian admin dashboard dan perbaikan UI ringan.

#### Tugas

- [ ] Menguji login, logout, dan navigasi dashboard admin.
- [ ] Menguji order queue dan pembaruan real-time SSE.
- [ ] Menguji indikator status pembayaran dan verifikasi pembayaran.
- [ ] Menguji alur status pesanan: baru → diproses → siap → selesai.
- [ ] Menguji menu management: tambah, edit, ketersediaan, dan hapus dengan konfirmasi.
- [ ] Menguji laporan omzet, filter periode, grafik, dan tampilan forecasting.
- [ ] Memeriksa responsivitas dashboard pada tablet dan desktop.
- [ ] Melakukan UI refinement ringan berdasarkan hasil QA.
- [ ] Menyusun laporan QA Admin Platform beserta bukti pengujian.

#### Batasan

- Tidak mengubah backend, skema database, autentikasi, aturan status, atau formula laporan tanpa persetujuan FS1.
- Bug API/backend dicatat dan diteruskan ke FS1.
- Perubahan UI harus melalui review FS1 sebelum digabung.

#### Deliverables FS3

- Checklist admin flow dengan status PASS/FAIL.
- Temuan UI/UX dan bukti screenshot.
- Pull request untuk refinement ringan jika diperlukan.
- `docs/qa/FS3_ADMIN_QA_REPORT.md`.

---

## 5.2 Next-Gen AI Engineer

**PIC:** Muhammad Syafiq Romadhon  
**Fokus:** Pengembangan model intent classification, sistem RAG, dan layanan REST API Gen AI.

### Tugas dan Checklist

#### A. Analisis dan Dataset Intent

- [ ] Mendokumentasikan masalah bisnis yang diselesaikan chatbot pada README/dokumentasi Gen AI.
- [ ] Menentukan minimal empat intent, misalnya:
  - `tanya_menu` / pertanyaan produk.
  - `pemesanan`.
  - `keluhan`.
  - `di_luar_konteks` atau intent lain yang disepakati.
- [ ] Menyusun dataset teks berlabel bersama tim.
- [ ] Melakukan preprocessing: pembersihan teks, normalisasi bahasa informal, dan penanganan data kosong/duplikat.
- [ ] Menjelaskan sumber dataset dan proses pelabelan.

#### B. Model Intent Classification

- [ ] Melatih model klasifikasi intent menggunakan dataset yang disepakati.
- [ ] Membandingkan minimal dua model atau konfigurasi menggunakan metrik yang sama.
- [ ] Menyiapkan pembagian data train/test yang sesuai.
- [ ] Melaporkan metrik evaluasi, minimal precision, recall, dan F1-score.
- [ ] Menjelaskan alasan pemilihan model terbaik dan keterbatasannya.

#### C. Retrieval-Augmented Generation (RAG)

- [ ] Menyiapkan knowledge base Kedai Bangjun.
- [ ] Menggunakan data menu, harga, kategori, pilihan saus, FAQ, lokasi, dan jam operasional yang sudah dikonfirmasi.
- [ ] Menyiapkan preprocessing dokumen dan chunking.
- [ ] Menggunakan embedding model.
- [ ] Menyiapkan vector database (mis. ChromaDB, FAISS, Pinecone, atau Weaviate).
- [ ] Menghubungkan hasil retrieval ke model generation/API LLM proprietary.
- [ ] Menyusun prompt terstruktur agar jawaban konsisten dan sesuai konteks Kedai Bangjun.

#### D. REST API dan Integrasi

- [ ] Menyediakan layanan FastAPI atau Flask yang dapat diakses oleh backend Full-Stack.
- [ ] Menyediakan endpoint `POST /chat`.
- [ ] Mengikuti kontrak request/response di `docs/GENAI_INTEGRATION_CONTRACT.md`.
- [ ] Mengembalikan `intent`, `confidence`, `answer`, dan `escalate` sesuai skema.
- [ ] Mengarahkan pertanyaan menu ke RAG.
- [ ] Mengembalikan sinyal eskalasi untuk keluhan pelanggan; keluhan tidak boleh dijawab seolah-olah sudah diselesaikan oleh bot.
- [ ] Menolak pertanyaan di luar konteks usaha secara sopan.
- [ ] Menangani input tidak valid, API LLM lambat, kuota habis, dan kegagalan layanan.
- [ ] Menyediakan dokumentasi API yang dapat dicoba (Swagger/OpenAPI).

#### E. Pengujian dan Deliverables

- [ ] Menguji minimal 10 pertanyaan di luar konteks dan mendokumentasikan hasilnya.
- [ ] Menguji pertanyaan menu/harga/saus/FAQ dengan jawaban yang sesuai knowledge base.
- [ ] Menguji skenario keluhan dan eskalasi.
- [ ] Menyimpan kode layanan, dataset intent, notebook/model, knowledge base, prompt template, README, dan hasil evaluasi di repositori.
- [ ] Menyediakan URL layanan, API key melalui kanal rahasia, dan panduan integrasi kepada FS1.

**Deliverables AI Engineer:**
- Source code layanan FastAPI/Flask.
- Dataset intent dan preprocessing.
- Model klasifikasi intent beserta evaluasinya.
- RAG pipeline dan knowledge base.
- Prompt template.
- Dokumentasi API.
- Bukti pengujian dan URL layanan.

**Di luar cakupan utama:** chatbot yang berjalan langsung di WhatsApp/Telegram, hosting LLM open-source lokal, dan model analisis sentimen ulasan pelanggan.

### Hasil Perbandingan Model & Evaluasi Intent Classification

Eksperimen klasifikasi intent didokumentasikan pada `gen-ai/intent_pipeline/` (`02_baseline_tfidf.ipynb`, `03_finetune_indobert.ipynb`, dan `04_calibration_and_threshold.ipynb`).

- **Dataset & Split:** Dataset sintetis berlabel (bukan log percakapan pelanggan asli) dengan 5 kelas intent (`tanya_menu`, `tanya_toko`, `ulasan`, `pesan`, `lainnya`). Setelah pembersihan dan deduplikasi: `train` = 3.721, `val` = 789, `test` = 1.166 (frame kalimat berbeda dari train), dan `test_hard` = 100 (multi-intent, singkatan, typo, dan *hard negative*).

#### Perbandingan Model (Macro F1 & Recall Kelas Kritis)

| Model | Pendekatan / Konfigurasi | Val Macro F1 | Test Macro F1 (n=1.166) | Test Hard Macro F1 (n=100) | Recall `ulasan` (test / hard) | Recall `pesan` (test / hard) |
|---|---|---|---|---|---|---|
| Logistic Regression | TF-IDF word+char (`C=0.1`) | 1.0000 | 0.7869 | 0.7909 | 0.724 / 0.700 | 0.803 / 0.800 |
| LinearSVC | TF-IDF word+char (`C=0.1`) | 1.0000 | 0.8202 | 0.8222 | 0.770 / 0.800 | 0.838 / 0.850 |
| IndoBERT | `indobenchmark/indobert-base-p1` (seed 42, 4 epoch) | 0.9960 | 0.9236 | 0.8680 | 0.946 / 0.950 | 0.906 / 0.900 |
| **IndoBERTweet (Terpilih)** | `indolem/indobertweet-base-uncased` (seed 42, 4 epoch, `max_len=48`) | **1.0000** | **0.9408** | **0.9270** | **0.941 / 1.000** | **0.957 / 1.000** |

#### Evaluasi Per Kelas — Model Terpilih (`IndoBERTweet`)

| Kelas Intent | `test` Precision | `test` Recall | `test` F1 (n=1.166) | `test_hard` Precision | `test_hard` Recall | `test_hard` F1 (n=100) |
|---|---|---|---|---|---|---|
| `tanya_menu` | 0.941 | 0.957 | 0.949 | 0.950 | 0.950 | 0.950 |
| `tanya_toko` | 0.905 | 0.940 | 0.922 | 0.833 | 1.000 | 0.909 |
| `ulasan` | 0.934 | 0.941 | 0.938 | 0.909 | 1.000 | 0.952 |
| `pesan` | 0.991 | 0.957 | 0.974 | 1.000 | 1.000 | 1.000 |
| `lainnya` | 0.935 | 0.906 | 0.921 | 1.000 | 0.700 | 0.824 |
| **Macro Avg** | **0.941** | **0.941** | **0.941** | **0.938** | **0.930** | **0.927** |

#### Kalibrasi Probabilitas & Ambang Confidence

- **Temperature Scaling:** Dikalibrasi pada split terstratifikasi 20% `test` (`n=233`) menghasilkan `T = 1.3474` (`gen-ai/intent_pipeline/models/calibration.json`).
  - Holdout `test_eval` (80% `test`, `n=933`): NLL `0.2138 → 0.1912`, ECE `0.0375 → 0.0177`, Brier `0.0983 → 0.0930`.
  - `test_hard` (`n=100`): NLL `0.3526 → 0.3019`, ECE `0.0472 → 0.0265`, Brier `0.1233 → 0.1223`.
- **Confidence Threshold (`0.80`):** Prediksi dengan confidence `< 0.80` diarahkan ke intent fallback `klarifikasi`.
  - Pada `test_eval`: coverage `93.14%` (869/933), akurasi prediksi diterima `96.78%`, menangkap `26/54` kesalahan prediksi.
  - Pada `test_hard`: coverage `93.00%` (93/100), akurasi prediksi diterima `95.70%`, menangkap `3/7` kesalahan prediksi.

#### Alasan Pemilihan & Keterbatasan

- **Alasan Pemilihan:** `IndoBERTweet` unggul konsisten di `test` (Macro F1 `0.9408`) dan terutama `test_hard` (`0.9270`, unggul +5,9 poin dari `IndoBERT` dan +10,5 poin dari `LinearSVC`) karena pretraining pada teks media sosial Indonesia lebih tangguh terhadap bahasa kasual, singkatan, dan typo. Recall kelas kritis (`ulasan` dan `pesan`) mencapai `1.000` pada `test_hard`.
- **Keterbatasan:** (1) Pelatihan dan evaluasi masih menggunakan dataset sintetis sehingga perlu validasi ulang saat data percakapan pelanggan nyata tersedia; (2) pada `test_hard`, recall kelas `lainnya` masih `0.700` (6 dari 7 kesalahan adalah pesan *hard negative* yang terklasifikasi ke intent domain); (3) eksperimen transformer baru dijalankan pada 1 seed (`seed=42`) dan ukuran bobot model (~422 MB) lebih berat dibanding baseline TF-IDF.

---

## 5.3 Data Science

Dua anggota Data Science bekerja pada analisis data, persiapan dataset, pemodelan forecasting, dashboard, dan penyediaan hasil yang dapat digunakan oleh Full-Stack.

### DS1 — Business Analysis, Data Wrangling, dan Dashboard

**PIC:** Ahmad Qomarul Arifin

#### Tugas dan Checklist

- [x] Mengidentifikasi akar masalah operasional Kedai Bangjun dan menjelaskan peran data dalam solusi.
- [x] Merumuskan minimal tiga pertanyaan bisnis yang dapat dijawab dengan analisis data.
- [x] Menyepakati kebutuhan dan format data bersama FS dan AI Engineer.
- [x] Melakukan proses data gathering, assessing, dan cleaning untuk data yang tersedia.
- [x] Menyiapkan dataset sintetis berlabel jika data transaksi primer belum mencukupi.
- [x] Menjelaskan bahwa dataset sintetis bukan histori transaksi aktual.
- [x] Menyusun data dictionary.
- [x] Melakukan transformasi/feature engineering sesuai kebutuhan model.
- [x] Menyiapkan pembaruan dataset melalui unggahan file atau sumber data yang disepakati.
- [x] Mengembangkan dashboard interaktif Streamlit sebagai Side Quest.
- [x] Menampilkan indikator bisnis dan filter yang relevan.
- [x] Mengintegrasikan dashboard/hasil analisis dengan aplikasi Full-Stack sesuai kesepakatan API.

**Deliverables DS1:**
- Dokumen pertanyaan bisnis (`data-science/README.md`).
- Skrip/notebook data wrangling (`data-science/notebooks/01_data_wrangling.py`).
- Dataset bersih dan berlabel (`data-science/data/synthetic_daily_sales.csv`).
- Data dictionary (`data-science/DATA_DICTIONARY.md`).
- Dashboard Streamlit (`data-science/app_streamlit.py` — *deployed* di Streamlit Community Cloud).
- Insight dan dokumentasi pembaruan data (`data-science/BUSINESS_INSIGHTS.md`).

### DS2 — Forecasting Model, Evaluasi, dan Rekomendasi

**PIC:** Ahmad Samsul Arifin

#### Tugas dan Checklist

- [x] Mengolah dan menganalisis data untuk menjawab pertanyaan bisnis.
- [x] Mendokumentasikan proses eksperimen dan hasil analisis.
- [x] Menentukan pendekatan forecasting yang sesuai untuk kebutuhan beras dan ayam.
- [x] Mengembangkan minimal dua model/konfigurasi forecasting.
- [x] Melakukan feature engineering dan mengevaluasi pengaruhnya terhadap performa.
- [x] Menyiapkan train/test split yang sesuai untuk data deret waktu dan mencegah data leakage.
- [x] Menguji model pada data yang tidak digunakan untuk training.
- [x] Memilih metrik evaluasi yang sesuai dan melaporkan hasilnya.
- [x] Membandingkan model dan menjelaskan keterbatasannya.
- [x] Menyajikan insight dan rekomendasi operasional yang mudah dipahami owner.
- [x] Mengekspor hasil prediksi dalam format terstruktur (mis. JSON/format yang disepakati).
- [x] Mengintegrasikan hasil prediksi melalui REST API bersama FS1.

**Deliverables DS2:**
- Skrip/notebook pemodelan forecasting (`data-science/notebooks/02_feature_engineering_and_modeling.py`).
- Minimal dua hasil eksperimen/model atau konfigurasi (*Ridge Regression* vs *Random Forest Regressor*).
- Tabel perbandingan performa (MAE & RMSE pada `data-science/README.md`).
- Hasil evaluasi pada data uji kronologis (*chronological test split*).
- Insight dan rekomendasi (`data-science/BUSINESS_INSIGHTS.md` & `data-science/UAT_FEEDBACK_MITRA.md`).
- Output prediksi terstruktur (`GET /forecast` JSON sesuai kontrak).
- Dokumentasi cara menggunakan model/API (`data-science/api.py` & `data-science/README.md`).

### Hasil Perbandingan Model & Evaluasi Forecasting

Eksperimen pemodelan *time series forecasting* didokumentasikan pada `data-science/notebooks/` (`01_data_wrangling.py` dan `02_feature_engineering_and_modeling.py`).

- **Dataset & Split:** Dataset sintetis berlabel (`is_synthetic = True`) sebanyak 183 hari (1 Juni – 30 November 2026) yang disimulasikan berdasarkan estimasi operasional mitra (beras 20–25 kg/hari, ayam ~20 kg/hari). Setelah rekayasa fitur historis (`lag_1`, `lag_7`, dan `rolling_mean_7` dengan `shift(1)` untuk mencegah *data leakage*), data dibagi secara kronologis (*chronological split* 80:20): **140 hari data latih** dan **36 hari data uji**.

#### Perbandingan Model (MAE & RMSE pada Data Uji)

| Komoditas | Model / Konfigurasi | MAE (kg) | RMSE (kg) | Status Pemilihan |
| :--- | :--- | :---: | :---: | :--- |
| **Beras** | **Ridge Regression (`alpha=1.0`)** | **2.02** | **2.39** | **Terpilih (Best Model)** |
| **Beras** | Random Forest Regressor (`n_estimators=100, max_depth=5`) | 2.10 | 2.48 | Pembanding |
| **Ayam** | **Ridge Regression (`alpha=1.0`)** | **1.45** | **1.75** | **Terpilih (Best Model)** |
| **Ayam** | Random Forest Regressor (`n_estimators=100, max_depth=5`) | 1.54 | 1.85 | Pembanding |

#### Alasan Pemilihan & Keterbatasan
- **Alasan Pemilihan:** *Ridge Regression* menghasilkan galat prediksi (*error*) paling rendah pada kedua komoditas (rata-rata selisih ~2,02 kg untuk beras dan ~1,45 kg untuk ayam) serta ringan dan cepat saat dijalankan melalui REST API (`GET /forecast`). Model terbaik disimpan pada `data-science/models/model_beras.joblib` dan `data-science/models/model_ayam.joblib`.
- **Keterbatasan:** (1) Pelatihan dan evaluasi saat ini menggunakan dataset simulasi berlabel karena kedai belum memiliki arsip transaksi digital historis; (2) apabila data transaksi baru pada database masih kurang dari 7 hari saat demo/UAT, endpoint API menerapkan mekanisme *fallback* ke rata-rata operasional harian (23 kg beras dan 20 kg ayam) dan perlu dikalibrasi ulang secara berkala setelah data transaksi riil terkumpul.

### Catatan Data untuk Data Science

- Kedai Bangjun tidak mempunyai arsip nota/transaksi digital historis.
- Data awal dapat berupa data sintetis yang dibangun secara transparan untuk pengujian.
- Informasi wawancara menyebut kebutuhan harian sekitar 20–25 kg beras dan sekitar 20 kg ayam; angka ini adalah estimasi awal dari mitra, bukan deret waktu transaksi aktual.
- Data sintetis tidak boleh dipresentasikan sebagai data penjualan historis asli.
- Prediksi stok adalah estimasi kebutuhan berdasarkan model dan data yang tersedia, bukan pencatatan stok fisik aktual.
- Hasil forecasting wajib menyertakan tanggal target, nama bahan, satuan, dan nilai prediksi.

**Format respons forecasting yang disepakati:**

```json
{
  "date": "YYYY-MM-DD",
  "items": [
    {
      "name": "beras",
      "unit": "kg",
      "predicted": 25
    },
    {
      "name": "ayam",
      "unit": "kg",
      "predicted": 20
    }
  ]
}
```


## 6. Kontrak Integrasi Antarlearning Path

Dokumen kontrak rinci:

- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Documentation](docs/DATABASE_DOCUMENTATION.md)
- [Gen AI Integration Contract](docs/GENAI_INTEGRATION_CONTRACT.md)
- [Data Science Integration Contract](docs/DATASCIENCE_INTEGRATION_CONTRACT.md)
- [FS1 Core Development Report](docs/FS1_CORE_DEVELOPMENT_REPORT.md)
- [FS2 Support Tasks](docs/team-handover/FS2_SUPPORT_TASKS.md)
- [FS3 Support Tasks](docs/team-handover/FS3_SUPPORT_TASKS.md)

### Integrasi Gen AI

Backend Express memanggil layanan Gen AI melalui `GENAI_API_URL`. API key disimpan di backend dan dikirim menggunakan header `X-API-Key`.

**Endpoint layanan Gen AI:**

`POST {GENAI_API_URL}/chat`

Request:

```json
{
  "message": "Apa menu andalan di Kedai Bangjun?"
}
```

Response:

```json
{
  "intent": "tanya_menu",
  "confidence": 0.95,
  "answer": "Informasi menu berdasarkan knowledge base Kedai Bangjun.",
  "escalate": false
}
```

### Integrasi Data Science

Data Science mengambil data penjualan dari backend:

`GET /api/v1/reports/daily-sales?from=YYYY-MM-DD&to=YYYY-MM-DD`

Akses layanan menggunakan `X-API-Key` sesuai konfigurasi service. Data yang dikembalikan hanya transaksi terbayar dan dikelompokkan berdasarkan zona waktu `Asia/Makassar` (WITA).

Backend mengambil hasil prediksi dari:

`GET {DS_API_URL}/forecast`

Respons harus sesuai format JSON forecasting di atas. Jika layanan belum tersedia, aplikasi menampilkan status layanan tidak terhubung dan tidak membuat angka prediksi palsu.

---

## 7. Status Pengerjaan

Status di bawah adalah titik awal pencatatan proyek. Perbarui checklist sesuai bukti pengerjaan aktual.

| Area | Status Awal | Catatan |
|---|---|---|
| Core backend dan API FS1 | Implemented | Fondasi route, validasi, autentikasi, dan integrasi inti tersedia |
| Database schema dan migration | Implemented | Inisialisasi serta seed lokal telah dijalankan |
| Frontend customer dan admin | Implemented | Build frontend telah berhasil dan aplikasi lokal sudah terhubung |
| Backend automated test | Needs Verification | Jalankan `npm test` dengan `TEST_DATABASE_URL` ke database khusus testing |
| Gen AI live service | Waiting External Service | Menunggu layanan AI Engineer aktif dan URL dikonfigurasi |
| Data Science live service | Waiting External Service | Menunggu API forecasting DS aktif dan URL dikonfigurasi |
| FS2 customer QA | To Do | Checklist di `docs/team-handover/FS2_SUPPORT_TASKS.md` |
| FS3 admin QA | To Do | Checklist di `docs/team-handover/FS3_SUPPORT_TASKS.md` |
| End-to-end testing dan UAT | To Do | Dilakukan setelah modul lintas learning path terintegrasi |

Status implementasi tidak boleh diubah menjadi selesai sebelum ada bukti pengujian atau hasil kerja yang dapat diperiksa.

---

## 8. Menjalankan Project Secara Lokal

### Prasyarat

- Node.js versi 20 atau lebih baru.
- npm.
- PostgreSQL.
- Git.

### 8.1 Backend

Masuk ke folder backend:

```powershell
cd backend
npm install
```

Buat file `backend/.env` secara lokal. Jangan commit file tersebut ke Git.

Contoh konfigurasi:

```env
PORT=3000
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/bangjun_dev
JWT_SECRET=REPLACE_WITH_A_LONG_RANDOM_SECRET
CORS_ORIGINS=http://localhost:5173

ADMIN_USERNAME=admin
ADMIN_PASSWORD=REPLACE_WITH_A_STRONG_PASSWORD

OWNER_WHATSAPP=628xxxxxxxxxx

GENAI_API_URL=
GENAI_API_KEY=

DS_API_URL=
DS_API_KEY=
SERVICE_API_KEY=

TEST_DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/bangjun_test
```

Ganti seluruh placeholder sesuai lingkungan lokal. Untuk password yang mengandung karakter khusus, gunakan URL encoding pada connection string.

Inisialisasi skema dan migrasi:

```powershell
npm run db:init
```

Masukkan menu awal dan akun admin:

```powershell
npm run db:seed
```

Jalankan backend:

```powershell
npm run dev
```

Health check:

`http://localhost:3000/api/v1/health`

### 8.2 Frontend

Buka terminal baru:

```powershell
cd frontend
npm install
```

Secara default frontend menggunakan API lokal:

`http://localhost:3000/api/v1`

Untuk mengubah URL, buat `frontend/.env` secara lokal:

```env
VITE_API_URL=http://localhost:3000/api/v1
```

Jalankan frontend:

```powershell
npm run dev
```

Buka:

`http://localhost:5173`

### 8.3 Pengujian

Backend menggunakan database khusus tes. Nama database harus mengandung kata `test` dan tidak boleh menunjuk ke database development/produksi.

PowerShell:

```powershell
cd backend
$env:TEST_DATABASE_URL="postgresql://postgres:YOUR_PASSWORD@localhost:5432/bangjun_test"
npm test
```

Build frontend:

```powershell
cd frontend
npm run build
```

> Jangan menjalankan automated test terhadap database produksi. Test suite dapat membersihkan dan mengisi ulang tabel pada database testing.

---

## 9. Environment Variables

| Variabel | Komponen | Fungsi |
|---|---|---|
| `PORT` | Backend | Port Express, default `3000` |
| `DATABASE_URL` | Backend | Koneksi PostgreSQL development/production |
| `TEST_DATABASE_URL` | Backend Test | Koneksi PostgreSQL khusus testing |
| `JWT_SECRET` | Backend | Secret untuk token admin |
| `CORS_ORIGINS` | Backend | Daftar origin frontend yang diizinkan |
| `ADMIN_USERNAME` | Backend Seed | Username admin awal |
| `ADMIN_PASSWORD` | Backend Seed | Password admin awal; di-hash sebelum disimpan |
| `OWNER_WHATSAPP` | Backend/Gen AI | Nomor WhatsApp owner untuk eskalasi keluhan |
| `GENAI_API_URL` | Backend | Base URL layanan Gen AI |
| `GENAI_API_KEY` | Backend | API key untuk memanggil layanan Gen AI |
| `DS_API_URL` | Backend | Base URL layanan forecasting Data Science |
| `DS_API_KEY` | Backend | API key untuk memanggil layanan DS |
| `SERVICE_API_KEY` | Backend/DS | Kunci akses internal DS untuk mengambil data penjualan |
| `VITE_API_URL` | Frontend | Base URL REST API backend |

**Keamanan:** Jangan pernah commit `.env`, password, JWT secret, API key, atau credential database ke repository. Simpan placeholder di file contoh environment jika diperlukan.

---

## 10. Workflow Kolaborasi Git

1. `main` digunakan sebagai branch utama yang stabil.
2. Buat branch kerja sesuai tugas, misalnya:
   - `feature/fs1-core-api`
   - `qa/fs2-customer-flow`
   - `qa/fs3-admin-flow`
   - `feature/ae-rag-service`
   - `feature/ds-forecasting`
3. Jangan commit langsung ke `main` untuk pekerjaan fitur.
4. Gunakan Pull Request untuk menggabungkan perubahan.
5. Perubahan kontrak API, database, dan shared component harus dikomunikasikan kepada FS1 sebelum merge.
6. Pastikan test/build sesuai perubahan lulus sebelum Pull Request disetujui.
7. Jangan memasukkan `.env`, `node_modules`, file build, atau data pelanggan sensitif ke Git.

---

## 11. Definition of Done

Sebuah fitur dinyatakan selesai apabila:

- Implementasi sesuai requirement dan kontrak yang disepakati.
- Request/response atau format data terdokumentasi.
- Validasi input dan error handling tersedia.
- Tidak merusak fitur yang telah berjalan.
- Pengujian yang relevan telah dijalankan.
- Bukti pengujian (log, screenshot, atau hasil evaluasi) tersedia.
- Perubahan sudah direview dan digabungkan melalui workflow Git.

Untuk layanan Gen AI dan Data Science, mock hanya boleh digunakan pada pengembangan/testing lokal dan harus diberi label. Mock bukan bukti live integration berhasil.

---

## 12. Referensi dan Dokumen Proyek

| Dokumen | Isi |
|---|---|
| `backend/README.md` | Setup backend, endpoint, environment, dan kontrak integrasi |
| `frontend/README.md` | Setup frontend, halaman, struktur kode, dan deployment |
| `docs/API_DOCUMENTATION.md` | Referensi REST API |
| `docs/DATABASE_DOCUMENTATION.md` | Skema dan relasi PostgreSQL |
| `docs/GENAI_INTEGRATION_CONTRACT.md` | Kontrak integrasi Gen AI |
| `docs/DATASCIENCE_INTEGRATION_CONTRACT.md` | Kontrak integrasi Data Science |
| `docs/FS1_CORE_DEVELOPMENT_REPORT.md` | Implementasi dan status tanggung jawab FS1 |
| `docs/team-handover/FS2_SUPPORT_TASKS.md` | Daftar tugas support FS2 |
| `docs/team-handover/FS3_SUPPORT_TASKS.md` | Daftar tugas support FS3 |

---

## 13. Catatan Akhir

Bangjun Digital Hub dikembangkan sebagai **MVP capstone untuk demonstrasi, validasi kebutuhan UMKM, dan pembuktian integrasi Full-Stack, Gen AI, serta Data Science**. Kesiapan operasional produksi memerlukan validasi lebih lanjut bersama Kedai Bangjun, termasuk verifikasi data bisnis, keamanan, kapasitas layanan, dan hasil User Acceptance Testing (UAT).
