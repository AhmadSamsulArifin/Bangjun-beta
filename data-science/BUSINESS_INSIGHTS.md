# Ringkasan Temuan Data (Data Insights) & Rekomendasi Bisnis
**Mitra UMKM:** Kedai Bangjun (Jl. Pramuka Belatuk 3, Samarinda)  
**Disusun oleh:** Tim Data Science A26-CS167 (Ahmad Qomarul Arifin & Ahmad Samsul Arifin)

---

## 1. Audit Kelayakan & Validasi Model Akhir
* **Bebas Kebocoran Data (*No Data Leakage*):** Seluruh fitur historis (`lag_1`, `lag_7`, dan `rolling_mean_7`) dihitung menggunakan pergeseran waktu mundur (`shift(1)`), serta pengujian dilakukan dengan pemisahan kronologis (*chronological split* 80:20) sehingga model tidak pernah melihat data masa depan saat dilatih.
* **Tingkat Akurasi Terukur:** Model terpilih (*Ridge Regression*) memiliki rata-rata selisih prediksi (**MAE**) sebesar **2,02 kg** untuk beras dan **1,45 kg** untuk ayam dada fillet—sangat presisi untuk skala belanja harian kedai (20–25 kg/hari).
* **Transparansi & Perlindungan Bias:** Dataset simulasi diberi label eksplisit (`is_synthetic = True`), dan API dilengkapi mekanisme *fallback* ke rata-rata operasional harian (23 kg beras & 20 kg ayam) apabila data transaksi baru belum mencukupi.

---

## 2. Temuan Utama Operasional (*Data Insights*)
1. **Pola Keramaian Mengikuti Kalender Mahasiswa:** Permintaan porsi harian meningkat rata-rata **8% pada hari kuliah aktif (Senin, Rabu, Jumat)** dan menurun sekitar **15% pada akhir pekan (Sabtu–Minggu)** serta **20% saat masa libur semester**.
2. **Stabilitas Kebutuhan Bahan Baku Inti:** Dalam kondisi operasional normal, kebutuhan harian Kedai Bangjun berada pada kisaran **21–25 kg beras** dan **18–21 kg ayam dada fillet (9–11 bungkus @ 2 kg)**.
3. **Korelasi Langsung Transaksi dengan Stok:** Setiap kenaikan 5 porsi pesanan pada menu utama (Katsu, Pok-Pok, Nasi Goreng) berkorelasi langsung dengan penambahan kebutuhan ±1 kg beras dan ±0,85 kg ayam fillet.

---

## 3. Rekomendasi Aksi Praktis untuk Pemilik Kedai Bangjun
* **Belanja Bertingkat Sesuai Hari (*Dynamic Restocking*):**
  * **Senin, Rabu, & Jumat:** Siapkan stok penuh sesuai angka rekomendasi di *Dashboard Owner* (kisaran **24–25 kg beras** dan **20–21 kg ayam**) untuk mencegah kehabisan stok (*sold out*) saat jam makan siang/malam mahasiswa.
  * **Akhir Pekan & Libur Kuliah:** Kurangi porsi belanja harian sekitar **15–20%** (kisaran **19–21 kg beras** dan **16–18 kg ayam**) untuk menekan risiko bahan baku mengendap di *freezer* atau sisa nasi terbuang.
* **Disiplin Pencatatan Digital Harian:** Pastikan seluruh pesanan meja maupun bawa pulang (*takeaway*) dicatat melalui sistem QR/kasir digital agar model prediksi otomatis menyesuaikan pola belanja kedai secara *real-time* tanpa bergantung pada nota kertas.