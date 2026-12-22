"""Window "Paket Bahaya SIK (H3)": one hazard raster of the project -> a package file for the SIK dashboard (see paket_sik.py)."""
import os
import re

from qgis.PyQt.QtCore import QThread, QTimer, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLineEdit, QMessageBox, QSpinBox, QTextEdit, QWidget
)
from qgis.core import (
    QgsCategorizedSymbolRenderer, QgsFeature, QgsGeometry, QgsPointXY, QgsProject, QgsRasterLayer,
    QgsRendererCategory, QgsFillSymbol, QgsVectorLayer
)

from . import h3_compat as h3c
from . import paket_sik as ps
from . import tampilan_sik as ts
from .bahasa import bil, tr

WARNA = {1: "#439458", 2: "#bb8300", 3: "#c53829"}  # the dashboard's class colours
MAKS_GAMBAR = 150_000  # more hexagons than this make QGIS crawl; the package itself has no such limit


def angka(teks):
    """"0,5" or "0.5" -> 0.5; anything else raises with a readable message."""
    try:
        return float(str(teks).strip().replace(",", "."))
    except ValueError:
        raise ValueError(tr('"{t}" bukan angka.', t=teks))


def nama_berkas(jenis, nama):
    s = re.sub(r"[^a-z0-9]+", "_", nama.lower()).strip("_")[:60]
    return f"{jenis}_{s}{ps.EKSTENSI}" if s else f"{jenis}{ps.EKSTENSI}"


def layer_paket(path, nama):
    """The package as a coloured hexagon layer in memory (None when it holds too many cells to draw)."""
    _, sel, kls, idx = ps.baca_paket(path)
    if len(sel) > MAKS_GAMBAR:
        return None
    lay = QgsVectorLayer("Polygon?crs=EPSG:4326&field=h3:string(16)&field=res:integer&field=kelas:integer&field=nilai:double", nama, "memory")
    fitur = []
    for s, r, k, n in zip(sel.tolist(), ps.resolusi(sel).tolist(), kls.tolist(), idx.tolist()):
        f = QgsFeature(lay.fields())
        f.setGeometry(QgsGeometry.fromPolygonXY([[QgsPointXY(lng, lat) for lat, lng in h3c.int_batas(s)]]))
        f.setAttributes([f"{s:x}", r, k, n / 10000])
        fitur.append(f)
    lay.dataProvider().addFeatures(fitur)
    lay.updateExtents()
    kat = []
    for k in (3, 2, 1):
        simbol = QgsFillSymbol.createSimple({"color": WARNA[k], "outline_style": "no"})
        simbol.setColor(QColor(WARNA[k]))
        kat.append(QgsRendererCategory(k, simbol, tr(ps.KELAS[k])))
    lay.setRenderer(QgsCategorizedSymbolRenderer("kelas", kat))
    lay.setOpacity(0.75)
    return lay


class PekerjaPaket(QThread):
    pesan = pyqtSignal(str)
    maju = pyqtSignal(int)
    jadi = pyqtSignal(dict)
    gagal = pyqtSignal(str)

    def __init__(self, isian, induk=None):
        super().__init__(induk)
        self.isian = isian
        self.berhenti = False

    def run(self):
        try:
            self.jadi.emit(ps.buat_paket(log=self.pesan.emit, progres=self.maju.emit, batal=lambda: self.berhenti, **self.isian))
        except ps.Dibatalkan:
            self.gagal.emit("")
        except Exception as e:  # shown in the window: a silent thread would look like it is still working
            self.gagal.emit(str(e) or e.__class__.__name__)


class PaketDialog(ts.Jendela):
    def __init__(self, induk=None):
        super().__init__("Paket Bahaya SIK (H3)", "Raster bahaya menjadi paket grid H3 untuk dashboard", induk, 660)
        self.pekerja = None
        self.keluaran_diubah = False
        self.info_raster = None  # what info_raster() gave, or the text of its error
        self.isi.addWidget(ts.label("Kelas tiap sel = kelas yang paling banyak mengisi sel itu; bila seri, dipakai kelas yang lebih tinggi. Hasilnya "
                                    "diimpor di dashboard: Kelola Data › Model Data Bahaya › Impor paket H3.", "redup", True))

        f = ts.formulir()
        self.raster = ts.asli(QComboBox())
        for lay in QgsProject.instance().mapLayers().values():
            if isinstance(lay, QgsRasterLayer) and os.path.isfile(lay.source().split("|")[0]):
                self.raster.addItem(lay.name(), lay.source().split("|")[0])
        self.info = ts.asli(ts.label("", "redup", True))
        self.band = QSpinBox()
        self.band.setMinimum(1)
        self.jenis = QComboBox()
        self.jenis.addItem("(pilih jenis bahaya)", "")
        for k, label in ps.JENIS:
            self.jenis.addItem(label, k)
        self.nama = QLineEdit()
        self.nama.setPlaceholderText("mis. Inundasi Tsunami BMKG")
        self.sumber = QLineEdit()
        self.sumber.setPlaceholderText("mis. BMKG")
        self.tanggal = QLineEdit()
        self.tanggal.setPlaceholderText("tahun atau tanggal data, mis. 2024")
        self.keterangan = QLineEdit()
        self.keterangan.setPlaceholderText("skenario, metode… (opsional)")
        f.addRow("Raster", self.raster)
        f.addRow("", self.info)
        f.addRow("Band", self.band)
        f.addRow("Jenis bahaya", self.jenis)
        f.addRow("Nama model", self.nama)
        f.addRow("Sumber data", self.sumber)
        f.addRow("Tanggal data", self.tanggal)
        f.addRow("Keterangan", self.keterangan)
        self.kartu("Raster dan keterangan").addLayout(f)

        fk = ts.formulir()
        self.skema = QComboBox()
        self.skema.addItem("Indeks 0–1 (BNPB InaRISK): Sedang mulai 0,3333, Tinggi mulai 0,6666", "indeks")
        self.skema.addItem("Kelas 1, 2, 3 (Rendah, Sedang, Tinggi)", "kelas")
        self.skema.addItem("Batas sendiri", "batas")
        fk.addRow("Nilai raster", self.skema)
        self.rinci = QWidget()
        fr = ts.formulir(self.rinci)
        fr.setContentsMargins(0, 0, 0, 0)
        self.arah = QComboBox()
        self.arah.addItem("Makin besar makin bahaya", "naik")
        self.arah.addItem("Makin kecil makin bahaya", "turun")
        self.satuan = QLineEdit()
        self.satuan.setPlaceholderText("mis. m")
        self.tt_aktif = QCheckBox("ada batas")
        self.tt_aktif.setChecked(True)
        self.tt, self.tt_inkl = self._batas(fr, "Tidak terpapar sampai", "0", True, "termasuk nilai ini", self.tt_aktif)
        self.b1, self.b1_inkl = self._batas(fr, "Sedang mulai dari", "", True, "tepat di nilai ini sudah Sedang")
        self.b2, self.b2_inkl = self._batas(fr, "Tinggi mulai dari", "", False, "tepat di nilai ini sudah Tinggi")
        fr.insertRow(0, "Satuan", self.satuan)
        fr.insertRow(0, "Arah nilai", self.arah)
        fk.addRow(self.rinci)
        self.kartu("Aturan kelas").addLayout(fk)

        f2 = ts.formulir()
        self.res = QComboBox()
        for r, t in ((11, "11 (sel ±45 m)"), (10, "10 (sel ±120 m)"), (9, "9 (sel ±310 m)")):
            self.res.addItem(t, r)
        f2.addRow("Sel terkecil di tepi kelas", self.res)
        baris = QHBoxLayout()
        baris.setSpacing(8)
        self.keluaran = QLineEdit()
        self.keluaran.textEdited.connect(lambda _: setattr(self, "keluaran_diubah", True))
        pilih = ts.tombol("Pilih…")
        pilih.clicked.connect(self.pilih_keluaran)
        baris.addWidget(self.keluaran)
        baris.addWidget(pilih)
        f2.addRow("Simpan ke", baris)
        self.tampil = QCheckBox("Tampilkan hasilnya di peta QGIS")
        self.tampil.setChecked(True)
        f2.addRow("", self.tampil)
        self.kartu("Hasil").addLayout(f2)

        self.batang = ts.batang()
        self.batang.setVisible(False)
        self.catatan = QTextEdit()
        self.catatan.setReadOnly(True)
        self.catatan.setMinimumHeight(120)
        self.catatan.setVisible(False)  # empty until the work starts
        self.isi.addWidget(self.batang)
        self.isi.addWidget(self.catatan)
        self.isi.addStretch()
        self.t_buat = ts.tombol("Buat paket", utama=True)
        self.t_buat.setMinimumWidth(110)  # its text changes to "Batalkan" and back
        self.t_buat.clicked.connect(self.mulai)
        self.t_tutup = ts.tombol("Tutup")
        self.t_tutup.clicked.connect(self.reject)
        self.kaki.addWidget(self.t_tutup)
        self.kaki.addWidget(self.t_buat)

        self.raster.currentIndexChanged.connect(self.raster_berubah)
        self.skema.currentIndexChanged.connect(self.skema_berubah)
        self.jenis.currentIndexChanged.connect(self.usul_keluaran)
        self.nama.textChanged.connect(self.usul_keluaran)
        self.raster_berubah()
        self.skema_berubah()
        self.hidup(self.info, self.teks_info)

    def _batas(self, form, label, nilai, inklusif, teks, saklar=None):
        w = QLineEdit(nilai)
        c = QCheckBox(teks)
        c.setChecked(inklusif)
        b = QHBoxLayout()
        b.setSpacing(12)
        b.addWidget(w, 1)
        b.addWidget(c)
        if saklar:
            b.addWidget(saklar)
            saklar.toggled.connect(w.setEnabled)
            saklar.toggled.connect(c.setEnabled)
        form.addRow(label, b)
        return w, c

    def skema_berubah(self):
        self.rinci.setVisible(self.skema.currentData() == "batas")
        self.isi.activate()
        self.pas()

    def raster_berubah(self):
        path = self.raster.currentData()
        self.t_buat.setEnabled(bool(path))
        if not path:
            return self.info.setText(self.teks_info())
        try:
            i = self.info_raster = ps.info_raster(path)
        except Exception as e:
            self.info_raster = str(e)
            self.t_buat.setEnabled(False)
            return self.info.setText(self.teks_info())
        self.band.setMaximum(max(1, i["band"]))
        self.res.setCurrentIndex(self.res.findData(ps.saran_res(i["pikselM"])))
        self.info.setText(self.teks_info())
        self.usul_keluaran()

    def teks_info(self):
        i = self.info_raster
        if i is None:
            return tr("Belum ada layer raster berupa file di proyek ini. Muat dulu rasternya ke QGIS.")
        if isinstance(i, str):
            return tr("Raster tidak terbaca: {e}", e=i)
        return tr("{w} × {h} piksel, ±{m} m, EPSG {epsg}, NoData {nodata}", w=bil(i["lebar"]), h=bil(i["tinggi"]), m=bil(i["pikselM"]), epsg=i["epsg"] or "?", nodata=i["nodata"]) \
            + ("" if i["pikselM"] <= 310 else tr(". Piksel lebih besar dari sel grid: batas di peta tidak lebih teliti dari rasternya."))

    def usul_keluaran(self):
        path = self.raster.currentData()
        if path and not self.keluaran_diubah:
            self.keluaran.setText(os.path.join(os.path.dirname(path), nama_berkas(self.jenis.currentData() or "bahaya", self.nama.text())))

    def pilih_keluaran(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Simpan paket"), self.keluaran.text(), tr("Paket SIK H3 (*{x})", x=ps.EKSTENSI))
        if path:
            self.keluaran.setText(path if path.endswith(ps.EKSTENSI) else path + ps.EKSTENSI)
            self.keluaran_diubah = True

    def aturan(self):
        s = self.skema.currentData()
        if s == "indeks":
            return ps.aturan_indeks()
        if s == "kelas":
            return ps.aturan_kelas123()
        if not self.b1.text().strip() or not self.b2.text().strip():
            raise ValueError(tr("Isi batas Sedang dan Tinggi."))
        return ps.aturan_batas(angka(self.b1.text()), angka(self.b2.text()), arah=self.arah.currentData(),
                               tidak_terpapar=angka(self.tt.text()) if self.tt_aktif.isChecked() else None,
                               tt_inklusif=self.tt_inkl.isChecked(), inklusif1=self.b1_inkl.isChecked(), inklusif2=self.b2_inkl.isChecked())

    def isian(self):
        """Everything the package needs, or ValueError with what is missing."""
        if not self.jenis.currentData():
            raise ValueError(tr("Pilih jenis bahaya."))
        if not self.nama.text().strip():
            raise ValueError(tr("Isi nama model."))
        if not self.keluaran.text().strip():
            raise ValueError(tr("Pilih tempat menyimpan paket."))
        a = self.aturan()
        galat = ps.periksa_aturan(a)
        if galat:
            raise ValueError(" ".join(galat))
        return dict(path_raster=self.raster.currentData(), keluaran=self.keluaran.text().strip(), jenis=self.jenis.currentData(),
                    nama=self.nama.text(), aturan=a, sumber=self.sumber.text(), tanggal=self.tanggal.text(),
                    satuan=self.satuan.text() if self.skema.currentData() == "batas" else "", keterangan=self.keterangan.text(),
                    res_halus=self.res.currentData(), band=self.band.value())

    def mulai(self):
        if self.pekerja:  # the same button cancels while it works
            self.pekerja.berhenti = True
            self.t_buat.setEnabled(False)
            return
        try:
            isian = self.isian()
        except ValueError as e:
            QMessageBox.warning(self, tr("Belum lengkap"), str(e))
            return
        if os.path.exists(isian["keluaran"]) and not ts.tanya(self, tr("Timpa berkas?"), tr("{nama} sudah ada. Timpa?", nama=os.path.basename(isian["keluaran"]))):
            return
        self.catatan.clear()
        self.batang.setValue(0)
        self.batang.setVisible(True)
        self.catatan.setVisible(True)
        self.isi.activate()
        self.pas()
        QTimer.singleShot(0, lambda: self.gulung.ensureWidgetVisible(self.catatan))  # after the layout knows its new height
        self.t_buat.setText(tr("Batalkan"))
        self.t_tutup.setEnabled(False)
        self.pekerja = PekerjaPaket(isian, self)
        self.pekerja.pesan.connect(self.catatan.append)
        self.pekerja.maju.connect(self.batang.setValue)
        self.pekerja.jadi.connect(self.selesai)
        self.pekerja.gagal.connect(self.berhenti)
        self.pekerja.start()

    def _lepas(self):
        self.pekerja.wait()
        self.pekerja = None
        self.t_buat.setText(tr("Buat paket"))
        self.t_buat.setEnabled(True)
        self.t_tutup.setEnabled(True)

    def berhenti(self, galat):
        self._lepas()
        self.batang.setVisible(False)
        self.catatan.append(tr("Gagal: {e}", e=galat) if galat else tr("Dibatalkan; tidak ada berkas yang dibuat."))

    def selesai(self, ket):
        path = self.pekerja.isian["keluaran"]
        self._lepas()
        self.catatan.append(tr("Selesai: {path}", path=path))
        self.catatan.append(tr("Berikutnya: dashboard › Kelola Data › Model Data Bahaya › Atur › Impor paket H3."))
        if self.tampil.isChecked():
            lay = layer_paket(path, tr("{nama} (paket H3)", nama=ket["nama"]))
            if lay:
                QgsProject.instance().addMapLayer(lay)
                self.catatan.append(tr("Celah kecil antara sel besar dan sel kecil hanya ada di gambar ini; dashboard tidak menampilkannya."))
            else:
                self.catatan.append(tr("Hasil tidak digambar di QGIS karena lebih dari {n} sel; paketnya tetap lengkap.", n=bil(MAKS_GAMBAR)))

    def reject(self):
        if not self.pekerja:  # closing the window would destroy a running thread
            super().reject()
