import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import joblib
import pandas as pd
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Bangjun Digital Hub - Data Science Forecasting API",
    version="1.0.0"
)

# Izinkan akses dari backend Express / frontend React
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Konfigurasi API Key (sesuai SERVICE_API_KEY di backend Express FS)
EXPECTED_API_KEY = os.getenv("SERVICE_API_KEY", "bangjun-secret-key-2026")

# Muat model terbaik hasil pelatihan Minggu 2
MODEL_BERAS = joblib.load("data-science/models/model_beras.joblib")
MODEL_AYAM = joblib.load("data-science/models/model_ayam.joblib")
DATA_PATH = "data-science/data/featured_daily_sales.csv"


def verify_api_key(x_api_key: str | None):
    # Jika SERVICE_API_KEY diset, validasi header X-API-Key
    if EXPECTED_API_KEY and x_api_key and x_api_key != EXPECTED_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid X-API-Key")


@app.get("/")
def health_check():
    return {"status": "ok", "service": "Bangjun DS Forecasting API"}


@app.get("/forecast")
def get_tomorrow_forecast(x_api_key: str | None = Header(default=None)):
    """
    Endpoint utama yang dipanggil oleh backend Express FS:
    GET {DS_API_URL}/forecast
    Mengembalikan rekomendasi stok beras (kg) dan ayam (kg) untuk besok (zona waktu WITA).
    """
    verify_api_key(x_api_key)

    # Tentukan tanggal besok dalam zona waktu WITA (Asia/Makassar)
    now_wita = datetime.now(ZoneInfo("Asia/Makassar"))
    tomorrow = now_wita + timedelta(days=1)
    tomorrow_str = tomorrow.strftime("%Y-%m-%d")

    try:
        df = pd.read_csv(DATA_PATH)
        if len(df) < 7:
            raise ValueError("Data historis kurang dari 7 hari, gunakan fallback.")

        last_row = df.iloc[-1]
        dayofweek_num = tomorrow.weekday()
        is_weekend = 1 if dayofweek_num in (5, 6) else 0
        is_semester_break = 1 if tomorrow.month in (7, 8) else 0

        # Susun fitur input untuk prediksi hari esok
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

        pred_beras = round(float(MODEL_BERAS.predict(X_beras)[0]), 1)
        pred_ayam = round(float(MODEL_AYAM.predict(X_ayam)[0]), 1)

    except Exception:
        # Mekanisme Fallback Aman (saran mentor): jika data minim/error,
        # kembalikan rata-rata operasional harian Kedai Bangjun agar web tidak crash
        pred_beras = 23.0
        pred_ayam = 20.0

    # Format JSON wajib sesuai docs/DATASCIENCE_INTEGRATION_CONTRACT.md
    return {
        "date": tomorrow_str,
        "items": [
            {"name": "beras", "unit": "kg", "predicted": max(5.0, pred_beras)},
            {"name": "ayam", "unit": "kg", "predicted": max(5.0, pred_ayam)},
        ]
    }