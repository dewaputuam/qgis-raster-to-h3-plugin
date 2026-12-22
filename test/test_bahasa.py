"""The two languages of the plugin. Needs no QGIS. Run: python -m unittest discover -s test"""
import ast
import glob
import os
import string
import sys
import unittest

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import bahasa as B


def isian(t):
    return sorted({n for _, n, _, _ in string.Formatter().parse(t) if n is not None})


class Bahasa(unittest.TestCase):
    def tearDown(self):
        B.pilih("id")

    def test_kamus(self):
        for a, b in B.KAMUS.items():
            self.assertEqual(isian(a), isian(b), a)
        ganda = [b for b in B.KAMUS.values() if list(B.KAMUS.values()).count(b) > 1]
        self.assertEqual(ganda, [])  # two texts with one English could not be changed back
        self.assertEqual(set(B.BANTUAN), set(B.BAHASA))
        self.assertEqual(isian(B.BANTUAN["id"]), isian(B.BANTUAN["en"]))

    def test_semua_tr_ada_di_kamus(self):
        """Every tr("...") in the code has its English and is given the values it names."""
        jumlah = 0
        for path in glob.glob(os.path.join(AKAR, "*.py")):
            with open(path, encoding="utf-8") as f:
                pohon = ast.parse(f.read())
            for n in ast.walk(pohon):
                if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and isinstance(n.args[0], ast.Constant):
                    t = n.args[0].value
                    self.assertIn(t, B.KAMUS, os.path.basename(path))
                    if all(k.arg for k in n.keywords):
                        self.assertEqual(isian(t), sorted(k.arg for k in n.keywords), t)
                    jumlah += 1
        self.assertGreater(jumlah, 100)

    def test_pakai(self):
        self.assertEqual((B.tr("{n} sel", n=B.bil(12345)), B.bil(1234.56, 1)), ("12.345 sel", "1.234,6"))
        B.pilih("en")
        self.assertEqual((B.tr("{n} sel", n=B.bil(12345)), B.bil(1234.56, 1)), ("12,345 cells", "1,234.6"))
        self.assertEqual((B.alih("Tutup"), B.alih("Close"), B.alih("Subak Jatiluwih")), ("Close", "Close", "Subak Jatiluwih"))
        self.assertIn("{x}", B.tr("Gagal: {e}", e="{x}"))  # a value may hold braces
        B.pilih("id")
        self.assertEqual((B.alih("Close"), B.alih("Tutup")), ("Tutup", "Tutup"))
        B.pilih("fr")
        self.assertEqual(B.kini, "id")


if __name__ == "__main__":
    unittest.main()
