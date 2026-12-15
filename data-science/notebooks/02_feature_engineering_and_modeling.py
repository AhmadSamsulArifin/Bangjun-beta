import pandas as pd
import numpy as np
import joblib
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

# =====================================================================
# 1. MEMUAT DATASET BERSIH HASIL MINGGU 1
# =====================================================================
df = pd.read_csv("data-science/data/synthetic_daily_sales.csv")
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

# =====================================================================
# 2. FEATURE ENGINEERING (BEBAS DATA LEAKAGE)
# Catatan: Seluruh fitur lag & rolling menggunakan .shift(1) agar hanya
# memakai informasi masa lalu (t-1 ke belakang), tidak membocorkan target hari-t.
# =====================================================================
df["dayofweek_num"] = df["date"].dt.dayofweek

# Fitur historis untuk target BERAS
df["beras_lag_1"] = df["beras_used_kg"].shift(1)
df["beras_lag_7"] = df["beras_used_kg"].shift(7)
df["beras_rolling_mean_7"] = df["beras_used_kg"].shift(1).rolling(window=7).mean()

# Fitur historis untuk target AYAM
df["ayam_lag_1"] = df["ayam_used_kg"].shift(1)
df["ayam_lag_7"] = df["ayam_used_kg"].shift(7)
df["ayam_rolling_mean_7"] = df["ayam_used_kg"].shift(1).rolling(window=7).mean()

# Hapus 7 baris awal yang bernilai NaN akibat pergeseran lag_7
df_model = df.dropna().reset_index(drop=True)

# Simpan dataset hasil feature engineering untuk keperluan dokumentasi/audit
df_model.to_csv("data-science/data/featured_daily_sales.csv", index=False)

# =====================================================================
# 3. TRAIN-TEST SPLIT BERBASIS WAKTU (CHRONOLOGICAL SPLIT 80:20)
# Tidak menggunakan random shuffle agar tidak terjadi data leakage!
# =====================================================================
split_idx = int(len(df_model) * 0.8)
train_df = df_model.iloc[:split_idx]
test_df = df_model.iloc[split_idx:]

print(f"Total data pemodelan : {len(df_model)} hari")
print(f"Data Latih (Train)   : {len(train_df)} hari ({train_df['date'].min().date()} s.d. {train_df['date'].max().date()})")
print(f"Data Uji (Test)      : {len(test_df)} hari ({test_df['date'].min().date()} s.d. {test_df['date'].max().date()})\n")

features_beras = ["dayofweek_num", "is_weekend", "is_semester_break", "beras_lag_1", "beras_lag_7", "beras_rolling_mean_7"]
features_ayam = ["dayofweek_num", "is_weekend", "is_semester_break", "ayam_lag_1", "ayam_lag_7", "ayam_rolling_mean_7"]

# =====================================================================
# 4. PELATIHAN & PERBANDINGAN MINIMAL 2 MODEL FORECASTING
# =====================================================================
models = {
    "Ridge Regression": Ridge(alpha=1.0, random_state=42),
    "Random Forest Regressor": RandomForestRegressor(n_estimators=100, max_depth=5, random_state=42)
}

def evaluate_target(target_col, feature_cols, label_name):
    print(f"=== EVALUASI MODEL PREDIKSI: {label_name.upper()} ===")
    X_train, y_train = train_df[feature_cols], train_df[target_col]
    X_test, y_test = test_df[feature_cols], test_df[target_col]
    
    best_model = None
    best_mae = float("inf")
    best_name = ""
    
    for name, model in models.items():
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        
        mae = mean_absolute_error(y_test, preds)
        rmse = root_mean_squared_error(y_test, preds)
        print(f"- {name:24s} | MAE: {mae:.2f} kg | RMSE: {rmse:.2f} kg")
        
        if mae < best_mae:
            best_mae = mae
            best_model = model
            best_name = name
            
    print(f"--> Model Terbaik ({label_name}): {best_name} (MAE: {best_mae:.2f} kg)\n")
    return best_model, best_name

best_model_beras, name_beras = evaluate_target("beras_used_kg", features_beras, "Beras (kg)")
best_model_ayam, name_ayam = evaluate_target("ayam_used_kg", features_ayam, "Ayam (kg)")

# =====================================================================
# 5. SIMPAN MODEL TERBAIK UNTUK INTEGRASI REST API (GET /forecast)
# =====================================================================
joblib.dump(best_model_beras, "data-science/models/model_beras.joblib")
joblib.dump(best_model_ayam, "data-science/models/model_ayam.joblib")
print("Model terbaik berhasil disimpan ke folder: data-science/models/")