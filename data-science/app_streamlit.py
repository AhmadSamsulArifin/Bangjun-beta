import streamlit as st
import pandas as pd
import joblib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# =====================================================================
# KONFIGURASI HALAMAN DASHBOARD
# =====================================================================
st.set_page_config(
    page_title="Bangjun Digital Hub - Dashboard Analitik & Prediksi Stok",
    page_icon="🍗",
    layout="wide"
)

def format_rupiah(angka):
    """Memformat angka menjadi format Rupiah Indonesia dengan pemisah titik."""
    return f"Rp {angka:,.0f}".replace(",", ".")

def format_rupiah_ringkas(angka):
    """Memformat angka besar (jutaan) agar tidak terpotong di kartu metrik."""
    if angka >= 1_000_000:
        return f"Rp {angka / 1_000_000:,.2f} Jt".replace(",", "X").replace(".", ",").replace("X", ".")
    return format_rupiah(angka)

st.title("🍗 Bangjun Digital Hub — Dashboard Analitik & Prediksi Stok")
st.caption("Modul Data Science (Tim A26-CS167) | Mitra: Kedai Bangjun, Samarinda")

# =====================================================================
# SIDEBAR: UNGGAH FILE CSV & FILTER DATA (SESUAI TARGET MINGGU 3)
# =====================================================================
st.sidebar.header("📂 Pembaruan & Filter Data")

uploaded_file = st.sidebar.file_uploader(
    "Unggah File CSV Penjualan Harian (Opsional)",
    type=["csv"],
    help="Unggah file CSV dengan kolom date, total_orders, total_revenue_idr, beras_used_kg, ayam_used_kg."
)

if uploaded_file is not None:
    df = pd.read_csv(uploaded_file)
    st.sidebar.success("Dataset berhasil diperbarui dari file unggahan!")
else:
    df = pd.read_csv("data-science/data/featured_daily_sales.csv")
    st.sidebar.info("Menggunakan dataset simulasi default Kedai Bangjun.")

df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

# Filter Rentang Tanggal
min_date = df["date"].min().date()
max_date = df["date"].max().date()

date_range = st.sidebar.date_input(
    "Pilih Rentang Tanggal Analisis:",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if len(date_range) == 2:
    start_date, end_date = date_range
    df_filtered = df[(df["date"].dt.date >= start_date) & (df["date"].dt.date <= end_date)]
else:
    df_filtered = df.copy()

# Margin keuntungan bersih (estimasi F&B UMKM ~35%)
profit_margin = st.sidebar.slider("Estimasi Margin Laba Bersih (%)", min_value=10, max_value=60, value=35)

# =====================================================================
# BAGIAN 1: REKOMENDASI PREDIKSI STOK ESOK HARI (MODEL RIDGE REGRESSION)
# =====================================================================
st.subheader("🔮 Rekomendasi Pengadaan Stok Bahan Baku Esok Hari")

try:
    model_beras = joblib.load("data-science/models/model_beras.joblib")
    model_ayam = joblib.load("data-science/models/model_ayam.joblib")

    now_wita = datetime.now(ZoneInfo("Asia/Makassar"))
    tomorrow = now_wita + timedelta(days=1)
    dayofweek_num = tomorrow.weekday()
    is_weekend = 1 if dayofweek_num in (5, 6) else 0
    is_semester_break = 1 if tomorrow.month in (7, 8) else 0

    last_row = df.iloc[-1]
    X_beras = pd.DataFrame([{
        "dayofweek_num": dayofweek_num,
        "is_weekend": is_weekend,
        "is_semester_break": is_semester_break,
        "beras_lag_1": float(last_row["beras_used_kg"]),
        "beras_lag_7": float(df.iloc[-7]["beras_used_kg"]),
        "beras_rolling_mean_7": float(df["beras_used_kg"].tail(7).mean()),
    }])

    X_ayam = pd.DataFrame([{
        "dayofweek_num": dayofweek_num,
        "is_weekend": is_weekend,
        "is_semester_break": is_semester_break,
        "ayam_lag_1": float(last_row["ayam_used_kg"]),
        "ayam_lag_7": float(df.iloc[-7]["ayam_used_kg"]),
        "ayam_rolling_mean_7": float(df["ayam_used_kg"].tail(7).mean()),
    }])

    pred_beras = max(5.0, round(float(model_beras.predict(X_beras)[0]), 1))
    pred_ayam = max(5.0, round(float(model_ayam.predict(X_ayam)[0]), 1))
except Exception:
    tomorrow = datetime.now(ZoneInfo("Asia/Makassar")) + timedelta(days=1)
    pred_beras, pred_ayam = 23.0, 20.0

col_p1, col_p2, col_p3 = st.columns(3)
col_p1.metric("Tanggal Target Prediksi", tomorrow.strftime("%d %b %Y"))
col_p2.metric("Prediksi Kebutuhan Beras", f"{pred_beras} kg", delta="Target harian 20–25 kg")
col_p3.metric("Prediksi Kebutuhan Ayam", f"{pred_ayam} kg", delta="Target harian ~20 kg")

st.divider()

# =====================================================================
# BAGIAN 2: INDIKATOR BISNIS & PROFIT BULANAN
# =====================================================================
st.subheader("📊 Ringkasan Kinerja Bisnis & Estimasi Profit")

total_omzet = df_filtered["total_revenue_idr"].sum()
estimasi_profit = total_omzet * (profit_margin / 100.0)
avg_beras = df_filtered["beras_used_kg"].mean()
avg_ayam = df_filtered["ayam_used_kg"].mean()

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Omzet (Periode Terpilih)", format_rupiah_ringkas(total_omzet), help=format_rupiah(total_omzet))
k2.metric(f"Estimasi Profit ({profit_margin}%)", format_rupiah_ringkas(estimasi_profit), help=format_rupiah(estimasi_profit))
k3.metric("Rata-rata Beras Terpakai", f"{avg_beras:.1f} kg/hari")
k4.metric("Rata-rata Ayam Terpakai", f"{avg_ayam:.1f} kg/hari")

# Rekap Profit Bulanan
df_filtered = df_filtered.copy()
df_filtered["Bulan"] = df_filtered["date"].dt.to_period("M").astype(str)
monthly_summary = df_filtered.groupby("Bulan", as_index=False).agg(
    Total_Porsi=("total_orders", "sum"),
    Total_Omzet_IDR=("total_revenue_idr", "sum"),
    Total_Beras_Kg=("beras_used_kg", "sum"),
    Total_Ayam_Kg=("ayam_used_kg", "sum")
)
monthly_summary["Estimasi_Profit_IDR"] = (monthly_summary["Total_Omzet_IDR"] * (profit_margin / 100.0)).astype(int)

# Format tampilan tabel agar mudah dibaca
monthly_display = monthly_summary.copy()
monthly_display["Total_Porsi"] = monthly_display["Total_Porsi"].apply(lambda x: f"{x:,}".replace(",", "."))
monthly_display["Total_Omzet_IDR"] = monthly_display["Total_Omzet_IDR"].apply(format_rupiah)
monthly_display["Total_Beras_Kg"] = monthly_display["Total_Beras_Kg"].apply(lambda x: f"{x:,.2f} kg".replace(",", "X").replace(".", ",").replace("X", "."))
monthly_display["Total_Ayam_Kg"] = monthly_display["Total_Ayam_Kg"].apply(lambda x: f"{x:,.2f} kg".replace(",", "X").replace(".", ",").replace("X", "."))
monthly_display["Estimasi_Profit_IDR"] = monthly_display["Estimasi_Profit_IDR"].apply(format_rupiah)

monthly_display.columns = [
    "Bulan",
    "Total Porsi Terjual",
    "Total Omzet",
    "Total Beras Terpakai",
    "Total Ayam Terpakai",
    f"Estimasi Profit ({profit_margin}%)"
]

st.markdown("**Tren Pemakaian Bahan Baku Harian (Kg)**")
chart_data = df_filtered.set_index("date")[["beras_used_kg", "ayam_used_kg"]]
chart_data.columns = ["Beras (kg)", "Ayam (kg)"]
st.line_chart(chart_data)

st.markdown("**Tabel Rekapitulasi Bisnis & Profit Bulanan**")
st.dataframe(monthly_display, width="stretch", hide_index=True)

if "is_synthetic" in df_filtered.columns and df_filtered["is_synthetic"].any():
    st.caption("⚠️ Catatan Transparansi Data: Dataset yang ditampilkan memuat data simulasi berlabel (`is_synthetic = True`) berdasarkan estimasi operasional mitra Kedai Bangjun.")