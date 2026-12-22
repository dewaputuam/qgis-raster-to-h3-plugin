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
    from qgis.core import QgsApplication, QgsProject, QgsRasterLayer, QgsSettings, QgsVectorLayer
    from qgis.PyQt.QtCore import QCoreApplication, QSettings
    from qgis.PyQt.QtGui import QColor, QPalette
    from qgis.PyQt.QtWidgets import QApplication, QComboBox, QLabel, QMainWindow, QMenu, QMessageBox, QPushButton, QSlider, QTextEdit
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
        self.w, self.menu, self.bilah = QMainWindow(), [], []
        self.plugin = QMenu("&Plugins", self.w)
        self.sub = None

    def mainWindow(self):
        return self.w

    def pluginMenu(self):
        return self.plugin

    def addPluginToMenu(self, nama, a):
        self.sub = self.sub or self.plugin.addMenu("&" + nama)
        self.menu.append(a.text())

    def removePluginMenu(self, _, a):
        self.menu.remove(a.text())

    def addToolBarWidget(self, w):
        self.bilah.append(w)
        return w

    def removeToolBarIcon(self, a):
        self.bilah.remove(a)


def potret(d, nama):
    """Shows a window: nothing may be cut off at the side. Saves a picture for a person to look at when GAMBAR names a folder."""
    d.show()
    QApplication.processEvents()
    lebih = d.gulungan.width() - d.gulung.viewport().width()
    if lebih > 0:
        raise AssertionError(f"{nama}: {lebih} px terpotong di kanan")
    if os.environ.get("GAMBAR"):
        d.grab().save(os.path.join(os.environ["GAMBAR"], nama + ".png"))


class Dijalankan:
    """Stands in for exec_(): runs `langkah(window)` instead of waiting for a person."""

    def __init__(self, langkah):
        self.langkah = langkah

    def __enter__(self):
        from r2h3 import tampilan_sik as ts
        self.kelas, langkah = ts.Jendela, self.langkah
        self.kelas.exec_ = lambda d: langkah(d)

    def __exit__(self, *_):
        del self.kelas.exec_


@unittest.skipUnless(ADA, "QGIS tidak terpasang")
class Qgis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QgsApplication([], True)
        cls.app.initQgis()
        cls.setelan = tempfile.TemporaryDirectory()  # never the settings of the person running the tests
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, cls.setelan.name)
        QCoreApplication.setOrganizationName("uji-r2h3")
        QgsSettings().remove("sik/mode")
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
        # the SIK icon: on the submenu and on one toolbar button with the same actions
        self.assertFalse(i.sub.menuAction().icon().isNull())
        self.assertFalse(i.bilah[0].icon().pixmap(24, 24).isNull())
        self.assertEqual([a.text() for a in i.bilah[0].menu().actions()], i.menu)
        self.assertTrue(all(not a.icon().pixmap(16, 16).isNull() for a in p.aksi))
        p.unload()
        self.assertEqual((i.menu, i.bilah), ([], []))

    def test_tampilan(self):
        """Every window: SIK logo, its files present, dark when QGIS is dark, never taller than the screen."""
        muat()
        import re
        from r2h3 import tampilan_sik as ts
        semula = QApplication.palette()
        try:
            for dasar, t in (("#f0f0f0", ts.TERANG), ("#2b2b2b", ts.GELAP)):
                warna = QPalette(semula)
                warna.setColor(QPalette.Window, QColor(dasar))
                QApplication.setPalette(warna)
                d = ts.Jendela("Uji")
                self.assertIs(d.t, t)
                self.assertTrue(d.logo.renderer().isValid())
                for f in re.findall(r'url\("(.+?)"\)', d.styleSheet()):
                    self.assertTrue(os.path.isfile(f), f)
                for _ in range(60):
                    d.isi.addWidget(QLabel("baris"))
                d.pas()
                self.assertLessEqual(d.height(), QApplication.primaryScreen().availableGeometry().height())
        finally:
            QApplication.setPalette(semula)
        self.assertEqual(ts.huruf(), "Inter")
        self.assertRegex(ts.versi(), r"^\d+\.\d+$")
        with open(os.path.join(AKAR, "gambar", "sik.svg")) as f:
            self.assertIn("#F5821F", f.read())  # the dashboard's own orange

    def test_ganti_mode(self):
        """The header button: every open window changes at once, the choice is remembered, and back at the mode of QGIS it is forgotten."""
        muat()
        from r2h3 import tampilan_sik as ts
        asal, lain = ts.tema_qgis(), ts.GELAP if ts.tema_qgis() is ts.TERANG else ts.TERANG
        a, b, isi = ts.Jendela("A"), ts.Jendela("B"), []
        a.saat_tema(lambda t: isi.append(t["nama"]))
        a.show()
        b.show()
        try:
            a.t_mode.click()
            self.assertTrue(a.t is b.t is lain)
            self.assertIn(lain["kartu"], b.styleSheet())
            self.assertIn(asal["nama"], a.t_mode.toolTip())
            self.assertEqual(isi, [asal["nama"], lain["nama"]])
            self.assertIs(ts.Jendela("C").t, lain)
            b.t_mode.click()
            self.assertTrue(a.t is b.t is asal)
            self.assertFalse(QgsSettings().contains(ts.SETELAN))
        finally:
            QgsSettings().remove(ts.SETELAN)
            a.close()
            b.close()

    def test_jendela_konversi(self):
        """The converter from its window: choose, process, close; and About."""
        p = muat().classFactory(Iface())
        tahap = []

        def langkah(d):
            tahap.append(d.windowTitle())
            if "Parameters" not in d.windowTitle():
                return potret(d, "plugin-tentang")
            d.findChild(QComboBox).setCurrentText("contoh")
            d.findChild(QSlider).setValue(8)
            potret(d, "plugin-konversi")
            next(b for b in d.findChildren(QPushButton) if b.text() == "Process").click()
            tahap.append(d.gulungan.findChild(QTextEdit).toPlainText())
            potret(d, "plugin-konversi-selesai")
            d.t_mode.click()  # while the window is open, with a filled log and the help panel
            self.assertIn(d.t["lunak_sorot"], d.badan.itemAt(1).widget().findChild(QTextEdit).toHtml())
            potret(d, "plugin-konversi-ganti")
            d.t_mode.click()

        def galat(*a):  # a message box would wait for a click for ever
            raise AssertionError(a[-1])

        tanya, kritis, cari = QMessageBox.question, QMessageBox.critical, importlib.util.find_spec
        QMessageBox.critical = galat
        QMessageBox.question = lambda *a: QMessageBox.No  # "open the Hierarchy Builder?"
        importlib.util.find_spec = lambda n, *a: True if n == "psycopg2" else cari(n, *a)  # only needed for the PostgreSQL export
        try:
            with Dijalankan(langkah):
                p.run()
                p.show_about_dialog()
        finally:
            QMessageBox.question, QMessageBox.critical, importlib.util.find_spec = tanya, kritis, cari
        self.assertEqual(tahap[0], "Raster to H3 Parameters")
        self.assertIn("Output file saved", tahap[1])
        self.assertIn("Estimated time for level 8", tahap[1])
        self.assertEqual(tahap[1].count("Estimated time"), 1)
        self.assertTrue(os.path.isfile(os.path.join(self.t.name, "H3 Output", "h3_raster_output_contoh_8.geojson")))

    def test_jendela_hierarki(self):
        muat()
        from r2h3 import h3_hierarchy_builder as hb
        g = muat().classFactory(Iface())._raster_to_h3_optimized(self.tif, 9, True, lambda s: None, None)
        path = os.path.join(self.t.name, "h9.geojson")
        g.to_file(path, driver="GeoJSON")
        lapis = QgsVectorLayer(path, "h9", "ogr")
        ditambah = []
        semula = hb.iface

        class I:
            activeLayer = staticmethod(lambda: lapis)
            addVectorLayer = staticmethod(lambda *a: ditambah.append(a))
        import qgis.utils
        utama, kabar = qgis.utils.iface, QMessageBox.information
        hb.iface = qgis.utils.iface = I
        QMessageBox.information = lambda *a: None
        try:
            d = hb.HierarchyDialog()
            self.assertIn("Resolution: 9", d.log_area.toPlainText())
            d.run_button.click()
            t = time.time()
            while d.cancel_button.text() != "Close" and time.time() - t < 40:
                self.app.processEvents()
                time.sleep(0.01)
            self.assertIn("Hierarchy exported successfully", d.log_area.toPlainText())
            self.assertEqual(len(ditambah), 1)
            potret(d, "plugin-hierarki")
        finally:
            hb.iface, qgis.utils.iface, QMessageBox.information = semula, utama, kabar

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
        potret(d, "plugin-isian")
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
            potret(d, "plugin-selesai")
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
        d = KeteranganHasil(h, gpkg)
        self.assertIn("bukan indeks risiko KRB resmi", d.teks.text())
        potret(d, "plugin-hasil")


if __name__ == "__main__":
    unittest.main()
