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
        raise BerkasSalah("Berkas rusak: warna lapisan tidak dikenali.")
    return w


def _periksa_lapisan(lap):
    nama = lap["nama"]
    if not re.fullmatch(r"\w{1,30}", lap["id"]):  # becomes a table name of the GeoPackage
        raise BerkasSalah(f'Berkas rusak: kode lapisan "{nama}" tidak dikenali.')
    if lap["jenis"] not in JENIS:
        raise BerkasSalah(f'Lapisan "{nama}" berjenis "{lap["jenis"]}", yang belum dikenal plugin ini. Perbarui plugin.')
    for k in lap["kolom"]:
        if len(k) != 3 or k[1] not in TIPE or not re.fullmatch(r"\w{1,30}", k[0]):
            raise BerkasSalah(f'Berkas rusak: kolom lapisan "{nama}" tidak dikenali.')
    n = len(lap["kolom"]) + 1
    if any(len(r) != n for r in lap["isi"]):
        raise BerkasSalah(f'Berkas rusak: jumlah kolom di lapisan "{nama}" tidak cocok.')
    g = lap["gaya"]
    if g["jenis"] == "garis":
        _warna(g["warna"])
    elif g["jenis"] in ("kategori", "rentang"):
        if g["kolom"] not in [k[0] for k in lap["kolom"]]:
            raise BerkasSalah(f'Berkas rusak: lapisan "{nama}" diwarnai menurut kolom yang tidak ada.')
        for k in g["kelas"]:
            _warna(k[-1])
    else:
        raise BerkasSalah(f'Gaya lapisan "{nama}" belum dikenal plugin ini. Perbarui plugin.')


def baca_hasil(path):
    """The checked content of the file as a dict; BerkasSalah when it is something else, damaged or newer than this plugin."""
    try:
        with gzip.open(path, "rb") as f:
            mentah = f.read(MAKS_BYTE + 1)
    except (gzip.BadGzipFile, EOFError, zlib.error):
        raise BerkasSalah(f"Ini bukan berkas hasil dashboard SIK, atau unduhannya terpotong. Berkasnya berakhiran {EKSTENSI}.")
    if len(mentah) > MAKS_BYTE:
        raise BerkasSalah("Berkas terlalu besar untuk dibuka.")
    try:
        h = json.loads(mentah.decode("utf-8"))
    except ValueError:
        # the hazard packages of this plugin are also gzip files, going the other way
        raise BerkasSalah("Ini bukan berkas hasil dashboard SIK. Paket bahaya (.sik-h3.gz) diimpor di dashboard, bukan dibuka di sini.")
    if not isinstance(h, dict) or h.get("format") != FORMAT:
        raise BerkasSalah("Ini bukan berkas hasil dashboard SIK.")
    if h.get("versi") != VERSI:
        raise BerkasSalah(f"Berkas ini memakai format versi {h.get('versi')}, plugin ini membaca versi {VERSI}. Perbarui plugin.")
    try:
        if not h["lapisan"]:
            raise BerkasSalah("Berkas ini tidak berisi lapisan.")
        for lap in h["lapisan"]:
            _periksa_lapisan(lap)
        for k in ("judul", "wilayah", "bahaya", "dibuat", "catatan"):
            h[k] = str(h.get(k) or "")
        for k in ("sumber", "metode"):
            h[k] = [str(t) for t in h.get(k) or []]
    except BerkasSalah:
        raise
    except (KeyError, TypeError, IndexError):
        raise BerkasSalah("Berkas rusak: isinya tidak lengkap.")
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
    baris += [f"{l}: {t}" for l, t in (("Wilayah", h["wilayah"]), ("Bahaya", h["bahaya"]), ("Dibuat", waktu_wita(h["dibuat"]))) if t]
    if h["catatan"]:
        baris += ["", f"Catatan: {h['catatan']}"]
    if h["sumber"]:
        baris += ["", "Sumber data:"] + [f"- {t}" for t in h["sumber"]]
    if h["metode"]:
        baris += ["", "Cara hitung:"] + [f"- {t}" for t in h["metode"]]
    return "\n".join(baris)
