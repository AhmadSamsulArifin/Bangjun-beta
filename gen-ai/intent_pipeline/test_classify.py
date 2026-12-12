import unittest
from classify import IntentClassifier, classify, classify_batch


class TestClassify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clf = IntentClassifier()

    def test_schema_and_probs_sum(self):
        res = self.clf.classify("katsunya enak, bisa takeaway ga?")
        for key in ["intent", "raw_intent", "confidence", "low_confidence", "guard_reason", "probs", "normalized_text"]:
            self.assertIn(key, res)
        self.assertEqual(set(res["probs"].keys()), set(self.clf.labels))
        self.assertAlmostEqual(sum(res["probs"].values()), 1.0, places=2)
        self.assertEqual(res["raw_intent"], "tanya_menu")
        self.assertIsNone(res["guard_reason"])

    def test_guard_cases(self):
        for raw, reason in [("", "kosong"), (None, "kosong"), ("???", "tanpa_teks"), ("😂😂", "hanya_emoji")]:
            res = self.clf.classify(raw)
            self.assertEqual(res["intent"], "lainnya")
            self.assertEqual(res["guard_reason"], reason)
            self.assertFalse(res["low_confidence"])

    def test_five_intents(self):
        cases = [
            ("harga nasi goreng katsu berapa bang?", "tanya_menu"),
            ("jam buka hari minggu sampai jam berapa?", "tanya_toko"),
            ("pesanan saya lama banget datangnya terus dingin lagi", "ulasan"),
            ("mau pesan 50 porsi nasi kotak buat acara kampus", "pesan"),
            ("ada promo diskon grabfood ga hari ini?", "lainnya"),
        ]
        preds = self.clf.classify_batch([c[0] for c in cases])
        for (text, expected), res in zip(cases, preds):
            self.assertEqual(res["raw_intent"], expected, f"Gagal pada: {text} -> {res}")

    def test_low_confidence_fallback(self):
        strict = IntentClassifier(threshold=0.9999, fallback_intent="klarifikasi")
        res = strict.classify("eh halo kak")
        if res["confidence"] < 0.9999:
            self.assertTrue(res["low_confidence"])
            self.assertEqual(res["intent"], "klarifikasi")

    def test_module_helper(self):
        res = classify("ada wifi ga di kedai?")
        self.assertEqual(res["raw_intent"], "tanya_toko")
        batch = classify_batch(["", "mau reservasi meja 6 orang"])
        self.assertEqual(batch[0]["guard_reason"], "kosong")
        self.assertEqual(batch[1]["raw_intent"], "pesan")


if __name__ == "__main__":
    unittest.main()
