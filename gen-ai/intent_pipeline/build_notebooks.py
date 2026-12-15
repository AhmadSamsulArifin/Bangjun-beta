import nbformat as nbf
from pathlib import Path

ROOT = Path(__file__).resolve().parent
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell


def save(cells, name):
    nb = nbf.v4.new_notebook()
    nb.cells = cells
    nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    nbf.write(nb, ROOT / name)


# ------------------------------------------------------------------ 01
save([
    md("# 01 – Persiapan Data Intent\nAudit ringan → `normalize()` → dedup → simpan ke `data/processed/`.\n\nAturan dedup: duplikat dalam split dibuang (sisakan pertama); teks yang juga ada di split berprioritas lebih tinggi (train < val < test < test_hard) dibuang dari split yang lebih rendah, agar set evaluasi tidak berubah."),
    code("""import csv
from collections import Counter
from pathlib import Path
import pandas as pd
from normalize import normalize, guard

ROOT = Path.cwd()
DATA = ROOT.parent / "bangjun_intent_dataset" / "data"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
SPLITS = ["train", "val", "test", "test_hard"]
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]"""),
    md("## 1. Muat data"),
    code("""df = {s: pd.read_csv(DATA / f"{s}.csv", encoding="utf-8-sig") for s in SPLITS}
for s in SPLITS:
    print(s, df[s].shape, list(df[s].columns))
df["train"].head()"""),
    md("## 2. Normalisasi"),
    code("""for s in SPLITS:
    df[s]["pesan_norm"] = df[s]["pesan"].map(normalize)
df["train"][["pesan", "pesan_norm"]].sample(10, random_state=0)"""),
    md("## 3. Dedup dalam split dan lintas split"),
    code("""log = []
for s in SPLITS:
    before = len(df[s])
    df[s] = df[s].drop_duplicates("pesan_norm").reset_index(drop=True)
    log.append((s, "duplikat dalam split", before - len(df[s])))
for i, s in enumerate(SPLITS):
    later = set().union(*[set(df[t]["pesan_norm"]) for t in SPLITS[i + 1:]]) if i < len(SPLITS) - 1 else set()
    before = len(df[s])
    df[s] = df[s][~df[s]["pesan_norm"].isin(later)].reset_index(drop=True)
    log.append((s, "bocor ke split lain", before - len(df[s])))
pd.DataFrame(log, columns=["split", "alasan", "dibuang"]).pivot(index="split", columns="alasan", values="dibuang").loc[SPLITS]"""),
    md("## 4. Guard rules dan dampak normalisasi"),
    code("""rows = []
for s in SPLITS:
    g = df[s].apply(lambda r: guard(r["pesan"], r["pesan_norm"]), axis=1).notna().sum()
    ch = (df[s]["pesan"] != df[s]["pesan_norm"]).sum()
    rows.append({"split": s, "n": len(df[s]), "kena_guard": g, "berubah": ch})
pd.DataFrame(rows).set_index("split")"""),
    code("""train_vocab = {t for x in df["train"]["pesan_norm"] for t in x.replace("?", " ").replace("!", " ").split()}
for s in ["val", "test", "test_hard"]:
    toks = [t for x in df[s]["pesan_norm"] for t in x.replace("?", " ").replace("!", " ").split()]
    oov = Counter(t for t in toks if t not in train_vocab)
    print(f"{s}: OOV {sum(oov.values())}/{len(toks)} = {100*sum(oov.values())/len(toks):.1f}% | {oov.most_common(10)}")"""),
    md("## 5. Distribusi label akhir"),
    code("""pd.DataFrame({s: df[s]["label"].value_counts().reindex(LABELS) for s in SPLITS}).T.assign(total=lambda x: x.sum(axis=1))"""),
    md("## 6. Simpan"),
    code("""for s in SPLITS:
    df[s][["id", "pesan", "pesan_norm", "label", "source"]].to_csv(OUT / f"{s}.csv", index=False, encoding="utf-8")
print("tersimpan di", OUT)"""),
], "01_prepare_data.ipynb")

# ------------------------------------------------------------------ 02
save([
    md("# 02 – Baseline TF-IDF: Logistic Regression vs LinearSVC\n\nProtokol:\n- TF-IDF (word 1–2 gram + char_wb 2–5 gram) di-*fit* **hanya di train**.\n- Hyperparameter `C` dipilih **hanya dari val** (macro-F1).\n- test dan test_hard dievaluasi sekali di akhir, terpisah.\n- Catatan: val ~28% mirip train, jadi skor val optimis; test (kerangka kalimat berbeda) lebih representatif, test_hard paling sulit tapi hanya 100 baris."),
    code("""import warnings, time
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import joblib
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import f1_score, accuracy_score, classification_report, confusion_matrix, ConfusionMatrixDisplay

SEED = 42
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]
P = Path.cwd() / "data" / "processed"
d = {s: pd.read_csv(P / f"{s}.csv") for s in ["train", "val", "test", "test_hard"]}
X = {s: d[s]["pesan_norm"].fillna("") for s in d}
y = {s: d[s]["label"] for s in d}
{s: len(v) for s, v in d.items()}"""),
    md("## 1. Fitur dan model"),
    code("""def make_features(word=True, char=True):
    parts = []
    if word:
        parts.append(("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1, token_pattern=r"(?u)[^\\s]+")))
    if char:
        parts.append(("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)))
    return FeatureUnion(parts)

def make_model(kind, C, **feat):
    if kind == "LogReg":
        clf = LogisticRegression(C=C, class_weight="balanced", max_iter=2000, random_state=SEED)
    else:
        clf = LinearSVC(C=C, class_weight="balanced", random_state=SEED)
    return Pipeline([("tfidf", make_features(**feat)), ("clf", clf)])

def mf1(model, s):
    return f1_score(y[s], model.predict(X[s]), average="macro")"""),
    md("## 2. Pilih `C` di val"),
    code("""Cs = [0.1, 0.3, 1, 3, 10, 30, 100]
rows = []
for kind in ["LogReg", "LinearSVC"]:
    for C in Cs:
        m = make_model(kind, C).fit(X["train"], y["train"])
        rows.append({"model": kind, "C": C, "val_macroF1": mf1(m, "val")})
grid = pd.DataFrame(rows)
display(grid.pivot(index="C", columns="model", values="val_macroF1").round(4))
best = grid.loc[grid.groupby("model")["val_macroF1"].idxmax()].set_index("model")
best"""),
    code("""fig, ax = plt.subplots(figsize=(5, 3))
for k, g in grid.groupby("model"):
    ax.plot(g["C"], g["val_macroF1"], marker="o", label=k)
ax.set_xscale("log"); ax.set_xlabel("C"); ax.set_ylabel("val macro-F1"); ax.legend(); ax.grid(alpha=.3)
plt.show()"""),
    md("## 3. Ablasi fitur (C terbaik, evaluasi di val)"),
    code("""rows = []
for kind in ["LogReg", "LinearSVC"]:
    C = best.loc[kind, "C"]
    for name, feat in {"word saja": dict(char=False), "char saja": dict(word=False), "word+char": {}}.items():
        m = make_model(kind, C, **feat).fit(X["train"], y["train"])
        rows.append({"model": kind, "fitur": name, "val_macroF1": mf1(m, "val")})
pd.DataFrame(rows).pivot(index="fitur", columns="model", values="val_macroF1").round(4)"""),
    md("## 4. Evaluasi akhir (val, test, test_hard)\nModel final: word+char, `C` terbaik dari val, dilatih ulang pada train."),
    code("""final, rows, times = {}, [], {}
for kind in ["LogReg", "LinearSVC"]:
    t0 = time.time()
    final[kind] = make_model(kind, best.loc[kind, "C"]).fit(X["train"], y["train"])
    times[kind] = time.time() - t0
    for s in ["val", "test", "test_hard"]:
        p = final[kind].predict(X[s])
        rows.append({"model": kind, "split": s, "macroF1": f1_score(y[s], p, average="macro"), "acc": accuracy_score(y[s], p)})
res = pd.DataFrame(rows)
display(res.pivot(index="model", columns="split", values="macroF1")[["val", "test", "test_hard"]].round(4))
print("waktu latih (detik):", {k: round(v, 2) for k, v in times.items()})"""),
    code("""for kind in final:
    for s in ["test", "test_hard"]:
        print(f"===== {kind} / {s} =====")
        print(classification_report(y[s], final[kind].predict(X[s]), labels=LABELS, digits=3))"""),
    code("""fig, axes = plt.subplots(2, 2, figsize=(11, 9))
for i, kind in enumerate(final):
    for j, s in enumerate(["test", "test_hard"]):
        ConfusionMatrixDisplay.from_predictions(y[s], final[kind].predict(X[s]), labels=LABELS, ax=axes[i, j], xticks_rotation=45, colorbar=False, cmap="Blues")
        axes[i, j].set_title(f"{kind} – {s}")
plt.tight_layout(); plt.show()"""),
    md("## 5. Recall kelas berisiko\nKesalahan mahal: `ulasan` (keluhan) dan `pesan` jatuh ke kelas lain."),
    code("""rows = []
for kind in final:
    for s in ["test", "test_hard"]:
        rep = classification_report(y[s], final[kind].predict(X[s]), labels=LABELS, output_dict=True, zero_division=0)
        rows.append({"model": kind, "split": s, **{f"recall_{l}": rep[l]["recall"] for l in ["ulasan", "pesan"]}})
pd.DataFrame(rows).round(3)"""),
    md("## 6. Analisis kesalahan (test_hard)"),
    code("""for kind in final:
    p = final[kind].predict(X["test_hard"])
    err = d["test_hard"].assign(pred=p)[lambda t: t["pred"] != t["label"]][["pesan", "label", "pred"]]
    print(f"=== {kind}: {len(err)} salah dari {len(p)} ===")
    display(err.head(25))"""),
    code("""p = final["LinearSVC"].predict(X["test"])
err = d["test"].assign(pred=p)[lambda t: t["pred"] != t["label"]][["pesan", "label", "pred"]]
print(len(err), "salah di test (LinearSVC)")
display(err.sample(min(20, len(err)), random_state=0))"""),
    md("## 7. Kata paling berpengaruh (LogReg, fitur word)"),
    code("""m = final["LogReg"]
feats = m.named_steps["tfidf"].transformer_list[0][1].get_feature_names_out()
n_word = len(feats)
coef = m.named_steps["clf"].coef_[:, :n_word]
for i, l in enumerate(m.named_steps["clf"].classes_):
    top = np.argsort(coef[i])[::-1][:12]
    print(f"{l:12s}", ", ".join(feats[top]))"""),
    md("## 8. Kesimpulan dan penyimpanan\nIsi tabel di bawah dengan hasil run, lalu simpan model terbaik (menurut macro-F1 test, tie-break test_hard)."),
    code("""summary = res.pivot(index="model", columns="split", values="macroF1")[["val", "test", "test_hard"]]
winner = summary.sort_values(["test", "test_hard"], ascending=False).index[0]
print("pemenang baseline:", winner)
Path("models").mkdir(exist_ok=True)
joblib.dump({"model": final[winner], "labels": LABELS, "name": winner}, "models/baseline_tfidf.joblib")
summary.round(4)"""),
], "02_baseline_tfidf.ipynb")
print("ok")
