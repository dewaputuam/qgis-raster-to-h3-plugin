"""Run: python -m unittest discover -s test   (needs numpy, h3 3.x or 4.x and rasterio; no QGIS)"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import calculate_default_transform, reproject, Resampling

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import h3_compat as h3c  # noqa: E402
import paket_sik as ps  # noqa: E402

D = 0.00027  # about 30 m


def raster(path, a, lng=115.2, lat=-8.5, d=D, nodata=-9999, crs="EPSG:4326"):
    with rasterio.open(path, "w", driver="GTiff", width=a.shape[1], height=a.shape[0], count=1, dtype=a.dtype, crs=crs,
                       transform=from_origin(lng, lat, d, d), nodata=nodata) as f:
        f.write(a, 1)
    return path


def medan(h=150, w=170, bintik=0.0):
    c, r = np.meshgrid(np.arange(w), np.arange(h))
    v = 0.55 + 0.4 * np.sin(c / 23) * np.cos(r / 17)
    if bintik:
        v = v + np.random.default_rng(5).normal(0, bintik, v.shape)
    return np.where(v < 0.35, -9999, np.clip((v - 0.35) / 0.6, 0, 1)).astype("float32")


def urai(sel, kls, res):
    """Every cell as its children at `res`."""
    out = {}
    for s, k in zip(sel.tolist(), kls.tolist()):
        r = int(ps.resolusi([s])[0])
        anak = [s]
        for t in range(r + 1, res + 1):
            geser = 3 * (15 - t)
            anak = [((a & ~(0xF << 52)) | (t << 52)) & ~(7 << geser) | (d << geser) for a in anak for d in range(7)]
        for a in anak:
            assert a not in out
            out[a] = k
    return out


class Kelas(unittest.TestCase):
    def test_indeks(self):
        k, i = ps.kelas_dan_indeks([0, 0.3332, 0.3333, 0.6665, 0.6666, 1, -9999, np.nan, 7], ps.aturan_indeks())
        self.assertEqual(k.tolist(), [0, 1, 2, 2, 3, 3, 0, 0, 0])  # 0 = outside the zone, like the dashboard
        self.assertEqual(i[5], 1)

    def test_batas_dan_arah(self):
        a = ps.aturan_batas(0.5, 3)
        self.assertEqual(ps.kelas_dan_indeks([0, 0.1, 0.5, 3, 3.01, -1], a)[0].tolist(), [0, 1, 2, 2, 3, 0])
        t = ps.aturan_batas(20, 10, arah="turun", tidak_terpapar=50)
        self.assertEqual(ps.kelas_dan_indeks([60, 50, 49, 20, 10, 9], t)[0].tolist(), [0, 0, 1, 2, 2, 3])
        self.assertEqual(ps.kelas_dan_indeks([0, 1, 2, 3], ps.aturan_kelas123())[0].tolist(), [0, 1, 2, 3])
        self.assertTrue(ps.periksa_aturan(ps.aturan_batas(3, 1)))
        self.assertTrue(ps.periksa_aturan(ps.aturan_batas(1, 3, tidak_terpapar=2)))
        self.assertFalse(ps.periksa_aturan(a))

    def test_indeks_tetap_di_kelasnya(self):
        a = ps.aturan_batas(0.5, 3)
        v = np.linspace(0.001, 9, 4000)
        k, i = ps.kelas_dan_indeks(v, a)
        n = ps._ke_kelas(i, k)
        self.assertTrue(((n >= ps.IDX_MIN[k]) & (n <= ps.IDX_MAKS[k])).all())


class Mayoritas(unittest.TestCase):
    def test_seri_ke_kelas_tinggi(self):
        sel = np.array([9, 9, 5, 5, 7, 7, 7], dtype=np.uint64)
        kls = np.array([1, 3, 0, 2, 0, 1, 2])
        n = np.array([4.0, 4, 6, 6, 5, 3, 4])
        s, k, i = ps.mayoritas(sel, kls, n, n * np.array([.2, .9, 0, .5, 0, .1, .5]))
        self.assertEqual(dict(zip(s.tolist(), k.tolist())), {9: 3, 5: 2})  # cell 7: most votes are "tidak terpapar"
        self.assertEqual(dict(zip(s.tolist(), i.tolist())), {9: 9000, 5: 5000})


class Sel(unittest.TestCase):
    def test_induk_sama_dengan_h3(self):
        for lat, lng in ((-8.1, 114.5), (-8.65, 115.2), (-8.8, 115.6)):
            s = h3c.int_titik(lat, lng, 11)
            for r in (10, 9, 8, 7):
                self.assertEqual(f"{int(ps.induk([s], r)[0]):x}", h3c.h3_to_parent(f"{s:x}", r))
            self.assertEqual(int(ps.resolusi([s])[0]), 11)

    def test_ringkas_tidak_mengubah_kelas(self):
        with tempfile.TemporaryDirectory() as t:
            f = raster(os.path.join(t, "a.tif"), medan())
            penuh = ps.hitung_sel(f, ps.aturan_indeks(), 11, 11)
            padat = ps.hitung_sel(f, ps.aturan_indeks(), 11, 9)
        self.assertEqual(urai(padat[0], padat[1], 11), dict(zip(penuh[0].tolist(), penuh[1].tolist())))
        self.assertLess(len(padat[0]), len(penuh[0]) / 2)
        self.assertTrue(((padat[2] >= ps.IDX_MIN[padat[1]]) & (padat[2] <= ps.IDX_MAKS[padat[1]])).all())


class Raster(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.f = lambda n: os.path.join(self.t.name, n)

    def tearDown(self):
        self.t.cleanup()

    def test_mayoritas_sama_dengan_cuplikan_rapat(self):
        """
        The vote per cell against a much denser sampling of the same raster. In a raster that changes class from pixel to pixel
        some cells are close to a tie, and a majority swallows lone pixels: cells and class areas may then differ a few per cent
        (the window shows the areas of raster and grid side by side for that reason).
        """
        for bintik, batas, batas_ha in ((0.0, 0.01, 0.02), (0.12, 0.06, 0.1)):
            f = raster(self.f(f"b{bintik}.tif"), medan(bintik=bintik))
            s, k, _, r = ps.hitung_sel(f, ps.aturan_indeks(), 11, 11)
            asli = ps.SUARA_PER_SEL
            ps.SUARA_PER_SEL = 150
            try:
                s2, k2, _, _ = ps.hitung_sel(f, ps.aturan_indeks(), 11, 11)
            finally:
                ps.SUARA_PER_SEL = asli
            a, b = dict(zip(s.tolist(), k.tolist())), dict(zip(s2.tolist(), k2.tolist()))
            beda = sum(a.get(c, 0) != b.get(c, 0) for c in set(a) | set(b)) / len(b)
            self.assertLess(beda, batas)
            for i in ("Rendah", "Sedang", "Tinggi"):
                self.assertAlmostEqual(r["kelasHa"][i] / r["kelasHaRaster"][i], 1, delta=batas_ha)

    def test_tepi_tidak_melebar(self):
        """Cells that only touch the hazard are not hazard: the area stays that of the raster."""
        a = np.full((120, 120), -9999, dtype="float32")
        a[40:80, 40:80] = 0.9
        _, k, _, r = ps.hitung_sel(raster(self.f("k.tif"), a), ps.aturan_indeks())
        self.assertEqual(set(k.tolist()), {3})
        self.assertAlmostEqual(r["kelasHa"]["Tinggi"] / r["kelasHaRaster"]["Tinggi"], 1, delta=0.03)

    def test_crs_proyeksi(self):
        """The same field in UTM 50S gives (nearly) the same grid."""
        f = raster(self.f("g.tif"), medan())
        with rasterio.open(f) as src:
            tf, w, h = calculate_default_transform(src.crs, "EPSG:32750", src.width, src.height, *src.bounds, resolution=10)
            with rasterio.open(self.f("u.tif"), "w", driver="GTiff", width=w, height=h, count=1, dtype="float32", crs="EPSG:32750", transform=tf, nodata=-9999) as d:
                reproject(rasterio.band(src, 1), rasterio.band(d, 1), resampling=Resampling.nearest)
        a = ps.hitung_sel(f, ps.aturan_indeks(), 11, 11)
        b = ps.hitung_sel(self.f("u.tif"), ps.aturan_indeks(), 11, 11)
        A, B = dict(zip(a[0].tolist(), a[1].tolist())), dict(zip(b[0].tolist(), b[1].tolist()))
        beda = sum(A.get(c, 0) != B.get(c, 0) for c in set(A) | set(B)) / len(A)
        self.assertLess(beda, 0.03)

    def test_piksel_besar_mengisi_semua_sel(self):
        a = np.full((6, 6), 0.5, dtype="float32")
        s, k, _, r = ps.hitung_sel(raster(self.f("p.tif"), a, d=0.0045), ps.aturan_indeks(), 11, 11)  # 500 m pixels
        self.assertAlmostEqual(r["kelasHa"]["Sedang"] / r["kelasHaRaster"]["Sedang"], 1, delta=0.05)

    def test_paket(self):
        f = raster(self.f("a.tif"), medan())
        ket = ps.buat_paket(f, self.f("x" + ps.EKSTENSI), "tsunami", "  Uji  paket ", ps.aturan_indeks(), sumber="BMKG", tanggal="2024")
        baca, s, k, i = ps.baca_paket(self.f("x" + ps.EKSTENSI))
        self.assertEqual(baca, json.loads(json.dumps(ket)))
        self.assertEqual((ket["jumlah"], ket["nama"], ket["resHalus"], ket["raster"]["nama"]), (len(s), "Uji paket", 11, "a.tif"))
        self.assertNotIn(self.t.name, json.dumps(ket))
        self.assertEqual(len(ket["raster"]["sidik"]), 64)
        with open(os.path.join(os.path.dirname(ps.__file__), "metadata.txt"), encoding="utf-8") as m:
            self.assertIn(f"\nversion={ket['pembuat'].split()[-1]}\n", m.read())  # the version that is installed
        s2, k2, i2, _ = ps.hitung_sel(f, ps.aturan_indeks())
        self.assertTrue((s == s2).all() and (k == k2).all() and (i == i2).all())
        self.assertFalse(os.path.exists(self.f("x" + ps.EKSTENSI + ".tmp")))

    def test_galat_dan_batal(self):
        f = raster(self.f("a.tif"), medan())
        with self.assertRaises(ps.Dibatalkan):
            ps.buat_paket(f, self.f("b" + ps.EKSTENSI), "banjir", "x", ps.aturan_indeks(), batal=lambda: True)
        self.assertFalse(os.path.exists(self.f("b" + ps.EKSTENSI)))
        with self.assertRaisesRegex(ValueError, "Tidak ada piksel"):
            ps.hitung_sel(raster(self.f("n.tif"), np.full((20, 20), -9999, dtype="float32")), ps.aturan_indeks())
        with self.assertRaisesRegex(ValueError, "Jenis bahaya"):
            ps.buat_paket(f, self.f("b"), "salah", "x", ps.aturan_indeks())


if __name__ == "__main__":
    unittest.main()
