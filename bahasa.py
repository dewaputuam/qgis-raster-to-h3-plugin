"""
Two languages, Indonesian and English, for everything the plugin shows. The code is written with the Indonesian text; KAMUS holds its English.

  tr("Tersimpan di {path}", path=p)   the text in the language chosen now, for logs, messages and anything with a value in it
  alih("Tutup")                       a fixed text that is on screen now, in whichever language, as the language chosen now
  bil(12345.6, 1)                     12.345,6 or 12,345.6

Does not import QGIS, so paket_sik.py and hasil_sik.py can use it on their own; the button and the saved choice are in tampilan_sik.py.
What comes out of a file (layer names, legends and method texts of the dashboard) is data and stays as it is.
"""
import configparser
import os

BAHASA = ("id", "en")
kini = "id"


def pilih(kode):
    global kini
    kini = kode if kode in BAHASA else "id"


def versi():
    """From metadata.txt, so that no window and no file can show an old number."""
    c = configparser.ConfigParser(interpolation=None)
    c.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "metadata.txt"), encoding="utf-8")
    return c.get("general", "version", fallback="?")


def tr(teks, **isi):
    t = KAMUS.get(teks, teks) if kini == "en" else teks
    return t.format(**isi) if isi else t


def alih(teks):
    return (KAMUS if kini == "en" else _BALIK).get(teks, teks)


def bil(n, desimal=0):
    s = f"{n:,.{desimal}f}"
    return s if kini == "en" else tukar(s)


def tukar(s):
    """1,234.5 <-> 1.234,5"""
    return s.translate({44: 46, 46: 44})


KAMUS = {
    # header, menu, About
    "Ganti ke mode terang": "Switch to light mode",
    "Ganti ke mode gelap": "Switch to dark mode",
    "Sistem Informasi Kebencanaan": "Disaster Information System",
    "SIK, Sistem Informasi Kebencanaan": "SIK, Disaster Information System",
    "Ya": "Yes",
    "Tidak": "No",
    "Tutup": "Close",
    "Batalkan": "Cancel",
    "Ubah Raster ke H3": "Convert Raster to H3",
    "Paket Bahaya SIK (H3)…": "SIK Hazard Package (H3)…",
    "Buka Hasil SIK…": "Open SIK Results…",
    "Tentang Raster to H3": "About Raster to H3",
    "Library belum lengkap": "Libraries are missing",
    "{e}\n\nJalankan dulu menu \"Ubah Raster ke H3\": plugin akan menawarkan pemasangan library yang kurang.":
        "{e}\n\nFirst run the menu \"Convert Raster to H3\": the plugin will offer to install the missing libraries.",
    "Versi {v}": "Version {v}",
    "Yang bisa dilakukan": "What it does",
    "Mengonversi data raster menjadi grid heksagonal Uber H3, lengkap dengan hierarki multi-level dan ekspor GeoJSON, CSV, atau PostgreSQL.<br><br>"
    "Untuk dashboard <b>Sistem Informasi Kebencanaan (SIK)</b>: membuat paket bahaya H3 dari raster, dan membuka hasil analisis dashboard di QGIS.":
        "Converts raster data to a hexagonal Uber H3 grid, with a multi-level hierarchy and export to GeoJSON, CSV or PostgreSQL.<br><br>"
        "For the dashboard <b>Sistem Informasi Kebencanaan (SIK)</b>: makes H3 hazard packages from rasters, and opens the dashboard's analysis results in QGIS.",
    "Pembuat": "Made by",
    "Dewa Putu Adikarma Mandala<br>Dibantu AI: ChatGPT (GPT-4o) &amp; Claude (Anthropic)": "Dewa Putu Adikarma Mandala<br>AI-assisted by ChatGPT (GPT-4o) &amp; Claude (Anthropic)",

    # installing libraries
    "pip tidak ditemukan": "pip not found",
    "'pip' tidak tersedia di QGIS ini.\n\nSistem operasi: {os}\nPasang sendiri paket berikut:\n\n{paket}":
        "'pip' is not available in this QGIS.\n\nOperating system: {os}\nPlease install these packages yourself:\n\n{paket}",
    "Paket berikut dibutuhkan tetapi belum ada:\n\n{paket}\n\nPasang sekarang?": "These required packages are missing:\n\n{paket}\n\nInstall them now?",
    "Pemasangan selesai": "Installation finished",
    "Terpasang: {paket}.\nMulai ulang QGIS.": "Installed: {paket}.\nPlease restart QGIS.",
    "Pemasangan gagal": "Installation failed",
    "Paket gagal dipasang: {e}": "The packages could not be installed: {e}",
    "Plugin tidak bisa berjalan tanpa paket yang dibutuhkan.": "The plugin cannot run without the required packages.",

    # converter window
    "Belum ada raster": "No raster layer",
    "Belum ada layer raster di proyek ini. Muat dulu rasternya ke QGIS.": "This project has no raster layer yet. Load the raster in QGIS first.",
    "Dari raster menjadi grid heksagon H3": "From a raster to a grid of H3 hexagons",
    "Cara pakai": "How to use",
    "Layer raster": "Raster layer",
    "Resolusi H3": "H3 resolution",
    "Sertakan geometri": "Include geometry",
    "Raster dan resolusi": "Raster and resolution",
    "Telusuri…": "Browse…",
    "Berkas hasil": "Output file",
    "Tampilkan hasil di peta setelah selesai": "Show the result on the map when done",
    "Simpan juga ke PostgreSQL": "Also export to PostgreSQL",
    "Hasil": "Output",
    "Tabel": "Table",
    "Nama pengguna": "Username",
    "Kata sandi": "Password",
    "Uji koneksi": "Test connection",
    "Metadata dan catatan proses": "Metadata and process log",
    "Koneksi PostgreSQL berhasil.": "PostgreSQL connection successful.",
    "Koneksi PostgreSQL gagal: {e}": "PostgreSQL connection failed: {e}",
    "Ringkasan raster": "Raster summary",
    "Ukuran piksel: ±{m} m ({luas} m²)": "Pixel size: ±{m} m ({luas} m²)",
    "Ukuran raster: {kolom} kolom × {baris} baris, {n} piksel": "Raster size: {kolom} columns × {baris} rows, {n} pixels",
    "Piksel berisi data: {n} ({p}%)": "Pixels with data: {n} ({p}%)",
    "Piksel NoData: {n} ({p}%), dilewati": "NoData pixels: {n} ({p}%), skipped",
    "Ukuran berkas: {u}": "File size: {u}",
    "Saran level H3: minimal {a}, maksimal {b}, paling cocok {c}": "Suggested H3 level: minimum {a}, maximum {b}, best {c}",
    "Perkiraan waktu level {r}: {t}": "Estimated time for level {r}: {t}",
    "Luas satu sel level {r} di lokasi raster: ±{luas}": "Area of one level {r} cell at the raster: ±{luas}",
    "{n} detik": "{n} sec",
    "{n} menit": "{n} min",
    "Metadata raster tidak terbaca: {e}": "The raster metadata could not be read: {e}",
    "Simpan hasil": "Save the output",
    "Berkas GeoJSON (*.geojson)": "GeoJSON files (*.geojson)",
    "Berkas CSV (*.csv)": "CSV files (*.csv)",
    "Batalkan proses": "Cancel process",
    "Proses": "Process",
    "Konversi raster ke H3 dimulai, mohon tunggu…": "Converting the raster to H3, please wait…",
    "Layer: {nama}": "Layer: {nama}",
    "Dibatalkan.": "Cancelled.",
    "Konversi selesai.": "Conversion finished.",
    "Menulis berkas hasil ({n} sel)…": "Writing the output file ({n} cells)…",
    "   Format: GeoJSON (dengan geometri)": "   Format: GeoJSON (with geometry)",
    "   Format: CSV (titik pusat sel)": "   Format: CSV (cell centres)",
    "Berkas hasil tersimpan: {u} ({t} detik)": "Output file saved: {u} ({t} sec)",
    "   Lokasi: {path}": "   Path: {path}",
    "Menyimpan ke PostgreSQL…": "Exporting to PostgreSQL…",
    "Tersimpan di PostgreSQL: {n} baris.": "Saved in PostgreSQL: {n} rows.",
    "Gagal menyimpan ke PostgreSQL: {e}": "PostgreSQL export failed: {e}",
    "Tabel \"{skema}\".\"{tabel}\" siap. Menyimpan {n} baris…": "Table \"{skema}\".\"{tabel}\" ready. Inserting {n} rows…",
    "Nama schema tidak sah: {n}": "Invalid schema name: {n}",
    "Nama tabel tidak sah: {n}": "Invalid table name: {n}",
    "Raster H3 ({nama})": "H3 Raster ({nama})",
    "Layer H3 ditambahkan ke peta.": "H3 layer added to the map.",
    "\nRingkasan konversi": "\nConversion summary",
    "Berkas raster: {path}": "Raster file: {path}",
    "Resolusi H3: {r}": "H3 resolution: {r}",
    "Jumlah sel H3: {n}": "Number of H3 cells: {n}",
    "Waktu seluruhnya: {t}": "Total time: {t}",
    "Konversi selesai": "Conversion finished",
    "Raster \"{nama}\" sudah dikonversi menjadi {n} sel H3.\n\nBuka Hierarki H3 untuk melanjutkan?":
        "The raster \"{nama}\" has been converted to {n} H3 cells.\n\nOpen the H3 Hierarchy Builder to continue?",
    "Hierarki H3 gagal dibuka: {e}": "The H3 Hierarchy Builder could not be opened: {e}",
    "Galat": "Error",
    "Galat plugin": "Plugin error",
    "Terjadi galat yang tidak terduga:\n\n{e}": "An unexpected error occurred:\n\n{e}",

    # conversion engine
    "Cara cepat gagal: {e}": "The fast method failed: {e}",
    "Beralih ke cara lama, piksel demi piksel…": "Falling back to the old method, pixel by pixel…",
    "[1/5] Memilih piksel berisi data…": "[1/5] Selecting pixels with data…",
    "   Seluruh piksel: {n}": "   Total pixels: {n}",
    "   Berisi data: {n}": "   With data: {n}",
    "   Dilewati (NoData/NaN): {n}": "   Skipped (NoData/NaN): {n}",
    "Tidak ada piksel berisi data.": "No pixels with data.",
    "   Selesai dalam {t} detik": "   Done in {t} sec",
    "[2/5] Menghitung koordinat piksel…": "[2/5] Computing pixel coordinates…",
    "[3/5] Mengubah koordinat ke EPSG:4326 ({n} bagian)…": "[3/5] Transforming coordinates to EPSG:4326 ({n} chunks)…",
    "[3/5] Koordinat sudah EPSG:4326, tidak perlu diubah.": "[3/5] Coordinates are already EPSG:4326, nothing to transform.",
    "   Bagian {i}/{n}: {p} piksel": "   Chunk {i}/{n}: {p} pixels",
    "[4/5] Memasukkan {n} piksel ke sel H3 (resolusi {r})…": "[4/5] Putting {n} pixels into H3 cells (resolution {r})…",
    "Merata-ratakan nilai per sel H3…": "Averaging the values per H3 cell…",
    "   Sel H3: {n}": "   H3 cells: {n}",
    "   Pemampatan: {p} piksel menjadi {n} sel ({x}:1)": "   Compression: {p} pixels to {n} cells ({x}:1)",
    "[5/5] Membuat {n} geometri heksagon…": "[5/5] Making {n} hexagon geometries…",
    "   Geometri: {i}/{n} ({p}%)": "   Geometries: {i}/{n} ({p}%)",
    "[Cara lama] Baris {i}/{n}": "[Old method] Row {i}/{n}",

    # hierarchy window
    "Hierarki H3": "H3 Hierarchy Builder",
    "Menggabungkan sel H3 ke tingkat di atasnya": "Aggregates H3 cells to parent levels",
    "Jumlah tingkat di atasnya": "Number of parent levels",
    "Cara menggabungkan": "Aggregation method",
    "Tingkat hierarki": "Hierarchy levels",
    "Rata-rata": "Mean",
    "Modus": "Mode",
    "Mayoritas (bila seri: nilai tertinggi)": "Majority (a tie goes to the highest value)",
    "Maksimum": "Maximum",
    "Kemencengan (skewness)": "Skewness",
    "Jumlah kelas": "Number of classes",
    "Palet warna": "Colour palette",
    "Hijau, kuning, merah (pastel)": "Green, yellow, red (pastel)",
    "Merah, kuning, hijau (RdYlGn)": "Red, yellow, green (RdYlGn)",
    "Kelas warna": "Colour classes",
    "Pilih sendiri tempat menyimpan": "Choose where to save",
    "Pilih berkas (.gpkg)…": "Choose a file (.gpkg)…",
    "Penyimpanan": "Storage",
    "Catatan proses": "Process log",
    "Buat hierarki": "Build hierarchy",
    "Ringkasan data": "Input data summary",
    "Lokasi: {path}": "Path: {path}",
    "Resolusi: {r}": "Resolution: {r}",
    "Sel H3: {n}": "H3 cells: {n}",
    "Cakupan: bujur {a} sampai {b}, lintang {c} sampai {d}": "Extent: longitude {a} to {b}, latitude {c} to {d}",
    "Rentang nilai: {a} sampai {b}, rata-rata {c}": "Value range: {a} to {b}, mean {c}",
    "Data layer tidak terbaca: {e}": "The layer data could not be read: {e}",
    "Simpan hierarki": "Save the hierarchy",
    "Disimpan ke: {path}": "Will be saved to: {path}",
    "Tidak ada layer yang aktif.": "There is no active layer.",
    "\nRencana hierarki": "\nPlanned hierarchy",
    "Level {r}: sekitar {n} sel H3": "Level {r}: about {n} H3 cells",
    "Tempat menyimpan belum dipilih.": "No place to save has been chosen yet.",
    "Sedang diproses…": "Processing…",
    "Hierarki selesai dibuat.": "The hierarchy is finished.",
    "Jumlah sel tertulis: {n}": "Cells written: {n}",
    "Hierarki selesai": "Hierarchy finished",
    "Hierarki H3 selesai dibuat.\nTersimpan di:\n{path}": "The H3 hierarchy is finished.\nSaved to:\n{path}",
    "Membatalkan…": "Cancelling…",
    "Terbaca {n} sel di level {r}": "Read {n} cells at level {r}",
    "Membuat {n} tingkat dengan cara \"{cara}\"": "Building {n} levels with the method \"{cara}\"",
    "Menyimpan GeoPackage dan warnanya…": "Saving the GeoPackage and its colours…",
    "Berkas tersimpan.": "File saved.",
    "Baris {i}/{n} ke level {r}": "Row {i}/{n} to level {r}",
    "Level {r} - Kelas {k}": "Level {r} - Class {k}",
    "Berkas tidak ditemukan: {path}": "File not found: {path}",
    "Berkas harus punya kolom 'h3_index' dan 'value'.": "The file must have the columns 'h3_index' and 'value'.",
    "Jenis berkas tidak didukung. Pakai .geojson atau .csv": "Unsupported file type. Use .geojson or .csv",
    "Layer tidak terbaca.": "The layer cannot be read.",
    "Layer harus punya kolom 'h3_index' dan 'value'.": "The layer must have the fields 'h3_index' and 'value'.",
    "Data masukan kosong.": "The input data is empty.",

    # hazard package window
    "Paket Bahaya SIK (H3)": "SIK Hazard Package (H3)",
    "Raster bahaya menjadi paket grid H3 untuk dashboard": "From a hazard raster to an H3 grid package for the dashboard",
    "Kelas tiap sel = kelas yang paling banyak mengisi sel itu; bila seri, dipakai kelas yang lebih tinggi. Hasilnya "
    "diimpor di dashboard: Kelola Data › Model Data Bahaya › Impor paket H3.":
        "The class of a cell is the class that fills most of it; a tie goes to the higher class. Import the result "
        "in the dashboard: Kelola Data › Model Data Bahaya › Impor paket H3.",
    "(pilih jenis bahaya)": "(choose the hazard)",
    "Banjir": "Flood",
    "Banjir Bandang": "Flash Flood",
    "Cuaca Ekstrem": "Extreme Weather",
    "Gelombang Ekstrem & Abrasi": "Extreme Waves & Abrasion",
    "Gempa Bumi": "Earthquake",
    "Kebakaran Hutan & Lahan": "Forest & Land Fire",
    "Kekeringan": "Drought",
    "Letusan Gunung Api": "Volcanic Eruption",
    "Likuefaksi": "Liquefaction",
    "Tanah Longsor": "Landslide",
    "Tidak terpapar": "Not exposed",
    "Rendah": "Low",
    "Sedang": "Medium",
    "Tinggi": "High",
    "mis. Inundasi Tsunami BMKG": "e.g. Inundasi Tsunami BMKG",
    "mis. BMKG": "e.g. BMKG",
    "tahun atau tanggal data, mis. 2024": "year or date of the data, e.g. 2024",
    "skenario, metode… (opsional)": "scenario, method… (optional)",
    "Jenis bahaya": "Hazard",
    "Nama model": "Model name",
    "Sumber data": "Data source",
    "Tanggal data": "Data date",
    "Keterangan": "Notes",
    "Raster dan keterangan": "Raster and description",
    "Indeks 0–1 (BNPB InaRISK): Sedang mulai 0,3333, Tinggi mulai 0,6666": "Index 0–1 (BNPB InaRISK): Medium from 0.3333, High from 0.6666",
    "Kelas 1, 2, 3 (Rendah, Sedang, Tinggi)": "Classes 1, 2, 3 (Low, Medium, High)",
    "Batas sendiri": "Own bounds",
    "Nilai raster": "Raster values",
    "Makin besar makin bahaya": "Higher is more dangerous",
    "Makin kecil makin bahaya": "Lower is more dangerous",
    "mis. m": "e.g. m",
    "ada batas": "has a bound",
    "Tidak terpapar sampai": "Not exposed up to",
    "termasuk nilai ini": "including this value",
    "Sedang mulai dari": "Medium from",
    "tepat di nilai ini sudah Sedang": "exactly this value is Medium",
    "Tinggi mulai dari": "High from",
    "tepat di nilai ini sudah Tinggi": "exactly this value is High",
    "Satuan": "Unit",
    "Arah nilai": "Direction",
    "Aturan kelas": "Class rules",
    "11 (sel ±45 m)": "11 (cells ±45 m)",
    "10 (sel ±120 m)": "10 (cells ±120 m)",
    "9 (sel ±310 m)": "9 (cells ±310 m)",
    "Sel terkecil di tepi kelas": "Smallest cell at class edges",
    "Pilih…": "Choose…",
    "Simpan ke": "Save to",
    "Tampilkan hasilnya di peta QGIS": "Show the result on the QGIS map",
    "Buat paket": "Make package",
    "\"{t}\" bukan angka.": "\"{t}\" is not a number.",
    "Belum ada layer raster berupa file di proyek ini. Muat dulu rasternya ke QGIS.": "This project has no raster layer from a file yet. Load the raster in QGIS first.",
    "Raster tidak terbaca: {e}": "The raster cannot be read: {e}",
    "{w} × {h} piksel, ±{m} m, EPSG {epsg}, NoData {nodata}": "{w} × {h} pixels, ±{m} m, EPSG {epsg}, NoData {nodata}",
    ". Piksel lebih besar dari sel grid: batas di peta tidak lebih teliti dari rasternya.": ". The pixels are larger than the grid cells: borders on the map are no more precise than the raster.",
    "Simpan paket": "Save the package",
    "Paket SIK H3 (*{x})": "SIK H3 package (*{x})",
    "Isi batas Sedang dan Tinggi.": "Fill in the bounds of Medium and High.",
    "Pilih jenis bahaya.": "Choose the hazard.",
    "Isi nama model.": "Fill in the model name.",
    "Pilih tempat menyimpan paket.": "Choose where to save the package.",
    "Belum lengkap": "Not complete yet",
    "Timpa berkas?": "Overwrite the file?",
    "{nama} sudah ada. Timpa?": "{nama} already exists. Overwrite it?",
    "Gagal: {e}": "Failed: {e}",
    "Dibatalkan; tidak ada berkas yang dibuat.": "Cancelled; no file was made.",
    "Selesai: {path}": "Finished: {path}",
    "Berikutnya: dashboard › Kelola Data › Model Data Bahaya › Atur › Impor paket H3.": "Next: dashboard › Kelola Data › Model Data Bahaya › Atur › Impor paket H3.",
    "{nama} (paket H3)": "{nama} (H3 package)",
    "Celah kecil antara sel besar dan sel kecil hanya ada di gambar ini; dashboard tidak menampilkannya.":
        "The small gaps between large and small cells are only in this drawing; the dashboard does not show them.",
    "Hasil tidak digambar di QGIS karena lebih dari {n} sel; paketnya tetap lengkap.": "The result is not drawn in QGIS because it has more than {n} cells; the package itself is complete.",

    # hazard package: rules and computation
    "Batas kelas belum lengkap.": "The class bounds are not complete.",
    "Batas Sedang-Tinggi harus lebih besar dari batas Rendah-Sedang.": "The Medium-High bound must be higher than the Low-Medium bound.",
    "Untuk arah turun, batas Sedang-Tinggi harus lebih kecil dari batas Rendah-Sedang.": "When lower is more dangerous, the Medium-High bound must be lower than the Low-Medium bound.",
    "Nilai \"tidak terpapar\" harus lebih kecil dari batas Rendah-Sedang.": "The \"not exposed\" value must be lower than the Low-Medium bound.",
    "Untuk arah turun, nilai \"tidak terpapar\" harus lebih besar dari batas Rendah-Sedang.": "When lower is more dangerous, the \"not exposed\" value must be higher than the Low-Medium bound.",
    "Raster tidak punya sistem koordinat (CRS). Isi dulu CRS-nya di QGIS.": "The raster has no coordinate system (CRS). Set its CRS in QGIS first.",
    "Resolusi H3 harus 7 sampai 11.": "The H3 resolution must be 7 to 11.",
    "Raster ini hanya punya {n} band.": "This raster has only {n} band(s).",
    "Piksel ±{m} m, sel terkecil res {r} (±{luas} m²); tiap piksel dibagi {k}×{k}.": "Pixels ±{m} m, smallest cells res {r} (±{luas} m²); each pixel is split {k}×{k}.",
    "Tidak ada piksel yang masuk kelas bahaya. Periksa jenis nilai dan batas kelasnya.": "No pixel falls in a hazard class. Check the kind of values and the class bounds.",
    "Tidak ada sel yang mayoritasnya bahaya.": "No cell is mostly hazard.",
    "Bukan paket SIK H3.": "Not a SIK H3 package.",
    "Jenis bahaya tidak dikenal.": "Unknown hazard.",
    "Nama model wajib diisi.": "The model name is required.",
    "Menghitung sidik raster…": "Computing the raster's fingerprint…",
    "{a} sel res {r} diringkas menjadi {b} sel; ukuran berkas {k} KB.": "{a} cells of res {r} reduced to {b} cells; file size {k} KB.",
    "{kelas}: grid {a} ha, raster {b} ha": "{kelas}: grid {a} ha, raster {b} ha",

    # dashboard results
    "Hasil SIK terbuka": "SIK results opened",
    "Lapisannya hanya ada di memori karena folder berkas tidak bisa ditulisi. Simpan sendiri sebelum menutup QGIS.":
        "The layers are only in memory because the folder of the file cannot be written to. Save them yourself before closing QGIS.",
    "{n} lapisan ditambahkan": "{n} layers added",
    "{n} sel": "{n} cells",
    "{n} titik": "{n} points",
    "{n} bidang": "{n} areas",
    "1 sel": "1 cell",
    "1 titik": "1 point",
    "1 bidang": "1 area",
    "Tersimpan di {path}": "Saved in {path}",
    "Sumber dan cara hitung": "Sources and method",
    "Hasil SIK": "SIK results",
    "Buka hasil dashboard SIK": "Open results of the SIK dashboard",
    "Hasil dashboard SIK (*{x});;Semua berkas (*)": "SIK dashboard results (*{x});;All files (*)",
    "Berkas tidak bisa dibuka": "The file cannot be opened",
    "Wilayah: {t}": "Area: {t}",
    "Bahaya: {t}": "Hazard: {t}",
    "Dibuat: {t}": "Created: {t}",
    "Catatan: {t}": "Note: {t}",
    "Sumber data:": "Data sources:",
    "Cara hitung:": "Method:",
    "Berkas rusak: \"{t}\" bukan sel H3.": "Damaged file: \"{t}\" is not an H3 cell.",
    "Berkas rusak: warna lapisan tidak dikenali.": "Damaged file: unknown layer colour.",
    "Berkas rusak: kode lapisan \"{nama}\" tidak dikenali.": "Damaged file: unknown code of layer \"{nama}\".",
    "Lapisan \"{nama}\" berjenis \"{jenis}\", yang belum dikenal plugin ini. Perbarui plugin.": "Layer \"{nama}\" is of the kind \"{jenis}\", which this plugin does not know yet. Update the plugin.",
    "Berkas rusak: kolom lapisan \"{nama}\" tidak dikenali.": "Damaged file: unknown columns in layer \"{nama}\".",
    "Berkas rusak: jumlah kolom di lapisan \"{nama}\" tidak cocok.": "Damaged file: the number of columns in layer \"{nama}\" does not match.",
    "Berkas rusak: lapisan \"{nama}\" diwarnai menurut kolom yang tidak ada.": "Damaged file: layer \"{nama}\" is coloured by a column that does not exist.",
    "Gaya lapisan \"{nama}\" belum dikenal plugin ini. Perbarui plugin.": "This plugin does not know the style of layer \"{nama}\" yet. Update the plugin.",
    "Ini bukan berkas hasil dashboard SIK, atau unduhannya terpotong. Berkasnya berakhiran {x}.": "This is not a result file of the SIK dashboard, or the download was cut off. The file ends in {x}.",
    "Berkas terlalu besar untuk dibuka.": "The file is too large to open.",
    "Ini bukan berkas hasil dashboard SIK. Paket bahaya (.sik-h3.gz) diimpor di dashboard, bukan dibuka di sini.":
        "This is not a result file of the SIK dashboard. A hazard package (.sik-h3.gz) is imported in the dashboard, not opened here.",
    "Ini bukan berkas hasil dashboard SIK.": "This is not a result file of the SIK dashboard.",
    "Berkas ini memakai format versi {a}, plugin ini membaca versi {b}. Perbarui plugin.": "This file uses format version {a}, this plugin reads version {b}. Update the plugin.",
    "Berkas ini tidak berisi lapisan.": "This file holds no layers.",
    "Berkas rusak: isinya tidak lengkap.": "Damaged file: its content is not complete.",
}
_BALIK = {v: k for k, v in KAMUS.items()}

# The help beside the converter; {resolusi} is the table of cell sizes, the rest are colours and the version
BANTUAN = {
    "id": """
        <p style="color:{teks2};">Mengubah raster (<code>.tif</code>) menjadi grid heksagon <b>Uber H3</b>. Setiap piksel masuk ke satu sel H3, lalu nilainya dirata-ratakan per sel.</p>
        <p><b>Langkah</b></p>
        <ol style="color:{teks2};">
            <li>Pilih <b>layer raster</b> yang sudah ada di QGIS</li>
            <li>Atur <b>resolusi H3</b> (0-15): makin tinggi, makin rinci</li>
            <li>Klik <b>Proses</b></li>
            <li>Hasilnya <b>GeoJSON</b> (dengan geometri) atau <b>CSV</b> (titik pusat sel)</li>
        </ol>
        <p><b>Ukuran sel per resolusi</b></p>
        <table width="100%" cellspacing="0" cellpadding="3" style="font-size:11px;">
            <tr style="background:{lunak};"><th align="center">Res</th><th align="left">Panjang sisi</th><th align="left">Luas sel</th></tr>
            {resolusi}
        </table>
        <p style="color:{redup}; font-size:11px;">Resolusi 8-10 (berwarna) paling umum untuk analisis kebencanaan.</p>
        <p><b>Fitur</b></p>
        <ul style="color:{teks2};">
            <li>Piksel NoData dilewati otomatis</li>
            <li>Menyarankan resolusi menurut ukuran piksel raster</li>
            <li><b>Hierarki H3</b>: menggabungkan sel ke tingkat di atasnya, lengkap dengan warnanya</li>
            <li><b>PostgreSQL</b>: menyimpan h3_index dan nilai ke database</li>
        </ul>
        <p style="color:{redup}; font-size:11px;">Raster to H3 Converter v{versi}<br>Dewa Putu Adikarma Mandala<br>Library: Uber H3 v3 / v4</p>
    """,
    "en": """
        <p style="color:{teks2};">Converts a raster (<code>.tif</code>) to a hexagonal <b>Uber H3</b> grid. Every pixel falls into one H3 cell, then the values are averaged per cell.</p>
        <p><b>Steps</b></p>
        <ol style="color:{teks2};">
            <li>Choose a <b>raster layer</b> that is already in QGIS</li>
            <li>Set the <b>H3 resolution</b> (0-15): higher is more detailed</li>
            <li>Click <b>Process</b></li>
            <li>The output is <b>GeoJSON</b> (with geometry) or <b>CSV</b> (cell centres)</li>
        </ol>
        <p><b>Cell size per resolution</b></p>
        <table width="100%" cellspacing="0" cellpadding="3" style="font-size:11px;">
            <tr style="background:{lunak};"><th align="center">Res</th><th align="left">Edge length</th><th align="left">Cell area</th></tr>
            {resolusi}
        </table>
        <p style="color:{redup}; font-size:11px;">Resolutions 8-10 (coloured) are the most common for disaster analysis.</p>
        <p><b>Features</b></p>
        <ul style="color:{teks2};">
            <li>NoData pixels are skipped automatically</li>
            <li>Suggests a resolution from the pixel size of the raster</li>
            <li><b>H3 Hierarchy Builder</b>: aggregates cells to parent levels, colours included</li>
            <li><b>PostgreSQL</b>: stores h3_index and value in a database</li>
        </ul>
        <p style="color:{redup}; font-size:11px;">Raster to H3 Converter v{versi}<br>Dewa Putu Adikarma Mandala<br>Library: Uber H3 v3 / v4</p>
    """,
}
