# Kamus Data (Data Dictionary) — Modul Data Science

Dokumen ini menjelaskan struktur kolom dataset mentah maupun hasil rekayasa fitur (*feature engineering*) yang digunakan pada sistem prediksi stok **Bangjun Digital Hub**.

## 1. Dataset Dasar (`data/synthetic_daily_sales.csv`)

| Nama Kolom | Tipe Data | Satuan / Format | Keterangan & Aturan Bisnis |
| :--- | :--- | :--- | :--- |
| `date` | `datetime` | `YYYY-MM-DD` | Tanggal transaksi harian (zona waktu WITA / `Asia/Makassar`). |
| `day_of_week` | `string` | Nama hari | Nama hari dalam seminggu (`Monday` s.d. `Sunday`). |
| `is_weekend` | `integer` | Biner (`0` / `1`) | Penanda akhir pekan (`1` = Sabtu/Minggu, `0` = Senin–Jumat). |
| `is_semester_break` | `integer` | Biner (`0` / `1`) | Penanda masa libur akademik mahasiswa (`1` = Juli–Agustus, `0` = bulan kuliah aktif). |
| `total_orders` | `integer` | Porsi | Total porsi makanan terjual pada hari tersebut (sinkron dengan *endpoint* `GET /api/v1/reports/daily-sales`). |
| `total_revenue_idr` | `integer` | Rupiah (IDR) | Total pendapatan kotor harian dari transaksi berstatus terbayar (`PAID`). |
| `beras_used_kg` | `float` | Kilogram (`kg`) | **Target Prediksi 1:** Jumlah pemakaian beras harian (estimasi operasional mitra: 20–25 kg/hari). |
| `ayam_used_kg` | `float` | Kilogram (`kg`) | **Target Prediksi 2:** Jumlah pemakaian daging ayam dada fillet harian (estimasi operasional mitra: ~20 kg/hari). |
| `data_source` | `string` | Teks | Identitas asal sumber data (`synthetic_simulation_v1` atau `backend_api_live`). |
| `is_synthetic` | `boolean` | `True` / `False` | Penanda transparansi data (`True` untuk data simulasi, `False` untuk transaksi asli dari database POS). |

## 2. Fitur Hasil Rekayasa (*Feature Engineering*)

| Nama Fitur | Tipe Data | Deskripsi & Pencegahan *Data Leakage* |
| :--- | :--- | :--- |
| `dayofweek_num` | `integer` | Representasi numerik hari (`0` = Senin s.d. `6` = Minggu). |
| `beras_lag_1` | `float` | Pemakaian beras (kg) **1 hari sebelumnya** ($t-1$). Dihitung dengan `shift(1)` agar tidak terjadi kebocoran data masa depan. |
| `beras_lag_7` | `float` | Pemakaian beras (kg) **7 hari sebelumnya** ($t-7$) untuk menangkap pola musiman mingguan. |
| `beras_rolling_mean_7` | `float` | Rata-rata bergerak (*moving average*) pemakaian beras selama 7 hari terakhir sebelum hari-$t$ (`shift(1).rolling(7).mean()`). |
| `ayam_lag_1` | `float` | Pemakaian ayam (kg) **1 hari sebelumnya** ($t-1$). |
| `ayam_lag_7` | `float` | Pemakaian ayam (kg) **7 hari sebelumnya** ($t-7$). |
| `ayam_rolling_mean_7` | `float` | Rata-rata bergerak pemakaian ayam selama 7 hari terakhir sebelum hari-$t$. |

## 3. Skema Keluaran API (`GET /forecast`)
Menyesuaikan kontrak integrasi bersama tim *Full-Stack* (`docs/DATASCIENCE_INTEGRATION_CONTRACT.md`):
* `date` (`string`): Tanggal target prediksi stok esok hari (`YYYY-MM-DD`).
* `items` (`array of object`): Daftar komoditas bahan baku berisi `name` (`"beras"` / `"ayam"`), `unit` (`"kg"`), dan `predicted` (`number`, dibulatkan 1 desimal).