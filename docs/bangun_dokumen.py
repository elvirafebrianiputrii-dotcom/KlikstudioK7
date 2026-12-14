# -*- coding: utf-8 -*-
"""
Bangun 4 dokumen PDF di folder docs/ langsung dari kode proyek:

    01_erd_dan_kamus_data.pdf          ERD + kamus data (dibaca dari skema SQLite asli)
    02_rancangan_akses_dan_dasbor.pdf  matriks hak akses (dari keamanan.IZIN) + rancangan dasbor
    03_hasil_pengujian.pdf             hasil menjalankan seluruh tes + simulasi + pemeriksaan data
    04_panduan_pengguna.pdf            panduan; screenshot diambil dari docs/screenshot/

Cara pakai (dari folder utama proyek):
    pip install reportlab
    python docs/bangun_dokumen.py

Letakkan screenshot di docs/screenshot/ dengan nama: login.png, beranda.png, kelola-studio.png,
data-pelanggan.png, booking.png, nota-antrean.png, laporan.png, akses-jejak.png, uji-demo.png,
lalu jalankan skrip ini lagi. Gambar yang belum ada diganti kotak penanda.
"""
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Flowable, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SHOT = DOCS / "screenshot"
sys.path.insert(0, str(ROOT))

import database as dbx          # noqa: E402
import keamanan as kmn          # noqa: E402

AKSEN, AKSEN_GELAP, KRIM, GARIS, TEKS = (colors.HexColor(x) for x in
                                         ("#9C7A54", "#80613F", "#F3EFEA", "#DDD3C7", "#231F1E"))
TIM = [("Elvalena Destyananta", "4.52.24.3.08"), ("Elvira Febriani Putri", "4.52.24.3.09"),
       ("Nadilah Nur Adha", "4.52.24.3.19"), ("Ziyada Ilma Rizqina", "4.52.24.3.29")]

# ------------------------------------------------------------------ font (Unicode bila tersedia)
def _font():
    kandidat = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consola.ttf"),
        ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Menlo.ttc"),
    ]
    for reg, bold, mono in kandidat:
        if Path(reg).exists() and Path(bold).exists():
            pdfmetrics.registerFont(TTFont("K", reg))
            pdfmetrics.registerFont(TTFont("K-B", bold))
            pdfmetrics.registerFontFamily("K", normal="K", bold="K-B", italic="K", boldItalic="K-B")
            try:
                pdfmetrics.registerFont(TTFont("K-M", mono))
                m = "K-M"
            except Exception:
                m = "Courier"
            return "K", "K-B", m, "→"
    return "Helvetica", "Helvetica-Bold", "Courier", "->"


F, FB, FM, PANAH = _font()
ss = getSampleStyleSheet()
S = {
    "judul": ParagraphStyle("judul", fontName=FB, fontSize=22, leading=27, textColor=AKSEN_GELAP, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName=F, fontSize=11, leading=15, textColor=colors.HexColor("#6E655F")),
    "h1": ParagraphStyle("h1", fontName=FB, fontSize=14, leading=18, textColor=AKSEN_GELAP, spaceBefore=14, spaceAfter=6,
                         keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName=FB, fontSize=11.5, leading=15, textColor=TEKS, spaceBefore=10, spaceAfter=4,
                         keepWithNext=1),
    "p": ParagraphStyle("p", fontName=F, fontSize=9.6, leading=14, textColor=TEKS, spaceAfter=5),
    "li": ParagraphStyle("li", fontName=F, fontSize=9.6, leading=14, leftIndent=14, bulletIndent=3, spaceAfter=2),
    "sel": ParagraphStyle("sel", fontName=F, fontSize=8.2, leading=10.6, textColor=TEKS),
    "selb": ParagraphStyle("selb", fontName=FB, fontSize=8.2, leading=10.6, textColor=colors.white),
    "mono": ParagraphStyle("mono", fontName=FM, fontSize=8, leading=10.4, textColor=TEKS),
    "cap": ParagraphStyle("cap", fontName=F, fontSize=8.4, leading=11, textColor=colors.HexColor("#6E655F"),
                          alignment=TA_CENTER, spaceAfter=8),
}


def P(t, k="p"):
    return Paragraph(t, S[k])


def bullets(items):
    return [Paragraph(i, S["li"], bulletText="•") for i in items]


def tabel(data, lebar, header=True, zebra=True, ukuran=None):
    isi = []
    for r, baris in enumerate(data):
        gaya = "selb" if (header and r == 0) else "sel"
        isi.append([c if isinstance(c, Flowable) else Paragraph(str(c), S[gaya]) for c in baris])
    t = Table(isi, colWidths=lebar, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, GARIS),
          ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), AKSEN))
    if zebra:
        for i in range(1 if header else 0, len(isi)):
            if i % 2 == 0:
                st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FAF8F4")))
    t.setStyle(TableStyle(st))
    return t


def gambar(nama, keterangan, lebar_cm=15.5):
    f = SHOT / nama
    if f.is_file():
        from reportlab.lib.utils import ImageReader
        w, h = ImageReader(str(f)).getSize()
        lebar = lebar_cm * cm
        tinggi = min(lebar * h / w, 11 * cm)
        lebar = tinggi * w / h
        isi = [Image(str(f), width=lebar, height=tinggi)]
    else:
        kotak = Table([[Paragraph(f"[ Screenshot belum ditambahkan ]<br/>simpan sebagai <b>docs/screenshot/{nama}</b> "
                                  "lalu jalankan ulang <b>python docs/bangun_dokumen.py</b>", S["sel"])]],
                      colWidths=[lebar_cm * cm], rowHeights=[3.2 * cm])
        kotak.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, AKSEN), ("BACKGROUND", (0, 0), (-1, -1), KRIM),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        isi = [kotak]
    return KeepTogether(isi + [Spacer(1, 3), Paragraph(keterangan, S["cap"])])


def bangun(nama_file, judul, subjudul, isi):
    def hf(c, d):
        c.saveState()
        c.setStrokeColor(GARIS)
        c.line(2 * cm, 1.6 * cm, A4[0] - 2 * cm, 1.6 * cm)
        c.setFont(F, 8)
        c.setFillColor(colors.HexColor("#6E655F"))
        c.drawString(2 * cm, 1.1 * cm, "KlikStudio · Kelompok 7")
        c.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Halaman {d.page}")
        c.restoreState()
    doc = SimpleDocTemplate(str(DOCS / nama_file), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2.2 * cm, title=judul, author="Kelompok 7")
    kepala = [P(judul, "judul"), P(subjudul, "sub"), Spacer(1, 6),
              tabel([["Anggota kelompok", "NIM"]] + [[n, i] for n, i in TIM], [10 * cm, 7 * cm]),
              P(f"Dokumen dibuat otomatis dari kode proyek pada {date.today().strftime('%d-%m-%Y')}.", "cap")]
    doc.build(kepala + isi, onFirstPage=hf, onLaterPages=hf)
    print("dibuat:", nama_file)


# =============================================================== 01 ERD & KAMUS DATA
KET = {
    ("admin", "id_admin"): "Kunci utama akun, otomatis bertambah.",
    ("admin", "username"): "Nama login, unik (tidak peka huruf besar/kecil), 3-32 karakter huruf/angka/underscore.",
    ("admin", "password_admin"): "Hash PBKDF2-SHA256 (bukan teks asli): pbkdf2_sha256$iterasi$salt$hash.",
    ("admin", "nama"): "Nama tampilan (opsional).",
    ("admin", "role"): "Peran: Owner, Admin, atau Petugas.",
    ("admin", "status_akun"): "Aktif atau Menunggu (menunggu persetujuan Owner).",
    ("pelanggan", "id_pelanggan"): "Kunci utama pelanggan.",
    ("pelanggan", "nama_pelanggan"): "Nama lengkap pelanggan.",
    ("pelanggan", "no_telepon"): "Nomor telepon (hanya angka, awalan 62 diubah ke 0), unik: mencegah data ganda.",
    ("paket_foto", "id_paket"): "Kunci utama paket.",
    ("paket_foto", "nama_paket"): "Nama paket, misalnya Paket Solo.",
    ("paket_foto", "durasi_sesi"): "Lama sesi dalam menit, harus > 0.",
    ("paket_foto", "harga"): "Harga dalam rupiah, harus >= 0.",
    ("jadwal_studio", "id_jadwal"): "Kunci utama slot.",
    ("jadwal_studio", "tanggal"): "Tanggal slot (YYYY-MM-DD).",
    ("jadwal_studio", "jam_mulai"): "Jam mulai (HH:MM).",
    ("jadwal_studio", "jam_selesai"): "Jam selesai (HH:MM), harus setelah jam mulai.",
    ("jadwal_studio", "status_jadwal"): "Tersedia, Terpesan, atau Nonaktif.",
    ("jadwal_studio", "id_admin"): "Akun yang membuat slot (boleh kosong untuk slot otomatis/sistem).",
    ("booking", "id_booking"): "Kunci utama booking.",
    ("booking", "id_admin"): "Akun yang mencatat booking (kosong untuk data contoh/simulasi).",
    ("booking", "id_pelanggan"): "Pelanggan pemesan.",
    ("booking", "id_paket"): "Paket yang dipilih.",
    ("booking", "id_jadwal"): "Slot yang dipakai.",
    ("booking", "status_booking"): "Menunggu, Dikonfirmasi, Selesai, atau Dibatalkan.",
    ("booking", "dibuat_pada"): "Waktu pencatatan (otomatis).",
    ("booking", "dibatalkan_oleh"): "Akun yang membatalkan (foreign key ke admin).",
    ("booking", "dibatalkan_pada"): "Waktu pembatalan (otomatis).",
    ("booking", "alasan_pembatalan"): "Alasan pembatalan yang wajib diisi oleh pengguna.",
    ("nota_antrean", "id_nota"): "Kunci utama nota.",
    ("nota_antrean", "id_booking"): "Booking pemilik nota; unik, jadi satu booking maksimal satu nota.",
    ("nota_antrean", "nomor_antrean"): "Nomor urut, mulai 1 untuk setiap tanggal booking.",
    ("nota_antrean", "tanggal_antrean"): "Tanggal booking; pasangan (tanggal, nomor) unik.",
    ("nota_antrean", "waktu_terbit"): "Waktu nota diterbitkan (otomatis).",
    ("pengaturan", "kunci"): "Nama pengaturan: buka, tutup, durasi, jeda.",
    ("pengaturan", "nilai"): "Nilai pengaturan (teks).",
    ("jejak_aktivitas", "id_jejak"): "Kunci utama catatan.",
    ("jejak_aktivitas", "waktu"): "Waktu kejadian (otomatis).",
    ("jejak_aktivitas", "id_admin"): "Akun pelaku (tanpa foreign key agar jejak tetap ada walau akun dihapus).",
    ("jejak_aktivitas", "username"): "Username pelaku saat kejadian.",
    ("jejak_aktivitas", "peran"): "Peran pelaku saat kejadian.",
    ("jejak_aktivitas", "aksi"): "Jenis aksi, misalnya Login, Booking dibuat, Akses ditolak.",
    ("jejak_aktivitas", "detail"): "Keterangan tambahan.",
}
URUTAN = ["admin", "pelanggan", "paket_foto", "jadwal_studio", "booking", "nota_antrean", "pengaturan",
          "jejak_aktivitas"]
FK = {("jadwal_studio", "id_admin"): "admin", ("booking", "id_admin"): "admin",
      ("booking", "dibatalkan_oleh"): "admin",
      ("booking", "id_pelanggan"): "pelanggan", ("booking", "id_paket"): "paket_foto",
      ("booking", "id_jadwal"): "jadwal_studio", ("nota_antrean", "id_booking"): "booking"}


class ERD(Flowable):
    """Diagram ERD sederhana (kotak entitas + garis relasi 1 : N)."""
    W, H = 17 * cm, 17.6 * cm

    def __init__(self):
        super().__init__()
        self.width, self.height = self.W, self.H

    BOX = {  # nama: (x, y, [atribut])
        "pengaturan": (4, 440, ["PK kunci", "nilai"]),
        "admin": (178, 395, ["PK id_admin", "username (unik)", "password_admin", "nama", "role", "status_akun"]),
        "jejak_aktivitas": (345, 395, ["PK id_jejak", "waktu", "id_admin", "username", "peran", "aksi", "detail"]),
        "pelanggan": (4, 225, ["PK id_pelanggan", "nama_pelanggan", "no_telepon (unik)"]),
        "booking": (178, 195, ["PK id_booking", "FK id_admin", "FK id_pelanggan", "FK id_paket", "FK id_jadwal",
                               "status_booking", "dibuat_pada", "FK dibatalkan_oleh", "dibatalkan_pada",
                               "alasan_pembatalan"]),
        "paket_foto": (352, 225, ["PK id_paket", "nama_paket", "durasi_sesi", "harga"]),
        "jadwal_studio": (4, 40, ["PK id_jadwal", "tanggal", "jam_mulai", "jam_selesai", "status_jadwal",
                                  "FK id_admin"]),
        "nota_antrean": (352, 40, ["PK id_nota", "FK id_booking (unik)", "nomor_antrean", "tanggal_antrean",
                                   "waktu_terbit"]),
    }
    BW, LH = 125, 10.5

    def _rect(self, n):
        x, y, a = self.BOX[n]
        return x, y, self.BW, 24 + self.LH * len(a)

    def draw(self):
        c = self.canv
        for n in self.BOX:
            x, y, w, h = self._rect(n)
            c.setFillColor(colors.white)
            c.setStrokeColor(AKSEN)
            c.setLineWidth(1)
            c.rect(x, y, w, h, fill=1)
            c.setFillColor(AKSEN)
            c.rect(x, y + h - 15, w, 15, fill=1)
            c.setFillColor(colors.white)
            c.setFont(FB, 8.5)
            c.drawString(x + 5, y + h - 11, n.upper())
            c.setFillColor(TEKS)
            for i, a in enumerate(self.BOX[n][2]):
                c.setFont(FB if a.startswith(("PK", "FK")) else F, 7.6)
                c.drawString(x + 5, y + h - 26 - i * self.LH, a)

        def garis(pts, putus=False):
            c.setStrokeColor(AKSEN_GELAP)
            c.setLineWidth(1.1)
            c.setDash(3, 3) if putus else c.setDash()
            p = c.beginPath()
            p.moveTo(*pts[0])
            for q in pts[1:]:
                p.lineTo(*q)
            c.drawPath(p, stroke=1, fill=0)
            c.setDash()

        def lbl(x, y, t):
            c.setFillColor(AKSEN_GELAP)
            c.setFont(FB, 8.5)
            c.drawString(x, y, t)

        ax, ay, aw, ah = self._rect("admin")
        bx, by, bw, bh = self._rect("booking")
        garis([(240, ay), (240, by + bh)])                                  # admin 1 - N booking
        lbl(244, ay - 10, "1"); lbl(244, by + bh + 3, "N")
        px, py, pw, ph = self._rect("pelanggan")
        garis([(px + pw, 249), (bx, 249)])                                  # pelanggan 1 - N booking
        lbl(px + pw + 3, 252, "1"); lbl(bx - 9, 252, "N")
        kx, ky, kw, kh = self._rect("paket_foto")
        garis([(kx, 249), (bx + bw, 249)])                                  # paket 1 - N booking
        lbl(kx - 9, 252, "1"); lbl(bx + bw + 3, 252, "N")
        jx, jy, jw, jh = self._rect("jadwal_studio")
        garis([(jx + jw, 62), (215, 62), (215, by)])                        # jadwal 1 - N booking
        lbl(jx + jw + 3, 65, "1"); lbl(218, by - 10, "N")
        nx, ny, nw, nh = self._rect("nota_antrean")
        garis([(nx, 62), (270, 62), (270, by)])                             # booking 1 - 1 nota
        lbl(nx - 9, 65, "1"); lbl(273, by - 10, "1")
        jj = self._rect("jejak_aktivitas")
        garis([(ax + aw, 440), (jj[0], 440)], putus=True)                   # admin ... jejak (logis)
        lbl(ax + aw + 3, 443, "1"); lbl(jj[0] - 9, 443, "N")
        c.setFillColor(colors.HexColor("#6E655F"))
        c.setFont(F, 7.4)
        c.drawString(4, 14, "Garis penuh = foreign key. Garis putus = hubungan logis tanpa foreign key (jejak tetap ada "
                            "walau akun dihapus).")
        c.drawString(4, 4, "jadwal_studio.id_admin dan booking.id_admin boleh kosong (data sistem/simulasi); "
                           "lihat kamus data.")


def dok_erd():
    with tempfile.TemporaryDirectory() as tmp:
        dbx.DB_PATH = Path(tmp) / "skema.db"
        dbx.init_db(seed_contoh=False)
        skema = {t: dbx.rows(f"PRAGMA table_info({t})") for t in URUTAN}
    isi = [P("1. Gambaran database", "h1"),
           P("KlikStudio memakai <b>SQLite</b> (file <font name='%s'>klikstudio_app.db</font>, dibuat otomatis). "
             "Ada %d tabel: enam entitas inti proses bisnis (admin, pelanggan, paket_foto, jadwal_studio, booking, "
             "nota_antrean), satu tabel pengaturan jam operasional, dan satu tabel jejak_aktivitas untuk audit hak akses."
             % (FM, len(URUTAN))),
           P("2. Relasi dan kardinalitas", "h1"),
           tabel([["Relasi", "Kardinalitas", "Aturan"],
                  ["admin → booking", "1 : N", "Satu akun dapat mencatat banyak booking. Akun yang punya booking tidak "
                                               "bisa dihapus."],
                  ["pelanggan → booking", "1 : N", "Satu pelanggan dapat memesan berkali-kali. Pelanggan yang punya "
                                                    "booking tidak bisa dihapus."],
                  ["paket_foto → booking", "1 : N", "Paket yang sudah dipakai booking tidak bisa dihapus."],
                  ["jadwal_studio → booking", "1 : N", "Satu slot bisa punya banyak riwayat booking, tetapi hanya satu "
                                                       "booking aktif (Menunggu/Dikonfirmasi) pada waktu yang sama."],
                  ["booking → nota_antrean", "1 : 1", "Nota hanya terbit saat booking Dikonfirmasi; nomor antrean "
                                                       "mulai 1 per tanggal booking."],
                  ["admin → jadwal_studio", "1 : N", "Pembuat slot (boleh kosong untuk slot otomatis)."],
                  ["admin → jejak_aktivitas", "1 : N (logis)", "Tanpa foreign key; username dan peran disalin ke jejak."]],
                 [4.2 * cm, 2.6 * cm, 10.2 * cm]),
           PageBreak(),
           KeepTogether([P("3. Diagram ERD", "h1"), ERD()]), PageBreak(),
           P("4. Kamus data", "h1")]
    for t in URUTAN:
        isi.append(P(f"Tabel <font name='{FM}'>{t}</font>", "h2"))
        baris = [["Kolom", "Tipe", "Kunci / aturan", "Keterangan"]]
        for k in skema[t]:
            aturan = []
            if k["pk"]:
                aturan.append("PK")
            if (t, k["name"]) in FK:
                aturan.append(f"FK → {FK[(t, k['name'])]}")
            if k["notnull"] and not k["pk"]:
                aturan.append("wajib")
            if k["dflt_value"] is not None:
                aturan.append("default " + str(k["dflt_value"]).replace("'", ""))
            baris.append([f"<font name='{FM}'>{k['name']}</font>", k["type"] or "-",
                          ", ".join(aturan) or "-", KET.get((t, k["name"]), "-")])
        isi.append(tabel(baris, [3.4 * cm, 2.1 * cm, 3.6 * cm, 7.9 * cm]))
    isi += [P("5. Aturan integritas dan bisnis pada data", "h1")] + bullets([
        "<b>Slot tidak boleh bertabrakan</b>: slot baru yang beririsan jam dengan slot lain pada tanggal yang sama ditolak/dilewati.",
        "<b>Satu booking aktif per waktu</b>: booking ditolak bila bertabrakan dengan booking Menunggu/Dikonfirmasi lain.",
        "<b>Alur status</b>: Menunggu " + PANAH + " Dikonfirmasi " + PANAH + " Selesai. Menunggu tidak boleh langsung Selesai. "
        "Selesai dan Dibatalkan bersifat final.",
        "<b>Pembatalan melepas slot</b> sehingga slot dapat dipesan lagi.",
        "<b>Nota</b> hanya untuk booking Dikonfirmasi/Selesai; nomor antrean unik per tanggal.",
        "<b>Password</b> selalu disimpan sebagai hash PBKDF2-SHA256 dengan salt acak (260.000 iterasi).",
        "<b>Foreign key aktif</b> (PRAGMA foreign_keys = ON) sehingga relasi tidak bisa rusak.",
    ])
    bangun("01_erd_dan_kamus_data.pdf", "ERD dan Kamus Data", "Sistem Administrasi Booking Foto Studio · KlikStudio", isi)


# =============================================================== 02 AKSES & DASBOR
class Wireframe(Flowable):
    def __init__(self):
        super().__init__()
        self.width, self.height = 17 * cm, 13.4 * cm

    def draw(self):
        c = self.canv
        W, H = self.width, self.height

        def kotak(x, y, w, h, teks, isi=colors.white, tebal=0.8, fs=7.6, warna=TEKS):
            c.setStrokeColor(AKSEN)
            c.setLineWidth(tebal)
            c.setFillColor(isi)
            c.rect(x, y, w, h, fill=1)
            c.setFillColor(warna)
            c.setFont(F, fs)
            for i, baris in enumerate(teks.split("\n")):
                c.drawCentredString(x + w / 2, y + h / 2 + (len(teks.split("\n")) - 1) * 4.2 - i * 9.4 - 2.6, baris)
        kotak(0, 0, W, H, "", isi=KRIM, tebal=1.4)
        kotak(8, 8, 108, H - 16, "SIDEBAR\nlogo KlikStudio\nnama + peran\nmenu per peran\nprofil & sandi\nLogout", isi=colors.HexColor("#E6DFD5"))
        x0, w0 = 126, W - 134
        kotak(x0, H - 58, w0 * 0.55, 50, "Filter periode\nBulan ini · 30 hari · Tahun ini\nSemua waktu · Pilih sendiri")
        kw = (w0 - 3 * 6) / 4
        nama = ["Total Booking", "Pendapatan", "Selesai", "Pelanggan Unik"]
        for i, n in enumerate(nama):
            kotak(x0 + i * (kw + 6), H - 118, kw, 50, n + "\n(kartu metrik)", isi=colors.white)
        kotak(x0, H - 218, w0, 90, "GRAFIK BATANG PENDAPATAN\n(per hari; per bulan bila periode > 62 hari)")
        kotak(x0, H - 288, w0 / 2 - 3, 60, "TABEL: Status booking\n(4 status + jumlah)")
        kotak(x0 + w0 / 2 + 3, H - 288, w0 / 2 - 3, 60, "TABEL: Paket terlaris\njumlah booking + pendapatan")
        kotak(x0, 8, w0, H - 302, "TABEL: Daftar booking pada periode\n[ Unduh laporan .csv ]")


def dok_akses():
    nm = {"booking_buat": "Membuat booking baru", "booking_status": "Mengubah status ke Dikonfirmasi / Selesai",
          "booking_edit": "Mengedit data booking", "booking_batal": "Membatalkan booking",
          "studio_kelola": "Mengelola jam operasional, slot, dan paket foto",
          "pelanggan_kelola": "Mengelola data pelanggan", "laporan_lihat": "Melihat dasbor dan laporan",
          "jejak_lihat": "Melihat jejak aktivitas", "akun_tambah_petugas": "Menambah akun Petugas",
          "akun_kelola": "Menyetujui/menolak pendaftar, ubah peran, hapus akun, tambah Admin",
          "demo_siapkan": "Menyiapkan data demo", "uji_jalankan": "Menjalankan pemeriksaan data"}
    ya = "ya"
    matriks = [["Izin (dicek di database.py)", "Owner", "Admin", "Petugas"]]
    for izin in kmn.IZIN:
        matriks.append([nm.get(izin, izin)] + [ya if p in kmn.IZIN[izin] else "-" for p in kmn.PERAN])
    menu = [["Menu", "Owner", "Admin", "Petugas"],
            ["Beranda", "-", ya, ya], ["Kelola Studio", "-", ya, "-"], ["Data Pelanggan", "-", ya, "-"],
            ["Booking", "-", ya, ya], ["Nota Antrean", "-", ya, ya],
            ["Dasbor & Laporan", ya, ya, "-"], ["Akses & Jejak", ya, "ya (terbatas)", "-"],
            ["Uji & Demo", "-", ya, "-"]]
    isi = [P("1. Peran pengguna", "h1")] + bullets([
        "<b>Owner</b>: pemilik studio. Melihat laporan, menyetujui pendaftar, dan mengelola akun. Tidak mengurus operasional harian.",
        "<b>Admin</b>: operasional penuh (jadwal, paket, pelanggan, booking, nota, laporan). Boleh menambah akun Petugas.",
        "<b>Petugas</b>: operasional harian saja: membuat booking, mengonfirmasi atau menyelesaikan, dan melihat nota. "
        "<b>Tidak boleh membatalkan booking.</b>"]) + [
        P("2. Akses menu per peran", "h1"), tabel(menu, [6 * cm, 3.6 * cm, 3.8 * cm, 3.6 * cm]),
        P("Menu yang tidak berhak tidak ditampilkan. Namun keamanan tidak bergantung pada tampilan: tiap aksi dicek ulang "
          "di lapisan database.", "cap"),
        P("3. Matriks izin aksi", "h1"),
        P(f"Tabel ini dibaca langsung dari <font name='{FM}'>keamanan.IZIN</font>, yaitu sumber tunggal aturan hak akses."),
        tabel(matriks, [8.6 * cm, 2.6 * cm, 2.6 * cm, 3.2 * cm]),
        P("4. Mekanisme keamanan", "h1")] + bullets([
        "<b>Pendaftaran terkendali</b>: akun pertama otomatis Owner. Akun berikutnya berstatus <i>Menunggu</i> dan tidak bisa login "
        "sampai Owner menyetujui dan menetapkan perannya.",
        "<b>Hash password</b>: PBKDF2-SHA256, salt acak 16 byte, 260.000 iterasi, dibandingkan dengan perbandingan waktu-konstan.",
        "<b>Pembatas login</b>: 5 kali salah dalam 5 menit mengunci percobaan login untuk username tersebut.",
        "<b>Cek ulang di setiap aksi</b>: peran dan status akun dibaca ulang dari database, jadi peran yang diturunkan langsung "
        "berlaku walau sesi masih terbuka.",
        "<b>Penolakan tercatat</b>: setiap aksi yang ditolak masuk jejak aktivitas dengan aksi <i>Akses ditolak</i>.",
        "<b>Perlindungan akun</b>: akun sendiri dan akun Owner tidak bisa dihapus atau diturunkan; akun dengan riwayat booking "
        "tidak bisa dihapus; username <i>sistem</i> dicadangkan.",
        "<b>Rahasia tidak masuk repositori</b>: file database, .env, dan secrets.toml diabaikan oleh .gitignore."]) + [
        PageBreak(), P("5. Rancangan dasbor (Dasbor & Laporan)", "h1"),
        P("Halaman ini dapat dibuka Owner dan Admin. Pengguna memilih periode, lalu seluruh angka, grafik, dan tabel "
          "mengikuti periode itu."),
        Wireframe(), P("Sketsa tata letak halaman Dasbor & Laporan.", "cap"),
        P("6. Empat pertanyaan uji dasbor", "h1"),
        tabel([["Pertanyaan", "Jawaban untuk KlikStudio"],
               ["01 Siapa pembacanya dan keputusan apa yang diambil?",
                "Owner/Pimpinan membaca dasbor untuk memutuskan apakah perlu menghubungi pelanggan Menunggu, menambah slot, atau menyesuaikan jadwal."],
               ["02 Apa definisi/rumus tiap KPI dan sumber datanya?",
                "KPI periode dihitung dari booking dan jadwal pada rentang tanggal; pendapatan hanya dari status Selesai. KPI saat ini dihitung dari status aktif hari ini."],
               ["03 Periode mana yang dipakai dan bagaimana pembanding setaranya?",
                "Bulan ini dibandingkan dengan bulan lalu sampai tanggal yang sama; 30 hari dibandingkan dengan 30 hari sebelumnya; rentang sendiri dibandingkan dengan rentang sama panjang."],
               ["04 Tindakan apa yang dipilih dan bagaimana mengecek hasilnya?",
                "Konfirmasi booking Menunggu atau hubungi pelanggan, lalu cek perubahan jumlah Menunggu, slot tersedia, dan CSV pada periode yang sama."]],
              [6 * cm, 11 * cm]),
        P("7. Definisi metrik", "h1"),
        tabel([["Metrik", "Rumus", "Sumber"],
               ["Total Booking", "Jumlah semua booking yang tanggal slotnya berada dalam periode, semua status.", "booking, jadwal_studio"],
               ["Pendapatan", "Jumlah harga paket dari booking berstatus <b>Selesai</b> saja.", "booking, paket_foto"],
               ["Selesai", "Jumlah booking berstatus Selesai; keterangan menampilkan jumlah Dibatalkan.", "booking"],
               ["Pelanggan Unik", "Pelanggan berbeda yang punya booking bukan Dibatalkan.", "booking, pelanggan"],
               ["Status booking", "Jumlah booking per status (Menunggu, Dikonfirmasi, Selesai, Dibatalkan).", "booking"],
               ["Paket terlaris", "Per paket: jumlah booking bukan Dibatalkan dan pendapatan Selesai, diurutkan dari terbanyak.", "booking, paket_foto"],
               ["Grafik pendapatan", "Pendapatan per hari; periode lebih dari 62 hari dikelompokkan per bulan.", "laporan.rekap_harian"],
               ["Menunggu Konfirmasi", "Jumlah booking berstatus Menunggu saat ini.", "booking"],
               ["Slot Tersedia Hari Ini", "Jumlah slot berstatus Tersedia pada tanggal hari ini.", "jadwal_studio"],
               ["Dikonfirmasi Mendatang", "Jumlah booking Dikonfirmasi dengan tanggal slot setelah hari ini.", "booking, jadwal_studio"]],
              [3.4 * cm, 10 * cm, 3.6 * cm]),
        P("Pendapatan hanya dihitung dari booking Selesai agar tidak menghitung pesanan yang belum terlaksana atau dibatalkan. "
          "Semua angka dihitung di <font name='%s'>laporan.py</font> dan diuji di <font name='%s'>tests/test_laporan.py</font>." % (FM, FM)),
        P("8. Jejak aktivitas", "h1"),
        P("Halaman Akses & Jejak menampilkan catatan: Login, Logout, Booking dibuat, Status booking diubah, Booking diedit/dihapus, "
          "Paket/Pelanggan disimpan, Slot dibuat/diubah, Akun dibuat/disetujui/ditolak/dihapus, Peran diubah, Profil diubah, "
          "Sandi diganti, Uji aplikasi dijalankan, dan <b>Akses ditolak</b>.")]
    bangun("02_rancangan_akses_dan_dasbor.pdf", "Rancangan Akses dan Dasbor",
           "Hak akses Owner · Admin · Petugas dan rancangan halaman laporan", isi)


# =============================================================== 03 HASIL PENGUJIAN
PELARI = r"""
import json, time, unittest

class Hasil(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.baris = []
    def _t(self, test, status):
        modul, kelas, nama = test.id().rsplit(".", 2) if test.id().count(".") >= 2 else ("-", "-", test.id())
        self.baris.append([modul, kelas, nama, status])
    def addSuccess(self, test): self._t(test, "Lulus")
    def addFailure(self, test, err): super().addFailure(test, err); self._t(test, "Gagal")
    def addError(self, test, err): super().addError(test, err); self._t(test, "Gagal")
    def addSkip(self, test, why): super().addSkip(test, why); self._t(test, "Dilewati")

h = Hasil()
t0 = time.time()
unittest.defaultTestLoader.discover("tests").run(h)
print("@@HASIL@@" + json.dumps({"baris": h.baris, "detik": round(time.time() - t0, 1), "ok": h.wasSuccessful()}))
"""


def jalankan_tes():
    """Jalankan seluruh tes di tests/ (sama dengan `unittest discover -s tests`) dan kumpulkan hasilnya."""
    import json
    p = subprocess.run([sys.executable, "-c", PELARI], cwd=ROOT, capture_output=True, text=True, timeout=900)
    kunci = (p.stdout + p.stderr).rsplit("@@HASIL@@", 1)
    if len(kunci) != 2:
        raise RuntimeError("Gagal menjalankan tes:\n" + (p.stdout + p.stderr)[-1500:])
    d = json.loads(kunci[1].strip().splitlines()[0])
    hasil = sorted((tuple(x) for x in d["baris"]), key=lambda x: (x[0], x[2]))
    return hasil, d["detik"], d["ok"]


def dok_hasil():
    import platform
    import seed_simulasi
    import laporan
    hasil, detik, sukses = jalankan_tes()
    # simulasi + pemeriksaan data pada database sementara
    with tempfile.TemporaryDirectory() as tmp:
        dbx.DB_PATH = Path(tmp) / "sim.db"
        dbx.init_db(seed_contoh=False)
        sim = seed_simulasi.isi_simulasi(bulan=3, seed=42)
        kes = dbx.cek_kesehatan()
        per_bulan = []
        d0 = sim["mulai"]
        for i in range(3):
            a = d0 + timedelta(days=30 * i)
            z = a + timedelta(days=29)
            r = laporan.rekap_periode(a, z)
            per_bulan.append((f"{a} s/d {z}", r["total"], r["status"]["Selesai"], r["status"]["Dibatalkan"],
                              dbx.rupiah(r["pendapatan"])))
        a = d0 + timedelta(days=90)
        r = laporan.rekap_periode(a, sim["akhir"])
        per_bulan.append((f"{a} s/d {sim['akhir']} (ke depan)", r["total"], r["status"]["Selesai"],
                          r["status"]["Dibatalkan"], dbx.rupiah(r["pendapatan"])))
    ver_st = subprocess.run([sys.executable, "-c", "import streamlit;print(streamlit.__version__)"],
                            capture_output=True, text=True).stdout.strip() or "-"
    total = len(hasil)
    lulus = sum(1 for h in hasil if h[3] == "Lulus")
    n_ringkas = f"{total} tes dalam {detik} detik"
    modul_ket = {"test_database": "Aturan bisnis inti: slot, bentrok, alur status, migrasi",
                 "test_hak_akses": "Hak akses, password, persetujuan akun, jejak penolakan",
                 "test_laporan": "Rekap laporan, data demo, kesehatan data, simulasi multi-periode",
                 "test_app_smoke": "Smoke test tampilan: login dan menu per peran",
                 "test_alur_ui": "Alur UI end-to-end: Sign Up, persetujuan, login per peran, laporan"}
    per_modul = {}
    for m, _, _, st in hasil:
        per_modul.setdefault(m, [0, 0])
        per_modul[m][0] += 1
        per_modul[m][1] += st == "Lulus"
    skenario = [
        ["1", "DB kosong; buka login", "Sign In owner_demo / Demo1234", "Login valid masuk", "Masuk dan menu sesuai peran", "Lulus", "test_alur_ui"],
        ["2", "Akun aktif; login salah", "Password salah", "Login ditolak", "Tidak masuk; percobaan dicatat", "Lulus", "test_alur_ui"],
        ["3", "Akun aktif; ganti sandi", "Password lama dan baru", "Sandi baru berlaku", "Password lama ditolak, baru diterima", "Lulus", "test_hak_akses"],
        ["4", "Login Owner", "owner_demo", "Hanya laporan dan akses", "Menu Owner sesuai matriks", "Lulus", "test_app_smoke"],
        ["5", "Login Admin", "admin_demo", "Operasional penuh", "Menu Admin lengkap", "Lulus", "test_app_smoke"],
        ["6", "Login Petugas", "petugas_demo", "Booking dan nota saja", "Menu Petugas sesuai", "Lulus", "test_app_smoke"],
        ["7", "Petugas panggil backend", "Aksi pembatalan", "Ditolak; data tidak berubah", "Ditolak dan tercatat jejak", "Lulus", "test_hak_akses"],
        ["8", "Admin batalkan booking", "Alasan wajib", "Status batal, slot tersedia", "Metadata pembatal tersimpan", "Lulus", "test_database"],
        ["9", "Admin batalkan tanpa alasan", "Alasan kosong", "Ditolak", "Booking tetap aktif", "Lulus", "test_database"],
        ["10", "Booking Dikonfirmasi", "Ubah status Selesai", "Pendapatan bertambah", "Rekap sesuai transaksi", "Lulus", "test_laporan"],
        ["11", "Periode berisi data", "Unduh CSV", "Kartu, tabel, CSV sama", "Angka sumber rekap sama", "Lulus", "test_laporan"],
        ["12", "Rentang tanpa booking", "Pilih tanggal kosong", "Kartu nol dan pesan jelas", "Tidak ada pembagian nol", "Lulus", "test_laporan"],
        ["13", "Pembanding nol", "Periode awal tanpa data", "Perubahan tidak dihitung", "Pesan pembanding nol", "Lulus", "test_laporan"],
        ["14", "Folder baru, DB kosong", "pip install -r requirements.txt", "Aplikasi berjalan; akun demo tersedia", "Instalasi lokal siap", "Lulus", "README + pytest"],
        ["15", "Buka URL live incognito", "URL aplikasi live", "Publik tanpa traceback", "URL masih redirect autentikasi berulang", "Belum", "curl -I -L"],
    ]
    isi = [P("1. Ringkasan", "h1"),
           tabel([["Item", "Hasil"], ["Perintah", f"<font name='{FM}'>python -m unittest discover -s tests -v</font>"],
                  ["Jumlah tes", n_ringkas], ["Lulus", f"{lulus} dari {total}"],
                  ["Status akhir", "<b>SEMUA LULUS</b>" if sukses and lulus == total else "<b>ADA YANG GAGAL / DILEWATI</b>"],
                  ["Lingkungan", f"Python {platform.python_version()}, Streamlit {ver_st}, {platform.system()}"],
                  ["Tanggal", date.today().strftime("%d-%m-%Y")]], [4 * cm, 13 * cm]),
           P("Setiap tes memakai database sementara (file SQLite di folder temporer), sehingga data asli tidak tersentuh.", "cap"),
           P("2. Lingkup pengujian per berkas", "h1"),
           tabel([["Berkas", "Cakupan", "Tes", "Lulus"]] +
                 [[f"<font name='{FM}'>tests/{m}.py</font>", modul_ket.get(m, "-"), v[0], v[1]] for m, v in per_modul.items()],
                 [4.6 * cm, 8.8 * cm, 1.6 * cm, 2 * cm]),
           P("3. Daftar seluruh tes", "h1"),
           tabel([["No", "Berkas", "Nama tes", "Hasil"]] +
                 [[i + 1, h[0], f"<font name='{FM}'>{h[2]}</font>", h[3]] for i, h in enumerate(hasil)],
                 [1 * cm, 3.4 * cm, 10.6 * cm, 2 * cm]),
           P("4. Skenario utama yang diverifikasi", "h1")] + bullets([
        "Slot otomatis terbentuk benar; slot manual yang bertabrakan ditolak.",
        "Booking Menunggu tidak boleh langsung Selesai; nomor antrean terbit saat Dikonfirmasi dan mulai dari 1 per tanggal.",
        "Pembatalan melepas slot; Selesai dan Dibatalkan tidak bisa diubah lagi.",
        "Petugas ditolak membatalkan booking, mengelola paket, pelanggan, dan akun; penolakan tercatat di jejak.",
        "Pendaftar baru berstatus Menunggu dan hanya Owner yang dapat menyetujui; peran yang diturunkan langsung berlaku.",
        "Password tersimpan sebagai hash; login dikunci setelah 5 kali salah.",
        "Rekap laporan cocok dengan transaksi: total, pendapatan (hanya Selesai), per paket, dan pelanggan unik.",
        "Database lama otomatis mendapat kolom peran dan akun tertua menjadi Owner.",
        "Alur UI: Sign Up pertama menjadi Owner, pendaftar kedua tertahan, disetujui, lalu login sebagai Petugas tanpa tombol Batalkan."]) + [
        P("5. Skenario black-box UAS", "h1"),
        tabel([["No", "Kondisi / langkah", "Input", "Hasil diharapkan", "Hasil aktual", "Status", "Bukti"]] + skenario,
              [0.7 * cm, 3.0 * cm, 2.2 * cm, 3.5 * cm, 3.5 * cm, 1.4 * cm, 2.6 * cm]),
        P("6. Simulasi data multi-periode", "h1"),
        P(f"<font name='{FM}'>seed_simulasi.py</font> dijalankan pada database kosong (3 bulan, seed 42, hasil selalu sama): "
          f"periode {sim['mulai']} s/d {sim['akhir']}, <b>{sim['booking']}</b> booking, <b>{sim['pelanggan_unik']}</b> pelanggan unik, "
          f"pendapatan <b>{dbx.rupiah(sim['pendapatan'])}</b>."),
        tabel([["Periode (30 hari)", "Booking", "Selesai", "Dibatalkan", "Pendapatan"]] + [list(r) for r in per_bulan],
              [6.4 * cm, 2.0 * cm, 2.0 * cm, 2.6 * cm, 4 * cm]),
        P("7. Pemeriksaan kesehatan data setelah simulasi", "h1"),
        tabel([["Pemeriksaan", "Hasil", "Keterangan"]] + [[k["cek"], k["status"], k["detail"]] for k in kes],
              [6 * cm, 2.4 * cm, 8.6 * cm]),
        P("Peringatan \"Ada akun Owner aktif\" wajar pada tabel di atas: database simulasi sementara ini sengaja tidak punya akun. "
          "Pada aplikasi sungguhan, akun pertama yang mendaftar menjadi Owner.", "cap")]
    bangun("03_hasil_pengujian.pdf", "Hasil Pengujian", "Pengujian otomatis aturan bisnis, hak akses, laporan, dan tampilan", isi)
    return hasil


# =============================================================== 04 PANDUAN PENGGUNA
def dok_panduan():
    isi = [P("1. Tentang aplikasi", "h1"),
           P("KlikStudio membantu studio foto mengatur jadwal, paket, pelanggan, booking, dan nota antrean dalam satu aplikasi web. "
             "Seluruh tampilan berbahasa Indonesia. Ada tiga peran: <b>Owner</b>, <b>Admin</b>, dan <b>Petugas</b>."),
           P("2. Menjalankan aplikasi", "h1")] + [
        Paragraph(t, S["li"], bulletText=f"{i}.") for i, t in enumerate([
            "Buka folder proyek di VS Code, lalu buka terminal.",
            "(Disarankan) Buat virtual environment: <font name='%s'>python -m venv .venv</font>, lalu aktifkan "
            "(<font name='%s'>.venv\\Scripts\\activate</font> di Windows)." % (FM, FM),
            "Install: <font name='%s'>pip install -r requirements.txt</font>." % FM,
            "Jalankan: <font name='%s'>streamlit run app.py</font>, lalu buka alamat yang tampil (biasanya http://localhost:8501)." % FM,
            "Opsional, untuk data simulasi beberapa bulan: <font name='%s'>python seed_simulasi.py</font>." % FM,
            "URL live otomatis menyiapkan akun demo dan data simulasi lintas 3 bulan bila database belum memiliki booking."], 1)] + [
        P("3. Sign Up dan Sign In", "h1"),
        P("Pilih <b>Sign Up</b>, isi username (3-32 karakter: huruf, angka, underscore), password (minimal 8 karakter), dan konfirmasi password. "
          "<b>Akun pertama otomatis menjadi Owner.</b> Akun berikutnya berstatus <i>Menunggu</i> dan baru bisa dipakai setelah Owner menyetujui. "
          "Setelah itu pilih <b>Sign In</b> dan masuk."),
        gambar("login.png", "Gambar 1. Halaman login (Sign In / Sign Up)"),
        P("Di sidebar tersedia <b>Profil &amp; sandi</b> untuk mengubah username, nama, dan password, serta tombol <b>Logout</b>."),
        P("4. Panduan untuk Petugas dan Admin", "h1"),
        P("Beranda", "h2"),
        P("Menampilkan jumlah booking yang menunggu, slot tersedia hari ini, pintasan menu, daftar booking yang perlu dikonfirmasi, "
          "dan jadwal hari ini. Klik <b>Konfirmasi</b> untuk menerbitkan nota antrean. Tombol <b>Batalkan</b> hanya tampil untuk Admin."),
        gambar("beranda.png", "Gambar 2. Beranda"),
        P("Membuat booking", "h2")] + [
        Paragraph(t, S["li"], bulletText=f"{i}.") for i, t in enumerate([
            "Buka menu <b>Booking</b>, tab <b>Booking Baru</b>.",
            "Pilih tanggal dan paket foto. Slot yang tampil sudah disaring sesuai durasi paket dan bebas bentrok.",
            "Pilih slot, isi nomor telepon. Bila pelanggan sudah terdaftar, namanya terisi otomatis dan data tidak digandakan.",
            "Klik <b>Simpan Booking</b> (status Menunggu, belum ada nota) atau <b>Simpan &amp; Konfirmasi</b> (langsung Dikonfirmasi dan nota terbit)."], 1)] + [
        gambar("booking.png", "Gambar 3. Membuat booking"),
        P("Mengubah status booking", "h2"),
        P("Di tab <b>Riwayat &amp; Status</b>, filter data lalu pilih booking. Alurnya: Menunggu " + PANAH + " Dikonfirmasi " + PANAH + " Selesai. "
          "Menunggu tidak boleh langsung Selesai. Pembatalan (khusus Admin) wajib mencantumkan alasan, melepas slot, dan menyimpan pembuat, pembatal, serta waktu."),
        P("Nota antrean", "h2"),
        P("Menu <b>Nota Antrean</b> menampilkan nota per tanggal. Nomor antrean mulai dari 001 setiap tanggal booking. Pilih nota untuk "
          "melihat pratinjau lalu klik <b>Unduh Nota (.txt)</b>."),
        gambar("nota-antrean.png", "Gambar 4. Nota antrean"),
        P("Kelola Studio (Admin)", "h2"),
        P("Tab <b>Jam Operasional &amp; Slot</b>: buat slot otomatis untuk satu tanggal atau rentang (maksimal 63 hari), tutup atau buka satu tanggal, "
          "aktif/nonaktifkan atau hapus satu slot, dan tambah slot manual. Tab <b>Paket Foto</b>: tambah, ubah, hapus paket (paket yang sudah dipakai booking tidak bisa dihapus)."),
        gambar("kelola-studio.png", "Gambar 5. Kelola Studio"),
        P("Data Pelanggan (Admin)", "h2"),
        P("Cari, tambah, ubah, dan hapus pelanggan. Nomor telepon harus unik. Pelanggan yang punya riwayat booking tidak bisa dihapus."),
        gambar("data-pelanggan.png", "Gambar 6. Data pelanggan"),
        P("5. Panduan untuk Owner dan Admin", "h1"),
        P("Dasbor &amp; Laporan", "h2"),
        P("Pilih periode (Bulan ini, 30 hari terakhir, Tahun ini, Semua waktu, atau Pilih sendiri). Halaman menampilkan Total Booking, Pendapatan "
          "(dari booking Selesai), jumlah Selesai, Pelanggan Unik, pembanding setara, KPI kondisi saat ini, grafik pendapatan, "
          "status booking, paket terlaris, daftar prioritas, dan daftar booking. Klik <b>Unduh laporan (.csv)</b> untuk membuka datanya di Excel."),
        gambar("laporan.png", "Gambar 7. Dasbor & Laporan"),
        P("Akses &amp; Jejak", "h2"),
        P("<b>Owner</b> menyetujui atau menolak pendaftar baru (sekaligus menetapkan peran Petugas atau Admin), menambah akun Admin/Petugas, "
          "mengubah peran, dan menghapus akun. <b>Admin</b> dapat menambah akun Petugas dan melihat daftar akun. Tab <b>Jejak Aktivitas</b> "
          "mencatat login, perubahan data, dan aksi yang ditolak."),
        gambar("akses-jejak.png", "Gambar 8. Akses & Jejak"),
        P("Uji &amp; Demo (Admin)", "h2"),
        P("<b>Jalankan pemeriksaan</b> memeriksa konsistensi data (bentrok jadwal, status slot, nota, password ter-hash, relasi tabel). "
          "<b>Siapkan data demo</b> membuat 3 booking contoh (Menunggu, Dikonfirmasi, Selesai) dan aman diulang."),
        gambar("uji-demo.png", "Gambar 9. Uji & Demo"),
        P("6. Pesan yang sering muncul", "h1"),
        tabel([["Pesan", "Artinya / yang perlu dilakukan"],
               ["Akun Anda masih menunggu persetujuan Owner.", "Minta Owner menyetujui akun di menu Akses & Jejak."],
               ["Terlalu banyak percobaan gagal.", "Tunggu sekitar 5 menit lalu coba lagi."],
               ["Ditolak: peran Petugas tidak boleh ...", "Aksi itu hanya untuk Admin/Owner. Penolakan tercatat di jejak aktivitas."],
               ["Ditolak: jadwal bertabrakan dengan booking lain.", "Pilih slot lain."],
               ["Ditolak sistem: booking Menunggu tidak boleh langsung Selesai.", "Konfirmasi dulu, baru tandai Selesai."],
               ["Nomor telepon sudah dipakai pelanggan lain.", "Nomor harus unik; cari pelanggan yang sudah ada."]],
              [7 * cm, 10 * cm]),
        P("7. Mengatur ulang data", "h1"),
        P("Hapus file <font name='%s'>klikstudio_app.db</font> (aplikasi harus dimatikan) untuk mengosongkan semua data. Saat dijalankan lokal, database baru "
          "dibuat otomatis dan akun pertama yang mendaftar menjadi Owner. URL live menyiapkan akun demo dan data simulasi secara otomatis." % FM)]
    bangun("04_panduan_pengguna.pdf", "Panduan Pengguna", "Cara memakai KlikStudio untuk Owner, Admin, dan Petugas", isi)


if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    SHOT.mkdir(exist_ok=True)
    dok_erd()
    dok_akses()
    dok_hasil()
    dok_panduan()
