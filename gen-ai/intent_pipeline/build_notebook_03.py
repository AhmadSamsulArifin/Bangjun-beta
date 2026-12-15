import nbformat as nbf
from pathlib import Path

ROOT = Path(__file__).resolve().parent
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell

cells = [
    md("""# 03 – Fine-tune IndoBERTweet vs IndoBERT

Protokol (sama dengan baseline):
- Input: kolom `pesan_norm` (hasil `normalize()`), label dipetakan dengan mapping tetap.
- Seleksi checkpoint (epoch terbaik) memakai **val loss**, karena val macro-F1 baseline sudah 1.0 (jenuh) sehingga tidak informatif.
- test dan test_hard hanya dievaluasi setelah training selesai.
- Class weight pada loss untuk menangani ketidakseimbangan.
- Logit disimpan ke `models/` agar bisa dipakai kalibrasi (temperature scaling) di tahap berikutnya.

Model:
- IndoBERTweet: `indolem/indobertweet-base-uncased`
- IndoBERT: `indobenchmark/indobert-base-p1`

> Mesin ini tanpa GPU, jadi training berjalan di CPU. Data kecil dan pesan pendek, jadi tetap layak (puluhan menit per model)."""),
    code("""import os, time, json, copy, random, warnings
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
import torch
from torch import nn
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
from sklearn.metrics import f1_score, accuracy_score, classification_report, ConfusionMatrixDisplay
import joblib

LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]
L2I = {l: i for i, l in enumerate(LABELS)}
MODELS = {
    "IndoBERTweet": "indolem/indobertweet-base-uncased",
    "IndoBERT": "indobenchmark/indobert-base-p1",
}
CFG = dict(max_len=48, batch=32, lr=3e-5, epochs=4, warmup=0.1, wd=0.01)
SEEDS = [42]          # tambah seed (mis. [42, 43, 44]) untuk rata-rata & simpangan
OUT = Path.cwd() / "models"; OUT.mkdir(exist_ok=True)
torch.set_num_threads(os.cpu_count() or 4)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
print(DEVICE, torch.__version__, CFG)"""),
    md("## 1. Data"),
    code("""P = Path.cwd() / "data" / "processed"
d = {s: pd.read_csv(P / f"{s}.csv") for s in ["train", "val", "test", "test_hard"]}
X = {s: d[s]["pesan_norm"].fillna("").tolist() for s in d}
y = {s: d[s]["label"].map(L2I).values for s in d}
print({s: len(v) for s, v in X.items()})
counts = np.bincount(y["train"], minlength=len(LABELS))
class_w = torch.tensor(len(y["train"]) / (len(LABELS) * counts), dtype=torch.float)
print(dict(zip(LABELS, class_w.numpy().round(3))))"""),
    md("## 2. Panjang token (cek `max_len`)"),
    code("""for name, hf in MODELS.items():
    tok = AutoTokenizer.from_pretrained(hf)
    lens = np.array([len(tok(t)["input_ids"]) for t in X["train"]])
    print(f"{name}: median={np.median(lens):.0f} p99={np.percentile(lens, 99):.0f} max={lens.max()} | > max_len: {(lens > CFG['max_len']).mean():.2%}")
    print("   contoh:", tok.tokenize(X["train"][0]))"""),
    md("## 3. Fungsi training"),
    code("""def encode(tok, texts):
    return tok(texts, truncation=True, max_length=CFG["max_len"])

def batches(enc, labels, tok, bs, shuffle, rng=None):
    idx = np.arange(len(labels))
    if shuffle:
        rng.shuffle(idx)
    for i in range(0, len(idx), bs):
        b = idx[i:i + bs]
        feats = tok.pad({k: [enc[k][j] for j in b] for k in enc.keys()}, return_tensors="pt")
        feats = {k: v.to(DEVICE) for k, v in feats.items()}
        yield feats, torch.tensor(labels[b]).to(DEVICE)

@torch.no_grad()
def predict_logits(model, tok, texts, labels):
    model.eval()
    enc = encode(tok, texts)
    out = []
    for feats, _ in batches(enc, labels, tok, 64, False):
        out.append(model(**feats).logits.float().cpu())
    return torch.cat(out).numpy()

def set_seed(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s)

def train_one(name, seed):
    tag = f"{name}_seed{seed}"
    f = OUT / f"logits_{tag}.npz"
    if f.exists():                       # lewati jika sudah pernah dilatih
        z = np.load(f, allow_pickle=True)
        return {k: z[k] for k in z.files if k != "history"}, json.loads(str(z["history"]))
    set_seed(seed)
    hf = MODELS[name]
    tok = AutoTokenizer.from_pretrained(hf)
    model = AutoModelForSequenceClassification.from_pretrained(hf, num_labels=len(LABELS)).to(DEVICE)
    enc = {s: encode(tok, X[s]) for s in X}
    steps = CFG["epochs"] * int(np.ceil(len(y["train"]) / CFG["batch"]))
    no_decay = ["bias", "LayerNorm.weight"]
    params = [
        {"params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)], "weight_decay": CFG["wd"]},
        {"params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], "weight_decay": 0.0},
    ]
    opt = torch.optim.AdamW(params, lr=CFG["lr"])
    sch = get_linear_schedule_with_warmup(opt, int(CFG["warmup"] * steps), steps)
    lossf = nn.CrossEntropyLoss(weight=class_w.to(DEVICE))
    rng = np.random.RandomState(seed)
    best, best_state, hist = 1e9, None, []
    for ep in range(1, CFG["epochs"] + 1):
        model.train(); t0 = time.time(); tl = 0; n = 0
        for feats, yb in batches(enc["train"], y["train"], tok, CFG["batch"], True, rng):
            loss = lossf(model(**feats).logits, yb)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sch.step(); opt.zero_grad()
            tl += loss.item() * len(yb); n += len(yb)
        lv = predict_logits(model, tok, X["val"], y["val"])
        vloss = lossf(torch.tensor(lv), torch.tensor(y["val"])).item()
        vf1 = f1_score(y["val"], lv.argmax(1), average="macro")
        hist.append(dict(epoch=ep, train_loss=tl / n, val_loss=vloss, val_f1=vf1, sec=time.time() - t0))
        print(f"[{tag}] ep{ep} train_loss={tl/n:.4f} val_loss={vloss:.4f} val_F1={vf1:.4f} ({time.time()-t0:.0f}s)")
        if vloss < best:
            best = vloss; best_state = copy.deepcopy(model.state_dict())
    model.load_state_dict(best_state)
    logits = {s: predict_logits(model, tok, X[s], y[s]) for s in X}
    np.savez(f, history=json.dumps(hist), **logits)
    model.save_pretrained(OUT / f"{tag}"); tok.save_pretrained(OUT / f"{tag}")
    return logits, hist"""),
    md("## 4. Latih (IndoBERTweet lalu IndoBERT)"),
    code("""runs = {}
for name in MODELS:
    for seed in SEEDS:
        runs[(name, seed)] = train_one(name, seed)"""),
    md("## 5. Kurva training"),
    code("""fig, axes = plt.subplots(1, len(MODELS), figsize=(10, 3.2))
for ax, name in zip(axes, MODELS):
    h = pd.DataFrame(runs[(name, SEEDS[0])][1])
    ax.plot(h["epoch"], h["train_loss"], marker="o", label="train loss")
    ax.plot(h["epoch"], h["val_loss"], marker="o", label="val loss")
    ax.set_title(name); ax.set_xlabel("epoch"); ax.legend(); ax.grid(alpha=.3)
plt.tight_layout(); plt.show()"""),
    md("## 6. Evaluasi (val, test, test_hard)"),
    code("""rows = []
for (name, seed), (lg, _) in runs.items():
    for s in ["val", "test", "test_hard"]:
        p = lg[s].argmax(1)
        rows.append(dict(model=name, seed=seed, split=s, macroF1=f1_score(y[s], p, average="macro"), acc=accuracy_score(y[s], p)))
res = pd.DataFrame(rows)
summ = res.groupby(["model", "split"])["macroF1"].agg(["mean", "std"]).round(4)
display(summ.unstack("split"))"""),
    code("""# Pembanding: baseline TF-IDF terbaik
base = joblib.load(OUT / "baseline_tfidf.joblib")
bm = base["model"]
brow = {s: f1_score(y[s], [L2I[p] for p in bm.predict(pd.Series(X[s]))], average="macro") for s in ["val", "test", "test_hard"]}
comp = pd.DataFrame({f"baseline ({base['name']})": brow, **{n: res[res.model == n].groupby("split")["macroF1"].mean() for n in MODELS}}).T[["val", "test", "test_hard"]]
comp.round(4)"""),
    code("""for name in MODELS:
    lg = runs[(name, SEEDS[0])][0]
    for s in ["test", "test_hard"]:
        print(f"===== {name} / {s} =====")
        print(classification_report(y[s], lg[s].argmax(1), target_names=LABELS, digits=3))"""),
    code("""fig, axes = plt.subplots(2, 2, figsize=(11, 9))
for i, name in enumerate(MODELS):
    lg = runs[(name, SEEDS[0])][0]
    for j, s in enumerate(["test", "test_hard"]):
        ConfusionMatrixDisplay.from_predictions(y[s], lg[s].argmax(1), display_labels=LABELS, ax=axes[i, j], xticks_rotation=45, colorbar=False, cmap="Blues")
        axes[i, j].set_title(f"{name} – {s}")
plt.tight_layout(); plt.show()"""),
    md("## 7. Recall kelas berisiko dan analisis kesalahan"),
    code("""rows = []
for name in MODELS:
    lg = runs[(name, SEEDS[0])][0]
    for s in ["test", "test_hard"]:
        rep = classification_report(y[s], lg[s].argmax(1), target_names=LABELS, output_dict=True, zero_division=0)
        rows.append(dict(model=name, split=s, recall_ulasan=rep["ulasan"]["recall"], recall_pesan=rep["pesan"]["recall"]))
pd.DataFrame(rows).round(3)"""),
    code("""for name in MODELS:
    p = runs[(name, SEEDS[0])][0]["test_hard"].argmax(1)
    err = d["test_hard"].assign(pred=[LABELS[i] for i in p])
    err = err[err.pred != err.label][["pesan", "label", "pred"]]
    print(f"=== {name}: {len(err)} salah dari {len(p)} (test_hard) ===")
    display(err.head(25))"""),
    code("""name = max(MODELS, key=lambda n: res[(res.model == n) & (res.split == "test")]["macroF1"].mean())
p = runs[(name, SEEDS[0])][0]["test"].argmax(1)
err = d["test"].assign(pred=[LABELS[i] for i in p])
err = err[err.pred != err.label][["pesan", "label", "pred"]]
print(name, len(err), "salah di test")
display(err.sample(min(20, len(err)), random_state=0))"""),
    md("## 8. Kesimpulan\nModel terbaik dipilih dari macro-F1 test (tie-break test_hard). Logit val disimpan untuk kalibrasi di langkah berikutnya."),
    code("""summary = res.groupby(["model", "split"])["macroF1"].mean().unstack("split")[["val", "test", "test_hard"]]
winner = summary.sort_values(["test", "test_hard"], ascending=False).index[0]
print("pemenang:", winner)
json.dump({"winner": winner, "seed": SEEDS[0], "labels": LABELS, "cfg": CFG, "hf_name": MODELS[winner]}, open(OUT / "best_transformer.json", "w"), indent=2)
summary.round(4)"""),
]

nb = nbf.v4.new_notebook()
nb.cells = cells
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nbf.write(nb, ROOT / "03_finetune_indobert.ipynb")
print("ok")
