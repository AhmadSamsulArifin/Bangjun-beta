"""Audit data intent (stdlib saja). Jalankan: python audit_data.py
Menulis laporan ke reports/audit_report.md dan daftar kata ke reports/vocab_train.csv
"""
import csv, re, unicodedata, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "bangjun_intent_dataset" / "data"
OUT = ROOT / "reports"
OUT.mkdir(exist_ok=True)
SPLITS = ["train", "val", "test", "test_hard"]
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def key(t):  # normalisasi kasar untuk deteksi duplikat
    t = unicodedata.normalize("NFKC", t).lower()
    t = re.sub(r"(.)\1{2,}", r"\1\1", t)
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def main():
    L = []
    w = L.append
    d = {s: load(DATA / f"{s}.csv") for s in SPLITS}
    clean = {s: load(DATA / "clean" / f"{s}.csv") for s in SPLITS}
    w("# Laporan Audit Data\n")

    w("## 1. Ukuran, skema, konsistensi clean vs raw")
    w("| split | n | kolom | clean==raw (id,pesan,label) |\n|---|---|---|---|")
    for s in SPLITS:
        same = [(r["id"], r["pesan"], r["label"]) for r in d[s]] == [
            (r["id"], r["pesan"], r["label"]) for r in clean[s]]
        w(f"| {s} | {len(d[s])} | {','.join(d[s][0].keys())} | {same} |")

    w("\n## 2. Kualitas dasar")
    for s in SPLITS:
        rows = d[s]
        bad = Counter(r["label"] for r in rows if r["label"] not in LABELS)
        empty = sum(1 for r in rows if not (r["pesan"] or "").strip())
        ids = Counter(r["id"] for r in rows)
        dup_id = sum(1 for v in ids.values() if v > 1)
        w(f"- {s}: label tak dikenal={dict(bad)}, pesan kosong={empty}, id duplikat={dup_id}")

    w("\n## 3. Distribusi label")
    w("| split | " + " | ".join(LABELS) + " |\n|---|" + "---|" * len(LABELS))
    for s in SPLITS:
        c = Counter(r["label"] for r in d[s])
        w(f"| {s} | " + " | ".join(str(c[l]) for l in LABELS) + " |")

    w("\n## 4. Kolom source")
    for s in SPLITS:
        c = Counter(r["source"] for r in d[s])
        w(f"- {s}: {dict(c)}")
    w("\nSource per label (train):")
    sl = defaultdict(Counter)
    for r in d["train"]:
        sl[r["label"]][r["source"]] += 1
    for l in LABELS:
        w(f"- {l}: {dict(sl[l])}")

    w("\n## 5. Panjang pesan (jumlah kata)")
    w("| split | min | median | p95 | p99 | max |\n|---|---|---|---|---|---|")
    for s in SPLITS:
        n = sorted(len(r["pesan"].split()) for r in d[s])
        p = lambda q: n[min(len(n) - 1, int(q * len(n)))]
        w(f"| {s} | {n[0]} | {statistics.median(n)} | {p(.95)} | {p(.99)} | {n[-1]} |")
    w("\nMedian kata per label (train): " + ", ".join(
        f"{l}={statistics.median(len(r['pesan'].split()) for r in d['train'] if r['label']==l)}"
        for l in LABELS))

    w("\n## 6. Duplikat (setelah normalisasi kasar)")
    k = {s: [key(r["pesan"]) for r in d[s]] for s in SPLITS}
    for s in SPLITS:
        c = Counter(k[s])
        w(f"- dalam {s}: {sum(v-1 for v in c.values() if v>1)} baris duplikat "
          f"({len(c)} unik dari {len(k[s])})")
    w("\nOverlap lintas split (teks identik setelah normalisasi):")
    leaks = []
    for i, a in enumerate(SPLITS):
        for b in SPLITS[i + 1:]:
            inter = set(k[a]) & set(k[b])
            w(f"- {a} ∩ {b}: {len(inter)}")
            for x in inter:
                la = {r["label"] for r in d[a] if key(r["pesan"]) == x}
                lb = {r["label"] for r in d[b] if key(r["pesan"]) == x}
                leaks.append((a, b, x, la, lb))
    conflict = [x for x in leaks if x[3] != x[4]]
    w(f"\nOverlap dengan label berbeda: {len(conflict)}")
    for a, b, x, la, lb in conflict[:15]:
        w(f"  - [{a}:{la} vs {b}:{lb}] {x}")

    # label konflik dalam split yang sama
    w("\nTeks sama dengan label berbeda (seluruh split digabung):")
    lab = defaultdict(set)
    for s in SPLITS:
        for r in d[s]:
            lab[key(r["pesan"])].add(r["label"])
    cf = [(x, v) for x, v in lab.items() if len(v) > 1]
    w(f"- {len(cf)} teks")
    for x, v in cf[:15]:
        w(f"  - {sorted(v)}: {x}")

    w("\n## 7. Near-duplicate ke train (Jaccard kata >= 0.8)")
    tr = [(set(x.split()), x) for x in set(k["train"])]
    for s in ["val", "test", "test_hard"]:
        hits, ex = 0, []
        for r in d[s]:
            ks = set(key(r["pesan"]).split())
            if not ks:
                continue
            best = max(((jaccard(ks, t), tx) for t, tx in tr), default=(0, ""))
            if best[0] >= 0.8:
                hits += 1
                if len(ex) < 4:
                    ex.append((round(best[0], 2), key(r["pesan"]), best[1]))
        w(f"- {s}: {hits}/{len(d[s])} ({100*hits/len(d[s]):.1f}%)")
        for e in ex:
            w(f"  - {e[0]} | {e[1]}  <->  {e[2]}")

    w("\n## 8. Fitur permukaan yang perlu ditangani normalize()")
    pats = {
        "huruf berulang >=3": r"(.)\1{2,}",
        "URL": r"https?://|www\.",
        "telepon": r"(\+?62|08)\d{8,}",
        "mention @": r"@\w+",
        "emoji/non-BMP": r"[\U0001F000-\U0001FFFF\u2600-\u27BF]",
        "ada huruf kapital": r"[A-Z]",
        "angka": r"\d",
        "tanda tanya": r"\?",
        "tanda seru": r"!",
        "newline": r"\n",
        "non-ascii lain": r"[^\x00-\x7F]",
    }
    w("| pola | " + " | ".join(SPLITS) + " |\n|---|" + "---|" * len(SPLITS))
    for n, p in pats.items():
        w(f"| {n} | " + " | ".join(
            str(sum(1 for r in d[s] if re.search(p, r["pesan"]))) for s in SPLITS) + " |")

    w("\n## 9. Kata di val/test/test_hard yang tidak ada di train (OOV)")
    tv = set(w_ for x in k["train"] for w_ in x.split())
    for s in ["val", "test", "test_hard"]:
        toks = [w_ for x in k[s] for w_ in x.split()]
        oov = Counter(t for t in toks if t not in tv)
        w(f"- {s}: OOV token {sum(oov.values())}/{len(toks)} "
          f"({100*sum(oov.values())/len(toks):.1f}%), contoh: "
          + ", ".join(f"{a}({b})" for a, b in oov.most_common(15)))

    w("\n## 10. Sampel kasus batas untuk dicek manual")
    boundary = {
        "harga/promo/diskon": r"diskon|promo|potongan|voucher|murah",
        "grab/gofood/delivery": r"grab|gofood|shopee|antar|delivery|ongkir",
        "pembayaran": r"bayar|qris|transfer|cash|tunai|debit",
        "marah/keluhan pesanan": r"lama|salah|dingin|kecewa|parah|mana pesanan",
        "multi-intent (koma + ?)": r",.*\?",
        "reservasi/jumlah banyak": r"reserv|booking|meja|\d{2,} porsi|rombongan",
    }
    for n, p in boundary.items():
        rows = [(s, r) for s in SPLITS for r in d[s] if re.search(p, r["pesan"].lower())]
        c = Counter(r["label"] for _, r in rows)
        w(f"\n**{n}** — {len(rows)} baris, label: {dict(c)}")
        for s, r in rows[:6]:
            w(f"- [{s}/{r['label']}] {r['pesan']}")

    w("\n## 11. Sampel acak test_hard per label")
    for l in LABELS:
        rs = [r for r in d["test_hard"] if r["label"] == l][:5]
        for r in rs:
            w(f"- [{l}/{r['source']}] {r['pesan']}")

    (OUT / "audit_report.md").write_text("\n".join(L), encoding="utf-8")

    cnt = Counter(t for x in k["train"] for t in x.split())
    with open(OUT / "vocab_train.csv", "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["token", "freq"])
        wr.writerows(cnt.most_common())
    print("\n".join(L))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
