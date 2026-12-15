# Intent pipeline – audit & preprocessing

Urutan: `python audit_data.py` → `python build_lexicon.py` → `python -m unittest test_normalize` → `python prepare_data.py`

| File | Fungsi |
|---|---|
| `audit_data.py` | Audit → `reports/audit_report.md` |
| `build_lexicon.py` | `known_words.csv` (dari train saja) untuk perapian huruf berulang |
| `normalize.py` | `normalize()` + `guard()`; **dipakai identik di training & inferensi** |
| `test_normalize.py` | 13 unit test |
| `prepare_data.py` | `data/processed/{split}.csv` (`id,pesan,pesan_norm,label,source`) + `reports/prepare_report.md` |

Kolom `source` tidak dipakai sebagai fitur. Label `pesan` tetap satu (sub-router aturan dibuat di tahap routing, bukan di model).

## Perlu validasi manual
- Kamus `SLANG` di `normalize.py`: pemetaan Kaltim/Banjar (`kada, ndak → ga`, `handak → mau`, `banar → banget`) adalah perkiraan. Partikel `ae, deh, pang, kah, nih` sengaja dibiarkan.
- Token tak dikenal di train: `uduk`, `nai`, `umkt`, `sas`, `bia`, `nak`.
