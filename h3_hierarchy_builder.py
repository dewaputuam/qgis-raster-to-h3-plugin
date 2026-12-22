import importlib
import subprocess
import sys

def ensure_dependencies():
    required_packages = [
        "h3",
        "geopandas",
        "rasterio",
        "shapely",
        "pyproj",
        "pandas",
        "scipy",
        "requests"
    ]
    for package in required_packages:
        if importlib.util.find_spec(package) is None:
            print(f"[Plugin Setup] Installing missing package: {package}")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])

# ensure_dependencies() dipanggil dari raster_to_h3_plugin.py saat run()
from qgis.core import QgsVectorLayer, QgsFeatureRequest
from qgis.PyQt.QtCore import QVariant
from qgis.utils import iface
from shapely.wkt import loads as load_wkt

from . import h3_compat as h3
from . import tampilan_sik as ts
from .bahasa import bil, tr
import json
import numpy as np
import geopandas as gpd
from shapely.geometry import shape
from collections import defaultdict
from statistics import mode
from scipy.stats import skew

def majority(values):
    """Most frequent value; a tie goes to the highest one (meant for class numbers: when in doubt, the higher hazard)."""
    values = [v for v in values if v is not None and not np.isnan(v)]
    if not values:
        return float("nan")
    u, n = np.unique(np.asarray(values, dtype=float), return_counts=True)
    return float(u[n == n.max()][-1])


def build_hierarchy(df, parent_level, stat_method="mean", progress_log=None):
    """
    Aggregates H3 child-level data to parent-level.

    Parameters:
        df (GeoDataFrame): Must contain 'h3_index' and 'value'
        parent_level (int): Desired H3 level to aggregate to
        stat_method (str): Aggregation method ('mean', 'mode', 'majority', 'min', 'max', 'skewness')

    Returns:
        GeoDataFrame: Aggregated values with parent H3 index and geometry
    """
    agg_map = defaultdict(list)

    for idx, (_, row) in enumerate(df.iterrows()):
        child_index = row.get("h3_index")
        value = row.get("value")
        if not h3.h3_is_valid(child_index):
            continue
        parent = h3.h3_to_parent(child_index, parent_level)
        agg_map[parent].append(value)
        if progress_log and idx % 1000 == 0:
            percent = int((idx + 1) / len(df) * 100)
            progress_log(percent)
            progress_log(tr("Baris {i}/{n} ke level {r}", i=bil(idx + 1), n=bil(len(df)), r=parent_level))

    parent_result = {}
    for parent, values in agg_map.items():
        if not values:
            continue
        if stat_method == "mean":
            agg = float(np.mean(values))
        elif stat_method == "mode":
            try:
                agg = float(mode(values))
            except:
                agg = float(np.mean(values))
        elif stat_method == "majority":
            agg = majority(values)
        elif stat_method == "min":
            agg = float(min(values))
        elif stat_method == "max":
            agg = float(max(values))
        elif stat_method == "skewness":
            agg = float(skew(values))
        else:
            agg = float(np.mean(values))
        parent_result[parent] = agg

    rows = []
    for parent, value in parent_result.items():
        boundary = h3.h3_to_geo_boundary(parent, geo_json=True)
        geometry = shape({
            "type": "Polygon",
            "coordinates": [boundary]
        })
        rows.append({
            "h3_index": parent,
            "value": value,
            "geometry": geometry
        })

    return gpd.GeoDataFrame(rows, crs="EPSG:4326")


# --- Utility function to load H3 raster-converted files (CSV or GeoJSON)
import os

def load_h3_file(filepath):
    """
    Loads H3 raster-converted file (CSV or GeoJSON) into a GeoDataFrame.

    Parameters:
        filepath (str): Path to the H3 output file.

    Returns:
        GeoDataFrame: Loaded data with required columns 'h3_index' and 'value'.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(tr("Berkas tidak ditemukan: {path}", path=filepath))

    ext = os.path.splitext(filepath)[1].lower()

    if ext == ".geojson":
        gdf = gpd.read_file(filepath)
        if "h3_index" not in gdf.columns or "value" not in gdf.columns:
            raise ValueError(tr("Berkas harus punya kolom 'h3_index' dan 'value'."))
        return gdf

    elif ext == ".csv":
        import pandas as pd
        df = pd.read_csv(filepath)
        if "h3_index" not in df.columns or "value" not in df.columns:
            raise ValueError(tr("Berkas harus punya kolom 'h3_index' dan 'value'."))

        geometries = []
        for h3_index in df["h3_index"]:
            if h3.h3_is_valid(h3_index):
                boundary = h3.h3_to_geo_boundary(h3_index, geo_json=True)
                geometry = shape({"type": "Polygon", "coordinates": [boundary]})
                geometries.append(geometry)
            else:
                geometries.append(None)

        gdf = gpd.GeoDataFrame(df, geometry=geometries, crs="EPSG:4326")
        return gdf

    else:
        raise ValueError(tr("Jenis berkas tidak didukung. Pakai .geojson atau .csv"))
def load_layer_from_qgis(layer):
    """
    Converts a QgsVectorLayer (already loaded in QGIS) into a GeoDataFrame compatible with H3 hierarchy processing.

    Parameters:
        layer (QgsVectorLayer): The selected layer from QGIS canvas.

    Returns:
        GeoDataFrame: Must include 'h3_index' and 'value' columns and geometry.
    """
    if not layer or not layer.isValid():
        raise ValueError(tr("Layer tidak terbaca."))

    h3_idx_idx = layer.fields().indexFromName("h3_index")
    value_idx = layer.fields().indexFromName("value")
    if h3_idx_idx == -1 or value_idx == -1:
        raise ValueError(tr("Layer harus punya kolom 'h3_index' dan 'value'."))

    features = layer.getFeatures()
    records = []
    for feat in features:
        h3_index = feat["h3_index"]
        value = feat["value"]
        geometry = feat.geometry()
        if geometry:
            records.append({
                "h3_index": h3_index,
                "value": value,
                "geometry": load_wkt(geometry.asWkt())
            })

    return gpd.GeoDataFrame(records, crs="EPSG:4326")

def generate_hierarchy_levels(df, parent_levels=0, stat_method="mean", progress_log=None):
    """
    Generate multiple parent H3 levels from a given base H3 dataframe.

    Parameters:
        df (GeoDataFrame): Must contain 'h3_index' and 'value'
        parent_levels (int): Number of levels above the base to generate
        stat_method (str): Aggregation method for parent levels

    Returns:
        dict: Mapping from H3 level to GeoDataFrame
    """
    from copy import deepcopy

    def level_of(h3_index):
        return h3.h3_get_resolution(h3_index)

    if df.empty:
        raise ValueError(tr("Data masukan kosong."))

    base_level = level_of(df.iloc[0]["h3_index"])
    results = {base_level: df.copy()}

    # Generate parent levels
    for i in range(1, parent_levels + 1):
        target_level = base_level - i
        if target_level < 0:
            break
        from .h3_hierarchy_builder import build_hierarchy
        if progress_log:
            progress_log(0)
        parent_df = build_hierarchy(df, parent_level=target_level, stat_method=stat_method, progress_log=progress_log)
        results[target_level] = parent_df
        if progress_log:
            progress_log(int(i / parent_levels * 100))

    return results


# --- Export to GPKG with QML RuleRenderer style ---
def export_to_gpkg_with_qml(
    hierarchy_dict,
    output_gpkg_path,
    column="resolution",
    n_classes=5,
    colormap_name="pastel_rgy"
):
    """
    Export multiple H3 levels into a single GeoPackage with a matching QML style file.

    Parameters:
        hierarchy_dict (dict): mapping from level -> GeoDataFrame
        output_gpkg_path (str): full path to .gpkg file
        column (str): name of the field storing resolution info (default: 'resolution')
        n_classes (int): number of classes for classification
        colormap_name (str): name of the color map to use
    """
    import os
    import pandas as pd
    import geopandas as gpd
    from xml.etree.ElementTree import Element, SubElement, ElementTree
    import numpy as np

    # Scale ranges must be contiguous (no gaps) so layers are always visible.
    # scalemindenom = zoom in limit (smaller number = more zoomed in)
    # scalemaxdenom = zoom out limit (larger number = more zoomed out)
    # Each level's scalemindenom equals the next level's scalemaxdenom.
    zoom_scale = {
        0: (500000000, 0),          # most zoomed out (no upper limit = 0)
        1: (200000000, 500000000),
        2: (50000000, 200000000),
        3: (10000000, 50000000),
        4: (5000000, 10000000),
        5: (1000000, 5000000),
        6: (500000, 1000000),
        7: (200000, 500000),
        8: (100000, 200000),
        9: (50000, 100000),
        10: (25000, 50000),
        11: (10000, 25000),
        12: (5000, 10000),
        13: (2500, 5000),
        14: (1000, 2500),
        15: (0, 1000),              # most zoomed in (no lower limit = 0)
    }

    # Ensure output dir exists
    os.makedirs(os.path.dirname(output_gpkg_path), exist_ok=True)
    style_path = output_gpkg_path.replace(".gpkg", ".qml")

    # Export each level to gpkg with shared layer name
    all_features = []
    for level, gdf in hierarchy_dict.items():
        gdf = gdf.copy()
        gdf[column] = level
        all_features.append(gdf)
    merged = gpd.GeoDataFrame(pd.concat(all_features, ignore_index=True), crs="EPSG:4326")
    merged.to_file(output_gpkg_path, driver="GPKG", layer="h3_multi")

    # --- Dynamically compute class ranges and colors ---
    # Gather all 'value' from all GeoDataFrames
    all_values = []
    for gdf in hierarchy_dict.values():
        all_values.append(gdf["value"].values)
    all_values = np.concatenate(all_values)
    vmin = np.nanmin(all_values)
    vmax = np.nanmax(all_values)
    # --- Classification logic: always equal interval ---
    breaks = np.linspace(vmin, vmax, n_classes + 1)
    breaks = np.array(breaks)
    # Colormap logic
    if colormap_name == "pastel_rgy":
        # green, yellow, red, and the steps between them for any number of classes
        jangkar = np.array([(153, 255, 153), (204, 255, 153), (255, 255, 153), (255, 204, 153), (255, 153, 153)], dtype=float)
        def get_custom_color(i, n):
            x = i / max(1, n - 1) * (len(jangkar) - 1)
            return ",".join(str(int(round(np.interp(x, range(len(jangkar)), jangkar[:, k])))) for k in range(3)) + ",255"
    else:
        try:
            from matplotlib import colormaps
            cmap = colormaps[colormap_name]
        except ImportError:  # matplotlib before 3.5
            from matplotlib import cm
            cmap = cm.get_cmap(colormap_name)
        def get_custom_color(i, n):
            return ",".join(str(int(255 * c)) for c in cmap(i / max(1, n - 1))[:3]) + ",255"
    # For equal interval, n_classes = len(breaks)-1
    class_ranges = []
    actual_n_classes = len(breaks) - 1
    for i in range(actual_n_classes):
        color_str = get_custom_color(i, actual_n_classes)
        class_ranges.append((breaks[i], breaks[i+1], color_str))

    # Generate QML
    qgis = Element("qgis", version="3.28", styleCategories="Symbology")
    renderer = SubElement(qgis, "renderer-v2", type="RuleRenderer", symbollevels="0",
                          forceraster="0", enableorderby="0")
    symbols = SubElement(renderer, "symbols")
    rules = SubElement(renderer, "rules")

    levels_sorted = sorted(hierarchy_dict.keys())

    symbol_id = 0
    for level in levels_sorted:
        minscale, maxscale = zoom_scale.get(level, (0, 0))
        for j, (vmin_c, vmax_c, color) in enumerate(class_ranges):
            symbol = SubElement(symbols, "symbol", name=str(symbol_id), type="fill", alpha="1", force_rhr="0")
            layer = SubElement(symbol, "layer", **{"pass": "0", "class": "SimpleFill", "locked": "0"})
            for k, v in {
                "color": color,
                "outline_color": "35,35,35,255",
                "outline_style": "solid",
                "outline_width": "0.26"
            }.items():
                SubElement(layer, "prop", k=k, v=v)
            # First class uses >= to include minimum value
            if j == 0:
                value_filter = f'"value" >= {vmin_c} AND "value" <= {vmax_c}'
            else:
                value_filter = f'"value" > {vmin_c} AND "value" <= {vmax_c}'
            label = tr("Level {r} - Kelas {k}", r=level, k=j + 1)
            rule_attrs = {
                "symbol": str(symbol_id),
                "filter": f'"{column}" = {level} AND {value_filter}',
                "label": label,
                "renderingPass": str(symbol_id),
            }
            # Only add scale limits if they are non-zero (0 means no limit)
            if minscale > 0:
                rule_attrs["scalemindenom"] = str(minscale)
            if maxscale > 0:
                rule_attrs["scalemaxdenom"] = str(maxscale)
            rule = SubElement(rules, "rule", **rule_attrs)
            symbol_id += 1

    ElementTree(qgis).write(style_path, encoding="utf-8", xml_declaration=True)

from qgis.PyQt.QtWidgets import QSpinBox, QComboBox, QTextEdit, QFileDialog, QCheckBox, QHBoxLayout, QApplication
from qgis.PyQt.QtCore import Qt

# --- Hierarchy Dialog for QGIS Plugin UI ---
class HierarchyDialog(ts.Jendela):
    def __init__(self, parent=None):
        super().__init__("Hierarki H3", "Menggabungkan sel H3 ke tingkat di atasnya", parent, 620)
        self.data = None  # what is known of the active layer
        self.kepala_log = ""

        tingkat = ts.formulir()
        self.parent_spin = QSpinBox()
        self.parent_spin.setMinimum(0)
        self.parent_spin.setMaximum(15)
        self.parent_spin.setValue(2)
        tingkat.addRow("Jumlah tingkat di atasnya", self.parent_spin)
        self.method_combo = QComboBox()
        for teks, cara in (("Rata-rata", "mean"), ("Modus", "mode"), ("Mayoritas (bila seri: nilai tertinggi)", "majority"), ("Minimum", "min"),
                           ("Maksimum", "max"), ("Kemencengan (skewness)", "skewness")):
            self.method_combo.addItem(teks, cara)
        tingkat.addRow("Cara menggabungkan", self.method_combo)
        self.kartu("Tingkat hierarki").addLayout(tingkat)

        warna = ts.formulir()
        self.class_spin = QSpinBox()
        self.class_spin.setMinimum(2)
        self.class_spin.setMaximum(9)
        self.class_spin.setValue(5)
        warna.addRow("Jumlah kelas", self.class_spin)
        self.colormap_combo = QComboBox()
        for teks, palet in (("Hijau, kuning, merah (pastel)", "pastel_rgy"), ("Plasma", "plasma"), ("Viridis", "viridis"), ("Magma", "magma"),
                            ("Cividis", "cividis"), ("Merah, kuning, hijau (RdYlGn)", "RdYlGn")):
            self.colormap_combo.addItem(teks, palet)
        warna.addRow("Palet warna", self.colormap_combo)
        self.kartu("Kelas warna").addLayout(warna)

        self.output_path = None
        self.output_box = QHBoxLayout()
        self.output_checkbox = QCheckBox("Pilih sendiri tempat menyimpan")
        self.output_checkbox.stateChanged.connect(self.toggle_output_selection)
        self.output_button = ts.tombol("Pilih berkas (.gpkg)…")
        self.output_button.setEnabled(False)
        self.output_button.clicked.connect(self.choose_output_path)
        self.output_box.addWidget(self.output_checkbox, 1)
        self.output_box.addWidget(self.output_button)
        self.kartu("Penyimpanan").addLayout(self.output_box)

        self.log_area = QTextEdit()
        self.log_area.setReadOnly(True)
        self.log_area.setMinimumHeight(170)
        self.progress_bar = ts.batang()
        self.progress_bar.setVisible(False)
        catatan = self.kartu("Catatan proses")
        catatan.addWidget(self.progress_bar)
        catatan.addWidget(self.log_area)

        self.cancel_button = ts.tombol("Batalkan")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_process)
        self.run_button = ts.tombol("Buat hierarki", utama=True)
        self.run_button.clicked.connect(self.run_extraction)
        self.kaki.addWidget(self.cancel_button)
        self.kaki.addWidget(self.run_button)

        # --- Load metadata summary on dialog init ---
        self.load_metadata_summary()
        self.saat_ubah(lambda _: self.tampilkan_ringkasan())

    def load_metadata_summary(self):
        layer = iface.activeLayer()
        if not layer or not layer.isValid():
            return
        try:
            gdf = load_layer_from_qgis(layer)
            self.data = {"nama": layer.name(), "path": layer.source(), "r": h3.h3_get_resolution(gdf.iloc[0]["h3_index"]), "n": len(gdf),
                         "batas": gdf.total_bounds, "nilai": (gdf["value"].min(), gdf["value"].max(), gdf["value"].mean())}
        except Exception as e:
            self.data = {"nama": layer.name(), "path": layer.source(), "galat": str(e)}

    def ringkasan(self):
        """The summary of the active layer that stays on top of the log."""
        import os
        d = self.data
        if not d:
            return ""
        baris = [tr("Ringkasan data"), tr("Layer: {nama}", nama=d["nama"]), tr("Lokasi: {path}", path=d["path"])]
        berkas = d["path"].split("|")[0]  # strip sublayer syntax
        if os.path.exists(berkas):
            baris.append(tr("Ukuran berkas: {u}", u=f"{bil(os.path.getsize(berkas) / (1024 * 1024), 2)} MB"))
        if "galat" in d:
            baris.append(tr("Data layer tidak terbaca: {e}", e=d["galat"]))
        else:
            x0, y0, x1, y1 = (bil(x, 4) for x in d["batas"])
            baris += [tr("Resolusi: {r}", r=d["r"]), tr("Sel H3: {n}", n=bil(d["n"])), tr("Cakupan: bujur {a} sampai {b}, lintang {c} sampai {d}", a=x0, b=x1, c=y0, d=y1),
                      tr("Rentang nilai: {a} sampai {b}, rata-rata {c}", **dict(zip("abc", (bil(x, 2) for x in d["nilai"]))))]
        return "\n".join(baris)

    def tampilkan_ringkasan(self):
        self.kepala_log = ts.ganti_awal(self.log_area, self.kepala_log, self.ringkasan())

    def toggle_output_selection(self, state):
        self.output_button.setEnabled(state == Qt.Checked)
        if state != Qt.Checked:
            self.output_path = None  # Reset if unchecked

    def choose_output_path(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("Simpan hierarki"), "", "GeoPackage (*.gpkg)")
        if path:
            if not path.endswith(".gpkg"):
                path += ".gpkg"
            self.output_path = path
            self.log_area.append(tr("Disimpan ke: {path}", path=path))

    # def toggle_manual_class_inputs(self, text):
    #     if text == "manual":
    #         self.manual_class_inputs.setVisible(True)
    #     else:
    #         self.manual_class_inputs.setVisible(False)

    def run_extraction(self):
        from qgis.PyQt.QtWidgets import QMessageBox
        import os
        import datetime
        try:
            layer = iface.activeLayer()
            if not layer:
                QMessageBox.warning(self, tr("Galat"), tr("Tidak ada layer yang aktif."))
                return

            self.load_metadata_summary()  # the active layer may be another one by now
            self.tampilkan_ringkasan()
            if "galat" in self.data:
                return
            base_level, jumlah = self.data["r"], self.data["n"]

            # Planned hierarchy
            parent = self.parent_spin.value()
            self.log_area.append(tr("\nRencana hierarki"))
            levels = [base_level - i for i in range(1, parent + 1) if base_level - i >= 0] + [base_level]
            for lvl in levels:
                est = max(1, int(jumlah / 7 ** (base_level - lvl)))
                self.log_area.append(tr("Level {r}: sekitar {n} sel H3", r=lvl, n=bil(est)))

            folder = os.path.dirname(layer.source())
            input_name = os.path.splitext(os.path.basename(layer.source().split("|")[0]))[0]
            timestamp = datetime.datetime.now().strftime("%Y%m%d")
            default_name = f"{input_name}_hierarchy_L{base_level}_par{parent}_{timestamp}.gpkg"
            default_path = os.path.join(folder, default_name)

            if not self.output_checkbox.isChecked():
                self.output_path = default_path
                self.log_area.append(tr("Disimpan ke: {path}", path=self.output_path))
            elif not self.output_path:
                self.log_area.append(tr("Tempat menyimpan belum dipilih."))
                return

            method = self.method_combo.currentData()

            # --- Style classification params ---
            n_classes = self.class_spin.value()

            self.run_button.setDisabled(True)
            self.log_area.append(tr("Sedang diproses…"))
            QApplication.processEvents()

            # --- Progress bar integration ---
            self.progress_bar.setVisible(True)
            self.progress_bar.setMinimum(0)
            self.progress_bar.setMaximum(100)
            self.progress_bar.setValue(0)

            self.worker = HierarchyWorker(layer, parent, method, self.output_path, n_classes, self.colormap_combo.currentData())
            self.worker.signals.log.connect(self.log_area.append)
            self.worker.signals.error.connect(lambda msg: QMessageBox.critical(self, tr("Galat"), msg))
            self.worker.signals.finished.connect(self.on_finished)
            self.worker.signals.progress.connect(self.progress_bar.setValue)
            self.progress_bar.setValue(0)

            QThreadPool.globalInstance().start(self.worker)

        except Exception as e:
            self.log_area.append(tr("Gagal: {e}", e=e))

    def on_finished(self, path, total):
        from qgis.PyQt.QtWidgets import QMessageBox
        self.run_button.setDisabled(False)
        self.log_area.append(tr("Hierarki selesai dibuat."))
        self.log_area.append(tr("Jumlah sel tertulis: {n}", n=bil(total)))
        if hasattr(self, "progress_bar"):
            self.progress_bar.setValue(100)
        # Add the layer to QGIS after writing, with a small retry if needed
        from qgis.core import QgsVectorLayer
        from qgis.utils import iface
        import time
        layer = QgsVectorLayer(path + "|layername=h3_multi", tr("Hierarki H3"), "ogr")
        if not layer.isValid():
            time.sleep(0.5)
            layer = QgsVectorLayer(path + "|layername=h3_multi", tr("Hierarki H3"), "ogr")
        if layer.isValid():
            iface.addVectorLayer(layer.source(), layer.name(), "ogr")
        # --- Update cancel_button to "Close" and connect to accept ---
        self.cancel_button.setText(tr("Tutup"))
        self.cancel_button.setEnabled(True)
        self.cancel_button.clicked.disconnect()
        self.cancel_button.clicked.connect(self.accept)
        QMessageBox.information(self, tr("Hierarki selesai"), tr("Hierarki H3 selesai dibuat.\nTersimpan di:\n{path}", path=path))

    def cancel_process(self):
        self.log_area.append(tr("Membatalkan…"))
        if hasattr(self, "worker"):
            self.worker._is_cancelled = True
# --- Background Worker for Hierarchy Extraction ---
from qgis.PyQt.QtCore import QRunnable, QThreadPool, pyqtSignal, QObject

class HierarchySignals(QObject):
    finished = pyqtSignal(str, int)
    error = pyqtSignal(str)
    log = pyqtSignal(str)
    progress = pyqtSignal(int)

class HierarchyWorker(QRunnable):
    def __init__(self, layer, parent, method, output_path, n_classes, palet="pastel_rgy"):
        super().__init__()
        self.layer = layer
        self.parent = parent
        self.method = method
        self.output_path = output_path
        self.n_classes = n_classes
        self.palet = palet
        self.signals = HierarchySignals()

    def run(self):
        from .h3_hierarchy_builder import load_layer_from_qgis, generate_hierarchy_levels, export_to_gpkg_with_qml
        try:
            gdf = load_layer_from_qgis(self.layer)
            from . import h3_compat as h3
            self.signals.log.emit(tr("Terbaca {n} sel di level {r}", n=bil(len(gdf)), r=h3.h3_get_resolution(gdf.iloc[0]["h3_index"])))
            self.signals.log.emit(tr("Membuat {n} tingkat dengan cara \"{cara}\"", n=self.parent, cara=self.method))
            def composite_logger(msg_or_percent):
                if isinstance(msg_or_percent, int):
                    self.signals.progress.emit(msg_or_percent)
                else:
                    self.signals.log.emit(str(msg_or_percent))
            hierarchy = generate_hierarchy_levels(
                gdf,
                parent_levels=self.parent,
                stat_method=self.method,
                progress_log=composite_logger
            )
            # Log before saving
            self.signals.log.emit(tr("Menyimpan GeoPackage dan warnanya…"))
            export_to_gpkg_with_qml(
                hierarchy,
                self.output_path,
                n_classes=self.n_classes,
                colormap_name=self.palet
            )
            # Log after saving
            self.signals.log.emit(tr("Berkas tersimpan."))
            total = sum(len(gdf) for gdf in hierarchy.values())
            self.signals.finished.emit(self.output_path, total)
        except Exception as e:
            self.signals.error.emit(str(e))
    # Duplicate and invalid methods removed