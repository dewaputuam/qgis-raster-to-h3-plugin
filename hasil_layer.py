"""Menu "Buka Hasil SIK…": the layers of a dashboard result file (hasil_sik.py) as one GeoPackage beside it, coloured as in the dashboard."""
import html
import os

from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QMessageBox, QVBoxLayout
from qgis.core import (
    QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFillSymbol, QgsGeometry, QgsGraduatedSymbolRenderer,
    QgsLayerMetadata, QgsMarkerSymbol, QgsPointXY, QgsProject, QgsRendererCategory, QgsRendererRange, QgsSingleSymbolRenderer, QgsVectorFileWriter,
    QgsVectorLayer
)

from . import h3_compat as h3c
from . import hasil_sik as hs
from . import tampilan_sik as ts
from .bahasa import bil, tr

GEOM = {"sel": "Polygon", "poligon": "MultiPolygon", "titik": "Point"}
TIPE = {"teks": (QVariant.String, "string"), "bulat": (QVariant.LongLong, "integer"), "desimal": (QVariant.Double, "double")}
TRANSPARAN = {"sel": 0.72, "poligon": 1, "titik": 1}


def _geometri(jenis, tempat):
    if jenis == "sel":
        if not h3c.h3_is_valid(tempat):
            raise hs.BerkasSalah(tr('Berkas rusak: "{t}" bukan sel H3.', t=tempat))
        return QgsGeometry.fromPolygonXY([[QgsPointXY(lng, lat) for lat, lng in h3c.h3_to_geo_boundary(tempat)]])
    if jenis == "titik":
        return QgsGeometry.fromPointXY(QgsPointXY(*tempat))
    return QgsGeometry.fromMultiPolygonXY([[[QgsPointXY(*t) for t in cincin]] for cincin in tempat])


def _simbol(jenis, warna):
    if jenis == "titik":
        return QgsMarkerSymbol.createSimple({"name": "circle", "color": warna, "size": "1.6", "outline_style": "no"})
    return QgsFillSymbol.createSimple({"color": warna, "outline_color": warna, "outline_width": "0.1"})


def _gaya(lap):
    g, jenis = lap["gaya"], lap["jenis"]
    if g["jenis"] == "garis":
        if jenis == "titik":
            return QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "circle", "color": g["warna"], "size": "3.4", "outline_color": "#ffffff", "outline_width": "0.5"}))
        return QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"style": "no", "outline_color": g["warna"], "outline_width": "0.5"}))
    if g["jenis"] == "rentang":
        return QgsGraduatedSymbolRenderer(g["kolom"], [QgsRendererRange(a, b, _simbol(jenis, w), l) for a, b, l, w in g["kelas"]])
    # a category without a value catches everything the others do not, here the cells without a class
    return QgsCategorizedSymbolRenderer(g["kolom"], [QgsRendererCategory(QVariant() if v is None else v, _simbol(jenis, w), l) for v, l, w in g["kelas"]])


def _isi_layer(lap):
    """One layer of the file in memory."""
    lay = QgsVectorLayer(f"{GEOM[lap['jenis']]}?crs=EPSG:4326", lap["nama"], "memory")
    sel = lap["jenis"] == "sel"
    kolom = ([QgsField("h3", QVariant.String, "string")] if sel else []) + [QgsField(n, *TIPE[t]) for n, t, _ in lap["kolom"]]
    lay.dataProvider().addAttributes(kolom)
    lay.updateFields()
    fitur = []
    for tempat, *nilai in lap["isi"]:
        f = QgsFeature(lay.fields())
        f.setGeometry(_geometri(lap["jenis"], tempat))
        f.setAttributes(([tempat] if sel else []) + nilai)
        fitur.append(f)
    lay.dataProvider().addFeatures(fitur)
    lay.updateExtents()
    return lay


def _nama_gpkg(path):
    """hasil.sik-hasil.gz -> hasil.gpkg beside it; an existing file is never overwritten, it may be open or edited."""
    dasar = path[:-len(hs.EKSTENSI)] if path.endswith(hs.EKSTENSI) else os.path.splitext(path)[0]
    i, calon = 1, dasar + ".gpkg"
    while os.path.exists(calon):
        i += 1
        calon = f"{dasar}-{i}.gpkg"
    return calon


def _rias(lay, lap, h):
    """Colours, column labels and metadata; the same for a layer in the GeoPackage and one in memory."""
    lay.setName(lap["nama"])
    lay.setRenderer(_gaya(lap))
    lay.setOpacity(TRANSPARAN[lap["jenis"]])
    for n, _, label in lap["kolom"]:
        lay.setFieldAlias(lay.fields().indexOf(n), label)
    m = QgsLayerMetadata()
    m.setTitle(f"{lap['nama']} · {h['judul']}")
    m.setAbstract(hs.keterangan(h))
    m.setRights(h["sumber"])
    m.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    lay.setMetadata(m)


def buat_layer(h, gpkg, proyek):
    """Every layer of h -> (layers in drawing order, bottom first; the GeoPackage path or None). When the folder cannot be written the layers stay in memory."""
    memori = [_isi_layer(lap) for lap in h["lapisan"]]
    for i, (lay, lap) in enumerate(zip(memori, h["lapisan"])):
        o = QgsVectorFileWriter.SaveVectorOptions()
        o.driverName, o.layerName = "GPKG", lap["id"]
        o.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer if i else QgsVectorFileWriter.CreateOrOverwriteFile
        if QgsVectorFileWriter.writeAsVectorFormatV3(lay, gpkg, proyek.transformContext(), o)[0] != QgsVectorFileWriter.NoError:
            gpkg = None
            break
    hasil = []
    if gpkg:
        # first the styles, one layer open at a time (GDAL complains when the file is written while its other layers are open), then all of them
        for lap in h["lapisan"]:
            lay = QgsVectorLayer(f"{gpkg}|layername={lap['id']}", lap["nama"], "ogr")
            _rias(lay, lap, h)
            lay.saveStyleToDatabase(lap["id"], h["judul"], True, "")  # the GeoPackage opens with its colours elsewhere too
            del lay
        hasil = [QgsVectorLayer(f"{gpkg}|layername={lap['id']}", lap["nama"], "ogr") for lap in h["lapisan"]]
    if not hasil or not all(lay.isValid() for lay in hasil):
        hasil, gpkg = memori, None
    for lay, lap in zip(hasil, h["lapisan"]):
        _rias(lay, lap, h)
    return hasil, gpkg


# What is switched on at first: one filled layer, or they cover each other
UTAMA = ("prioritas", "penduduk")


def buka_hasil(path, proyek=None):
    """File -> layers in a group at the top of the project. Returns (content, layers, GeoPackage path or None)."""
    proyek = proyek or QgsProject.instance()
    h = hs.baca_hasil(path)
    layer, gpkg = buat_layer(h, _nama_gpkg(path), proyek)
    ada = [lap["id"] for lap in h["lapisan"]]
    utama = next((u for u in UTAMA if u in ada), None)
    grup = proyek.layerTreeRoot().insertGroup(0, h["judul"] or tr("Hasil SIK"))
    for lay, lap in zip(layer, h["lapisan"]):
        proyek.addMapLayer(lay, False)
        simpul = grup.insertLayer(0, lay)
        simpul.setItemVisibilityChecked(lap["id"] == utama or lap["gaya"]["jenis"] == "garis")
        simpul.setExpanded(lap["id"] == utama)
    return h, layer, gpkg


LAMBANG = {"sel": ("⬢", "{n} sel"), "titik": ("●", "{n} titik"), "poligon": ("▬", "{n} bidang")}


class KeteranganHasil(ts.Jendela):
    """What was opened: the layers with their colours, where they are stored, sources and method."""

    def __init__(self, h, gpkg, induk=None):
        super().__init__("Hasil SIK terbuka", h["judul"], induk, 660)
        ts.asli(self.subjudul)
        if not gpkg:
            self.isi.addWidget(ts.label("Lapisannya hanya ada di memori karena folder berkas tidak bisa ditulisi. Simpan sendiri sebelum menutup QGIS.", "awas", True))
        k = self.kartu()
        k.addWidget(self.hidup(ts.label("", "judulKartu"), lambda: tr("{n} lapisan ditambahkan", n=len(h["lapisan"]))))
        for lap in reversed(h["lapisan"]):  # as in the layer panel, top first
            lambang, satuan = LAMBANG[lap["jenis"]]
            tanda = lambda w: f'<span style="color:{w}">{lambang}</span> '
            g, nama = lap["gaya"], html.escape(lap["nama"])
            baris = QVBoxLayout()
            baris.setSpacing(2)
            atas = QHBoxLayout()
            atas.addWidget(ts.asli(ts.label(tanda(g["warna"]) + nama if g["jenis"] == "garis" else nama, "label")), 1)
            atas.addWidget(self.hidup(ts.label("", "redup"), lambda s=satuan, n=len(lap["isi"]): tr(s, n=bil(n)) if n != 1 else tr(s.replace("{n}", "1"))))
            baris.addLayout(atas)
            if g["jenis"] != "garis":
                baris.addWidget(ts.asli(ts.label(" &nbsp; ".join(tanda(x[-1]) + html.escape(x[-2]) for x in g["kelas"]), "redup", True)))
            k.addLayout(baris)
        if gpkg:
            tempat = self.hidup(ts.label("", "redup", True), lambda: tr("Tersimpan di {path}", path=html.escape(gpkg)))
            tempat.setTextInteractionFlags(Qt.TextSelectableByMouse)
            k.addWidget(tempat)
        self.teks = self.hidup(ts.label("", "redup", True), lambda: html.escape(hs.keterangan(h)).replace("\n", "<br>"))
        self.teks.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.kartu("Sumber dan cara hitung").addWidget(self.teks)
        self.isi.addStretch()
        tutup = ts.tombol("Tutup", utama=True)
        tutup.clicked.connect(self.reject)
        self.kaki.addWidget(tutup)


def jalankan(iface):
    ts.muat_bahasa()
    path, _ = QFileDialog.getOpenFileName(iface.mainWindow(), tr("Buka hasil dashboard SIK"), "", tr("Hasil dashboard SIK (*{x});;Semua berkas (*)", x=hs.EKSTENSI))
    if not path:
        return
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        h, layer, gpkg = buka_hasil(path)
    except (hs.BerkasSalah, OSError) as e:
        QApplication.restoreOverrideCursor()
        QMessageBox.warning(iface.mainWindow(), tr("Berkas tidak bisa dibuka"), str(e))
        return
    except Exception:
        QApplication.restoreOverrideCursor()
        raise
    QApplication.restoreOverrideCursor()
    iface.setActiveLayer(layer[-1])
    iface.zoomToActiveLayer()
    KeteranganHasil(h, gpkg, iface.mainWindow()).exec_()
