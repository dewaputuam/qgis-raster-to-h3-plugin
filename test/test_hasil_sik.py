"""Reading a result file of the SIK dashboard. Needs neither QGIS nor h3. Run: python -m unittest discover -s test"""
import copy
import gzip
import json
import os
import sys
import tempfile
import unittest

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, AKAR)
import hasil_sik as hs

CONTOH = os.path.join(AKAR, "test", "contoh.sik-hasil.gz")  # written by the dashboard's own code


class Hasil(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)

    def tulis(self, isi):
        p = os.path.join(self.t.name, "x.sik-hasil.gz")
        with gzip.open(p, "wb") as f:
            f.write(isi if isinstance(isi, bytes) else json.dumps(isi).encode())
        return p

    def test_contoh(self):
        h = hs.baca_hasil(CONTOH)
        self.assertEqual([x["id"] for x in h["lapisan"]], ["penduduk", "prioritas", "jarak", "bangunan", "desa", "area"])
        k = hs.keterangan(h)
        for t in ("Wilayah: Radius 800 m", "Sumber data:", "Cara hitung:", "bukan indeks risiko KRB resmi"):
            self.assertIn(t, k)
        self.assertEqual(hs.waktu_wita("2026-12-22T17:10:29.836Z"), "23-12-2026 01:10 WITA")
        self.assertEqual(hs.waktu_wita("entah"), "entah")

    def test_bukan_berkas_hasil(self):
        p = os.path.join(self.t.name, "a.txt")
        with open(p, "w") as f:
            f.write("bukan gzip")
        for path in (p, self.tulis(b"SIKH3\x00\xff"), self.tulis({"a": 1}), self.tulis([1])):
            with self.assertRaisesRegex(hs.BerkasSalah, "bukan berkas hasil"):
                hs.baca_hasil(path)

    def test_terpotong(self):
        with open(CONTOH, "rb") as f:
            isi = f.read()
        p = os.path.join(self.t.name, "b.sik-hasil.gz")
        with open(p, "wb") as f:
            f.write(isi[:len(isi) // 2])
        with self.assertRaisesRegex(hs.BerkasSalah, "terpotong"):
            hs.baca_hasil(p)

    def test_isi_salah(self):
        asli = hs.baca_hasil(CONTOH)

        def ubah(fn):
            h = copy.deepcopy(asli)
            fn(h)
            return self.tulis(h)
        for pesan, fn in (
            ("Perbarui plugin", lambda h: h.update(versi=2)),
            ("Perbarui plugin", lambda h: h["lapisan"][0].update(jenis="garis3d")),
            ("tidak berisi", lambda h: h.update(lapisan=[])),
            ("jumlah kolom", lambda h: h["lapisan"][0]["isi"][0].pop()),
            ("warna", lambda h: h["lapisan"][4]["gaya"].update(warna="red; x")),
            ("kode lapisan", lambda h: h["lapisan"][0].update(id="a|b")),
            ("kolom yang tidak ada", lambda h: h["lapisan"][0]["gaya"].update(kolom="zzz")),
            ("tidak lengkap", lambda h: h["lapisan"][0].pop("gaya")),
        ):
            with self.subTest(pesan), self.assertRaisesRegex(hs.BerkasSalah, pesan):
                hs.baca_hasil(ubah(fn))


if __name__ == "__main__":
    unittest.main()
