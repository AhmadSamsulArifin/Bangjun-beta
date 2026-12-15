import pandas as pd
import numpy as np

# =====================================================================
# 1. DATA GATHERING: Membuat Dataset Sintetis Berlabel Transparan
# Berdasarkan hasil wawancara owner Kedai Bangjun:
# - Rata-rata beras: 20 - 25 kg/hari
# - Rata-rata ayam: ~20 kg/hari (10 bungkus @ 2 kg)
# - Pelanggan utama mahasiswa (fluktuasi dipengaruhi hari kerja/kuliah vs akhir pekan)
# =====================================================================

np.random.seed(42)
dates = pd.date_range(start="2026-06-01", end="2026-11-30", freq="D")

data = []
for d in dates:
    # Tandai akhir pekan (Sabtu=5, Minggu=6) dan masa libur semester (Juli-Agustus)
    is_weekend = 1 if d.dayofweek in [5, 6] else 0
    is_semester_break = 1 if d.month in [7, 8] else 0
    
    base_beras = 23.0
    base_ayam = 20.0
    
    # Penyesuaian faktor keramaian kedai di area kampus
    factor = 1.0
    if is_weekend:
        factor -= 0.15  # Akhir pekan mahasiswa berkurang ~15%
    if is_semester_break:
        factor -= 0.20  # Libur semester turun ~20%
    if d.dayofweek in (0, 2, 4):
        factor += 0.08  # Senin (0), Rabu (2), Jumat (4) cenderung lebih ramai

    beras_kg = round(np.random.normal(loc=base_beras * factor, scale=1.8), 2)
    ayam_kg = round(np.random.normal(loc=base_ayam * factor, scale=1.5), 2)
    
    # Simulasi jumlah porsi & omzet (selaras dengan struktur daily-sales backend FS)
    total_porsi = int((beras_kg * 5) + np.random.randint(-5, 6))  # Asumsi 1 kg beras = ~5 porsi
    total_omzet = total_porsi * 15000  # Rata-rata harga menu Rp15.000
    
    data.append({
        "date": d.strftime("%Y-%m-%d"),
        "day_of_week": d.day_name(),
        "is_weekend": is_weekend,
        "is_semester_break": is_semester_break,
        "total_orders": total_porsi,
        "total_revenue_idr": total_omzet,
        "beras_used_kg": max(5.0, beras_kg),
        "ayam_used_kg": max(5.0, ayam_kg),
        "data_source": "synthetic_simulation_v1",  # Label wajib sesuai kontrak
        "is_synthetic": True
    })

df_raw = pd.DataFrame(data)

# Simulasikan sedikit dirty data untuk membuktikan proses Assessing & Cleaning
df_raw.loc[5, "beras_used_kg"] = np.nan
df_raw = pd.concat([df_raw, df_raw.iloc[[10]]], ignore_index=True)

# =====================================================================
# 2. DATA ASSESSING: Memeriksa Kualitas, Missing Value, & Duplikat
# =====================================================================
print("=== INFO DATASET ===")
print(df_raw.info())
print("\n=== CEK MISSING VALUES ===")
print(df_raw.isnull().sum())
print("\n=== CEK DUPLIKAT ===")
print(f"Jumlah baris duplikat: {df_raw.duplicated().sum()}")

# =====================================================================
# 3. DATA CLEANING: Menghapus Duplikat & Mengisi Data Kosong
# =====================================================================
df_clean = df_raw.drop_duplicates().copy()
df_clean["date"] = pd.to_datetime(df_clean["date"])
df_clean = df_clean.sort_values("date").reset_index(drop=True)

# Imputasi missing value menggunakan interpolasi deret waktu
df_clean["beras_used_kg"] = df_clean["beras_used_kg"].interpolate(method="linear").round(2)

# Simpan hasil dataset bersih berlabel transparan
output_path = "data-science/data/synthetic_daily_sales.csv"
df_clean.to_csv(output_path, index=False)
print(f"\nData Wrangling selesai! File tersimpan di: {output_path}")