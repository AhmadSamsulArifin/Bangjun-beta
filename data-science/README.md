# Modul Data Science — Bangjun Digital Hub (Tim A26-CS167)

**PIC:** Ahmad Qomarul Arifin (DS1) & Ahmad Samsul Arifin (DS2)

## 1. Identifikasi Masalah Operasional & Peran Data
Kedai Bangjun merupakan UMKM kuliner F&B di Samarinda dengan pelanggan utama mahasiswa. Pencatatan pesanan masih dilakukan secara manual menggunakan nota kertas yang langsung dibuang setelah pesanan disajikan, sehingga kedai tidak memiliki arsip riwayat penjualan harian. Akibatnya, kebutuhan pengadaan bahan baku utama—khususnya **beras (estimasi 20–25 kg/hari)** dan **ayam dada fillet (estimasi 20 kg/hari)**—hanya diperkirakan secara manual dan sering habis mendadak saat jam sibuk (*peak hours*).

**Peran Data:** Mengubah data transaksi digital menjadi landasan analisis deret waktu (*time series forecasting*) untuk memprediksi kebutuhan stok beras dan ayam keesokan harinya, serta menyajikan visualisasi omzet dan tren penjualan bagi pemilik usaha.

## 2. Pertanyaan Bisnis Utama
1. **Pola Fluktuasi Permintaan:** Bagaimana pola tren penjualan harian serta pemakaian bahan baku beras dan ayam pada hari kuliah aktif dibandingkan akhir pekan atau masa libur akademik mahasiswa?
2. **Prediksi Kebutuhan Stok Harian:** Berapa estimasi jumlah pengadaan bahan baku beras (kg) dan ayam (kg) yang optimal untuk disiapkan pada keesokan harinya guna mencegah kehabisan stok (*lost sales*) maupun penumpukan berlebih?
3. **Kontribusi Menu Terhadap Pemakaian Bahan:** Menu andalan mana (seperti Katsu, Pok-Pok, dan Nasi Goreng) yang paling memengaruhi lonjakan konsumsi harian beras dan ayam?

## 3. Kesepakatan Kebutuhan & Format Data Lintas Tim
* **Catatan Transparansi Data:** Kedai Bangjun tidak memiliki arsip transaksi historis asli. Oleh karena itu, tim Data Science menggunakan **dataset sintetis berlabel (`is_synthetic = True`)** yang disimulasikan berdasarkan estimasi operasional mitra (beras ~25 kg/hari dan ayam ~20 kg/hari) untuk pengembangan dan pengujian model.
* **Sinkronisasi dengan Full-Stack (`GET /api/v1/reports/daily-sales`):** Skema dataset disesuaikan dengan zona waktu WITA (`Asia/Makassar`) dan mengacu pada kontrak output `GET /forecast` (`date`, `items: [{name, unit, predicted}]`).
* **Kesepakatan dengan Tim Gen AI:** Dataset teks percakapan/pertanyaan pelanggan disepakati menggunakan format terstruktur dengan minimal 4 kelas *intent* (`tanya_menu`, `pemesanan`, `keluhan`, `di_luar_konteks`) beserta pelabelan transparan untuk data buatan tim.

## 4. Evaluasi & Perbandingan Model Forecasting
Pengujian dilakukan menggunakan pembagian data berbasis kronologis (*chronological train-test split* 80:20, yaitu 140 hari data latih dan 36 hari data uji) untuk mencegah kebocoran data (*data leakage*).

### A. Prediksi Kebutuhan Beras (`beras_used_kg`)

| Model / Konfigurasi | MAE (kg) | RMSE (kg) | Status Pemilihan |
| :--- | :---: | :---: | :--- |
| **Ridge Regression (`alpha=1.0`)** | **2.02** | **2.39** | **Terpilih (Best Model)** |
| Random Forest Regressor (`n_estimators=100, max_depth=5`) | 2.10 | 2.48 | Pembanding |

### B. Prediksi Kebutuhan Ayam (`ayam_used_kg`)

| Model / Konfigurasi | MAE (kg) | RMSE (kg) | Status Pemilihan |
| :--- | :---: | :---: | :--- |
| **Ridge Regression (`alpha=1.0`)** | **1.45** | **1.75** | **Terpilih (Best Model)** |
| Random Forest Regressor (`n_estimators=100, max_depth=5`) | 1.54 | 1.85 | Pembanding |

**Kesimpulan Pemilihan Model:** *Ridge Regression* menghasilkan tingkat kesalahan prediksi (*error*) paling rendah pada kedua komoditas (selisih rata-rata ~2.02 kg untuk beras dan ~1.45 kg untuk ayam) serta ringan saat dijalankan di lingkungan produksi REST API. Model terbaik telah disimpan ke `models/model_beras.joblib` dan `models/model_ayam.joblib`.