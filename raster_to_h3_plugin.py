"""
Raster to H3 Converter Plugin v1.8

Deskripsi:
Plugin QGIS untuk mengonversi data raster menjadi grid heksagonal Uber H3.
Mendukung output GeoJSON/CSV, optimized chunked-vectorized engine,
multi-level hierarchy builder dengan auto-styling, dan export ke PostgreSQL.

Terakhir diperbarui: 2026-12-22
Dibuat oleh: Dewa Putu Adikarma Mandala
AI-assisted by: ChatGPT (GPT-4o) & Claude (Anthropic)
"""
from qgis.PyQt.QtWidgets import (
    QAction, QFileDialog, QMessageBox,
    QCheckBox, QHBoxLayout, QComboBox, QLineEdit, QMenu, QTextEdit, QTextBrowser, QWidget,
    QApplication, QSlider, QToolButton
)
from qgis.PyQt.QtCore import Qt
from qgis.core import QgsVectorLayer, QgsProject, QgsRasterLayer
import os
import platform
import csv
import datetime
import numpy as np

from . import bahasa
from . import tampilan_sik as ts
from .bahasa import bil, tr

try:
    import rasterio
    from rasterio.warp import transform as warp_transform
    import geopandas as gpd
    from shapely.geometry import shape
    from . import h3_compat as h3
    from . import paket_sik as ps
    from .h3_hierarchy_builder import load_h3_file, build_hierarchy
except ImportError:
    # Missing libraries must not keep the plugin from loading: run() is what offers to install them
    rasterio = warp_transform = gpd = shape = h3 = ps = load_h3_file = build_hierarchy = None

MENU = "Raster to H3"


def lama(detik):
    return tr("{n} detik", n=bil(detik, 1)) if detik < 60 else tr("{n} menit", n=bil(detik / 60, 1))


class RasterToH3Plugin:
    def __init__(self, iface):
        self.iface = iface
        self.aksi = []
        self.tombol_sik = None
        self.cancel_requested = False

    def initGui(self):
        """The same four actions in the Plugins menu and behind one SIK button in the toolbar."""
        ts.muat_bahasa()
        jendela = self.iface.mainWindow()
        for ikon, teks, fungsi in (("konversi", "Ubah Raster ke H3", self.run), ("paket", "Paket Bahaya SIK (H3)…", self.run_paket),
                                   ("hasil", "Buka Hasil SIK…", self.run_hasil), ("tentang", "Tentang Raster to H3", self.show_about_dialog)):
            a = QAction(ts.ikon(ikon), tr(teks), jendela)
            a.triggered.connect(lambda _=False, f=fungsi: f())
            self.iface.addPluginToMenu(MENU, a)
            self.aksi.append(a)
        for m in self.iface.pluginMenu().actions():
            if m.menu() and m.text().replace("&", "") == MENU:
                m.setIcon(ts.ikon())
        tombol = QToolButton()
        tombol.setIcon(ts.ikon())
        tombol.setToolTip("SIK · Raster to H3")
        tombol.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(tombol)
        menu.addActions(self.aksi)
        tombol.setMenu(menu)
        self.tombol_sik = self.iface.addToolBarWidget(tombol)
        ts.PENDENGAR.append(self._ganti_nama_menu)

    def _ganti_nama_menu(self):
        for a in self.aksi:
            a.setText(bahasa.alih(a.text()))

    def unload(self):
        if self._ganti_nama_menu in ts.PENDENGAR:
            ts.PENDENGAR.remove(self._ganti_nama_menu)
        for a in self.aksi:
            self.iface.removePluginMenu(MENU, a)
        self.aksi = []
        if self.tombol_sik:
            self.iface.removeToolBarIcon(self.tombol_sik)
            self.tombol_sik = None

    def run_paket(self):
        """Window that writes one hazard raster as a compact H3 package for the SIK dashboard."""
        try:
            from .paket_dialog import PaketDialog
        except ImportError as e:
            self._library_kurang(e)
            return
        PaketDialog(self.iface.mainWindow()).exec_()

    def run_hasil(self):
        """Opens a result file downloaded from the SIK dashboard as coloured layers."""
        try:
            from .hasil_layer import jalankan
        except ImportError as e:
            self._library_kurang(e)
            return
        jalankan(self.iface)

    def _library_kurang(self, e):
        QMessageBox.warning(self.iface.mainWindow(), tr("Library belum lengkap"),
                            tr("{e}\n\nJalankan dulu menu \"Ubah Raster ke H3\": plugin akan menawarkan pemasangan library yang kurang.", e=e))

    def show_about_dialog(self):
        d = ts.Jendela("Raster to H3 Converter", "", self.iface.mainWindow(), 540)
        d.hidup(d.subjudul, lambda: tr("Versi {v}", v=bahasa.versi())).show()
        d.kartu("Yang bisa dilakukan").addWidget(ts.label(
            "Mengonversi data raster menjadi grid heksagonal Uber H3, lengkap dengan hierarki multi-level dan ekspor GeoJSON, CSV, atau PostgreSQL.<br><br>"
            "Untuk dashboard <b>Sistem Informasi Kebencanaan (SIK)</b>: membuat paket bahaya H3 dari raster, dan membuka hasil analisis dashboard di QGIS.", bungkus=True))
        d.kartu("Pembuat").addWidget(ts.label("Dewa Putu Adikarma Mandala<br>Dibantu AI: ChatGPT (GPT-4o) &amp; Claude (Anthropic)", "redup", True))
        d.isi.addStretch()
        tutup = ts.tombol("Tutup", utama=True)
        tutup.clicked.connect(d.accept)
        d.kaki.addWidget(tutup)
        d.exec_()

    def run(self):
        # Reset important state variables at the start of each run
        self.cancel_requested = False
        self.cancel_button = None
        self._input_folder = None
        self._base_name = None
        self._output_folder = None
        ts.muat_bahasa()
        # --- Automatic dependency check and install ---
        import subprocess, sys, importlib.util

        required_packages = {
            "h3": "h3",
            "geopandas": "geopandas",
            "rasterio": "rasterio",
            "shapely": "shapely",
            "pyproj": "pyproj",
            "pandas": "pandas",
            "requests": "requests",
            "psycopg2": "psycopg2"
        }

        missing = []
        for pkg, module in required_packages.items():
            if importlib.util.find_spec(module) is None:
                missing.append(pkg)

        if missing:
            try:
                import pip
            except ImportError:
                os_name = platform.system()
                QMessageBox.critical(
                    None,
                    tr("pip tidak ditemukan"),
                    tr("'pip' tidak tersedia di QGIS ini.\n\nSistem operasi: {os}\nPasang sendiri paket berikut:\n\n{paket}", os=os_name, paket=", ".join(missing))
                )
                return

            if ts.tanya(None, tr("Library belum lengkap"), tr("Paket berikut dibutuhkan tetapi belum ada:\n\n{paket}\n\nPasang sekarang?", paket=", ".join(missing))):
                try:
                    for pkg in missing:
                        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
                    QMessageBox.information(None, tr("Pemasangan selesai"), tr("Terpasang: {paket}.\nMulai ulang QGIS.", paket=", ".join(missing)))
                except Exception as e:
                    QMessageBox.critical(None, tr("Pemasangan gagal"), tr("Paket gagal dipasang: {e}", e=e))
                return
            else:
                QMessageBox.critical(None, tr("Library belum lengkap"), tr("Plugin tidak bisa berjalan tanpa paket yang dibutuhkan."))
                return

        # === 1. Identifikasi Layer dan Input Awal ===
        layers = [layer for layer in QgsProject.instance().mapLayers().values() if isinstance(layer, QgsRasterLayer)]
        if not layers:
            QMessageBox.warning(None, tr("Belum ada raster"), tr("Belum ada layer raster di proyek ini. Muat dulu rasternya ke QGIS."))
            return
        dialog = ts.Jendela("Ubah Raster ke H3", "Dari raster menjadi grid heksagon H3", self.iface.mainWindow(), 980)

        # --- Right panel: help/description, beside the scrolling form ---
        help_panel = QTextBrowser()
        help_panel.setOpenExternalLinks(True)
        help_panel.setFixedWidth(290)
        help_panel.setProperty("peran", "bantuan")
        ukuran = (("~1,107 km", "~4,357,449 km²"), ("~418 km", "~609,788 km²"), ("~158 km", "~86,745 km²"), ("~59 km", "~12,392 km²"),
                  ("~22 km", "~1,770 km²"), ("~8.3 km", "~252 km²"), ("~3.1 km", "~36 km²"), ("~1.2 km", "~5.2 km²"),
                  ("~460 m", "~0.74 km²"), ("~174 m", "~0.1 km²"), ("~66 m", "~0.015 km²"), ("~25 m", "~0.002 km²"),
                  ("~9.4 m", "~307 m²"), ("~3.6 m", "~44 m²"), ("~1.3 m", "~6.3 m²"), ("~0.5 m", "~0.9 m²"))
        def isi_bantuan(t):
            angka = bahasa.tukar if bahasa.kini == "id" else str
            resolusi = "".join(
                f'<tr style="background:{t["lunak_sorot"] if 8 <= r <= 10 else t["kartu"]};"><td align="center">{r}</td><td>{angka(sisi)}</td><td>{angka(luas)}</td></tr>'
                for r, (sisi, luas) in enumerate(ukuran))
            help_panel.setHtml(bahasa.BANTUAN[bahasa.kini].format(resolusi=resolusi, versi=bahasa.versi(), **t))
        dialog.saat_ubah(isi_bantuan)

        bantuan = QWidget()
        kolom = QHBoxLayout(bantuan)
        kolom.setContentsMargins(0, 16, 16, 16)
        dialog.kartu("Cara pakai", kolom).addWidget(help_panel)
        dialog.badan.addWidget(bantuan)

        # Raster layer selector (single select with QComboBox)
        masukan = ts.formulir()
        raster_combo = ts.asli(QComboBox())
        raster_names = [layer.name() for layer in layers]
        raster_combo.addItems(raster_names)
        masukan.addRow("Layer raster", raster_combo)

        # H3 resolution input (slider)
        res_layout = QHBoxLayout()
        res_layout.setSpacing(12)
        res_slider = QSlider(Qt.Horizontal)
        res_slider.setMinimum(0)
        res_slider.setMaximum(15)
        res_slider.setValue(9)
        res_slider.setTickPosition(QSlider.NoTicks)
        res_value = ts.asli(ts.label("9", "angka"))
        res_value.setFixedWidth(24)
        info = {}  # what is known of the chosen raster; "galat" when it cannot be read
        kepala_log = [""]  # the summary on top of the log, as shown now; the process log comes below it

        def ringkasan():
            """What the raster holds, and what the chosen level means for it."""
            if "galat" in info:
                return tr("Metadata raster tidak terbaca: {e}", e=info["galat"])
            r = res_slider.value()
            persen = 100 * info["sah"] / max(1, info["piksel"])
            detik = max(info["sah"] / 100_000 * 1.3 ** (r - info["cocok"]), 0.5)  # about 1 second per 100,000 valid pixels at the best level; finer levels have more cells
            luas = h3.int_luas(h3.int_titik(info["lat"], info["lng"], r), unit="m^2")
            m, kb = info["pikselM"], info["byte"] / 1024
            return "\n".join((
                tr("Ringkasan raster"),
                tr("Ukuran piksel: ±{m} m ({luas} m²)", m=bil(m, 0 if m >= 10 else 2), luas=bil(info["luasPiksel"], 0 if m >= 10 else 2)),
                tr("Ukuran raster: {kolom} kolom × {baris} baris, {n} piksel", kolom=bil(info["lebar"]), baris=bil(info["tinggi"]), n=bil(info["piksel"])),
                tr("Piksel berisi data: {n} ({p}%)", n=bil(info["sah"]), p=bil(persen, 1)),
                tr("Piksel NoData: {n} ({p}%), dilewati", n=bil(info["piksel"] - info["sah"]), p=bil(100 - persen, 1)),
                tr("Ukuran berkas: {u}", u=f"{bil(kb, 1)} KB" if kb < 1024 else f"{bil(kb / 1024, 1)} MB"),
                "",
                tr("Saran level H3: minimal {a}, maksimal {b}, paling cocok {c}", a=info["minimal"], b=15, c=info["cocok"]),
                tr("Perkiraan waktu level {r}: {t}", r=r, t=lama(detik)),
                tr("Luas satu sel level {r} di lokasi raster: ±{luas}", r=r,
                   luas=f"{bil(luas / 1e6, 0 if luas >= 1e8 else 2)} km²" if luas >= 1e5 else f"{bil(luas, 0 if luas >= 10 else 1)} m²"),
            ))

        def tampilkan_ringkasan():
            if info:
                kepala_log[0] = ts.ganti_awal(summary_text, kepala_log[0], ringkasan())
        def on_slider_change(val):
            res_value.setText(str(val))
            tampilkan_ringkasan()
            # Update output path based on slider value
            ext = ".geojson" if geom_checkbox.isChecked() else ".csv"
            default_output_path = os.path.join(self._output_folder, f"h3_raster_output_{self._base_name}_{val}{ext}")
            output_input.setText(default_output_path)
        res_slider.valueChanged.connect(on_slider_change)
        res_layout.addWidget(res_slider)
        res_layout.addWidget(res_value)
        masukan.addRow("Resolusi H3", res_layout)

        # Geom checkbox
        geom_checkbox = QCheckBox("Sertakan geometri")
        geom_checkbox.setChecked(True)
        masukan.addRow("", geom_checkbox)
        dialog.kartu("Raster dan resolusi").addLayout(masukan)

        summary_text = QTextEdit()
        summary_text.setReadOnly(True)
        summary_text.setMinimumHeight(230)
        progress_bar = ts.batang()

        # === 2. Pengaturan Parameter dan Komponen Dialog ===
        output_layout = QHBoxLayout()
        output_layout.setSpacing(8)
        output_input = QLineEdit()
        output_button = ts.tombol("Telusuri…")
        output_layout.addWidget(output_input)
        output_layout.addWidget(output_button)
        keluaran = ts.formulir()
        keluaran.addRow("Berkas hasil", output_layout)

        show_layer_checkbox = QCheckBox("Tampilkan hasil di peta setelah selesai")
        show_layer_checkbox.setChecked(True)
        keluaran.addRow("", show_layer_checkbox)

        # === PostgreSQL Export Option ===
        pg_checkbox = QCheckBox("Simpan juga ke PostgreSQL")
        pg_checkbox.setChecked(False)
        keluaran.addRow("", pg_checkbox)
        kartu_keluaran = dialog.kartu("Hasil")
        kartu_keluaran.addLayout(keluaran)

        pg_group = QWidget()
        pg_form = ts.formulir(pg_group)
        pg_form.setContentsMargins(0, 0, 0, 0)
        pg_host = QLineEdit("localhost")
        pg_port = QLineEdit("5432")
        pg_dbname = QLineEdit("h3_webgis")
        pg_schema = QLineEdit("public")
        pg_table = QLineEdit("h3_raster")
        pg_user = QLineEdit("postgres")
        pg_password = QLineEdit()
        pg_password.setEchoMode(QLineEdit.Password)
        pg_form.addRow("Host", pg_host)
        pg_form.addRow("Port", pg_port)
        pg_form.addRow("Database", pg_dbname)
        pg_form.addRow("Schema", pg_schema)
        pg_form.addRow("Tabel", pg_table)
        pg_form.addRow("Nama pengguna", pg_user)
        pg_form.addRow("Kata sandi", pg_password)
        pg_test_btn = ts.tombol("Uji koneksi")
        pg_form.addRow("", pg_test_btn)
        pg_group.setVisible(False)
        kartu_keluaran.addWidget(pg_group)

        kartu_log = dialog.kartu("Metadata dan catatan proses")
        kartu_log.addWidget(progress_bar)
        kartu_log.addWidget(summary_text)

        def toggle_pg_form(state):
            pg_group.setVisible(state == Qt.Checked)

        pg_checkbox.stateChanged.connect(toggle_pg_form)

        def get_pg_params():
            return {
                "host": pg_host.text(),
                "port": pg_port.text(),
                "dbname": pg_dbname.text(),
                "schema": pg_schema.text(),
                "table": pg_table.text(),
                "user": pg_user.text(),
                "password": pg_password.text()
            }

        def test_pg_connection():
            params = get_pg_params()
            try:
                import psycopg2
                conn = psycopg2.connect(
                    host=params["host"],
                    port=params["port"],
                    dbname=params["dbname"],
                    user=params["user"],
                    password=params["password"]
                )
                conn.close()
                summary_text.append(tr("Koneksi PostgreSQL berhasil."))
            except Exception as e:
                summary_text.append(tr("Koneksi PostgreSQL gagal: {e}", e=e))

        pg_test_btn.clicked.connect(test_pg_connection)

        # === 3. Fungsi Pembantu Dialog ===
        def update_metadata(index):
            selected_layer = layers[index]
            tif_path = selected_layer.source()
            info.clear()
            try:
                info.update(ps.info_raster(tif_path), byte=os.path.getsize(tif_path))
                info["piksel"] = info["lebar"] * info["tinggi"]
                # H3 level estimation: in metres on the ground, also for a raster whose own unit is degrees
                h3_edge_meters = [
                    1107000, 418000, 158000, 59000, 22000, 8300, 3100, 1150,
                    430, 160, 60, 23, 8.5, 3.2, 1.2, 0.45
                ]
                info["cocok"], info["minimal"] = (next((i for i, edge in enumerate(h3_edge_meters) if m >= edge), 15) for m in (info["pikselM"], info["pikselM"] * 10))
                # Quick NoData scan to count valid pixels (fast with NumPy)
                try:
                    with rasterio.open(tif_path) as src:
                        raster_data, nodata_val = src.read(1), src.nodata
                    sah = np.ones(raster_data.shape, dtype=bool) if nodata_val is None else raster_data != nodata_val
                    if np.issubdtype(raster_data.dtype, np.floating):
                        sah &= ~np.isnan(raster_data)
                    info["sah"] = int(np.count_nonzero(sah))
                except Exception:
                    info["sah"] = info["piksel"]  # fallback: assume all valid
            except Exception as e:
                info["galat"] = str(e)
            summary_text.clear()
            kepala_log[0] = ""
            # After reading tif_path, set up output folder, base_name, etc.
            self._input_folder = os.path.dirname(tif_path)
            # Check if folder is writable, otherwise fallback to ~/H3_Outputs
            if not os.access(self._input_folder, os.W_OK):
                self._input_folder = os.path.expanduser("~/H3_Outputs")
            self._base_name = os.path.splitext(os.path.basename(tif_path))[0]
            self._output_folder = os.path.join(self._input_folder, "H3 Output")
            os.makedirs(self._output_folder, exist_ok=True)
            ext = ".geojson" if geom_checkbox.isChecked() else ".csv"
            default_output_path = os.path.join(self._output_folder, f"h3_raster_output_{self._base_name}_{res_slider.value()}{ext}")
            output_input.setText(default_output_path)
            tampilkan_ringkasan()

        # Connect raster_combo index change to update_metadata
        raster_combo.currentIndexChanged.connect(update_metadata)
        # Initial metadata update
        update_metadata(0)
        dialog.saat_ubah(lambda _: tampilkan_ringkasan())

        def select_output_file():
            filetype = tr("Berkas GeoJSON (*.geojson)") if geom_checkbox.isChecked() else tr("Berkas CSV (*.csv)")
            path, _ = QFileDialog.getSaveFileName(None, tr("Simpan hasil"), "", filetype)
            if path:
                output_input.setText(path)
        output_button.clicked.connect(select_output_file)

        def update_output_extension():
            val = res_slider.value()
            ext = ".geojson" if geom_checkbox.isChecked() else ".csv"
            new_output_path = os.path.join(self._output_folder, f"h3_raster_output_{self._base_name}_{val}{ext}")
            output_input.setText(new_output_path)
        geom_checkbox.stateChanged.connect(update_output_extension)

        # === 4. Tombol dan Logika Proses ===
        cancel_button = ts.tombol("Tutup")
        cancel_button.clicked.connect(dialog.reject)
        self.cancel_button = ts.tombol("Batalkan proses")
        self.cancel_button.clicked.connect(lambda: setattr(self, 'cancel_requested', True))
        self.cancel_button.setVisible(False)  # only while a conversion runs
        process_button = ts.tombol("Proses", utama=True)
        process_button.clicked.connect(lambda: start_processing())
        for b in (cancel_button, self.cancel_button, process_button):
            dialog.kaki.addWidget(b)

        # === 5. Fungsi Konversi dan Proses Utama ===
        def start_processing():
            self.cancel_requested = False
            # Hide the regular Cancel button, show Cancel Process button
            cancel_button.setVisible(False)
            self.cancel_button.setVisible(True)
            process_button.setEnabled(False)
            dialog.gulung.ensureWidgetVisible(summary_text)
            log_path = os.path.join(os.path.expanduser("~"), "h3_conversion.log")
            def log_message(msg):
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                full_msg = f"[{timestamp}] {msg}"
                summary_text.append(msg)
                QApplication.processEvents()
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(full_msg + "\n")

            # Do not clear summary_text; just append log process below existing content
            import time as _time
            total_start_time = _time.time()
            summary_text.append("")
            log_message(tr("Konversi raster ke H3 dimulai, mohon tunggu…"))

            selected_layer = layers[raster_combo.currentIndex()]
            resolution = res_slider.value()
            include_geom = geom_checkbox.isChecked()
            show_layer = show_layer_checkbox.isChecked()
            output_folder_local = getattr(self, '_output_folder', os.path.expanduser("~"))

            try:
                progress_bar.setValue(0)
                tif_path = selected_layer.source()
                base_name_local = os.path.splitext(os.path.basename(tif_path))[0]
                output_path = os.path.join(output_folder_local, f"h3_raster_output_{base_name_local}_{resolution}{'.geojson' if include_geom else '.csv'}")

                log_message(tr("Layer: {nama}", nama=selected_layer.name()))
                gdf = self.raster_to_h3(
                    tif_path, resolution, include_geom, summary_text, progress_bar
                )
                # Check for cancel
                if hasattr(self, "cancel_requested") and self.cancel_requested:
                    log_message(tr("Dibatalkan."))
                    self.cancel_button.setVisible(False)
                    cancel_button.setVisible(True)
                    process_button.setEnabled(True)
                    return
                log_message(tr("Menulis berkas hasil ({n} sel)…", n=bil(len(gdf))))
                QApplication.processEvents()

                import time as _time
                save_start = _time.time()

                if include_geom:
                    log_message(tr("   Format: GeoJSON (dengan geometri)"))
                    QApplication.processEvents()
                    gdf.to_file(output_path, driver='GeoJSON')
                else:
                    log_message(tr("   Format: CSV (titik pusat sel)"))
                    QApplication.processEvents()
                    # Vectorized CSV export (jauh lebih cepat dari iterrows)
                    h3_indices_list = gdf['h3_index'].tolist()
                    coords = [h3.h3_to_geo(idx) for idx in h3_indices_list]
                    lats = [c[0] for c in coords]
                    lons = [c[1] for c in coords]
                    import pandas as pd
                    csv_df = pd.DataFrame({
                        'h3_index': h3_indices_list,
                        'value': gdf['value'].tolist(),
                        'longitude': lons,
                        'latitude': lats
                    })
                    csv_df.to_csv(output_path, index=False)

                save_elapsed = _time.time() - save_start
                file_size = os.path.getsize(output_path)
                file_size_str = f"{bil(file_size / 1024, 1)} KB" if file_size < 1024 * 1024 else f"{bil(file_size / 1024 / 1024, 1)} MB"
                log_message(tr("Berkas hasil tersimpan: {u} ({t} detik)", u=file_size_str, t=bil(save_elapsed, 1)))
                log_message(tr("   Lokasi: {path}", path=output_path))

                # --- PostgreSQL Export ---
                if pg_checkbox.isChecked():
                    log_message(tr("Menyimpan ke PostgreSQL…"))
                    try:
                        pg_params = get_pg_params()
                        pg_rows = self.export_to_postgresql(
                            gdf, pg_params, resolution, selected_layer.name(), log_message
                        )
                        log_message(tr("Tersimpan di PostgreSQL: {n} baris.", n=bil(pg_rows)))
                    except Exception as pg_err:
                        log_message(tr("Gagal menyimpan ke PostgreSQL: {e}", e=pg_err))

                if show_layer:
                    vlayer = QgsVectorLayer(output_path, tr("Raster H3 ({nama})", nama=selected_layer.name()), "ogr")
                    QgsProject.instance().addMapLayer(vlayer)
                    log_message(tr("Layer H3 ditambahkan ke peta."))

                total_elapsed = _time.time() - total_start_time
                log_message(tr("\nRingkasan konversi"))
                log_message(tr("Berkas raster: {path}", path=tif_path))
                log_message(tr("Resolusi H3: {r}", r=resolution))
                log_message(tr("Jumlah sel H3: {n}", n=bil(len(gdf))))
                log_message(tr("Waktu seluruhnya: {t}", t=lama(total_elapsed)))
                # Show additional notification dialog with total hexagons and ask about hierarchy
                if ts.tanya(dialog, tr("Konversi selesai"), tr("Raster \"{nama}\" sudah dikonversi menjadi {n} sel H3.\n\nBuka Hierarki H3 untuk melanjutkan?",
                                                               nama=selected_layer.name(), n=bil(len(gdf)))):
                    try:
                        from .h3_hierarchy_builder import HierarchyDialog
                        dlg = HierarchyDialog(dialog)
                        dlg.exec_()
                    except Exception as e:
                        QMessageBox.warning(dialog, tr("Galat"), tr("Hierarki H3 gagal dibuka: {e}", e=e))

                self.cancel_button.setVisible(False)
                cancel_button.setVisible(True)
                process_button.setVisible(False)  # done: only Close is left, as before
            except Exception as e:
                self.cancel_button.setVisible(False)
                cancel_button.setVisible(True)
                process_button.setEnabled(True)
                QMessageBox.critical(dialog, tr("Galat"), str(e))

        try:
            dialog.exec_()
        except Exception as e:
            import traceback
            error_msg = traceback.format_exc()
            QMessageBox.critical(None, tr("Galat plugin"), tr("Terjadi galat yang tidak terduga:\n\n{e}", e=error_msg))

    def raster_to_h3(self, tif_path, resolution, include_geom=True, summary_text=None, progress_bar=None):
        """
        Convert raster pixels to H3 hexagonal grid.
        Uses optimized chunked-vectorized approach with fallback to legacy per-pixel method.
        """
        import os
        import datetime
        import pandas as pd

        log_path = os.path.join(os.path.expanduser("~"), "h3_conversion.log")

        def log(msg):
            if summary_text:
                summary_text.append(msg)
                QApplication.processEvents()
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {msg}\n")

        try:
            gdf = self._raster_to_h3_optimized(
                tif_path, resolution, include_geom, log, progress_bar
            )
            return gdf
        except Exception as e:
            log(tr("Cara cepat gagal: {e}", e=e))
            log(tr("Beralih ke cara lama, piksel demi piksel…"))
            return self._raster_to_h3_legacy(
                tif_path, resolution, include_geom, summary_text, progress_bar
            )

    def _raster_to_h3_optimized(self, tif_path, resolution, include_geom, log_fn, progress_bar):
        """
        Optimized raster-to-H3 conversion using chunked vectorization.
        - NumPy batch NoData filtering
        - Batch coordinate generation
        - Chunked CRS transform (500K pixels per chunk)
        - Pandas groupby aggregation
        """
        import pandas as pd
        import time as _time
        CHUNK_SIZE = 500_000

        with rasterio.open(tif_path) as src:
            raster = src.read(1)
            src_transform = src.transform
            nodata = src.nodata
            src_crs = src.crs

            # === Tahap 1: Safe NoData Filter ===
            t1 = _time.time()
            log_fn(tr("[1/5] Memilih piksel berisi data…"))
            if progress_bar:
                progress_bar.setValue(5)

            # Build valid mask safely based on dtype
            if np.issubdtype(raster.dtype, np.floating):
                # Float raster: check both nodata and NaN
                if nodata is not None:
                    valid_mask = (raster != nodata) & ~np.isnan(raster)
                else:
                    valid_mask = ~np.isnan(raster)
            else:
                # Integer raster: no NaN possible
                if nodata is not None:
                    valid_mask = raster != int(nodata)
                else:
                    valid_mask = np.ones(raster.shape, dtype=bool)

            rows_idx, cols_idx = np.where(valid_mask)
            values = raster[rows_idx, cols_idx].astype(np.float64)
            total_valid = len(values)

            log_fn(tr("   Seluruh piksel: {n}", n=bil(raster.size)))
            log_fn(tr("   Berisi data: {n}", n=bil(total_valid)))
            log_fn(tr("   Dilewati (NoData/NaN): {n}", n=bil(raster.size - total_valid)))

            if total_valid == 0:
                log_fn(tr("Tidak ada piksel berisi data."))
                return gpd.GeoDataFrame(columns=["h3_index", "value"], crs="EPSG:4326")

            log_fn(tr("   Selesai dalam {t} detik", t=bil(_time.time() - t1, 1)))

            # === Tahap 2: Batch Coordinate Generation ===
            t2 = _time.time()
            log_fn(tr("[2/5] Menghitung koordinat piksel…"))
            if progress_bar:
                progress_bar.setValue(15)

            xs, ys = rasterio.transform.xy(src_transform, rows_idx, cols_idx, offset='center')
            xs = np.array(xs, dtype=np.float64)
            ys = np.array(ys, dtype=np.float64)

            log_fn(tr("   Selesai dalam {t} detik", t=bil(_time.time() - t2, 1)))

            # === Tahap 3: Chunked CRS Transform ===
            t3 = _time.time()
            need_transform = str(src_crs) != 'EPSG:4326'
            n_chunks = max(1, (total_valid + CHUNK_SIZE - 1) // CHUNK_SIZE)
            log_fn(tr("[3/5] Mengubah koordinat ke EPSG:4326 ({n} bagian)…", n=n_chunks) if need_transform else tr("[3/5] Koordinat sudah EPSG:4326, tidak perlu diubah."))

            all_lons = np.empty(total_valid, dtype=np.float64)
            all_lats = np.empty(total_valid, dtype=np.float64)

            for i in range(n_chunks):
                # Cancel check per chunk
                if hasattr(self, 'cancel_requested') and self.cancel_requested:
                    return gpd.GeoDataFrame(columns=["h3_index", "value"], crs="EPSG:4326")

                start = i * CHUNK_SIZE
                end = min((i + 1) * CHUNK_SIZE, total_valid)

                if need_transform:
                    chunk_lons, chunk_lats = warp_transform(
                        src_crs, 'EPSG:4326',
                        xs[start:end].tolist(),
                        ys[start:end].tolist()
                    )
                    all_lons[start:end] = chunk_lons
                    all_lats[start:end] = chunk_lats
                else:
                    all_lons[start:end] = xs[start:end]
                    all_lats[start:end] = ys[start:end]

                if progress_bar:
                    progress = 15 + int((i + 1) / n_chunks * 35)
                    progress_bar.setValue(progress)

                if n_chunks > 1:
                    log_fn(tr("   Bagian {i}/{n}: {p} piksel", i=i + 1, n=n_chunks, p=bil(end - start)))
                    QApplication.processEvents()

            log_fn(tr("   Selesai dalam {t} detik", t=bil(_time.time() - t3, 1)))

            # === Tahap 4: H3 Convert + Aggregasi ===
            t4 = _time.time()
            log_fn(tr("[4/5] Memasukkan {n} piksel ke sel H3 (resolusi {r})…", n=bil(total_valid), r=resolution))
            if progress_bar:
                progress_bar.setValue(55)

            # H3 conversion in chunks with progress + cancel support
            h3_indices = []
            h3_chunk_size = CHUNK_SIZE
            n_h3_chunks = max(1, (total_valid + h3_chunk_size - 1) // h3_chunk_size)

            for i in range(n_h3_chunks):
                # Cancel check
                if hasattr(self, 'cancel_requested') and self.cancel_requested:
                    return gpd.GeoDataFrame(columns=["h3_index", "value"], crs="EPSG:4326")

                start = i * h3_chunk_size
                end = min((i + 1) * h3_chunk_size, total_valid)

                chunk_h3 = [
                    h3.geo_to_h3(float(all_lats[j]), float(all_lons[j]), resolution)
                    for j in range(start, end)
                ]
                h3_indices.extend(chunk_h3)

                if progress_bar:
                    progress = 55 + int((i + 1) / n_h3_chunks * 30)
                    progress_bar.setValue(progress)

                if n_h3_chunks > 1:
                    log_fn(tr("   Bagian {i}/{n}: {p} piksel", i=i + 1, n=n_h3_chunks, p=bil(end - start)))
                    QApplication.processEvents()

            # Aggregate using pandas groupby (much faster than manual dict)
            log_fn(tr("Merata-ratakan nilai per sel H3…"))
            df = pd.DataFrame({
                'h3_index': h3_indices,
                'value': values
            })

            # Filter out invalid H3 indices (empty string or None)
            df = df[df['h3_index'].astype(str).str.len() > 0]

            result = df.groupby('h3_index', as_index=False)['value'].mean()
            unique_cells = len(result)
            log_fn(tr("   Sel H3: {n}", n=bil(unique_cells)))
            log_fn(tr("   Pemampatan: {p} piksel menjadi {n} sel ({x}:1)", p=bil(total_valid), n=bil(unique_cells), x=bil(total_valid / max(1, unique_cells), 1)))
            log_fn(tr("   Selesai dalam {t} detik", t=bil(_time.time() - t4, 1)))

            # === Tahap 5: Build GeoDataFrame ===
            t5 = _time.time()
            if include_geom:
                total_geom = len(result)
                log_fn(tr("[5/5] Membuat {n} geometri heksagon…", n=bil(total_geom)))
                if progress_bar:
                    progress_bar.setValue(88)
                QApplication.processEvents()

                geometries = []
                log_interval = max(1, total_geom // 5)  # log setiap 20%
                for idx, row in result.iterrows():
                    boundary = h3.h3_to_geo_boundary(row['h3_index'], geo_json=True)
                    geometries.append(shape({
                        "type": "Polygon",
                        "coordinates": [boundary]
                    }))
                    # Progress feedback per 20%
                    count = idx + 1
                    if count % log_interval == 0 or count == total_geom:
                        pct = count / total_geom * 100
                        if progress_bar:
                            progress_bar.setValue(88 + int(pct * 0.10))  # 88-98%
                        log_fn(tr("   Geometri: {i}/{n} ({p}%)", i=bil(count), n=bil(total_geom), p=bil(pct)))
                        QApplication.processEvents()

                result['geometry'] = geometries

            gdf = gpd.GeoDataFrame(result, crs="EPSG:4326")
            log_fn(tr("   Selesai dalam {t} detik", t=bil(_time.time() - t5, 1)))

            if progress_bar:
                progress_bar.setValue(100)

            log_fn(tr("Konversi selesai."))
            QApplication.processEvents()
            return gdf

    def _raster_to_h3_legacy(self, tif_path, resolution, include_geom=True, summary_text=None, progress_bar=None):
        """
        Legacy per-pixel raster-to-H3 conversion (fallback method).
        Slower but proven reliable.
        """
        import os
        import datetime
        h3_data = {}
        with rasterio.open(tif_path) as src:
            raster = src.read(1)
            transform = src.transform
            nodata = src.nodata
            h3_res = resolution

            for row in range(raster.shape[0]):
                if hasattr(self, 'cancel_requested') and self.cancel_requested:
                    break
                for col in range(raster.shape[1]):
                    value = raster[row, col]
                    if nodata is not None and value == nodata:
                        continue
                    try:
                        if np.isnan(value):
                            continue
                    except (TypeError, ValueError):
                        pass

                    x, y = rasterio.transform.xy(transform, row, col, offset='center')
                    lon, lat = warp_transform(src.crs, 'EPSG:4326', [x], [y])
                    lon = lon[0]
                    lat = lat[0]
                    h3_index = h3.geo_to_h3(lat, lon, h3_res)

                    if h3_index not in h3_data:
                        h3_data[h3_index] = []
                    h3_data[h3_index].append(value)

                if row % 10 == 0 and progress_bar is not None and summary_text is not None:
                    progress = int(row / raster.shape[0] * 100)
                    progress_bar.setValue(progress)
                    msg = tr("[Cara lama] Baris {i}/{n}", i=row, n=raster.shape[0])
                    summary_text.append(msg)
                    QApplication.processEvents()
                    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    log_path = os.path.join(os.path.expanduser("~"), "h3_conversion.log")
                    with open(log_path, "a", encoding="utf-8") as f:
                        f.write(f"[{timestamp}] {msg}\n")

        if hasattr(self, 'cancel_requested') and self.cancel_requested:
            cols = ["h3_index", "value", "geometry" if include_geom else "longitude", "latitude"]
            return gpd.GeoDataFrame(columns=cols, crs="EPSG:4326")

        rows = []
        for h3_index, values in h3_data.items():
            avg_val = float(np.mean(values))
            row = {
                "h3_index": h3_index,
                "value": avg_val
            }
            if include_geom:
                boundary = h3.h3_to_geo_boundary(h3_index, geo_json=True)
                row["geometry"] = shape({
                    "type": "Polygon",
                    "coordinates": [boundary]
                })
            rows.append(row)

        gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
        if progress_bar is not None:
            progress_bar.setValue(100)
        return gdf

    def export_to_postgresql(self, gdf, pg_params, resolution, source_name, log_fn=None):
        """
        Export H3 data (h3_index + value) to PostgreSQL.
        Only stores index and value — geometry is generated on-the-fly
        by h3-pg extension in PostgreSQL.

        Returns number of rows inserted.
        """
        import psycopg2
        from psycopg2.extras import execute_values

        schema = pg_params.get("schema", "public")
        table = pg_params.get("table", "h3_raster")
        # Sanitize schema/table names (allow only alphanumeric + underscore)
        import re
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', schema):
            raise ValueError(tr("Nama schema tidak sah: {n}", n=schema))
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', table):
            raise ValueError(tr("Nama tabel tidak sah: {n}", n=table))

        conn = psycopg2.connect(
            host=pg_params["host"],
            port=pg_params["port"],
            dbname=pg_params["dbname"],
            user=pg_params["user"],
            password=pg_params["password"]
        )
        cur = conn.cursor()

        # Create schema if not exists
        cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')

        # Create table if not exists
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS "{schema}"."{table}" (
                h3_index TEXT NOT NULL,
                value DOUBLE PRECISION,
                resolution INTEGER,
                source_file TEXT,
                created_at TIMESTAMP DEFAULT NOW(),
                PRIMARY KEY (h3_index, source_file)
            )
        """)

        if log_fn:
            log_fn(tr("Tabel \"{skema}\".\"{tabel}\" siap. Menyimpan {n} baris…", skema=schema, tabel=table, n=bil(len(gdf))))

        # Prepare data tuples
        data = [
            (row["h3_index"], float(row["value"]), resolution, source_name)
            for _, row in gdf.iterrows()
        ]

        # Bulk insert with ON CONFLICT upsert
        insert_sql = f"""
            INSERT INTO "{schema}"."{table}" (h3_index, value, resolution, source_file)
            VALUES %s
            ON CONFLICT (h3_index, source_file)
            DO UPDATE SET value = EXCLUDED.value,
                          resolution = EXCLUDED.resolution,
                          created_at = NOW()
        """
        execute_values(cur, insert_sql, data, page_size=5000)

        conn.commit()
        row_count = len(data)
        cur.close()
        conn.close()

        return row_count
