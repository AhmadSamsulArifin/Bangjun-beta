"""Inferensi intent classification (IndoBERTweet terkalibrasi).

Alur:
  teks mentah
    -> guard() (kosong / tanpa_teks / hanya_emoji / terlalu_panjang -> lainnya)
    -> normalize()
    -> tokenizer -> IndoBERTweet -> logits / T -> softmax
    -> argmax + ambang confidence -> output dict terstruktur

Pakai sebagai modul:
  from classify import classify, IntentClassifier
  res = classify("katsunya enak, bisa takeaway ga?")

Pakai via CLI:
  python classify.py "katsunya enak, bisa takeaway ga?"
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from normalize import guard, normalize

HERE = Path(__file__).resolve().parent
DEFAULT_CALIBRATION = HERE / "models" / "calibration.json"
DEFAULT_LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]


class IntentClassifier:
    """Wrapper inferensi terkalibrasi untuk model transformer intent."""

    def __init__(
        self,
        model_dir: str | Path | None = None,
        calibration_path: str | Path | None = None,
        temperature: float | None = None,
        threshold: float | None = None,
        fallback_intent: str | None = None,
        max_len: int | None = None,
        device: str | None = None,
    ) -> None:
        cal_path = Path(calibration_path) if calibration_path else DEFAULT_CALIBRATION
        cal = json.loads(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else {}

        self.labels: list[str] = list(cal.get("labels", DEFAULT_LABELS))
        self.temperature: float = float(temperature if temperature is not None else cal.get("temperature", 1.0))
        self.threshold: float = float(threshold if threshold is not None else cal.get("threshold", 0.80))
        self.fallback_intent: str = str(fallback_intent if fallback_intent is not None else cal.get("fallback_intent", "klarifikasi"))
        self.max_len: int = int(max_len if max_len is not None else cal.get("max_len", 48))

        if model_dir is None:
            rel = cal.get("model_dir", "IndoBERTweet_seed42")
            self.model_dir = HERE / "models" / rel
        else:
            self.model_dir = Path(model_dir)

        labels_file = self.model_dir / "labels.json"
        if labels_file.exists():
            lf = json.loads(labels_file.read_text(encoding="utf-8"))
            if isinstance(lf, dict) and "labels" in lf:
                self.labels = list(lf["labels"])

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_dir, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            self.model_dir, local_files_only=True
        ).to(self.device)
        self.model.eval()

    def _guard_result(self, norm: str, reason: str) -> dict:
        probs = {l: (1.0 if l == "lainnya" else 0.0) for l in self.labels}
        return {
            "intent": "lainnya",
            "raw_intent": "lainnya",
            "confidence": 1.0,
            "low_confidence": False,
            "guard_reason": reason,
            "probs": probs,
            "normalized_text": norm,
        }

    def _probs_to_result(self, probs_row: list[float], norm: str) -> dict:
        top_idx = max(range(len(probs_row)), key=lambda i: probs_row[i])
        conf = float(probs_row[top_idx])
        raw_intent = self.labels[top_idx]
        low_conf = conf < self.threshold
        intent = self.fallback_intent if low_conf else raw_intent
        return {
            "intent": intent,
            "raw_intent": raw_intent,
            "confidence": round(conf, 4),
            "low_confidence": low_conf,
            "guard_reason": None,
            "probs": {l: round(float(p), 4) for l, p in zip(self.labels, probs_row)},
            "normalized_text": norm,
        }

    def classify(self, text: str | None) -> dict:
        """Klasifikasikan satu pesan mentah menjadi dict hasil intent."""
        return self.classify_batch([text])[0]

    @torch.no_grad()
    def classify_batch(self, texts: Iterable[str | None], batch_size: int = 32) -> list[dict]:
        """Klasifikasikan banyak pesan sekaligus dengan batching."""
        raw_list = list(texts)
        results: list[dict | None] = [None] * len(raw_list)
        to_infer_idx: list[int] = []
        to_infer_norm: list[str] = []

        for i, raw in enumerate(raw_list):
            norm = normalize(raw)
            reason = guard(raw, norm)
            if reason is not None:
                results[i] = self._guard_result(norm, reason)
            else:
                to_infer_idx.append(i)
                to_infer_norm.append(norm)

        for start in range(0, len(to_infer_norm), batch_size):
            chunk_idx = to_infer_idx[start : start + batch_size]
            chunk_norm = to_infer_norm[start : start + batch_size]
            enc = self.tokenizer(
                chunk_norm,
                truncation=True,
                max_length=self.max_len,
                padding=True,
                return_tensors="pt",
            )
            enc = {k: v.to(self.device) for k, v in enc.items()}
            logits = self.model(**enc).logits.float() / self.temperature
            probs = torch.softmax(logits, dim=-1).cpu().tolist()
            for idx, norm_txt, prow in zip(chunk_idx, chunk_norm, probs):
                results[idx] = self._probs_to_result(prow, norm_txt)

        return [r for r in results if r is not None]


@lru_cache(maxsize=1)
def get_classifier() -> IntentClassifier:
    """Lazy-load singleton IntentClassifier dengan konfigurasi default."""
    return IntentClassifier()


def classify(text: str | None) -> dict:
    """Fungsi praktis untuk mengklasifikasikan satu teks."""
    return get_classifier().classify(text)


def classify_batch(texts: Iterable[str | None], batch_size: int = 32) -> list[dict]:
    """Fungsi praktis untuk mengklasifikasikan batch teks."""
    return get_classifier().classify_batch(texts, batch_size=batch_size)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print('Pakai: python classify.py "pesan pengguna"')
        sys.exit(1)
    for arg in sys.argv[1:]:
        print(json.dumps(classify(arg), indent=2, ensure_ascii=False))
