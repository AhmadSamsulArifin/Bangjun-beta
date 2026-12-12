"""Terapkan normalize() ke semua split, dedup, tulis data/processed/*.csv.
Jalankan: python prepare_data.py
Aturan dedup: duplikat dalam split dibuang (sisakan pertama); teks yang muncul di
val/test/test_hard dibuang dari split yang LEBIH AWAL dalam prioritas
(train < val < test < test_hard), agar set evaluasi tidak berubah.
"""
import csv, sys
from collections import Counter
from pathlib import Path
from normalize import normalize, guard

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "bangjun_intent_dataset" / "data"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
SPLITS = ["train", "val", "test", "test_hard"]
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = {}
    for s in SPLITS:
        with open(DATA / f"{s}.csv", encoding="utf-8-sig", newline="") as f:
            rows[s] = list(csv.DictReader(f))
    for s in SPLITS:
        for r in rows[s]:
            r["pesan_norm"] = normalize(r["pesan"])
    log = ["# Ringkasan prepare_data\n"]
    # dedup dalam split
    for s in SPLITS:
        seen, keep, dropped = set(), [], 0
        for r in rows[s]:
            if r["pesan_norm"] in seen:
                dropped += 1
                continue
            seen.add(r["pesan_norm"])
            keep.append(r)
        rows[s] = keep
        log.append(f"- {s}: duplikat dalam split dibuang = {dropped}")
    # dedup lintas split: bersihkan split berprioritas rendah
    for i, s in enumerate(SPLITS):
        later = {r["pesan_norm"] for t in SPLITS[i + 1:] for r in rows[t]}
        before = len(rows[s])
        rows[s] = [r for r in rows[s] if r["pesan_norm"] not in later]
        log.append(f"- {s}: bocor ke split lain dibuang = {before - len(rows[s])}")
    # guard check
    for s in SPLITS:
        bad = [r for r in rows[s] if guard(r["pesan"], r["pesan_norm"])]
        log.append(f"- {s}: baris yang kena guard (kosong/hanya emoji) = {len(bad)}")
    # statistik perubahan
    log.append("\n## Dampak normalisasi")
    for s in SPLITS:
        ch = sum(1 for r in rows[s] if r["pesan"] != r["pesan_norm"])
        log.append(f"- {s}: {ch}/{len(rows[s])} baris berubah")
    tv = {t for r in rows["train"] for t in r["pesan_norm"].split()}
    for s in ["val", "test", "test_hard"]:
        toks = [t for r in rows[s] for t in r["pesan_norm"].split()]
        oov = Counter(t for t in toks if t not in tv)
        log.append(f"- OOV {s} (setelah norm): {sum(oov.values())}/{len(toks)} = "
                   f"{100*sum(oov.values())/len(toks):.1f}%; teratas: "
                   + ", ".join(f"{a}({b})" for a, b in oov.most_common(12)))
    log.append("\n## Distribusi label akhir")
    log.append("| split | " + " | ".join(LABELS) + " | total |\n|---|" + "---|" * (len(LABELS) + 1))
    for s in SPLITS:
        c = Counter(r["label"] for r in rows[s])
        log.append(f"| {s} | " + " | ".join(str(c[l]) for l in LABELS) + f" | {len(rows[s])} |")
    # contoh sebelum -> sesudah
    log.append("\n## Contoh baris yang berubah (train)")
    for r in [r for r in rows["train"] if r["pesan"] != r["pesan_norm"]][:25]:
        log.append(f"- `{r['pesan']}` → `{r['pesan_norm']}`")
    # tulis
    for s in SPLITS:
        with open(OUT / f"{s}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["id", "pesan", "pesan_norm", "label", "source"])
            w.writeheader()
            for r in rows[s]:
                w.writerow({k: r[k] for k in w.fieldnames})
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "prepare_report.md").write_text("\n".join(log), encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
