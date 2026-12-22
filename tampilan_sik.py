"""The look of the SIK dashboard for every window of the plugin: logo, colours (light and dark, following QGIS), typeface, cards and buttons."""
import configparser
import os

from qgis.PyQt.QtCore import QEvent, QSize, Qt
from qgis.PyQt.QtGui import QFontDatabase, QIcon
from qgis.PyQt.QtSvg import QSvgWidget
from qgis.core import QgsSettings
from qgis.PyQt.QtWidgets import (
    QApplication, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget
)

AKAR = os.path.dirname(os.path.abspath(__file__))

# client/src/theme.js of the dashboard, its oklch values as hex
TERANG = dict(nama="terang", latar="#eff2f6", kartu="#f8fafd", kepala="#f8fafd", teks="#141b24", teks2="#3b434d", redup="#5c646f", garis="#dbdee2", garis2="#ced1d5",
              aksen="#2a5885", utama="#01345e", utama_sorot="#0a4475", di_utama="#f8fafd", isian="#ffffff", lunak="#e1e9f2", lunak_sorot="#c9daeb", awas="#8a4600", awas_latar="#f6ecda")
GELAP = dict(nama="gelap", latar="#0a0d13", kartu="#11161e", kepala="#11161e", teks="#e2e5e8", teks2="#acb2b9", redup="#8c96a1", garis="#282e38", garis2="#343e4d",
             aksen="#65bdff", utama="#5dc3ff", utama_sorot="#6ed4ff", di_utama="#0a0d13", isian="#131921", lunak="#1b2433", lunak_sorot="#1b3356", awas="#f0b45f", awas_latar="#2b2214")


def berkas(nama):
    return os.path.join(AKAR, "gambar", nama)


def ikon(nama="ikon"):
    return QIcon(berkas(nama + ".svg"))


def versi():
    """From metadata.txt, so that no window can show an old number."""
    c = configparser.ConfigParser(interpolation=None)
    c.read(os.path.join(AKAR, "metadata.txt"), encoding="utf-8")
    return c.get("general", "version", fallback="?")


SETELAN = "sik/mode"  # "terang" or "gelap" when chosen with the button; absent: follow QGIS


def tema_qgis():
    return GELAP if QApplication.palette().window().color().lightness() < 128 else TERANG


def tema():
    """The mode chosen with the button in the header, otherwise light or dark as QGIS itself is now."""
    return {"terang": TERANG, "gelap": GELAP}.get(QgsSettings().value(SETELAN, ""), tema_qgis())


def ganti_mode():
    """The other mode, remembered for next time and applied to every open window. Back at the mode of QGIS the choice is forgotten, so the windows follow QGIS again."""
    t = TERANG if tema() is GELAP else GELAP
    if t is tema_qgis():
        QgsSettings().remove(SETELAN)
    else:
        QgsSettings().setValue(SETELAN, t["nama"])
    for w in QApplication.topLevelWidgets():
        if isinstance(w, Jendela):
            w.terapkan()


_huruf = None


def huruf():
    """Loads Inter once; "" when it cannot be loaded, then the windows keep the typeface of QGIS."""
    global _huruf
    if _huruf is None:
        nomor = [QFontDatabase.addApplicationFont(berkas(f"Inter-{n}.ttf")) for n in ("Regular", "Bold")]
        _huruf = "Inter" if min(nomor) >= 0 else ""
    return _huruf


def gaya(t):
    gambar = lambda n: 'url("' + berkas(f"{n}-{t['nama']}.svg").replace("\\", "/") + '")'
    keluarga = f'font-family: "{huruf()}";' if huruf() else ""
    return f"""
    QWidget {{ {keluarga} font-size: 13px; color: {t['teks']}; }}
    QDialog, QMessageBox {{ background: {t['latar']}; }}
    QLabel, QCheckBox {{ background: transparent; }}
    QScrollArea, #gulungan {{ background: transparent; border: none; }}
    #kepala {{ background: {t['kepala']}; border: none; border-bottom: 1px solid {t['garis']}; }}
    #kaki {{ background: {t['kepala']}; border: none; border-top: 1px solid {t['garis']}; }}
    #garisLogo {{ background: {t['garis2']}; border: none; }}
    #judul {{ font-size: 15px; font-weight: 700; }}
    #subjudul, QLabel[peran="redup"] {{ font-size: 12px; color: {t['redup']}; }}
    QLabel[peran="label"] {{ font-size: 12px; font-weight: 700; color: {t['teks2']}; }}
    QLabel[peran="angka"] {{ font-size: 15px; font-weight: 700; color: {t['utama']}; }}
    QLabel[peran="awas"] {{ font-size: 12px; color: {t['awas']}; background: {t['awas_latar']}; border-radius: 8px; padding: 8px 10px; }}
    QFrame[peran="kartu"] {{ background: {t['kartu']}; border: 1px solid {t['garis']}; border-radius: 14px; }}
    QLabel[peran="judulKartu"] {{ font-size: 13px; font-weight: 700; }}
    QLineEdit, QComboBox, QSpinBox {{ background: {t['isian']}; border: 1px solid {t['garis2']}; border-radius: 9px; padding: 5px 10px; min-height: 20px;
        selection-background-color: {t['utama']}; selection-color: {t['di_utama']}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {t['aksen']}; }}
    QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: {t['redup']}; background: {t['lunak']}; }}
    QComboBox {{ padding-left: 12px; }}
    QComboBox::drop-down {{ border: none; width: 28px; }}
    QComboBox::down-arrow {{ image: {gambar('bawah')}; width: 14px; height: 14px; }}
    QComboBox QAbstractItemView {{ background: {t['kartu']}; border: 1px solid {t['garis2']}; padding: 4px; outline: none;
        selection-background-color: {t['utama']}; selection-color: {t['di_utama']}; }}
    QSpinBox::up-button, QSpinBox::down-button {{ border: none; background: transparent; width: 24px; }}
    QSpinBox::up-arrow {{ image: {gambar('atas')}; width: 12px; height: 12px; }}
    QSpinBox::down-arrow {{ image: {gambar('bawah')}; width: 12px; height: 12px; }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {t['redup']}; border-radius: 5px; background: {t['isian']}; }}
    QCheckBox::indicator:checked {{ background: {t['utama']}; border-color: {t['utama']}; image: {gambar('centang')}; }}
    QCheckBox::indicator:focus {{ border: 1px solid {t['aksen']}; }}
    QCheckBox:disabled {{ color: {t['redup']}; }}
    QTextEdit, QTextBrowser {{ background: {t['isian']}; border: 1px solid {t['garis']}; border-radius: 10px; padding: 6px 8px; font-size: 12px; color: {t['teks2']};
        selection-background-color: {t['utama']}; selection-color: {t['di_utama']}; }}
    QTextBrowser[peran="bantuan"], QTextBrowser[peran="keterangan"] {{ background: transparent; border: none; padding: 0; }}
    QPushButton {{ background: {t['kartu']}; border: 1px solid {t['garis2']}; border-radius: 16px; padding: 6px 16px; min-height: 18px; font-weight: 700; }}
    QPushButton:hover {{ background: {t['lunak']}; }}
    QPushButton:pressed {{ background: {t['lunak_sorot']}; }}
    QPushButton:focus {{ border: 1px solid {t['aksen']}; }}
    QPushButton:disabled {{ color: {t['redup']}; background: {t['lunak']}; border-color: {t['garis']}; }}
    QPushButton[peran="utama"] {{ background: {t['utama']}; border-color: {t['utama']}; color: {t['di_utama']}; }}
    QPushButton[peran="utama"]:hover {{ background: {t['utama_sorot']}; }}
    QPushButton[peran="utama"]:focus {{ border: 2px solid {t['aksen']}; padding: 5px 15px; }}
    QPushButton[peran="utama"]:disabled {{ color: {t['redup']}; background: {t['lunak']}; border-color: {t['garis']}; }}
    QPushButton[peran="ikon"] {{ background: transparent; border-radius: 8px; padding: 0; }}
    QPushButton[peran="ikon"]:hover {{ background: {t['lunak']}; }}
    QProgressBar {{ background: {t['lunak']}; border: none; border-radius: 4px; min-height: 8px; max-height: 8px; }}
    QProgressBar::chunk {{ background: {t['utama']}; border-radius: 4px; }}
    QSlider {{ min-height: 22px; background: transparent; }}
    QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {t['lunak_sorot']}; }}
    QSlider::sub-page:horizontal {{ height: 6px; border-radius: 3px; background: {t['utama']}; }}
    QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0; border-radius: 9px; background: {t['kartu']}; border: 2px solid {t['utama']}; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t['garis2']}; border-radius: 3px; min-height: 28px; }}
    QScrollBar::handle:vertical:hover {{ background: {t['redup']}; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; border: none; width: 0; height: 0; }}
    QToolTip {{ background: {t['teks']}; color: {t['latar']}; border: none; padding: 4px 8px; }}
    """


def label(teks, peran="", bungkus=False):
    w = QLabel(teks)
    if peran:
        w.setProperty("peran", peran)
    w.setWordWrap(bungkus)
    return w


def tombol(teks, utama=False):
    w = QPushButton(teks)
    if utama:
        w.setProperty("peran", "utama")
        w.setDefault(True)
    else:
        w.setAutoDefault(False)
    w.setCursor(Qt.PointingHandCursor)
    return w


def batang():
    w = QProgressBar()
    w.setTextVisible(False)  # the bar is thin, as in the dashboard; the log says what is being done
    return w


def formulir(induk=None):
    """Form whose fields take the full width on every system (macOS would keep them small)."""
    f = QFormLayout(induk) if induk else QFormLayout()
    f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
    f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    f.setHorizontalSpacing(14)
    f.setVerticalSpacing(8)
    return f


class Jendela(QDialog):
    """Header with the SIK logo and the light/dark button, a scrolling middle (self.isi) and a footer for the buttons (self.kaki)."""

    def __init__(self, judul, subjudul="", induk=None, lebar=640):
        super().__init__(induk)
        self._saat_tema = []
        self.setWindowTitle(judul)
        self.setWindowIcon(ikon())
        self.setMinimumWidth(min(lebar, 520))
        self.lebar = lebar
        tata = QVBoxLayout(self)
        tata.setContentsMargins(0, 0, 0, 0)
        tata.setSpacing(0)

        self.kepala = QFrame()
        self.kepala.setObjectName("kepala")
        k = QHBoxLayout(self.kepala)
        k.setContentsMargins(20, 14, 20, 14)
        k.setSpacing(14)
        self.logo = QSvgWidget()
        self.logo.setFixedSize(49, 26)
        self.logo.setAccessibleName("SIK, Sistem Informasi Kebencanaan")
        self.logo.setToolTip("Sistem Informasi Kebencanaan")
        garis = QFrame()
        garis.setObjectName("garisLogo")
        garis.setFixedSize(1, 30)
        nama = QVBoxLayout()
        nama.setSpacing(1)
        self.judul = QLabel(judul)
        self.judul.setObjectName("judul")
        self.subjudul = QLabel(subjudul)
        self.subjudul.setObjectName("subjudul")
        self.subjudul.setWordWrap(True)
        self.subjudul.setVisible(bool(subjudul))
        nama.addWidget(self.judul)
        nama.addWidget(self.subjudul)
        k.addWidget(self.logo)
        k.addWidget(garis)
        k.addLayout(nama, 1)
        self.t_mode = QPushButton()
        self.t_mode.setProperty("peran", "ikon")
        self.t_mode.setFixedSize(34, 34)
        self.t_mode.setIconSize(QSize(18, 18))
        self.t_mode.setAutoDefault(False)
        self.t_mode.setCursor(Qt.PointingHandCursor)
        self.t_mode.clicked.connect(lambda: ganti_mode())
        k.addWidget(self.t_mode)
        tata.addWidget(self.kepala)

        self.badan = QHBoxLayout()
        self.badan.setContentsMargins(0, 0, 0, 0)
        self.badan.setSpacing(0)
        self.gulung = QScrollArea()
        self.gulung.setWidgetResizable(True)
        self.gulung.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.gulungan = QWidget()
        self.gulungan.setObjectName("gulungan")
        self.isi = QVBoxLayout(self.gulungan)
        self.isi.setContentsMargins(16, 16, 16, 16)
        self.isi.setSpacing(12)
        self.gulung.setWidget(self.gulungan)
        self.badan.addWidget(self.gulung, 1)
        tata.addLayout(self.badan, 1)

        self.bingkai_kaki = QFrame()
        self.bingkai_kaki.setObjectName("kaki")
        self.kaki = QHBoxLayout(self.bingkai_kaki)
        self.kaki.setContentsMargins(16, 10, 16, 10)
        self.kaki.setSpacing(8)
        self.kaki.addStretch()
        tata.addWidget(self.bingkai_kaki)
        self.terapkan()

    def terapkan(self):
        """Colours of the current mode, also while the window is open."""
        self.t = tema()
        self.setStyleSheet(gaya(self.t))
        self.logo.load(berkas("sik-gelap.svg" if self.t is GELAP else "sik.svg"))
        self.t_mode.setIcon(ikon("mode-" + self.t["nama"]))
        teks = "Ganti ke mode terang" if self.t is GELAP else "Ganti ke mode gelap"
        self.t_mode.setToolTip(teks)
        self.t_mode.setAccessibleName(teks)
        for f in self._saat_tema:
            f(self.t)

    def saat_tema(self, f):
        """f(colours) now and at every change of mode, for content that carries its own colours."""
        self._saat_tema.append(f)
        f(self.t)

    def kartu(self, judul="", ke=None):
        """A card at the end of the window (or of the layout `ke`); returns its layout."""
        w = QFrame()
        w.setProperty("peran", "kartu")
        tata = QVBoxLayout(w)
        tata.setContentsMargins(16, 14, 16, 14)
        tata.setSpacing(10)
        if judul:
            tata.addWidget(label(judul, "judulKartu"))
        (self.isi if ke is None else ke).addWidget(w)  # an empty layout is falsy, so not "or"
        return tata

    def pas(self):
        """As tall as the content needs, but never taller than the screen: the middle scrolls then."""
        layar = (self.screen() if hasattr(self, "screen") else QApplication.primaryScreen()).availableGeometry()
        lebar = min(max(self.lebar, self.width() if self.isVisible() else 0), layar.width() - 40)
        self.isi.activate()
        if self.gulungan.minimumSizeHint().width() + self._samping() + 14 > layar.width() - 20:  # a narrow screen: the form goes before the help beside it
            for i in range(1, self.badan.count()):
                self.badan.itemAt(i).widget().hide()
        lebar = max(lebar, self.gulungan.minimumSizeHint().width() + self._samping() + 14)  # 14: the scroll bar; nothing is cut off at the side
        t = self.isi.totalHeightForWidth(lebar - self._samping()) if self.isi.hasHeightForWidth() else self.isi.sizeHint().height()
        self.resize(lebar, min(self.kepala.sizeHint().height() + t + self.bingkai_kaki.sizeHint().height() + 4, int(layar.height() * 0.88)))

    def _samping(self):
        """Width taken by what stands beside the scrolling part."""
        return sum(self.badan.itemAt(i).widget().sizeHint().width() for i in range(1, self.badan.count()) if not self.badan.itemAt(i).widget().isHidden())

    def _ratakan(self):
        """The fields of all cards start on one line."""
        label_ = [f.itemAt(i, QFormLayout.LabelRole).widget() for f in self.gulungan.findChildren(QFormLayout) for i in range(f.rowCount()) if f.itemAt(i, QFormLayout.LabelRole)]
        if label_:
            lebar = max(w.sizeHint().width() for w in label_)
            for w in label_:
                w.setMinimumWidth(lebar)

    def showEvent(self, e):
        for w in self.gulungan.findChildren(QComboBox):  # a long choice must not make the whole window wider
            w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(12)
        self._ratakan()
        # The wheel scrolls the window; it must not change a value the pointer happens to pass over
        for jenis in (QComboBox, QSpinBox, QSlider):
            for w in self.gulungan.findChildren(jenis):
                w.setFocusPolicy(Qt.StrongFocus)
                w.installEventFilter(self)
        self.pas()
        super().showEvent(e)

    def eventFilter(self, w, e):
        if e.type() == QEvent.Wheel and isinstance(w, (QComboBox, QSpinBox, QSlider)) and not w.hasFocus():
            e.ignore()
            return True
        return super().eventFilter(w, e)
