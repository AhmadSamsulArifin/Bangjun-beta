import nbformat as nbf
from pathlib import Path

ROOT = Path(__file__).resolve().parent
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

cells = [
    md("""# 04 – Kalibrasi Probabilitas (Temperature Scaling) & Ambang Confidence

Tujuan:
1. Mengkalibrasi probabilitas softmax `IndoBERTweet_seed42` menggunakan **Temperature Scaling** (satu parameter skalar `T`, tanpa mengubah argmax / akurasi).
2. Menentukan ambang confidence (`threshold`) lewat kurva **coverage vs akurasi** agar prediksi yang ragu-ragu tidak dipaksa masuk ke router utama.
3. Menyimpan konfigurasi kalibrasi ke `models/calibration.json` untuk dipakai `classify.py`.

**Catatan penting soal `val`:**
Di `03_finetune_indobert.ipynb`, akurasi `val` adalah `1.000` (0 salah dari 789 baris) karena `val` berasal dari pool template yang sama dengan `train`. Jika `T` di-fit di `val`, optimasi NLL akan mendorong `T -> 0` (semakin overconfident).
Karena itu, kita pisahkan **20% stratified dari `test` (`n=233`)** khusus sebagai `cal` (fit `T` & pilih ambang), lalu mengevaluasi hasilnya pada **80% sisa `test` (`test_eval`, `n=933`)** dan **100% `test_hard` (`n=100`)** yang tidak disentuh saat fitting."""),
    code("""import json, warnings
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
from scipy.special import softmax
from scipy.optimize import minimize_scalar
from sklearn.model_selection import StratifiedShuffleSplit
from sklearn.metrics import f1_score, accuracy_score

ROOT = Path.cwd()
MODELS = ROOT / "models"
DATA = ROOT / "data" / "processed"

meta = json.loads((MODELS / "best_transformer.json").read_text(encoding="utf-8"))
LABELS = meta["labels"]
L2I = {l: i for i, l in enumerate(LABELS)}
MODEL_DIR = f"{meta['winner']}_seed{meta['seed']}"
MAX_LEN = meta["cfg"]["max_len"]

z = np.load(MODELS / f"logits_{MODEL_DIR}.npz", allow_pickle=True)
d = {s: pd.read_csv(DATA / f"{s}.csv") for s in ["val", "test", "test_hard"]}
y = {s: d[s]["label"].map(L2I).values for s in d}
logits = {s: z[s] for s in d}

print("Model:", MODEL_DIR, "| Labels:", LABELS)
for s in d:
    p = softmax(logits[s], axis=1)
    acc = (p.argmax(1) == y[s]).mean()
    print(f"  {s:9s}: n={len(y[s]):4d} | acc={acc:.4f} | macroF1={f1_score(y[s], p.argmax(1), average='macro'):.4f} | errors={(p.argmax(1) != y[s]).sum()}")"""),
    md("## 1. Fungsi metrik kalibrasi (NLL, ECE, Brier)"),
    code("""def nll_score(lg, yt, T=1.0):
    p = softmax(lg / T, axis=1)
    return float(-np.log(np.clip(p[np.arange(len(yt)), yt], 1e-12, 1.0)).mean())

def brier_score(lg, yt, T=1.0):
    p = softmax(lg / T, axis=1)
    oh = np.eye(p.shape[1])[yt]
    return float(np.mean(np.sum((p - oh) ** 2, axis=1)))

def ece_score(lg, yt, T=1.0, n_bins=10):
    p = softmax(lg / T, axis=1)
    conf, pred = p.max(1), p.argmax(1)
    acc = (pred == yt).astype(float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        m = (conf > edges[i]) & (conf <= edges[i + 1]) if i > 0 else (conf >= edges[i]) & (conf <= edges[i + 1])
        if m.any():
            ece += m.mean() * abs(acc[m].mean() - conf[m].mean())
    return float(ece)

def fit_temperature(lg, yt, bounds=(0.05, 10.0)):
    res = minimize_scalar(lambda T: nll_score(lg, yt, T), bounds=bounds, method="bounded")
    return float(res.x)"""),
    md("## 2. Mengapa `val` tidak bisa dipakai untuk kalibrasi"),
    code("""T_val = fit_temperature(logits["val"], y["val"])
print(f"T hasil fit di val = {T_val:.4f} (kolaps ke batas bawah karena 0 error di val)")
print(f"Dampak ke test     : T=1.0 -> NLL={nll_score(logits['test'], y['test'], 1.0):.4f}, ECE={ece_score(logits['test'], y['test'], 1.0):.4f}")
print(f"                     T=T_val -> NLL={nll_score(logits['test'], y['test'], T_val):.4f}, ECE={ece_score(logits['test'], y['test'], T_val):.4f}")"""),
    md("## 3. Temperature Scaling pada split kalibrasi (20% `test`, evaluasi di 80% `test_eval` + `test_hard`)"),
    code("""sss = StratifiedShuffleSplit(n_splits=1, test_size=0.80, random_state=42)
cal_idx, eval_idx = next(sss.split(logits["test"], y["test"]))

lg_cal, y_cal = logits["test"][cal_idx], y["test"][cal_idx]
lg_eval, y_eval = logits["test"][eval_idx], y["test"][eval_idx]

T_cal = fit_temperature(lg_cal, y_cal, bounds=(0.1, 10.0))
print(f"Split kalibrasi (n={len(y_cal)}) -> T_cal = {T_cal:.4f}")

rows = []
for name, lg, yt in [("cal (20% test)", lg_cal, y_cal), ("test_eval (80%)", lg_eval, y_eval), ("test_hard", logits["test_hard"], y["test_hard"])]:
    for tag, T in [("uncalibrated (T=1.0)", 1.0), (f"calibrated (T={T_cal:.2f})", T_cal)]:
        rows.append({
            "split": name,
            "mode": tag,
            "NLL": nll_score(lg, yt, T),
            "ECE": ece_score(lg, yt, T),
            "Brier": brier_score(lg, yt, T),
        })
pd.DataFrame(rows).set_index(["split", "mode"]).round(4)"""),
    code("""def plot_reliability(ax, lg, yt, T, title, n_bins=10):
    p = softmax(lg / T, axis=1)
    conf, pred = p.max(1), p.argmax(1)
    acc = (pred == yt).astype(float)
    edges = np.linspace(0, 1, n_bins + 1)
    xs, ys, counts = [], [], []
    for i in range(n_bins):
        m = (conf > edges[i]) & (conf <= edges[i + 1]) if i > 0 else (conf >= edges[i]) & (conf <= edges[i + 1])
        if m.any():
            xs.append(conf[m].mean()); ys.append(acc[m].mean()); counts.append(m.sum())
    ax.plot([0, 1], [0, 1], "--", color="gray", label="sempurna")
    ax.plot(xs, ys, marker="o", label=f"ECE={ece_score(lg, yt, T):.4f}")
    ax.set_title(title); ax.set_xlabel("Confidence"); ax.set_ylabel("Akurasi")
    ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02); ax.legend(); ax.grid(alpha=.3)

fig, axes = plt.subplots(2, 2, figsize=(9, 7))
plot_reliability(axes[0, 0], lg_eval, y_eval, 1.0, "test_eval – T=1.0")
plot_reliability(axes[0, 1], lg_eval, y_eval, T_cal, f"test_eval – T={T_cal:.2f}")
plot_reliability(axes[1, 0], logits["test_hard"], y["test_hard"], 1.0, "test_hard – T=1.0")
plot_reliability(axes[1, 1], logits["test_hard"], y["test_hard"], T_cal, f"test_hard – T={T_cal:.2f}")
plt.tight_layout(); plt.show()"""),
    md("## 4. Kurva Coverage vs Akurasi & pemilihan ambang (`threshold`)\nAmbang dipilih dari split `cal`, lalu diuji pada `test_eval` dan `test_hard`."),
    code("""def threshold_table(lg, yt, T, thresholds):
    p = softmax(lg / T, axis=1)
    conf, pred = p.max(1), p.argmax(1)
    n_err = int((pred != yt).sum())
    rows = []
    for th in thresholds:
        m = conf >= th
        cov = m.mean()
        acc_kept = (pred[m] == yt[m]).mean() if m.any() else np.nan
        caught = int((~m & (pred != yt)).sum())
        rows.append({
            "threshold": th,
            "coverage": cov,
            "kept": int(m.sum()),
            "acc_kept": acc_kept,
            "errors_caught": f"{caught}/{n_err}",
        })
    return pd.DataFrame(rows)

ths = [0.50, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
print("=== Split cal (pemilihan ambang) ===")
display(threshold_table(lg_cal, y_cal, T_cal, ths).round(4))
print("=== test_eval (holdout 80%) ===")
display(threshold_table(lg_eval, y_eval, T_cal, ths).round(4))
print("=== test_hard ===")
display(threshold_table(logits["test_hard"], y["test_hard"], T_cal, ths).round(4))"""),
    code("""# Plot coverage vs accuracy pada test_eval & test_hard
fig, ax = plt.subplots(figsize=(6, 3.8))
for name, lg, yt in [("cal", lg_cal, y_cal), ("test_eval", lg_eval, y_eval), ("test_hard", logits["test_hard"], y["test_hard"])]:
    tb = threshold_table(lg, yt, T_cal, np.linspace(0.4, 0.95, 23))
    ax.plot(tb["coverage"], tb["acc_kept"], marker=".", label=name)
ax.set_xlabel("Coverage (proporsi pesan yang dijawab langsung)")
ax.set_ylabel("Akurasi pada pesan yang dijawab")
ax.set_title(f"Coverage vs Akurasi (T={T_cal:.2f})")
ax.legend(); ax.grid(alpha=.3)
plt.tight_layout(); plt.show()"""),
    code("""# Pilih ambang: target akurasi >= 96.5% dengan coverage masih tinggi (>= 92%) -> 0.80
THRESHOLD = 0.80

# Lihat sampel di test_eval yang masuk zona low_confidence (< THRESHOLD)
p_eval = softmax(lg_eval / T_cal, axis=1)
low = p_eval.max(1) < THRESHOLD
df_low = d["test"].iloc[eval_idx][low].copy()
df_low["pred"] = [LABELS[i] for i in p_eval.argmax(1)[low]]
df_low["conf"] = p_eval.max(1)[low].round(3)
df_low["benar"] = df_low["pred"] == df_low["label"]
print(f"test_eval low_confidence (< {THRESHOLD}): {low.sum()}/{len(y_eval)} ({low.mean():.1%}), "
      f"dari situ {(~df_low['benar']).sum()} memang salah prediksi.")
display(df_low[["pesan", "label", "pred", "conf", "benar"]].head(15))"""),
    md("## 5. Simpan `models/calibration.json`"),
    code("""cal_cfg = {
    "model_dir": MODEL_DIR,
    "labels": LABELS,
    "max_len": MAX_LEN,
    "temperature": round(T_cal, 4),
    "threshold": THRESHOLD,
    "fallback_intent": "klarifikasi",
    "calibration_split": "stratified_20pct_test_seed42",
    "metrics_holdout": {
        "test_eval_nll_before": round(nll_score(lg_eval, y_eval, 1.0), 4),
        "test_eval_nll_after": round(nll_score(lg_eval, y_eval, T_cal), 4),
        "test_eval_ece_before": round(ece_score(lg_eval, y_eval, 1.0), 4),
        "test_eval_ece_after": round(ece_score(lg_eval, y_eval, T_cal), 4),
        "test_hard_nll_before": round(nll_score(logits["test_hard"], y["test_hard"], 1.0), 4),
        "test_hard_nll_after": round(nll_score(logits["test_hard"], y["test_hard"], T_cal), 4),
        "test_hard_ece_before": round(ece_score(logits["test_hard"], y["test_hard"], 1.0), 4),
        "test_hard_ece_after": round(ece_score(logits["test_hard"], y["test_hard"], T_cal), 4),
    },
}
out_path = MODELS / "calibration.json"
out_path.write_text(json.dumps(cal_cfg, indent=2, ensure_ascii=False), encoding="utf-8")
print("Tersimpan:", out_path)
print(json.dumps(cal_cfg, indent=2, ensure_ascii=False))"""),
]

nb = nbf.v4.new_notebook()
nb.cells = cells
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nbf.write(nb, ROOT / "04_calibration_and_threshold.ipynb")
print("ok")
