# -*- coding: utf-8 -*-
"""
KlikStudio - pengisi data simulasi multi-periode.

Membuat slot, pelanggan, dan booking untuk beberapa bulan ke belakang (ditambah
seminggu ke depan) supaya Dasbor & Laporan terlihat bermakna.

    python seed_simulasi.py                 # 3 bulan, minta konfirmasi bila perlu
    python seed_simulasi.py --bulan 6       # 6 bulan ke belakang
    python seed_simulasi.py --ulang         # hapus data simulasi lama, buat ulang
    python seed_simulasi.py --ya            # lewati pertanyaan konfirmasi

Aman dijalankan ulang: pelanggan simulasi dikenali dari nomor telepon berawalan
08990, sehingga data asli tidak pernah dihapus. Tanpa --ulang, skrip berhenti bila
data simulasi sudah ada.
"""
import argparse
import random
import sys
from datetime import date, timedelta

import database as dbx
import laporan
from keamanan import SISTEM

PREFIX = "08990"      # awalan nomor telepon pelanggan simulasi
JUMLAH_PELANGGAN = 40
NAMA_DEPAN = ["Rina", "Dimas", "Salsa", "Bagas", "Citra", "Fajar", "Nadia", "Rizky", "Putri", "Andre",
              "Maya", "Tegar", "Livia", "Arga", "Sekar", "Yoga", "Intan", "Bima", "Kirana", "Reza"]
NAMA_BELAKANG = ["Pratama", "Wulandari", "Saputra", "Lestari", "Hidayat", "Anggraini", "Nugroho",
                 "Permata", "Kusuma", "Maharani"]


def jumlah_simulasi() -> int:
    return dbx.one("SELECT COUNT(*) c FROM pelanggan WHERE no_telepon LIKE ?", (PREFIX + "%",))["c"]


def jumlah_non_simulasi() -> int:
    return dbx.one("SELECT COUNT(*) c FROM booking b JOIN pelanggan p ON p.id_pelanggan=b.id_pelanggan "
                   "WHERE p.no_telepon NOT LIKE ?", (PREFIX + "%",))["c"]


def hapus_simulasi() -> int:
    """Hapus booking, nota, dan pelanggan simulasi saja. Slot dilepas kembali."""
    with dbx.db() as con:
        ids = [r[0] for r in con.execute(
            "SELECT b.id_booking FROM booking b JOIN pelanggan p ON p.id_pelanggan=b.id_pelanggan "
            "WHERE p.no_telepon LIKE ?", (PREFIX + "%",))]
        for i in ids:
            con.execute("DELETE FROM nota_antrean WHERE id_booking=?", (i,))
            con.execute("DELETE FROM booking WHERE id_booking=?", (i,))
        con.execute("DELETE FROM pelanggan WHERE no_telepon LIKE ?", (PREFIX + "%",))
        con.execute("UPDATE jadwal_studio SET status_jadwal='Tersedia' WHERE status_jadwal='Terpesan' AND NOT EXISTS "
                    "(SELECT 1 FROM booking b WHERE b.id_jadwal=jadwal_studio.id_jadwal "
                    "AND b.status_booking!='Dibatalkan')")
    return len(ids)


def isi_simulasi(bulan: int = 3, seed: int = 42, hari_ini: date = None) -> dict:
    """Buat data simulasi. Hasil sama untuk seed yang sama. Mengembalikan ringkasan."""
    rnd = random.Random(seed)
    hari_ini = hari_ini or date.today()
    mulai = hari_ini - timedelta(days=30 * bulan)
    akhir = hari_ini + timedelta(days=7)
    dbx.init_db(seed_contoh=False)
    cfg = dbx.get_settings()
    pakets = dbx.rows("SELECT * FROM paket_foto ORDER BY id_paket")
    if not pakets:
        raise RuntimeError("Belum ada paket foto.")

    with dbx.db() as con:                       # slot: buka Senin-Sabtu, Minggu libur
        d = mulai
        while d <= akhir:
            if d.weekday() != 6:
                dbx.buat_slot(con, d.isoformat(), dbx.to_min(cfg["buka"]), dbx.to_min(cfg["tutup"]),
                              cfg["durasi"], cfg["jeda"])
            d += timedelta(days=1)

    pelanggan = [(f"{rnd.choice(NAMA_DEPAN)} {rnd.choice(NAMA_BELAKANG)}", f"{PREFIX}{i:06d}")
                 for i in range(1, JUMLAH_PELANGGAN + 1)]
    bobot = [5, 3, 2][:len(pakets)] + [1] * max(0, len(pakets) - 3)
    ringkas = {"Menunggu": 0, "Dikonfirmasi": 0, "Selesai": 0, "Dibatalkan": 0, "gagal": 0}

    d = mulai
    while d <= akhir:
        if d.weekday() != 6:
            n = rnd.choice([1, 2, 2, 3, 3, 4]) + (1 if d.weekday() == 5 else 0)      # Sabtu lebih ramai
            for _ in range(n):
                paket = rnd.choices(pakets, weights=bobot)[0]
                slots = dbx.slot_tersedia(d.isoformat(), paket["durasi_sesi"])
                if not slots:
                    continue
                slot = rnd.choice(slots)
                nama, telp = rnd.choice(pelanggan)
                r = rnd.random()
                if d < hari_ini:                       # masa lalu: selesai atau batal
                    akhir_status = "Selesai" if r < 0.82 else "Dibatalkan"
                else:                                  # hari ini & ke depan: belum selesai
                    akhir_status = "Dikonfirmasi" if r < 0.5 else "Menunggu"
                dikonfirmasi_dulu = akhir_status in ("Dikonfirmasi", "Selesai") or rnd.random() < 0.5
                ok, _, idb = dbx.simpan_booking(nama, telp, paket["id_paket"], slot["id_jadwal"],
                                                dikonfirmasi_dulu, aktor=SISTEM)
                if not ok:
                    ringkas["gagal"] += 1
                    continue
                if akhir_status in ("Selesai", "Dibatalkan"):
                    ok, _ = dbx.ubah_status(idb, akhir_status, aktor=SISTEM)
                    if not ok:
                        ringkas["gagal"] += 1
                        continue
                ringkas[akhir_status] += 1
        d += timedelta(days=1)

    rk = laporan.rekap_periode(mulai, akhir)
    return {"mulai": mulai, "akhir": akhir, "booking": rk["total"], "pendapatan": rk["pendapatan"],
            "pelanggan_unik": rk["pelanggan_unik"], "status": ringkas}


def _tanya(pesan: str) -> bool:
    return input(pesan + " (ketik 'ya' untuk lanjut): ").strip().lower() in ("ya", "y")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Isi data simulasi multi-periode untuk KlikStudio.")
    p.add_argument("--bulan", type=int, default=3, help="jumlah bulan ke belakang (default 3)")
    p.add_argument("--seed", type=int, default=42, help="angka acak agar hasil bisa diulang")
    p.add_argument("--ulang", action="store_true", help="hapus data simulasi lama lalu buat ulang")
    p.add_argument("--ya", action="store_true", help="lewati semua pertanyaan konfirmasi")
    p.add_argument("--db", help="path file database (default: klikstudio_app.db)")
    a = p.parse_args(argv)
    if not 1 <= a.bulan <= 24:
        print("--bulan harus 1-24.")
        return 2
    if a.db:
        dbx.DB_PATH = dbx.Path(a.db)
    dbx.init_db(seed_contoh=False)

    ada = jumlah_simulasi()
    if ada and not a.ulang:
        print(f"Data simulasi sudah ada ({ada} pelanggan). Tidak ada yang diubah.\n"
              "Pakai --ulang untuk menghapus data simulasi lama lalu membuatnya lagi.")
        return 0
    asli = jumlah_non_simulasi()
    if asli and not a.ya:
        print(f"Database berisi {asli} booking non-simulasi (data asli/contoh).")
        print("Data simulasi akan DITAMBAHKAN di samping data itu; data asli tidak dihapus.")
        if not _tanya("Lanjutkan?"):
            print("Dibatalkan.")
            return 1
    if ada and a.ulang:
        if not a.ya and not _tanya(f"Hapus {ada} pelanggan simulasi beserta booking-nya?"):
            print("Dibatalkan.")
            return 1
        print(f"Dihapus: {hapus_simulasi()} booking simulasi.")

    h = isi_simulasi(a.bulan, a.seed)
    print(f"Selesai. Periode {h['mulai']} s/d {h['akhir']}")
    print(f"  Booking          : {h['booking']}")
    print(f"  Pelanggan unik   : {h['pelanggan_unik']}")
    print(f"  Pendapatan       : {dbx.rupiah(h['pendapatan'])}")
    print("  Status           : " + ", ".join(f"{k}={v}" for k, v in h["status"].items() if k != "gagal"))
    if h["status"]["gagal"]:
        print(f"  (dilewati karena tidak valid: {h['status']['gagal']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
