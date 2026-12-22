"""The plugin inside QGIS, without a screen. Skipped where QGIS is not installed. Run: python -m unittest discover -s test"""
import importlib.util
import os
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(AKAR, "test"))
try:
    from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer
    from qgis.PyQt.QtWidgets import QMainWindow, QMessageBox
    ADA = True
except ImportError:
    ADA = False


def muat():
    """The repository folder as the package QGIS would load (its own name has hyphens)."""
    if "r2h3" not in sys.modules:
        spec = importlib.util.spec_from_file_location("r2h3", os.path.join(AKAR, "__init__.py"), submodule_search_locations=[AKAR])
        m = importlib.util.module_from_spec(spec)
        sys.modules["r2h3"] = m
        spec.loader.exec_module(m)
    return sys.modules["r2h3"]


class Iface:
    def __init__(self):
        self.w, self.menu = QMainWindow(), []

    def mainWindow(self):
        return self.w

    def addPluginToMenu(self, _, a):
        self.menu.append(a.text())

    def removePluginMenu(self, _, a):
        self.menu.remove(a.text())


@unittest.skipUnless(ADA, "QGIS tidak terpasang")
class Qgis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QgsApplication([], True)
        cls.app.initQgis()
        from test_paket_sik import medan, raster
        cls.t = tempfile.TemporaryDirectory()
        cls.tif = raster(os.path.join(cls.t.name, "contoh.tif"), medan(90, 110))
        QgsProject.instance().addMapLayer(QgsRasterLayer(cls.tif, "contoh"))

    def test_menu(self):
        i = Iface()
        p = muat().classFactory(i)
        p.initGui()
        self.assertIn("Paket Bahaya SIK (H3)…", i.menu)
        self.assertIn("Buka Hasil SIK…", i.menu)
        p.unload()
        self.assertEqual(i.menu, [])

    def test_konversi_lama(self):
        """The original converter and hierarchy builder, whichever h3 version is installed."""
        p = muat().classFactory(Iface())
        g = p._raster_to_h3_optimized(self.tif, 9, True, lambda s: None, None)
        self.assertGreater(len(g), 20)
        self.assertTrue(g.geometry.is_valid.all())
        from r2h3.h3_hierarchy_builder import build_hierarchy, majority
        self.assertEqual(majority([1, 1, 2, 2, 3]), 2)
        self.assertEqual(majority([3, 1, 1]), 1)
        g["value"] = 2.0
        self.assertEqual(set(build_hierarchy(g, 8, "majority")["value"]), {2.0})

    def test_jendela_paket(self):
        muat()
        from r2h3 import paket_sik as ps
        from r2h3.paket_dialog import PaketDialog, angka
        self.assertEqual(angka("0,5"), 0.5)
        d = PaketDialog()
        self.assertIn("±30 m", d.info.text())
        self.assertEqual(d.res.currentData(), 11)
        with self.assertRaisesRegex(ValueError, "jenis bahaya"):
            d.isian()
        d.jenis.setCurrentIndex(d.jenis.findData("tsunami"))
        d.nama.setText("Inundasi Tsunami BMKG")
        self.assertTrue(d.keluaran.text().endswith("tsunami_inundasi_tsunami_bmkg.sik-h3.gz"))
        d.skema.setCurrentIndex(2)
        with self.assertRaisesRegex(ValueError, "batas"):
            d.isian()
        d.b1.setText("0,2")
        d.b2.setText("0,7")
        self.assertEqual(d.isian()["aturan"]["batas"][0], {"nilai": 0.2, "inklusif": True})
        gambar = os.environ.get("GAMBAR")
        if gambar:
            d.show()
            d.grab().save(os.path.join(gambar, "plugin-isian.png"))
        d.mulai()
        t = time.time()
        while d.pekerja and time.time() - t < 60:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertIsNone(d.pekerja)
        self.assertIn("Selesai", d.catatan.toPlainText())
        ket, sel, kls, _ = ps.baca_paket(d.keluaran.text())
        self.assertEqual(ket["jenis"], "tsunami")
        lay = [x for x in QgsProject.instance().mapLayers().values() if "paket H3" in x.name()]
        self.assertEqual(lay[0].featureCount(), len(sel))
        if gambar:
            d.grab().save(os.path.join(gambar, "plugin-selesai.png"))
            from qgis.core import QgsMapRendererParallelJob, QgsMapSettings
            from qgis.PyQt.QtCore import QSize
            r = [x for x in QgsProject.instance().mapLayers().values() if x.name() == "contoh"]
            for nama, ls in (("plugin-raster", r), ("plugin-grid", lay)):
                m = QgsMapSettings()
                m.setLayers(ls)
                m.setExtent(r[0].extent())
                m.setOutputSize(QSize(900, 740))
                j = QgsMapRendererParallelJob(m)
                j.start()
                j.waitForFinished()
                j.renderedImage().save(os.path.join(gambar, nama + ".png"))
        d.reject()


    def test_buka_hasil(self):
        """A file written by the dashboard's own code (server/test/prioritasQgis.test.mjs there) -> a GeoPackage with coloured layers."""
        muat()
        import shutil
        from r2h3.hasil_layer import KeteranganHasil, buka_hasil
        path = os.path.join(self.t.name, "contoh.sik-hasil.gz")
        shutil.copy(os.path.join(AKAR, "test", "contoh.sik-hasil.gz"), path)
        proyek = QgsProject()
        h, layer, gpkg = buka_hasil(path, proyek)
        self.assertEqual(gpkg, os.path.join(self.t.name, "contoh.gpkg"))
        L = {lap["id"]: x for lap, x in zip(h["lapisan"], layer)}
        for lap in h["lapisan"]:
            self.assertEqual(L[lap["id"]].featureCount(), len(lap["isi"]), lap["id"])
            self.assertTrue(all(f.geometry().isGeosValid() for f in L[lap["id"]].getFeatures()), lap["id"])
        p = L["prioritas"]
        self.assertEqual({k.value(): k.label() for k in p.renderer().categories()}.get("Tinggi"), "Prioritas tinggi")
        self.assertEqual(len([f for f in p.getFeatures() if not isinstance(f["indeks"], float)]), 1)  # the cell without a PKD score stays empty
        self.assertEqual(p.attributeDisplayName(p.fields().indexOf("kapasitas")), "Kapasitas (skor PKD, 0-1)")
        self.assertIn("Sumber data:", p.metadata().abstract())
        self.assertIn("bukan indeks risiko KRB resmi", p.metadata().abstract())
        nyala = [n.name() for n in proyek.layerTreeRoot().findLayers() if n.itemVisibilityChecked()]
        self.assertIn(p.name(), nyala)
        self.assertNotIn(L["penduduk"].name(), nyala)
        ulang = QgsVectorLayer(f"{gpkg}|layername=prioritas", "x", "ogr")
        self.assertEqual(ulang.renderer().type(), "categorizedSymbol")  # the colours are in the file
        self.assertTrue(buka_hasil(path, QgsProject())[2].endswith("contoh-2.gpkg"))
        gambar = os.environ.get("GAMBAR")
        if gambar:
            d = KeteranganHasil(h, gpkg)
            d.show()
            d.grab().save(os.path.join(gambar, "plugin-hasil.png"))


if __name__ == "__main__":
    unittest.main()
