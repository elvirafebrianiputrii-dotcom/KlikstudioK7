# -*- coding: utf-8 -*-
"""
KlikStudio - modul keamanan.

Berisi: hash & verifikasi password (PBKDF2-SHA256), validasi username/password,
matriks hak akses per peran (Owner / Admin / Petugas), dan pembatas percobaan login.
File ini tidak memakai Streamlit maupun database, sehingga mudah diuji sendiri.
"""
import hashlib
import hmac
import re
import secrets
import time

PASSWORD_ITERATIONS = 260_000

OWNER, ADMIN, PETUGAS = "Owner", "Admin", "Petugas"
PERAN = (OWNER, ADMIN, PETUGAS)

# Pengguna internal untuk skrip (seed, data demo). Tidak pernah berasal dari login.
SISTEM = {"id_admin": None, "username": "sistem", "nama": "Sistem", "peran": ADMIN,
          "status_akun": "Aktif"}

# izin -> peran yang boleh melakukannya
IZIN = {
    "booking_buat":       {ADMIN, PETUGAS},
    "booking_status":     {ADMIN, PETUGAS},   # Dikonfirmasi / Selesai
    "booking_edit":       {ADMIN, PETUGAS},
    "booking_batal":      {ADMIN},            # hanya Admin
    "booking_hapus":      {ADMIN},
    "studio_kelola":      {ADMIN},            # jam operasional, slot, paket foto
    "pelanggan_kelola":   {ADMIN},
    "laporan_lihat":      {OWNER, ADMIN},
    "jejak_lihat":        {OWNER, ADMIN},
    "akun_tambah_petugas": {OWNER, ADMIN},
    "akun_kelola":        {OWNER},            # setujui/tolak, ubah peran, hapus, buat Admin
    "demo_siapkan":       {ADMIN},
    "uji_jalankan":       {ADMIN},
}


def boleh(aktor, izin: str) -> bool:
    """True bila aktor (dict sesi) berstatus Aktif dan perannya memiliki izin tersebut."""
    if not aktor or izin not in IZIN:
        return False
    if aktor.get("status_akun", "Aktif") != "Aktif":
        return False
    return aktor.get("peran") in IZIN[izin]


# ------------------------------------------------------------------ password
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt), PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algoritma, iterasi, salt, expected = stored.split("$", 3)
        if algoritma != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt), int(iterasi))
        return hmac.compare_digest(digest.hex(), expected)
    except (AttributeError, TypeError, ValueError):
        return False


# ------------------------------------------------------------------ validasi
def cek_username(username: str):
    """Kembalikan pesan error, atau None bila valid."""
    if not 3 <= len(username or "") <= 32 or not re.fullmatch(r"[A-Za-z0-9_]+", username or ""):
        return "Username harus 3-32 karakter dan hanya boleh berisi huruf, angka, atau underscore."
    return None


def cek_password(password: str):
    if not 8 <= len(password or "") <= 128:
        return "Password harus 8-128 karakter."
    return None


# ------------------------------------------------------------------ pembatas login
MAKS_GAGAL = 5
JENDELA_DETIK = 300
_gagal = {}   # username(lowercase) -> [waktu kegagalan]


def _bersihkan(kunci: str, sekarang: float):
    _gagal[kunci] = [t for t in _gagal.get(kunci, []) if sekarang - t < JENDELA_DETIK]


def catat_gagal(username: str, sekarang: float = None):
    sekarang = time.time() if sekarang is None else sekarang
    kunci = (username or "").strip().lower()
    _bersihkan(kunci, sekarang)
    _gagal[kunci].append(sekarang)


def terkunci(username: str, sekarang: float = None) -> bool:
    """True bila sudah MAKS_GAGAL kali salah dalam JENDELA_DETIK terakhir."""
    sekarang = time.time() if sekarang is None else sekarang
    kunci = (username or "").strip().lower()
    _bersihkan(kunci, sekarang)
    return len(_gagal[kunci]) >= MAKS_GAGAL


def reset_gagal(username: str):
    _gagal.pop((username or "").strip().lower(), None)
