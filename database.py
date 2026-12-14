# -*- coding: utf-8 -*-
"""
KlikStudio - lapisan database & aturan bisnis (SQLite).

Entitas: ADMIN (akun + peran), PELANGGAN, PAKET_FOTO, JADWAL_STUDIO, BOOKING,
NOTA_ANTREAN, PENGATURAN (jam operasional) dan JEJAK_AKTIVITAS (audit).
File ini TIDAK memakai Streamlit, jadi aturan bisnis bisa diuji terpisah.

Hak akses dicek di sini (lapisan logika), bukan hanya dengan menyembunyikan menu:
setiap fungsi yang mengubah data menerima `aktor` (dict sesi) dan menolak peran
yang tidak berhak. Penolakan dicatat di jejak aktivitas.
"""
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from keamanan import (ADMIN, OWNER, PASSWORD_ITERATIONS, PETUGAS, SISTEM, boleh,  # noqa: F401
                      cek_password, cek_username, hash_password, verify_password)

# Lokasi database. Bisa diganti lewat variabel lingkungan KLIKSTUDIO_DB (dipakai tes agar data asli aman).
DB_PATH = Path(os.environ.get("KLIKSTUDIO_DB") or Path(__file__).parent / "klikstudio_app.db")

# ------------------------------------------------------------------ konstanta
STATUS_BOOKING = ["Menunggu", "Dikonfirmasi", "Selesai", "Dibatalkan"]
STATUS_AKTIF = ("Menunggu", "Dikonfirmasi")          # status yang menahan slot
TRANSISI = {                                          # perubahan status yang boleh
    "Menunggu": ["Dikonfirmasi", "Dibatalkan"],
    "Dikonfirmasi": ["Selesai", "Dibatalkan"],
    "Selesai": [],
    "Dibatalkan": [],
}
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
USERNAME_RESERVED = {"sistem"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin (
    id_admin       INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE,
    password_admin TEXT NOT NULL,
    nama           TEXT,
    role           TEXT NOT NULL DEFAULT 'Petugas',
    status_akun    TEXT NOT NULL DEFAULT 'Aktif'
);
CREATE TABLE IF NOT EXISTS pelanggan (
    id_pelanggan   INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_pelanggan TEXT NOT NULL,
    no_telepon     TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS paket_foto (
    id_paket     INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_paket   TEXT NOT NULL,
    durasi_sesi  INTEGER NOT NULL CHECK (durasi_sesi > 0),
    harga        INTEGER NOT NULL CHECK (harga >= 0)
);
CREATE TABLE IF NOT EXISTS jadwal_studio (
    id_jadwal     INTEGER PRIMARY KEY AUTOINCREMENT,
    tanggal       TEXT NOT NULL,
    jam_mulai     TEXT NOT NULL,
    jam_selesai   TEXT NOT NULL,
    status_jadwal TEXT NOT NULL DEFAULT 'Tersedia'
                  CHECK (status_jadwal IN ('Tersedia','Terpesan','Nonaktif')),
    id_admin      INTEGER REFERENCES admin(id_admin)
);
CREATE TABLE IF NOT EXISTS booking (
    id_booking     INTEGER PRIMARY KEY AUTOINCREMENT,
    id_admin       INTEGER REFERENCES admin(id_admin),
    id_pelanggan   INTEGER NOT NULL REFERENCES pelanggan(id_pelanggan),
    id_paket       INTEGER NOT NULL REFERENCES paket_foto(id_paket),
    id_jadwal      INTEGER NOT NULL REFERENCES jadwal_studio(id_jadwal),
    status_booking TEXT NOT NULL DEFAULT 'Menunggu'
                   CHECK (status_booking IN ('Menunggu','Dikonfirmasi','Selesai','Dibatalkan')),
    dibuat_pada    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    dibatalkan_oleh INTEGER REFERENCES admin(id_admin),
    dibatalkan_pada TEXT,
    alasan_pembatalan TEXT
);
CREATE TABLE IF NOT EXISTS nota_antrean (
    id_nota         INTEGER PRIMARY KEY AUTOINCREMENT,
    id_booking      INTEGER NOT NULL UNIQUE REFERENCES booking(id_booking),
    nomor_antrean   INTEGER NOT NULL,
    tanggal_antrean TEXT NOT NULL,
    waktu_terbit    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE (tanggal_antrean, nomor_antrean)
);
CREATE TABLE IF NOT EXISTS pengaturan (
    kunci TEXT PRIMARY KEY,
    nilai TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jejak_aktivitas (
    id_jejak INTEGER PRIMARY KEY AUTOINCREMENT,
    waktu    TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    id_admin INTEGER,
    username TEXT NOT NULL,
    peran    TEXT,
    aksi     TEXT NOT NULL,
    detail   TEXT
);
"""

BOOKING_SQL = """
SELECT b.id_booking, b.status_booking, b.id_pelanggan, b.id_paket, b.id_jadwal,
       p.nama_pelanggan, p.no_telepon,
       f.nama_paket, f.durasi_sesi, f.harga,
       j.tanggal, j.jam_mulai, j.jam_selesai,
       n.id_nota, n.nomor_antrean, n.tanggal_antrean, n.waktu_terbit,
       b.dibatalkan_oleh, b.dibatalkan_pada, b.alasan_pembatalan,
       pembuat.username AS pembuat_username, pembatal.username AS pembatal_username
FROM booking b
JOIN pelanggan p     ON p.id_pelanggan = b.id_pelanggan
JOIN paket_foto f    ON f.id_paket     = b.id_paket
JOIN jadwal_studio j ON j.id_jadwal    = b.id_jadwal
LEFT JOIN nota_antrean n ON n.id_booking = b.id_booking
LEFT JOIN admin pembuat ON pembuat.id_admin = b.id_admin
LEFT JOIN admin pembatal ON pembatal.id_admin = b.dibatalkan_oleh
"""


# ------------------------------------------------------------------ util
def to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def to_hhmm(menit: int) -> str:
    return f"{menit // 60:02d}:{menit % 60:02d}"


def fmt_jam(hhmm: str) -> str:
    """'10:00' -> '10.00' (gaya penulisan di presentasi)."""
    return hhmm.replace(":", ".")


def overlap(a1: int, a2: int, b1: int, b2: int) -> bool:
    """Dua rentang bertabrakan jika jam mulai salah satunya < jam selesai yang lain."""
    return a1 < b2 and b1 < a2


def rupiah(n) -> str:
    return "Rp " + f"{int(n):,}".replace(",", ".")


def tgl_id(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d").date()
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def hari_tgl_id(d: date) -> str:
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


def norm_phone(raw: str) -> str:
    """Ambil angka saja; awalan 62 / +62 diubah menjadi 0."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("62"):
        digits = "0" + digits[2:]
    return digits


# ------------------------------------------------------------------ koneksi
@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def rows(sql, params=()):
    with db() as con:
        return [dict(r) for r in con.execute(sql, params).fetchall()]


def one(sql, params=()):
    r = rows(sql, params)
    return r[0] if r else None


# ------------------------------------------------------------------ jejak & hak akses
def catat(aktor, aksi: str, detail: str = ""):
    """Tulis jejak aktivitas. Aksi internal 'sistem' (seed/skrip) tidak dicatat."""
    a = aktor or {}
    if a.get("username") == "sistem" and a.get("id_admin") is None:
        return
    with db() as con:
        con.execute("INSERT INTO jejak_aktivitas (id_admin, username, peran, aksi, detail) "
                    "VALUES (?,?,?,?,?)",
                    (a.get("id_admin"), a.get("username") or "-", a.get("peran"), aksi, detail))


def list_jejak(limit: int = 100):
    return rows("SELECT * FROM jejak_aktivitas ORDER BY id_jejak DESC LIMIT ?", (int(limit),))


def _akun_segar(aktor):
    """Ambil data aktor terbaru dari DB (peran/status bisa berubah setelah login)."""
    if not aktor:
        return None
    if aktor.get("id_admin") is None:
        return aktor if aktor.get("username") == "sistem" else None
    r = one("SELECT id_admin, username, nama, role, status_akun FROM admin WHERE id_admin=?",
            (aktor["id_admin"],))
    if not r:
        return None
    return {"id_admin": r["id_admin"], "username": r["username"], "nama": r["nama"],
            "peran": r["role"], "status_akun": r["status_akun"]}


def _izin(aktor, izin: str, aksi: str):
    """Kembalikan (aktor_segar, None) bila boleh, atau (None, pesan_ditolak)."""
    a = _akun_segar(aktor)
    if a and boleh(a, izin):
        return a, None
    peran = (a or aktor or {}).get("peran", "-")
    catat(a or aktor, "Akses ditolak", f"{aksi} (izin: {izin}, peran: {peran})")
    return None, f"Ditolak: peran {peran} tidak boleh {aksi}."


# ------------------------------------------------------------------ akun
def _profil(r) -> dict:
    return {"id_admin": r["id_admin"], "username": r["username"], "nama": r["nama"],
            "peran": r["role"], "status_akun": r["status_akun"]}


def autentikasi_admin(username: str, password: str):
    username = (username or "").strip()
    r = one("SELECT id_admin, username, nama, password_admin, role, status_akun FROM admin "
            "WHERE username=? COLLATE NOCASE", (username,))
    if not r or not verify_password(password or "", r["password_admin"]):
        return None
    return _profil(r)


def daftar_admin(username: str, password: str, nama: str = None):
    """Sign Up. Akun pertama otomatis Owner (Aktif); selanjutnya Petugas (Menunggu)."""
    username = (username or "").strip()
    err = cek_username(username) or cek_password(password)
    if err:
        return False, err
    if username.lower() in USERNAME_RESERVED:
        return False, "Username ini dicadangkan sistem. Gunakan username lain."
    nama = (nama or "").strip()[:60] or None
    with db() as con:
        if con.execute("SELECT 1 FROM admin WHERE username=? COLLATE NOCASE", (username,)).fetchone():
            return False, "Username sudah terdaftar. Silakan gunakan username lain."
        pertama = con.execute("SELECT COUNT(*) FROM admin").fetchone()[0] == 0
        con.execute("INSERT INTO admin (username, password_admin, nama, role, status_akun) VALUES (?,?,?,?,?)",
                    (username, hash_password(password), nama,
                     OWNER if pertama else PETUGAS, "Aktif" if pertama else "Menunggu"))
    if pertama:
        return True, "Akun Owner pertama berhasil dibuat. Silakan Sign In."
    return True, "Pendaftaran berhasil. Akun Anda menunggu persetujuan Owner sebelum bisa dipakai."


def siapkan_akun_demo() -> int:
    """Buat atau reset tiga akun demo simulasi untuk URL live."""
    akun = [
        ("owner_demo", "Demo1234", "Owner"),
        ("admin_demo", "Demo1234", "Admin"),
        ("petugas_demo", "Demo1234", "Petugas"),
    ]
    dibuat = 0
    with db() as con:
        for username, password, peran in akun:
            ada = con.execute("SELECT id_admin FROM admin WHERE username=? COLLATE NOCASE", (username,)).fetchone()
            if ada:
                con.execute(
                    "UPDATE admin SET password_admin=?, role=?, status_akun='Aktif' WHERE id_admin=?",
                    (hash_password(password), peran, ada["id_admin"]))
            else:
                con.execute(
                    "INSERT INTO admin (username, password_admin, nama, role, status_akun) "
                    "VALUES (?, ?, ?, ?, 'Aktif')",
                    (username, hash_password(password), f"Akun Demo {peran}", peran))
                dibuat += 1
    return dibuat


def list_akun():
    return rows("""SELECT a.id_admin, a.username, a.nama, a.role AS peran, a.status_akun,
                          COUNT(b.id_booking) AS jml_booking
                   FROM admin a LEFT JOIN booking b ON b.id_admin = a.id_admin
                   GROUP BY a.id_admin ORDER BY a.status_akun DESC, a.id_admin""")


def list_pendaftar():
    return [a for a in list_akun() if a["status_akun"] == "Menunggu"]


def setujui_akun(id_admin: int, peran: str, aktor=None):
    a, err = _izin(aktor, "akun_kelola", "menyetujui akun")
    if err:
        return False, err
    if peran not in (ADMIN, PETUGAS):
        return False, "Peran harus Admin atau Petugas."
    with db() as con:
        t = con.execute("SELECT username, status_akun FROM admin WHERE id_admin=?", (id_admin,)).fetchone()
        if not t or t["status_akun"] != "Menunggu":
            return False, "Akun tidak ditemukan atau tidak sedang menunggu persetujuan."
        con.execute("UPDATE admin SET role=?, status_akun='Aktif' WHERE id_admin=?", (peran, id_admin))
    catat(a, "Akun disetujui", f"{t['username']} sebagai {peran}")
    return True, f"Akun {t['username']} disetujui sebagai {peran}."


def tolak_akun(id_admin: int, aktor=None):
    a, err = _izin(aktor, "akun_kelola", "menolak pendaftar")
    if err:
        return False, err
    with db() as con:
        t = con.execute("SELECT username, status_akun FROM admin WHERE id_admin=?", (id_admin,)).fetchone()
        if not t or t["status_akun"] != "Menunggu":
            return False, "Akun tidak ditemukan atau tidak sedang menunggu persetujuan."
        con.execute("DELETE FROM admin WHERE id_admin=?", (id_admin,))
    catat(a, "Pendaftar ditolak", t["username"])
    return True, f"Pendaftaran {t['username']} ditolak dan dihapus."


def simpan_akun(username: str, password: str, peran: str, aktor=None, nama: str = None):
    """Tambah akun langsung (Aktif). Admin hanya boleh membuat Petugas; Owner boleh keduanya."""
    izin = "akun_tambah_petugas" if peran == PETUGAS else "akun_kelola"
    a, err = _izin(aktor, izin, f"menambah akun {peran}")
    if err:
        return False, err
    if peran not in (ADMIN, PETUGAS):
        return False, "Peran harus Admin atau Petugas."
    username = (username or "").strip()
    err = cek_username(username) or cek_password(password)
    if err:
        return False, err
    if username.lower() in USERNAME_RESERVED:
        return False, "Username ini dicadangkan sistem. Gunakan username lain."
    with db() as con:
        if con.execute("SELECT 1 FROM admin WHERE username=? COLLATE NOCASE", (username,)).fetchone():
            return False, "Username sudah terdaftar. Silakan gunakan username lain."
        con.execute("INSERT INTO admin (username, password_admin, nama, role, status_akun) "
                    "VALUES (?,?,?,?,'Aktif')",
                    (username, hash_password(password), (nama or "").strip()[:60] or None, peran))
    catat(a, "Akun dibuat", f"{username} ({peran})")
    return True, f"Akun {username} ({peran}) ditambahkan."


def ubah_peran(id_admin: int, peran: str, aktor=None):
    a, err = _izin(aktor, "akun_kelola", "mengubah peran akun")
    if err:
        return False, err
    if peran not in (ADMIN, PETUGAS):
        return False, "Peran harus Admin atau Petugas."
    if id_admin == a["id_admin"]:
        return False, "Peran akun sendiri tidak bisa diubah."
    with db() as con:
        t = con.execute("SELECT username, role FROM admin WHERE id_admin=?", (id_admin,)).fetchone()
        if not t:
            return False, "Akun tidak ditemukan."
        if t["role"] == OWNER:
            return False, "Peran Owner tidak bisa diubah."
        con.execute("UPDATE admin SET role=? WHERE id_admin=?", (peran, id_admin))
    catat(a, "Peran diubah", f"{t['username']}: {t['role']} -> {peran}")
    return True, f"Peran {t['username']} sekarang {peran}."


def hapus_akun(id_admin: int, aktor=None):
    a, err = _izin(aktor, "akun_kelola", "menghapus akun")
    if err:
        return False, err
    if id_admin == a["id_admin"]:
        return False, "Akun sendiri tidak bisa dihapus."
    with db() as con:
        t = con.execute("SELECT username, role FROM admin WHERE id_admin=?", (id_admin,)).fetchone()
        if not t:
            return False, "Akun tidak ditemukan."
        if t["role"] == OWNER:
            return False, "Akun Owner tidak bisa dihapus."
        if con.execute(
                "SELECT 1 FROM booking WHERE id_admin=? OR dibatalkan_oleh=?",
                (id_admin, id_admin)).fetchone():
            return False, "Akun punya riwayat booking, tidak bisa dihapus."
        con.execute("UPDATE jadwal_studio SET id_admin=NULL WHERE id_admin=?", (id_admin,))
        con.execute("DELETE FROM admin WHERE id_admin=?", (id_admin,))
    catat(a, "Akun dihapus", t["username"])
    return True, f"Akun {t['username']} dihapus."


def ubah_profil(aktor, username: str, nama: str):
    """Ubah username & nama akun sendiri. Mengembalikan (ok, pesan, akun_baru)."""
    a = _akun_segar(aktor)
    if not a or a["id_admin"] is None:
        return False, "Sesi tidak valid. Silakan login ulang.", None
    username = (username or "").strip()
    err = cek_username(username)
    if err:
        return False, err, None
    if username.lower() in USERNAME_RESERVED:
        return False, "Username ini dicadangkan sistem.", None
    with db() as con:
        bentrok_nama = con.execute("SELECT 1 FROM admin WHERE username=? COLLATE NOCASE AND id_admin!=?",
                                   (username, a["id_admin"])).fetchone()
        if bentrok_nama:
            return False, "Username sudah dipakai akun lain.", None
        con.execute("UPDATE admin SET username=?, nama=? WHERE id_admin=?",
                    (username, (nama or "").strip()[:60] or None, a["id_admin"]))
    baru = _akun_segar(a)
    catat(baru, "Profil diubah", f"username {a['username']} -> {baru['username']}")
    return True, "Profil diperbarui.", baru


def ganti_sandi(aktor, lama: str, baru: str):
    a = _akun_segar(aktor)
    if not a or a["id_admin"] is None:
        return False, "Sesi tidak valid. Silakan login ulang."
    r = one("SELECT password_admin FROM admin WHERE id_admin=?", (a["id_admin"],))
    if not r or not verify_password(lama or "", r["password_admin"]):
        return False, "Password lama salah."
    err = cek_password(baru)
    if err:
        return False, err
    with db() as con:
        con.execute("UPDATE admin SET password_admin=? WHERE id_admin=?", (hash_password(baru), a["id_admin"]))
    catat(a, "Sandi diganti", a["username"])
    return True, "Password berhasil diganti."


# ------------------------------------------------------------------ pengaturan
DEFAULT_SETTINGS = {"buka": "09:00", "tutup": "17:00", "durasi": "60", "jeda": "15"}


def get_settings() -> dict:
    data = {r["kunci"]: r["nilai"] for r in rows("SELECT * FROM pengaturan")}
    cfg = {**DEFAULT_SETTINGS, **data}
    return {"buka": cfg["buka"], "tutup": cfg["tutup"],
            "durasi": int(cfg["durasi"]), "jeda": int(cfg["jeda"])}


def save_settings(buka: str, tutup: str, durasi: int, jeda: int):
    with db() as con:
        for k, v in {"buka": buka, "tutup": tutup, "durasi": durasi, "jeda": jeda}.items():
            con.execute("INSERT OR REPLACE INTO pengaturan (kunci, nilai) VALUES (?,?)", (k, str(v)))


# ------------------------------------------------------------------ slot
def buat_slot(con, tanggal: str, buka: int, tutup: int, durasi: int, jeda: int, id_admin=None):
    """Bentuk slot dari jam operasional. Slot yang beririsan dengan slot lama dilewati."""
    ada = [(to_min(r["jam_mulai"]), to_min(r["jam_selesai"])) for r in con.execute(
        "SELECT jam_mulai, jam_selesai FROM jadwal_studio WHERE tanggal=?", (tanggal,))]
    dibuat = dilewati = 0
    mulai = buka
    while durasi > 0 and mulai + durasi <= tutup:
        selesai = mulai + durasi
        if any(overlap(mulai, selesai, a, b) for a, b in ada):
            dilewati += 1
        else:
            con.execute("INSERT INTO jadwal_studio (tanggal, jam_mulai, jam_selesai, id_admin) "
                        "VALUES (?,?,?,?)", (tanggal, to_hhmm(mulai), to_hhmm(selesai), id_admin))
            ada.append((mulai, selesai))
            dibuat += 1
        mulai = selesai + jeda
    return dibuat, dilewati


def buat_slot_rentang(tgl_awal: date, tgl_akhir: date, buka: str, tutup: str, durasi: int, jeda: int,
                      aktor=None):
    a, err = _izin(aktor, "studio_kelola", "membuat slot")
    if err:
        return False, err, 0, 0
    if to_min(tutup) <= to_min(buka):
        return False, "Jam tutup harus lebih besar dari jam buka.", 0, 0
    if tgl_akhir < tgl_awal:
        return False, "Tanggal akhir tidak boleh sebelum tanggal awal.", 0, 0
    if (tgl_akhir - tgl_awal).days > 62:
        return False, "Rentang tanggal maksimal 63 hari.", 0, 0
    total_dibuat = total_lewat = 0
    with db() as con:
        d = tgl_awal
        while d <= tgl_akhir:
            x, y = buat_slot(con, d.isoformat(), to_min(buka), to_min(tutup), durasi, jeda, a["id_admin"])
            total_dibuat += x
            total_lewat += y
            d += timedelta(days=1)
    save_settings(buka, tutup, durasi, jeda)
    catat(a, "Slot dibuat", f"{tgl_awal} s/d {tgl_akhir}: {total_dibuat} slot")
    return True, "ok", total_dibuat, total_lewat


def tambah_slot_manual(tanggal: str, mulai: str, selesai: str, aktor=None):
    a, err = _izin(aktor, "studio_kelola", "menambah slot manual")
    if err:
        return False, err
    if to_min(selesai) <= to_min(mulai):
        return False, "Jam selesai harus lebih besar dari jam mulai."
    with db() as con:
        for r in con.execute("SELECT jam_mulai, jam_selesai FROM jadwal_studio WHERE tanggal=?", (tanggal,)):
            if overlap(to_min(mulai), to_min(selesai), to_min(r["jam_mulai"]), to_min(r["jam_selesai"])):
                return False, (f"Ditolak: bertabrakan dengan slot {fmt_jam(r['jam_mulai'])}-"
                               f"{fmt_jam(r['jam_selesai'])} pada tanggal yang sama.")
        con.execute("INSERT INTO jadwal_studio (tanggal, jam_mulai, jam_selesai, id_admin) VALUES (?,?,?,?)",
                    (tanggal, mulai, selesai, a["id_admin"]))
    catat(a, "Slot manual ditambah", f"{tanggal} {mulai}-{selesai}")
    return True, "Slot manual ditambahkan."


def toggle_slot(id_jadwal: int, aktor=None):
    a, err = _izin(aktor, "studio_kelola", "mengubah status slot")
    if err:
        return False, err
    with db() as con:
        s = con.execute("SELECT status_jadwal FROM jadwal_studio WHERE id_jadwal=?", (id_jadwal,)).fetchone()
        if not s:
            return False, "Slot tidak ditemukan."
        if s[0] == "Terpesan":
            return False, "Slot sedang terpesan. Batalkan booking-nya dulu."
        baru = "Nonaktif" if s[0] == "Tersedia" else "Tersedia"
        con.execute("UPDATE jadwal_studio SET status_jadwal=? WHERE id_jadwal=?", (baru, id_jadwal))
    catat(a, "Status slot diubah", f"slot #{id_jadwal} -> {baru}")
    return True, f"Slot sekarang berstatus {baru}."


def hapus_slot(id_jadwal: int, aktor=None):
    a, err = _izin(aktor, "studio_kelola", "menghapus slot")
    if err:
        return False, err
    with db() as con:
        if con.execute("SELECT 1 FROM booking WHERE id_jadwal=?", (id_jadwal,)).fetchone():
            return False, "Slot punya riwayat booking, tidak bisa dihapus. Nonaktifkan saja."
        con.execute("DELETE FROM jadwal_studio WHERE id_jadwal=?", (id_jadwal,))
    catat(a, "Slot dihapus", f"slot #{id_jadwal}")
    return True, "Slot dihapus."


def set_tanggal(tanggal: str, buka: bool, aktor=None):
    """Buka / tutup satu tanggal sekaligus (slot terpesan tidak disentuh)."""
    a, err = _izin(aktor, "studio_kelola", "membuka/menutup tanggal")
    if err:
        return False, err
    dari, ke = ("Nonaktif", "Tersedia") if buka else ("Tersedia", "Nonaktif")
    with db() as con:
        cur = con.execute("UPDATE jadwal_studio SET status_jadwal=? WHERE tanggal=? AND status_jadwal=?",
                          (ke, tanggal, dari))
        n = cur.rowcount
    catat(a, "Tanggal dibuka" if buka else "Tanggal ditutup", f"{tanggal}: {n} slot")
    return True, f"{n} slot {'diaktifkan' if buka else 'dinonaktifkan'}."


def bentrok(con, id_jadwal: int, abaikan_booking: int = None) -> bool:
    """True bila slot beririsan dengan booking aktif lain pada tanggal yang sama."""
    s = con.execute("SELECT tanggal, jam_mulai, jam_selesai FROM jadwal_studio WHERE id_jadwal=?",
                    (id_jadwal,)).fetchone()
    q = ("SELECT 1 FROM booking b JOIN jadwal_studio j ON j.id_jadwal=b.id_jadwal "
         "WHERE j.tanggal=? AND b.status_booking IN ('Menunggu','Dikonfirmasi') "
         "AND j.jam_mulai < ? AND ? < j.jam_selesai AND b.id_jadwal != ?")
    params = [s["tanggal"], s["jam_selesai"], s["jam_mulai"], id_jadwal]
    if abaikan_booking:
        q += " AND b.id_booking != ?"
        params.append(abaikan_booking)
    return con.execute(q, params).fetchone() is not None


def slot_tersedia(tanggal: str, durasi_paket: int):
    """Slot Tersedia yang cukup untuk durasi paket dan tidak bentrok dengan booking lain."""
    hasil = []
    with db() as con:
        for s in con.execute("SELECT * FROM jadwal_studio WHERE tanggal=? AND status_jadwal='Tersedia' "
                             "ORDER BY jam_mulai", (tanggal,)).fetchall():
            durasi_slot = to_min(s["jam_selesai"]) - to_min(s["jam_mulai"])
            if durasi_slot >= durasi_paket and not bentrok(con, s["id_jadwal"]):
                hasil.append(dict(s))
    return hasil


def tanggal_berikut_tersedia(dari: str, durasi_paket: int, maks_hari: int = 30):
    d = datetime.strptime(dari, "%Y-%m-%d").date()
    for i in range(1, maks_hari + 1):
        t = (d + timedelta(days=i)).isoformat()
        if slot_tersedia(t, durasi_paket):
            return t
    return None


# ------------------------------------------------------------------ pelanggan
def cari_pelanggan(telepon: str):
    return one("SELECT * FROM pelanggan WHERE no_telepon=?", (telepon,)) if telepon else None


def _pelanggan_upsert(con, nama: str, telepon: str) -> int:
    r = con.execute("SELECT id_pelanggan, nama_pelanggan FROM pelanggan WHERE no_telepon=?",
                    (telepon,)).fetchone()
    if r:
        if nama and nama != r["nama_pelanggan"]:
            con.execute("UPDATE pelanggan SET nama_pelanggan=? WHERE id_pelanggan=?",
                        (nama, r["id_pelanggan"]))
        return r["id_pelanggan"]
    return con.execute("INSERT INTO pelanggan (nama_pelanggan, no_telepon) VALUES (?,?)",
                       (nama, telepon)).lastrowid


def _validasi_pelanggan(nama: str, telepon: str):
    if not nama.strip():
        return "Nama pelanggan wajib diisi."
    if len(telepon) < 9 or len(telepon) > 15:
        return "Nomor telepon tidak valid (9-15 angka)."
    return None


def list_pelanggan(cari: str = ""):
    sql = """SELECT p.id_pelanggan, p.nama_pelanggan, p.no_telepon,
                    COUNT(b.id_booking) AS jml_booking
             FROM pelanggan p LEFT JOIN booking b ON b.id_pelanggan = p.id_pelanggan"""
    params = ()
    if cari:
        sql += " WHERE p.nama_pelanggan LIKE ? OR p.no_telepon LIKE ?"
        params = (f"%{cari}%", f"%{cari}%")
    return rows(sql + " GROUP BY p.id_pelanggan ORDER BY p.nama_pelanggan COLLATE NOCASE", params)


def simpan_pelanggan(nama: str, telepon: str, id_pelanggan: int = None, aktor=None):
    a, err = _izin(aktor, "pelanggan_kelola", "mengelola data pelanggan")
    if err:
        return False, err
    nama, telepon = (nama or "").strip(), norm_phone(telepon)
    err = _validasi_pelanggan(nama, telepon)
    if err:
        return False, err
    with db() as con:
        pemakai = con.execute("SELECT id_pelanggan FROM pelanggan WHERE no_telepon=?",
                              (telepon,)).fetchone()
        if pemakai and pemakai["id_pelanggan"] != id_pelanggan:
            return False, "Nomor telepon sudah dipakai pelanggan lain."
        if id_pelanggan:
            if not con.execute("SELECT 1 FROM pelanggan WHERE id_pelanggan=?", (id_pelanggan,)).fetchone():
                return False, "Pelanggan tidak ditemukan."
            con.execute("UPDATE pelanggan SET nama_pelanggan=?, no_telepon=? WHERE id_pelanggan=?",
                        (nama, telepon, id_pelanggan))
            msg = "Data pelanggan diperbarui."
        else:
            con.execute("INSERT INTO pelanggan (nama_pelanggan, no_telepon) VALUES (?,?)", (nama, telepon))
            msg = "Pelanggan ditambahkan."
    catat(a, "Pelanggan disimpan", f"{nama} ({telepon})")
    return True, msg


def hapus_pelanggan(id_pelanggan: int, aktor=None):
    a, err = _izin(aktor, "pelanggan_kelola", "menghapus pelanggan")
    if err:
        return False, err
    with db() as con:
        if con.execute("SELECT 1 FROM booking WHERE id_pelanggan=?", (id_pelanggan,)).fetchone():
            return False, "Pelanggan punya riwayat booking, tidak bisa dihapus."
        con.execute("DELETE FROM pelanggan WHERE id_pelanggan=?", (id_pelanggan,))
    catat(a, "Pelanggan dihapus", f"#{id_pelanggan}")
    return True, "Pelanggan dihapus."


# ------------------------------------------------------------------ nota
def terbitkan_nota(con, id_booking: int) -> int:
    ada = con.execute("SELECT id_nota FROM nota_antrean WHERE id_booking=?", (id_booking,)).fetchone()
    if ada:
        return ada[0]
    tgl = con.execute("SELECT j.tanggal FROM booking b JOIN jadwal_studio j ON j.id_jadwal=b.id_jadwal "
                      "WHERE b.id_booking=?", (id_booking,)).fetchone()[0]
    # nomor dimulai dari 1 pada setiap TANGGAL BOOKING (bukan tanggal tombol ditekan)
    nomor = con.execute("SELECT COALESCE(MAX(nomor_antrean),0)+1 FROM nota_antrean WHERE tanggal_antrean=?",
                        (tgl,)).fetchone()[0]
    return con.execute("INSERT INTO nota_antrean (id_booking, nomor_antrean, tanggal_antrean) VALUES (?,?,?)",
                       (id_booking, nomor, tgl)).lastrowid


def nota_txt(b: dict) -> str:
    garis = "=" * 34
    return "\n".join([
        garis, "          KLIK STUDIO", "      Nota Antrean Digital", garis,
        f"Nomor Antrean : {int(b['nomor_antrean']):03d}",
        f"Tanggal       : {tgl_id(b['tanggal'])}",
        f"Jam           : {fmt_jam(b['jam_mulai'])} - {fmt_jam(b['jam_selesai'])}",
        f"Nama          : {b['nama_pelanggan']}",
        f"Telepon       : {b['no_telepon']}",
        f"Paket         : {b['nama_paket']} ({b['durasi_sesi']} menit)",
        f"Harga         : {rupiah(b['harga'])}",
        f"ID Booking    : {b['id_booking']}",
        f"Status        : {b['status_booking']}",
        f"Diterbitkan   : {b['waktu_terbit']}",
        garis, "Terima kasih sudah memilih KlikStudio!", garis,
    ])


# ------------------------------------------------------------------ booking
def simpan_booking(nama: str, telepon: str, id_paket: int, id_jadwal: int, konfirmasi: bool, aktor=None):
    a, err = _izin(aktor, "booking_buat", "membuat booking")
    if err:
        return False, err, None
    nama = (nama or "").strip()
    telepon = norm_phone(telepon)
    err = _validasi_pelanggan(nama, telepon)
    if err:
        return False, err, None
    with db() as con:
        slot = con.execute("SELECT * FROM jadwal_studio WHERE id_jadwal=?", (id_jadwal,)).fetchone()
        paket = con.execute("SELECT * FROM paket_foto WHERE id_paket=?", (id_paket,)).fetchone()
        if not slot or not paket:
            return False, "Slot atau paket tidak ditemukan.", None
        if slot["status_jadwal"] != "Tersedia":
            return False, "Ditolak: slot sudah tidak tersedia.", None
        if to_min(slot["jam_selesai"]) - to_min(slot["jam_mulai"]) < paket["durasi_sesi"]:
            return False, f"Ditolak: slot belum cukup untuk durasi {paket['durasi_sesi']} menit.", None
        if bentrok(con, id_jadwal):
            return False, "Ditolak: jadwal bertabrakan dengan booking lain.", None
        id_pel = _pelanggan_upsert(con, nama, telepon)
        id_b = con.execute("INSERT INTO booking (id_admin, id_pelanggan, id_paket, id_jadwal, status_booking) "
                           "VALUES (?,?,?,?, 'Menunggu')",
                           (a["id_admin"], id_pel, id_paket, id_jadwal)).lastrowid
        con.execute("UPDATE jadwal_studio SET status_jadwal='Terpesan' WHERE id_jadwal=?", (id_jadwal,))
        if konfirmasi:
            terbitkan_nota(con, id_b)
            con.execute("UPDATE booking SET status_booking='Dikonfirmasi' WHERE id_booking=?", (id_b,))
    catat(a, "Booking dibuat", f"#{id_b} {nama} ({'Dikonfirmasi' if konfirmasi else 'Menunggu'})")
    msg = "Booking disimpan & dikonfirmasi. Nota antrean terbit." if konfirmasi \
        else "Booking disimpan dengan status Menunggu (belum ada nota)."
    return True, msg, id_b


def ubah_status(id_booking: int, baru: str, aktor=None, alasan: str = None):
    izin = "booking_batal" if baru == "Dibatalkan" else "booking_status"
    a, err = _izin(aktor, izin, "membatalkan booking" if baru == "Dibatalkan" else "mengubah status booking")
    if err:
        return False, err
    with db() as con:
        b = con.execute("SELECT * FROM booking WHERE id_booking=?", (id_booking,)).fetchone()
        if not b:
            return False, "Booking tidak ditemukan."
        lama = b["status_booking"]
        if baru == lama:
            return False, f"Booking sudah berstatus {lama}."
        if baru not in TRANSISI[lama]:
            if lama == "Menunggu" and baru == "Selesai":
                return False, "Ditolak sistem: booking Menunggu tidak boleh langsung Selesai. Konfirmasi dulu."
            if not TRANSISI[lama]:
                return False, f"Ditolak sistem: booking {lama} sudah final dan tidak bisa diubah."
            return False, f"Ditolak sistem: {lama} tidak bisa langsung menjadi {baru}."
        if baru == "Dikonfirmasi":
            terbitkan_nota(con, id_booking)
        if baru == "Dibatalkan":
            alasan = (alasan or "").strip()
            if not alasan:
                if a["id_admin"] is None:
                    alasan = "Pembatalan data simulasi"
                else:
                    return False, "Alasan pembatalan wajib diisi."
            con.execute("UPDATE jadwal_studio SET status_jadwal='Tersedia' WHERE id_jadwal=?", (b["id_jadwal"],))
            con.execute(
                "UPDATE booking SET status_booking=?, dibatalkan_oleh=?, dibatalkan_pada=datetime('now','localtime'), "
                "alasan_pembatalan=? WHERE id_booking=?",
                (baru, a["id_admin"], alasan, id_booking))
        else:
            con.execute("UPDATE booking SET status_booking=? WHERE id_booking=?", (baru, id_booking))
    catat(a, "Status booking diubah",
          f"#{id_booking}: {lama} -> {baru}" + (f" | Alasan: {alasan}" if baru == "Dibatalkan" else ""))
    pesan = {"Dikonfirmasi": "Booking dikonfirmasi, nota antrean diterbitkan.",
             "Selesai": "Booking ditandai Selesai.",
             "Dibatalkan": "Booking dibatalkan, slot dilepas dan bisa dipesan kembali."}
    return True, pesan[baru]


def edit_booking(id_booking: int, nama: str, telepon: str, id_paket: int, aktor=None):
    a, err = _izin(aktor, "booking_edit", "mengedit booking")
    if err:
        return False, err
    nama, telepon = (nama or "").strip(), norm_phone(telepon)
    err = _validasi_pelanggan(nama, telepon)
    if err:
        return False, err
    with db() as con:
        b = con.execute(BOOKING_SQL + " WHERE b.id_booking=?", (id_booking,)).fetchone()
        if not b or b["status_booking"] not in STATUS_AKTIF:
            return False, "Hanya booking Menunggu / Dikonfirmasi yang bisa diedit."
        paket = con.execute("SELECT * FROM paket_foto WHERE id_paket=?", (id_paket,)).fetchone()
        if not paket:
            return False, "Paket tidak ditemukan."
        if to_min(b["jam_selesai"]) - to_min(b["jam_mulai"]) < paket["durasi_sesi"]:
            return False, "Ditolak: slot booking ini tidak cukup untuk durasi paket yang dipilih."
        id_pel = _pelanggan_upsert(con, nama, telepon)
        con.execute("UPDATE booking SET id_pelanggan=?, id_paket=? WHERE id_booking=?",
                    (id_pel, id_paket, id_booking))
    catat(a, "Booking diedit", f"#{id_booking}")
    return True, "Perubahan booking disimpan."


def hapus_booking(id_booking: int, aktor=None):
    """Booking tidak boleh dihapus fisik; gunakan pembatalan beralasan."""
    return False, "Ditolak: booking tidak boleh dihapus fisik. Gunakan pembatalan dengan alasan."


def get_booking(id_booking: int):
    return one(BOOKING_SQL + " WHERE b.id_booking=?", (id_booking,))


def list_booking(where: str = "", params=()):
    return rows(BOOKING_SQL + (" WHERE " + where if where else "") + " ORDER BY j.tanggal DESC, j.jam_mulai", params)


# ------------------------------------------------------------------ paket foto
def simpan_paket(nama: str, durasi: int, harga: int, id_paket: int = None, aktor=None):
    a, err = _izin(aktor, "studio_kelola", "mengelola paket foto")
    if err:
        return False, err
    nama = (nama or "").strip()
    if not nama:
        return False, "Nama paket wajib diisi."
    with db() as con:
        if id_paket:
            con.execute("UPDATE paket_foto SET nama_paket=?, durasi_sesi=?, harga=? WHERE id_paket=?",
                        (nama, durasi, harga, id_paket))
            msg = "Paket diperbarui."
        else:
            con.execute("INSERT INTO paket_foto (nama_paket, durasi_sesi, harga) VALUES (?,?,?)",
                        (nama, durasi, harga))
            msg = "Paket ditambahkan."
    catat(a, "Paket disimpan", f"{nama} ({durasi} mnt, {rupiah(harga)})")
    return True, msg


def hapus_paket(id_paket: int, aktor=None):
    a, err = _izin(aktor, "studio_kelola", "menghapus paket foto")
    if err:
        return False, err
    with db() as con:
        if con.execute("SELECT 1 FROM booking WHERE id_paket=?", (id_paket,)).fetchone():
            return False, "Paket sudah dipakai di booking, tidak bisa dihapus."
        con.execute("DELETE FROM paket_foto WHERE id_paket=?", (id_paket,))
    catat(a, "Paket dihapus", f"#{id_paket}")
    return True, "Paket dihapus."


# ------------------------------------------------------------------ demo & uji
DEMO_PELANGGAN = [("Demo Anisa", "081200000001"), ("Demo Bagas", "081200000002"),
                  ("Demo Citra", "081200000003")]


def siapkan_demo(aktor=None):
    """Isi 3 booking contoh (Menunggu, Dikonfirmasi, Selesai). Aman dijalankan berulang."""
    a, err = _izin(aktor, "demo_siapkan", "menyiapkan data demo")
    if err:
        return False, err, None
    telp = [t for _, t in DEMO_PELANGGAN]
    ada = one("SELECT COUNT(*) c FROM booking b JOIN pelanggan p ON p.id_pelanggan=b.id_pelanggan "
              "WHERE p.no_telepon IN (?,?,?)", telp)["c"]
    if ada >= 3:
        return True, "Data demo sudah tersedia (tidak digandakan).", {"booking": ada}
    paket = one("SELECT * FROM paket_foto ORDER BY durasi_sesi, id_paket")
    if not paket:
        return False, "Belum ada paket foto.", None
    cfg = get_settings()
    dipilih = []
    for i in range(14):
        tgl = (date.today() + timedelta(days=i)).isoformat()
        with db() as con:
            buat_slot(con, tgl, to_min(cfg["buka"]), to_min(cfg["tutup"]), cfg["durasi"], cfg["jeda"],
                      a["id_admin"])
        for s in slot_tersedia(tgl, paket["durasi_sesi"]):
            if len(dipilih) < 3:
                dipilih.append(s)
        if len(dipilih) == 3:
            break
    if len(dipilih) < 3:
        return False, "Slot kosong tidak cukup untuk data demo.", None
    ids = []
    for (nama, tel), slot, konfirm in zip(DEMO_PELANGGAN, dipilih, (False, True, True)):
        ok, msg, idb = simpan_booking(nama, tel, paket["id_paket"], slot["id_jadwal"], konfirm, aktor=a)
        if not ok:
            return False, msg, None
        ids.append(idb)
    ok, msg = ubah_status(ids[2], "Selesai", aktor=a)
    if not ok:
        return False, msg, None
    catat(a, "Data demo disiapkan", f"booking {ids}")
    return True, "3 booking demo dibuat (Menunggu, Dikonfirmasi, Selesai).", {"booking": ids}


def catat_uji(aktor, catatan: str = ""):
    catat(aktor, "Uji aplikasi dijalankan", catatan)


def cek_kesehatan():
    """Pemeriksaan konsistensi data. Status: Lulus / Peringatan / Gagal."""
    hasil = []

    def tambah(cek, ok, detail, peringatan=False):
        hasil.append({"cek": cek, "status": "Lulus" if ok else ("Peringatan" if peringatan else "Gagal"),
                      "detail": detail})

    ada = {r["name"] for r in rows("SELECT name FROM sqlite_master WHERE type='table'")}
    wajib = {"admin", "pelanggan", "paket_foto", "jadwal_studio", "booking", "nota_antrean",
             "pengaturan", "jejak_aktivitas"}
    kurang = sorted(wajib - ada)
    tambah("Tabel lengkap", not kurang, "Semua tabel tersedia." if not kurang else f"Hilang: {', '.join(kurang)}")

    plain = rows("SELECT username FROM admin WHERE password_admin NOT LIKE 'pbkdf2_sha256$%'")
    tambah("Password terenkripsi (hash)", not plain,
           "Semua password berupa hash." if not plain else f"Belum hash: {', '.join(p['username'] for p in plain)}")

    n_owner = one("SELECT COUNT(*) c FROM admin WHERE role='Owner' AND status_akun='Aktif'")["c"]
    tambah("Ada akun Owner aktif", n_owner >= 1, f"{n_owner} Owner aktif.", peringatan=True)

    bentrok_ = rows("""SELECT b1.id_booking a, b2.id_booking b FROM booking b1
        JOIN jadwal_studio j1 ON j1.id_jadwal=b1.id_jadwal
        JOIN booking b2 ON b2.id_booking>b1.id_booking
        JOIN jadwal_studio j2 ON j2.id_jadwal=b2.id_jadwal AND j2.tanggal=j1.tanggal
        WHERE b1.status_booking IN ('Menunggu','Dikonfirmasi') AND b2.status_booking IN ('Menunggu','Dikonfirmasi')
          AND j1.jam_mulai < j2.jam_selesai AND j2.jam_mulai < j1.jam_selesai""")
    tambah("Tidak ada jadwal bentrok", not bentrok_,
           "Tidak ada booking aktif yang bertabrakan." if not bentrok_ else f"{len(bentrok_)} pasangan bentrok.")

    salah_slot = rows("""SELECT b.id_booking FROM booking b JOIN jadwal_studio j ON j.id_jadwal=b.id_jadwal
        WHERE b.status_booking!='Dibatalkan' AND j.status_jadwal!='Terpesan'""")
    slot_yatim = rows("""SELECT j.id_jadwal FROM jadwal_studio j WHERE j.status_jadwal='Terpesan' AND NOT EXISTS
        (SELECT 1 FROM booking b WHERE b.id_jadwal=j.id_jadwal AND b.status_booking!='Dibatalkan')""")
    tambah("Status slot sesuai booking", not salah_slot and not slot_yatim,
           "Slot Terpesan sesuai booking." if not (salah_slot or slot_yatim)
           else f"{len(salah_slot)} booking tanpa slot terpesan, {len(slot_yatim)} slot terpesan tanpa booking.")

    nota_salah = rows("""SELECT b.id_booking FROM booking b LEFT JOIN nota_antrean n ON n.id_booking=b.id_booking
        WHERE (b.status_booking IN ('Dikonfirmasi','Selesai') AND n.id_nota IS NULL)
           OR (b.status_booking='Menunggu' AND n.id_nota IS NOT NULL)""")
    tambah("Nota sesuai status booking", not nota_salah,
           "Nota ada pada booking terkonfirmasi/selesai saja." if not nota_salah
           else f"{len(nota_salah)} booking tidak sesuai aturan nota.")

    dobel = rows("SELECT tanggal_antrean, nomor_antrean FROM nota_antrean "
                 "GROUP BY tanggal_antrean, nomor_antrean HAVING COUNT(*)>1")
    tambah("Nomor antrean unik per tanggal", not dobel, "Tidak ada nomor ganda." if not dobel else f"{len(dobel)} ganda.")

    fk = rows("PRAGMA foreign_key_check")
    tambah("Integritas relasi (foreign key)", not fk, "Semua relasi valid." if not fk else f"{len(fk)} relasi rusak.")
    return hasil


# ------------------------------------------------------------------ inisialisasi
def _migrasi_admin(con):
    kolom = {r["name"] for r in con.execute("PRAGMA table_info(admin)")}
    baru = "role" not in kolom
    if baru:
        con.execute("ALTER TABLE admin ADD COLUMN role TEXT NOT NULL DEFAULT 'Petugas'")
    if "status_akun" not in kolom:
        con.execute("ALTER TABLE admin ADD COLUMN status_akun TEXT NOT NULL DEFAULT 'Aktif'")
    if baru:      # database lama: akun tertua jadi Owner, sisanya Admin
        con.execute("UPDATE admin SET role='Admin'")
        con.execute("UPDATE admin SET role='Owner' WHERE id_admin=(SELECT MIN(id_admin) FROM admin)")
    con.execute("UPDATE admin SET role='Admin' WHERE role='Kepala'")
    con.execute("UPDATE admin SET role='Petugas' WHERE role='Kasir'")


def _migrasi_booking(con):
    kolom = {r["name"] for r in con.execute("PRAGMA table_info(booking)")}
    if "dibatalkan_oleh" not in kolom:
        con.execute("ALTER TABLE booking ADD COLUMN dibatalkan_oleh INTEGER REFERENCES admin(id_admin)")
    if "dibatalkan_pada" not in kolom:
        con.execute("ALTER TABLE booking ADD COLUMN dibatalkan_pada TEXT")
    if "alasan_pembatalan" not in kolom:
        con.execute("ALTER TABLE booking ADD COLUMN alasan_pembatalan TEXT")


def init_db(seed_contoh: bool = True):
    with db() as con:
        con.executescript(SCHEMA)
        _migrasi_admin(con)
        _migrasi_booking(con)
        if con.execute("SELECT COUNT(*) FROM paket_foto").fetchone()[0] == 0:
            con.executemany("INSERT INTO paket_foto (nama_paket, durasi_sesi, harga) VALUES (?,?,?)",
                            [("Paket Solo", 30, 150000), ("Paket Couple", 60, 300000),
                             ("Paket Family", 60, 450000)])
        if seed_contoh and con.execute("SELECT COUNT(*) FROM jadwal_studio").fetchone()[0] == 0:
            cfg = DEFAULT_SETTINGS
            hari_ini = date.today()
            for i in range(7):
                buat_slot(con, (hari_ini + timedelta(days=i)).isoformat(), to_min(cfg["buka"]),
                          to_min(cfg["tutup"]), int(cfg["durasi"]), int(cfg["jeda"]))
    if seed_contoh and not rows("SELECT 1 FROM booking LIMIT 1"):
        _seed_contoh()


def _seed_contoh():
    """Data contoh: Rina (Couple) & Dimas (Solo) masih Menunggu, Salsa sudah Dikonfirmasi."""
    t = date.today().isoformat()
    slots = rows("SELECT * FROM jadwal_studio WHERE tanggal=? ORDER BY jam_mulai", (t,))
    paket = {p["nama_paket"]: p["id_paket"] for p in rows("SELECT * FROM paket_foto")}
    if len(slots) >= 4 and {"Paket Couple", "Paket Solo", "Paket Family"} <= set(paket):
        simpan_booking("Rina Wulandari", "081234567801", paket["Paket Couple"], slots[1]["id_jadwal"], False, SISTEM)
        simpan_booking("Dimas Prakoso", "081234567802", paket["Paket Solo"], slots[2]["id_jadwal"], False, SISTEM)
        simpan_booking("Salsa Amelia", "081234567803", paket["Paket Family"], slots[0]["id_jadwal"], True, SISTEM)


# Laporan dipisah ke laporan.py; diekspor ulang agar `database.rekap_periode` tetap bisa dipakai.
from laporan import rekap_harian, rekap_periode  # noqa: E402,F401
