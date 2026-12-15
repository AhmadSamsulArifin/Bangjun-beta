"""Verifikasi model transformer lokal: muat dari disk, evaluasi, bandingkan dengan logit tersimpan.
Pakai: python verify_model.py [folder_model]   (default models/IndoBERTweet_seed42)
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parent
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "models" / "IndoBERTweet_seed42"
tok = AutoTokenizer.from_pretrained(path)
model = AutoModelForSequenceClassification.from_pretrained(path).eval()
print("folder:", path, "| num_labels:", model.config.num_labels, "| id2label:", model.config.id2label)

for s in ["val", "test", "test_hard"]:
    df = pd.read_csv(ROOT / "data" / "processed" / f"{s}.csv")
    texts = df["pesan_norm"].fillna("").tolist()
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), 64):
            b = tok(texts[i:i + 64], truncation=True, max_length=48, padding=True, return_tensors="pt")
            out.append(model(**b).logits)
    lg = torch.cat(out).numpy()
    y = df["label"].map({l: i for i, l in enumerate(LABELS)}).values
    msg = f"{s}: macroF1={f1_score(y, lg.argmax(1), average='macro'):.4f}"
    f = ROOT / "models" / f"logits_{path.name}.npz"
    if f.exists():
        ref = np.load(f, allow_pickle=True)[s]
        msg += f" | maks selisih logit vs tersimpan={np.abs(ref - lg).max():.2e}"
    print(msg)
