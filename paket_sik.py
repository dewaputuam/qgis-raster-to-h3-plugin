"""
Paket SIK: one hazard raster as a compact H3 grid for the SIK dashboard (Kelola Data > Model Data Bahaya > Impor paket H3).

This module does not import QGIS, so it can be tested and run on its own; paket_dialog.py is its window in QGIS.

What it does
  1. Every pixel is classified (Rendah / Sedang / Tinggi, or tidak terpapar) with the same rules as the dashboard.
  2. Every pixel votes in the H3 cell it falls in. Pixels larger than about a third of a cell are first split into k x k equal parts,
     otherwise most small cells would hold one pixel centre or none. (Where a whole neighbourhood has one class the outcome is
     certain, so those pixels vote unsplit: only the cell's value is a little coarser there.) NoData and "tidak terpapar" vote too: without them any cell
     that touches the hazard would count as hazard.
  3. The class with the most votes wins; a tie goes to the higher class. The cell's value (0-1) is the mean of the winning votes,
     so it always lies inside the cell's class.
  4. Seven sibling cells of one class become their parent cell, again and again up to `res_kasar`: only the edges between classes
     keep the finest cells. This never changes a class, and is what makes the file small.

The file: gzip text. Line 1 is "#" + JSON (the description), line 2 the column names, then one line per cell: h3,res,kelas,nilai.
Cells that are not in the file are "tidak terpapar / tanpa data".
"""
import datetime
import gzip
import hashlib
import json
import math
import os

import numpy as np

try:
    from . import h3_compat as h3c
    from .bahasa import bil, tr, versi
except ImportError:  # run on its own (tests)
    import h3_compat as h3c
    from bahasa import bil, tr, versi

FORMAT = "sik-h3-bahaya"
VERSI = 1
EKSTENSI = ".sik-h3.gz"
KELAS = ["Tidak terpapar", "Rendah", "Sedang", "Tinggi"]
KOLOM = "h3,res,kelas,nilai"

# The dashboard's hazard keys (server/lib/inarisk.js HAZARD_LAYERS)
JENIS = [
    ("banjir", "Banjir"),
    ("banjir_bandang", "Banjir Bandang"),
    ("cuaca_ekstrim", "Cuaca Ekstrem"),
    ("gelombang_abrasi", "Gelombang Ekstrem & Abrasi"),
    ("gempabumi", "Gempa Bumi"),
    ("karhutla", "Kebakaran Hutan & Lahan"),
    ("kekeringan", "Kekeringan"),
    ("gunungapi", "Letusan Gunung Api"),
    ("likuefaksi", "Likuefaksi"),
    ("tanah_longsor", "Tanah Longsor"),
    ("tsunami", "Tsunami"),
]

SUARA_PER_SEL = 12  # votes a finest cell should get on average
K_MAKS = 16
BLOK_SUARA = 3_000_000
# class bounds of the 0-1 index in 1/10000 (dashboard classifyValue: < 0.3333 Rendah, < 0.6666 Sedang, else Tinggi)
IDX_MIN = np.array([0, 1, 3333, 6666], dtype=np.int64)
IDX_MAKS = np.array([0, 3332, 6665, 10000], dtype=np.int64)


class Dibatalkan(Exception):
    """The user pressed Batal."""


# ---------------- class rules ----------------

def aturan_indeks():
    """The raster already holds the 0-1 index of BNPB InaRISK. 0 means no hazard there: outside the zone, not class Rendah."""
    return {
        "indeks": True, "arah": "naik", "nodata": [],
        "tidakTerpapar": {"aktif": True, "nilai": 0, "inklusif": True},
        "batas": [{"nilai": 0.3333, "inklusif": True}, {"nilai": 0.6666, "inklusif": True}],
    }


def aturan_kelas123():
    """The raster holds classes: 1 Rendah, 2 Sedang, 3 Tinggi (0 = tidak terpapar)."""
    return aturan_batas(1.5, 2.5, tidak_terpapar=0.5)


def aturan_batas(rendah_sedang, sedang_tinggi, arah="naik", tidak_terpapar=0, tt_inklusif=True,
                 inklusif1=True, inklusif2=False, nodata=()):
    """Raw values with their own class bounds - the same fields as the dashboard's profil.json. tidak_terpapar=None: no such bound."""
    return {
        "indeks": False, "arah": arah, "nodata": [float(n) for n in nodata],
        "tidakTerpapar": {"aktif": tidak_terpapar is not None, "nilai": 0 if tidak_terpapar is None else float(tidak_terpapar), "inklusif": bool(tt_inklusif)},
        "batas": [{"nilai": float(rendah_sedang), "inklusif": bool(inklusif1)}, {"nilai": float(sedang_tinggi), "inklusif": bool(inklusif2)}],
    }


def periksa_aturan(a):
    """Problems that keep a rule from being used (empty = usable); the same checks as the dashboard."""
    galat = []
    b1, b2 = a["batas"][0]["nilai"], a["batas"][1]["nilai"]
    naik = a["arah"] != "turun"
    if not (math.isfinite(b1) and math.isfinite(b2)):
        return [tr("Batas kelas belum lengkap.")]
    if (b2 <= b1) if naik else (b2 >= b1):
        galat.append(tr("Batas Sedang-Tinggi harus lebih besar dari batas Rendah-Sedang.") if naik
                     else tr("Untuk arah turun, batas Sedang-Tinggi harus lebih kecil dari batas Rendah-Sedang."))
    t = a["tidakTerpapar"]
    if t["aktif"] and ((t["nilai"] >= b1) if naik else (t["nilai"] <= b1)):
        galat.append(tr('Nilai "tidak terpapar" harus lebih kecil dari batas Rendah-Sedang.') if naik
                     else tr('Untuk arah turun, nilai "tidak terpapar" harus lebih besar dari batas Rendah-Sedang.'))
    return galat


def kelas_dan_indeks(v, a, nodata=None):
    """
    Class (0 tidak terpapar, 1, 2, 3) and 0-1 index of raw values. The arithmetic of classOfRaw/indexOfRaw in the dashboard's
    server/lib/hazardModels.js, so a pixel gets the class it would get there.
    """
    v = np.asarray(v, dtype=np.float64)
    sah = np.isfinite(v)
    with np.errstate(invalid="ignore"):
        sah &= np.abs(v) <= 1e30
        if nodata is not None and np.isfinite(nodata):
            sah &= v != nodata
        for n in a["nodata"]:
            sah &= v != n
        kls = np.zeros(v.shape, dtype=np.uint8)
        idx = np.zeros(v.shape, dtype=np.float64)
        if a["indeks"]:
            sah &= (v > 0) & (v <= 1.01)  # rasters exist whose NoData background is not tagged; 0 = outside the zone
            kls[sah] = 1
            kls[sah & (v >= 0.3333)] = 2
            kls[sah & (v >= 0.6666)] = 3
            idx[sah] = np.clip(v[sah], 0, 1)
            return kls, idx
        s = -1.0 if a["arah"] == "turun" else 1.0
        x = s * np.where(sah, v, 0)
        b1, b2, t = s * a["batas"][0]["nilai"], s * a["batas"][1]["nilai"], a["tidakTerpapar"]
        lebar = (b2 - b1) or 1.0
        lo = s * t["nilai"] if t["aktif"] else b1 - lebar
        hi = b2 + lebar
        if t["aktif"]:
            sah &= ~((x <= lo) if t["inklusif"] else (x < lo))
        sedang = sah & ((x >= b1) if a["batas"][0]["inklusif"] else (x > b1))
        tinggi = sah & ((x >= b2) if a["batas"][1]["inklusif"] else (x > b2))
        kls[sah] = 1
        kls[sedang] = 2
        kls[tinggi] = 3
        r = kls == 1
        idx[r] = 0.01 + 0.32 * np.clip((x[r] - lo) / ((b1 - lo) or 1.0), 0, 1)
        m = kls == 2
        idx[m] = 0.34 + 0.32 * np.clip((x[m] - b1) / lebar, 0, 1)
        g = kls == 3
        idx[g] = 0.67 + 0.33 * np.clip((x[g] - b2) / ((hi - b2) or 1.0), 0, 1)
    return kls, idx


# ---------------- cells as numbers ----------------

def induk(sel, res_induk):
    """Parent cells (uint64 array) - the bit layout of an H3 index, so a million cells take milliseconds."""
    sel = np.asarray(sel, dtype=np.uint64)
    isi = np.uint64((1 << (3 * (15 - res_induk))) - 1)
    return (sel & ~np.uint64(0xF << 52)) | np.uint64(res_induk << 52) | isi


def resolusi(sel):
    return ((np.asarray(sel, dtype=np.uint64) >> np.uint64(52)) & np.uint64(0xF)).astype(np.int64)


def _titik_ke_sel(lat, lng, res):
    n = len(lat)
    f = h3c.int_titik
    return np.fromiter((f(a, b, res) for a, b in zip(lat.tolist(), lng.tolist())), dtype=np.uint64, count=n)


def _gabung(kunci, *bobot):
    """Sum of each weight per distinct key."""
    u, balik = np.unique(kunci, return_inverse=True)
    balik = balik.reshape(-1)
    return (u, *(np.bincount(balik, weights=b, minlength=len(u)) for b in bobot))


def mayoritas(sel, kls, n, jumlah_idx):
    """
    From votes per (cell, class) to one class per cell: most votes, a tie goes to the higher class.
    Returns (cells, class, index in 1/10000), without the cells won by "tidak terpapar".
    """
    urut = np.lexsort((kls, n, sel))
    sel, kls, n, jumlah_idx = sel[urut], kls[urut], n[urut], jumlah_idx[urut]
    akhir = np.ones(len(sel), dtype=bool)
    akhir[:-1] = sel[1:] != sel[:-1]
    ambil = akhir & (kls > 0)
    return sel[ambil], kls[ambil].astype(np.uint8), _ke_kelas(jumlah_idx[ambil] / n[ambil], kls[ambil])


def _ke_kelas(idx, kls):
    i = np.rint(np.asarray(idx) * 10000).astype(np.int64)
    return np.clip(i, IDX_MIN[kls], IDX_MAKS[kls])


def ringkas(sel, kls, idx, res_halus, res_kasar):
    """Seven siblings of one class -> their parent (value = their mean), level by level. Returns the same three arrays."""
    jadi = []
    for res in range(res_halus, res_kasar, -1):
        if not len(sel):
            break
        p = induk(sel, res - 1)
        u, balik = np.unique(p, return_inverse=True)
        balik = balik.reshape(-1)
        n = np.bincount(balik, minlength=len(u))
        jk = np.bincount(balik, weights=kls, minlength=len(u))
        jk2 = np.bincount(balik, weights=kls.astype(np.float64) ** 2, minlength=len(u))
        rata = np.bincount(balik, weights=idx, minlength=len(u)) / np.maximum(n, 1)
        # all the same class: n * sum(k^2) == sum(k)^2 (exact in doubles for these small whole numbers)
        satu = (n == 7) & (n * jk2 == jk ** 2)
        tetap = ~satu[balik]
        jadi.append((sel[tetap], kls[tetap], idx[tetap]))
        kls = np.rint(jk[satu] / 7).astype(np.uint8)
        idx = _ke_kelas(rata[satu] / 10000, kls)
        sel = u[satu]
    jadi.append((sel, kls, idx))
    return tuple(np.concatenate([j[i] for j in jadi]) for i in range(3))


# ---------------- raster ----------------

def _pelebar(mask, m):
    """Mask grown by m pixels in every direction (square)."""
    for sumbu in (0, 1):
        n = mask.shape[sumbu]
        kum = np.concatenate([np.zeros_like(np.take(mask, [0], sumbu), dtype=np.int32), np.cumsum(mask, axis=sumbu, dtype=np.int32)], axis=sumbu)
        i = np.arange(n)
        mask = (np.take(kum, np.minimum(i + m + 1, n), sumbu) - np.take(kum, np.maximum(i - m, 0), sumbu)) > 0
    return mask


def _seragam(kls, m):
    """Hazard pixels whose neighbours within m pixels are all of the same class."""
    hasil = np.zeros(kls.shape, dtype=bool)
    for c in (1, 2, 3):
        sama = kls == c
        if sama.any():
            hasil |= ~_pelebar(~sama, m)
    return hasil


def _ke_wgs84(crs):
    """(x, y) arrays of the raster's CRS -> (lng, lat). None = already lat/lng."""
    if crs is None:
        raise ValueError(tr("Raster tidak punya sistem koordinat (CRS). Isi dulu CRS-nya di QGIS."))
    if crs.to_epsg() == 4326:
        return None
    from rasterio.warp import transform

    def f(x, y):
        lng, lat = transform(crs, "EPSG:4326", x, y)
        return np.asarray(lng, dtype=np.float64), np.asarray(lat, dtype=np.float64)
    return f


def info_raster(path):
    """Size, pixel size in metres and corner box (lat/lng) of a raster - also used by the window before anything is computed."""
    import rasterio
    with rasterio.open(path) as src:
        tf, ubah = src.transform, _ke_wgs84(src.crs)
        c, r = src.width / 2, src.height / 2
        xy = np.array([tf * p for p in ((c, r), (c + 1, r), (c, r + 1))])
        tepi = np.array([tf * p for p in ((0, 0), (src.width, 0), (0, src.height), (src.width, src.height), (c, 0), (c, src.height), (0, r), (src.width, r))])
        if ubah:
            xy = np.column_stack(ubah(xy[:, 0], xy[:, 1]))
            tepi = np.column_stack(ubah(tepi[:, 0], tepi[:, 1]))
        # metres on the sphere H3 measures its cells on, so hectares of the raster and of the grid can be compared
        m_lat, m_lng = 111195.0, 111195.0 * math.cos(math.radians(xy[0, 1]))
        a = (xy[1] - xy[0]) * (m_lng, m_lat)
        b = (xy[2] - xy[0]) * (m_lng, m_lat)
        luas = abs(a[0] * b[1] - a[1] * b[0])
        return {
            "lebar": src.width, "tinggi": src.height, "band": src.count, "nodata": src.nodata,
            "epsg": src.crs.to_epsg() if src.crs else None, "luasPiksel": luas, "pikselM": math.sqrt(luas),
            "lat": float(xy[0, 1]), "lng": float(xy[0, 0]),
            "bbox": [float(tepi[:, 0].min()), float(tepi[:, 1].min()), float(tepi[:, 0].max()), float(tepi[:, 1].max())],
        }


def saran_res(piksel_m):
    """Finest resolution worth using: res 11 cells are about 45 m wide, res 10 about 120 m, res 9 about 310 m."""
    return 11 if piksel_m <= 60 else 10 if piksel_m <= 160 else 9


def sidik_berkas(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hitung_sel(path, aturan, res_halus=11, res_kasar=9, band=1, log=None, progres=None, batal=None):
    """The grid of one raster: (cells uint64, class uint8, index 1/10000 int64, summary dict)."""
    import rasterio
    from rasterio.windows import Window
    log = log or (lambda s: None)
    progres = progres or (lambda p: None)
    batal = batal or (lambda: False)
    galat = periksa_aturan(aturan)
    if galat:
        raise ValueError(" ".join(galat))
    if not (7 <= res_kasar <= res_halus <= 11):
        raise ValueError(tr("Resolusi H3 harus 7 sampai 11."))
    info = info_raster(path)
    if not 1 <= band <= info["band"]:
        raise ValueError(tr("Raster ini hanya punya {n} band.", n=info["band"]))
    luas_sel = h3c.int_luas(h3c.int_titik(info["lat"], info["lng"], res_halus), unit="m^2")
    k = int(min(K_MAKS, max(1, math.ceil(math.sqrt(SUARA_PER_SEL * info["luasPiksel"] / luas_sel)))))
    # a cell reaches at most one cell width past the hazard's edge: only pixels that near can change its majority
    m = int(math.ceil(2.4 * math.sqrt(luas_sel) / info["pikselM"])) + 1
    # inside a uniform area: just enough parts that every cell still holds at least one centre (part diagonal < cell width)
    kd = min(k, int(math.ceil(1.5 * info["pikselM"] / (1.07 * math.sqrt(luas_sel)))))
    log(tr("Piksel ±{m} m, sel terkecil res {r} (±{luas} m²); tiap piksel dibagi {k}×{k}.", m=bil(info["pikselM"]), r=res_halus, luas=bil(luas_sel), k=k))

    bagian = []
    with rasterio.open(path) as src:
        W, H, tf, nod, ubah = src.width, src.height, src.transform, src.nodata, _ke_wgs84(src.crs)
        baris = max(8, int(BLOK_SUARA / (k * k * W)))
        for r0 in range(0, H, baris):
            if batal():
                raise Dibatalkan()
            r1 = min(H, r0 + baris)
            a0, a1 = max(0, r0 - m), min(H, r1 + m)
            kls, idx = kelas_dan_indeks(src.read(band, window=Window(0, a0, W, a1 - a0)), aturan, nod)
            if kls.any():
                dekat = _pelebar(kls > 0, m)[r0 - a0:r1 - a0]
                kt, it = kls[r0 - a0:r1 - a0], idx[r0 - a0:r1 - a0]
                dalam = _seragam(kls, m)[r0 - a0:r1 - a0] if kd < k else np.zeros(kt.shape, dtype=bool)
                for pilih, bagi in ((dekat & ~dalam, k), (dalam, kd)):
                    rr, cc = np.nonzero(pilih)
                    if not len(rr):
                        continue
                    kv, iv, bobot = kt[rr, cc].astype(np.uint64), it[rr, cc], (k / bagi) ** 2
                    geser = (np.arange(bagi) + 0.5) / bagi
                    for sr in geser:
                        for sc in geser:
                            if batal():
                                raise Dibatalkan()
                            c, r = cc + sc, rr + r0 + sr
                            x, y = tf.a * c + tf.b * r + tf.c, tf.d * c + tf.e * r + tf.f
                            lng, lat = ubah(x, y) if ubah else (x, y)
                            sel = _titik_ke_sel(lat, lng, res_halus)
                            # the last bits of a cell coarser than res 15 are always 1: room for the class
                            bagian.append(_gabung((sel & ~np.uint64(3)) | kv, np.full(len(sel), bobot), iv * bobot))
            progres(int(85 * r1 / H))
    if not bagian:
        raise ValueError(tr("Tidak ada piksel yang masuk kelas bahaya. Periksa jenis nilai dan batas kelasnya."))
    kunci, n, jumlah = _gabung(np.concatenate([b[0] for b in bagian]), np.concatenate([b[1] for b in bagian]), np.concatenate([b[2] for b in bagian]))
    kls = (kunci & np.uint64(3)).astype(np.int64)
    sel = kunci | np.uint64(3)
    # hectares of the raster itself, from the same votes, to compare the grid with
    suara_ha = np.bincount(kls, weights=n, minlength=4) * info["luasPiksel"] / (k * k) / 10000
    s, kc, ic = mayoritas(sel, kls, n, jumlah)
    if not len(s):
        raise ValueError(tr("Tidak ada sel yang mayoritasnya bahaya."))
    asli = len(s)
    s, kc, ic = ringkas(s, kc, ic, res_halus, res_kasar)
    progres(90)
    urut = np.argsort(s)  # the resolution is in the high bits: coarse cells first, neighbours close together
    s, kc, ic = s[urut], kc[urut], ic[urut]
    luas = np.fromiter((h3c.int_luas(x, unit="m^2") for x in s.tolist()), dtype=np.float64, count=len(s))
    ha = np.bincount(kc, weights=luas, minlength=4) / 10000
    rs = resolusi(s)
    ringkasan = {
        "jumlah": int(len(s)), "jumlahTanpaRingkas": int(asli),
        "perRes": {str(r): int((rs == r).sum()) for r in range(res_kasar, res_halus + 1)},
        "kelasHa": {KELAS[i]: round(float(ha[i]), 1) for i in (1, 2, 3)},
        "kelasHaRaster": {KELAS[i]: round(float(suara_ha[i]), 1) for i in (1, 2, 3)},
        "bagiPiksel": k, "info": info,
    }
    return s, kc, ic, ringkasan


# ---------------- the file ----------------

def tulis_paket(keluaran, sel, kls, idx, ket):
    """Writes next to the target first, so a failed run never leaves half a package under the final name."""
    res = resolusi(sel)
    sementara = keluaran + ".tmp"
    with open(sementara, "wb") as f, gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=f, mtime=0) as g:
        g.write(("#" + json.dumps(ket, ensure_ascii=False, separators=(",", ":")) + "\n" + KOLOM + "\n").encode("utf-8"))
        for i in range(0, len(sel), 100_000):
            j = i + 100_000
            g.write("".join(f"{s:x},{r},{k},{n / 10000:.4f}\n" for s, r, k, n in
                            zip(sel[i:j].tolist(), res[i:j].tolist(), kls[i:j].tolist(), idx[i:j].tolist())).encode("ascii"))
    os.replace(sementara, keluaran)


def baca_paket(path):
    """(description, cells, class, index 1/10000) of a package."""
    with gzip.open(path, "rt", encoding="utf-8") as g:
        kepala = g.readline()
        if not kepala.startswith("#{"):
            raise ValueError(tr("Bukan paket SIK H3."))
        ket = json.loads(kepala[1:])
        if ket.get("format") != FORMAT:
            raise ValueError(tr("Bukan paket SIK H3."))
        g.readline()
        sel, kls, idx = [], [], []
        for baris in g:
            a, _, c, d = baris.rstrip("\n").split(",")
            sel.append(int(a, 16))
            kls.append(int(c))
            idx.append(int(round(float(d) * 10000)))
    return ket, np.array(sel, dtype=np.uint64), np.array(kls, dtype=np.uint8), np.array(idx, dtype=np.int64)


def buat_paket(path_raster, keluaran, jenis, nama, aturan, sumber="", tanggal="", satuan="", keterangan="",
               res_halus=None, res_kasar=9, band=1, log=None, progres=None, batal=None):
    """Raster file -> package file. Returns the description written in the package."""
    log = log or (lambda s: None)
    if jenis not in dict(JENIS):
        raise ValueError(tr("Jenis bahaya tidak dikenal."))
    nama = " ".join(str(nama or "").split())[:160]
    if not nama:
        raise ValueError(tr("Nama model wajib diisi."))
    if res_halus is None:
        res_halus = saran_res(info_raster(path_raster)["pikselM"])
    sel, kls, idx, r = hitung_sel(path_raster, aturan, res_halus, min(res_kasar, res_halus), band, log, progres, batal)
    info = r["info"]
    log(tr("Menghitung sidik raster…"))
    ket = {
        "format": FORMAT, "versi": VERSI, "jenis": jenis, "nama": nama, "sumber": str(sumber or "").strip()[:160],
        "tanggal": str(tanggal or "").strip()[:40], "satuan": str(satuan or "").strip()[:24], "keterangan": str(keterangan or "").strip()[:600],
        "aturan": aturan, "statistik": "mayoritas", "resHalus": res_halus, "resKasar": min(res_kasar, res_halus),
        "jumlah": r["jumlah"], "perRes": r["perRes"], "kelasHa": r["kelasHa"], "kelasHaRaster": r["kelasHaRaster"],
        "bbox": [round(x, 5) for x in info["bbox"]],
        # the file name only: a full path would carry the name of the person's computer account
        "raster": {"nama": os.path.basename(path_raster)[:160], "sidik": sidik_berkas(path_raster), "pikselM": round(info["pikselM"], 1),
                   "epsg": info["epsg"], "lebar": info["lebar"], "tinggi": info["tinggi"], "band": band},
        "dibuat": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "pembuat": f"Raster to H3 Converter {versi()}",
    }
    tulis_paket(keluaran, sel, kls, idx, ket)
    if progres:
        progres(100)
    log(tr("{a} sel res {r} diringkas menjadi {b} sel; ukuran berkas {k} KB.", a=bil(r["jumlahTanpaRingkas"]), r=res_halus, b=bil(r["jumlah"]), k=bil(os.path.getsize(keluaran) / 1024)))
    for i in (3, 2, 1):
        log(tr("{kelas}: grid {a} ha, raster {b} ha", kelas=tr(KELAS[i]), a=bil(r["kelasHa"][KELAS[i]]), b=bil(r["kelasHaRaster"][KELAS[i]])))
    return ket
