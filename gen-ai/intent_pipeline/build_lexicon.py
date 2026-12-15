"""Bangun known_words.csv dari TRAIN saja (bukan val/test, hindari kebocoran).
Jalankan: python build_lexicon.py
"""
import csv, re, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRAIN = ROOT.parent / "bangjun_intent_dataset" / "data" / "train.csv"

cnt = Counter()
with open(TRAIN, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        t = unicodedata.normalize("NFKC", r["pesan"]).lower()
        cnt.update(re.findall(r"[a-z]+", t))

with open(ROOT / "known_words.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["token", "freq"])
    for tok, n in cnt.most_common():
        if n >= 2:
            w.writerow([tok, n])
print(len([1 for n in cnt.values() if n >= 2]), "kata ditulis")
