"""
Results of the SIK dashboard in QGIS: reads a "Hasil lengkap untuk QGIS" file (.sik-hasil.gz) that a login downloads from Analisis Detail or
Analisis gabungan. The file is written by client/src/lib/hasilQgis.js of the dashboard, which also describes its layout.

This half only reads and checks the file and needs neither QGIS nor h3; hasil_layer.py turns it into layers.
"""
import datetime
import gzip
import json
import re
import zlib

try:
    from .bahasa import tr
except ImportError:  # run on its own (tests)
    from bahasa import tr

EKSTENSI = ".sik-hasil.gz"
FORMAT = "sik-hasil"
VERSI = 1
MAKS_BYTE = 400_000_000  # unpacked: a damaged or hostile file must not fill the memory
JENIS = ("sel", "titik", "poligon")
TIPE = ("teks", "bulat", "desimal")


class BerkasSalah(ValueError):
    """The file cannot be used; the message is meant for the user."""


def _warna(w):
    if not isinstance(w, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", w):
        raise BerkasSalah(tr("Berkas rusak: warna lapisan tidak dikenali."))
    return w


def _periksa_lapisan(lap):
    nama = lap["nama"]
    if not re.fullmatch(r"\w{1,30}", lap["id"]):  # becomes a table name of the GeoPackage
        raise BerkasSalah(tr('Berkas rusak: kode lapisan "{nama}" tidak dikenali.', nama=nama))
    if lap["jenis"] not in JENIS:
        raise BerkasSalah(tr('Lapisan "{nama}" berjenis "{jenis}", yang belum dikenal plugin ini. Perbarui plugin.', nama=nama, jenis=lap["jenis"]))
    for k in lap["kolom"]:
        if len(k) != 3 or k[1] not in TIPE or not re.fullmatch(r"\w{1,30}", k[0]):
            raise BerkasSalah(tr('Berkas rusak: kolom lapisan "{nama}" tidak dikenali.', nama=nama))
    n = len(lap["kolom"]) + 1
    if any(len(r) != n for r in lap["isi"]):
        raise BerkasSalah(tr('Berkas rusak: jumlah kolom di lapisan "{nama}" tidak cocok.', nama=nama))
    g = lap["gaya"]
    if g["jenis"] == "garis":
        _warna(g["warna"])
    elif g["jenis"] in ("kategori", "rentang"):
        if g["kolom"] not in [k[0] for k in lap["kolom"]]:
            raise BerkasSalah(tr('Berkas rusak: lapisan "{nama}" diwarnai menurut kolom yang tidak ada.', nama=nama))
        for k in g["kelas"]:
            _warna(k[-1])
    else:
        raise BerkasSalah(tr('Gaya lapisan "{nama}" belum dikenal plugin ini. Perbarui plugin.', nama=nama))


def baca_hasil(path):
    """The checked content of the file as a dict; BerkasSalah when it is something else, damaged or newer than this plugin."""
    try:
        with gzip.open(path, "rb") as f:
            mentah = f.read(MAKS_BYTE + 1)
    except (gzip.BadGzipFile, EOFError, zlib.error):
        raise BerkasSalah(tr("Ini bukan berkas hasil dashboard SIK, atau unduhannya terpotong. Berkasnya berakhiran {x}.", x=EKSTENSI))
    if len(mentah) > MAKS_BYTE:
        raise BerkasSalah(tr("Berkas terlalu besar untuk dibuka."))
    try:
        h = json.loads(mentah.decode("utf-8"))
    except ValueError:
        # the hazard packages of this plugin are also gzip files, going the other way
        raise BerkasSalah(tr("Ini bukan berkas hasil dashboard SIK. Paket bahaya (.sik-h3.gz) diimpor di dashboard, bukan dibuka di sini."))
    if not isinstance(h, dict) or h.get("format") != FORMAT:
        raise BerkasSalah(tr("Ini bukan berkas hasil dashboard SIK."))
    if h.get("versi") != VERSI:
        raise BerkasSalah(tr("Berkas ini memakai format versi {a}, plugin ini membaca versi {b}. Perbarui plugin.", a=h.get("versi"), b=VERSI))
    try:
        if not h["lapisan"]:
            raise BerkasSalah(tr("Berkas ini tidak berisi lapisan."))
        for lap in h["lapisan"]:
            _periksa_lapisan(lap)
        for k in ("judul", "wilayah", "bahaya", "dibuat", "catatan"):
            h[k] = str(h.get(k) or "")
        for k in ("sumber", "metode"):
            h[k] = [str(t) for t in h.get(k) or []]
    except BerkasSalah:
        raise
    except (KeyError, TypeError, IndexError):
        raise BerkasSalah(tr("Berkas rusak: isinya tidak lengkap."))
    return h


def waktu_wita(iso):
    """"2026-12-22T11:10:29.836Z" -> "22-12-2026 19:10 WITA"; anything else is shown as it is."""
    try:
        t = datetime.datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S") + datetime.timedelta(hours=8)
    except ValueError:
        return iso
    return t.strftime("%d-%m-%Y %H:%M WITA")


def keterangan(h):
    """The text shown after opening and kept in each layer's metadata: area, sources, method, caveats."""
    baris = [h["judul"]]
    baris += [tr(l, t=t) for l, t in (("Wilayah: {t}", h["wilayah"]), ("Bahaya: {t}", h["bahaya"]), ("Dibuat: {t}", waktu_wita(h["dibuat"]))) if t]
    if h["catatan"]:
        baris += ["", tr("Catatan: {t}", t=h["catatan"])]
    if h["sumber"]:
        baris += ["", tr("Sumber data:")] + [f"- {t}" for t in h["sumber"]]
    if h["metode"]:
        baris += ["", tr("Cara hitung:")] + [f"- {t}" for t in h["metode"]]
    return "\n".join(baris)
