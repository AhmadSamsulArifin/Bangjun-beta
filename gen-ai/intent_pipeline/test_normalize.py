import unittest
from normalize import normalize, guard


class TestNormalize(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(normalize("  Katsunya   ENAK,\n bisa takeaway ga? "), "katsunya enak bisa takeaway ga?")

    def test_none_empty(self):
        self.assertEqual(normalize(None), "")
        self.assertEqual(normalize("   "), "")

    def test_slang(self):
        self.assertEqual(normalize("bg brp hrg nasgor"), "bang berapa hrg nasi goreng")
        self.assertEqual(normalize("kada handak pedas banar"), "ga mau pedas banget")
        self.assertEqual(normalize("gk bs yg ini"), "ga bisa yang ini")

    def test_repeat(self):
        self.assertEqual(normalize("mauuu pesen"), "mau pesan")
        self.assertEqual(normalize("buukaa jam berapaaa"), "buka jam berapa")
        self.assertEqual(normalize("maaf ya"), "maaf ya")  # kata sah ber-huruf ganda

    def test_mask(self):
        self.assertEqual(normalize("cek https://maps.app/xyz ya"), "cek <url> ya")
        self.assertEqual(normalize("wa 0812-3456-7890"), "wa <tel>")
        self.assertEqual(normalize("@bangjun halo"), "halo")

    def test_numbers_kept(self):
        self.assertEqual(normalize("mau psn 50 porsi"), "mau pesan 50 porsi")
        self.assertEqual(normalize("katsu 15k"), "katsu 15 ribu")
        self.assertEqual(normalize("buka jam 10.00?"), "buka jam 10:00?")

    def test_punct(self):
        self.assertEqual(normalize("kok lama banget!!!"), "kok lama banget!")
        self.assertEqual(normalize("ada wifi??"), "ada wifi?")
        self.assertEqual(normalize("rame-rame (4 orang), ok."), "rame rame 4 orang ok")

    def test_reduplication(self):
        self.assertEqual(normalize("potong kecil2 ya"), "potong kecil kecil ya")

    def test_menu_names(self):
        self.assertEqual(normalize("Pok-pok sama Bang Jades"), "pokpok sama bangjades")
        self.assertEqual(normalize("Mix Platter"), "mix platter")

    def test_emoji(self):
        self.assertEqual(normalize("lama banget 😡😡"), "lama banget :marah: :marah:")
        self.assertEqual(normalize("enak 👍"), "enak :jempol:")

    def test_idempotent(self):
        for s in ["Kok lamaaa bgt!!! 😡", "mau booking meja 10.00 utk 20 org?", "pokpok 15k"]:
            n = normalize(s)
            self.assertEqual(normalize(n), n, s)

    def test_no_stopword_removal(self):
        self.assertEqual(normalize("ada ga dong"), "ada ga dong")


class TestGuard(unittest.TestCase):
    def test_guard(self):
        self.assertEqual(guard(""), "kosong")
        self.assertEqual(guard(None), "kosong")
        self.assertEqual(guard("???"), "tanpa_teks")
        self.assertEqual(guard("😂😂"), "hanya_emoji")
        self.assertIsNone(guard("buka jam berapa"))
        self.assertIsNone(guard("ya"))


if __name__ == "__main__":
    unittest.main()
