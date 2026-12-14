# -*- coding: utf-8 -*-
"""
KlikStudio - modul laporan (rekap periode untuk Dasbor & Laporan).

Pendapatan dihitung hanya dari booking berstatus Selesai. Booking Dibatalkan ikut
dihitung di `total`/`status`, tetapi tidak di `per_paket` dan `pelanggan_unik`.
Modul ini mengambil data lewat `database` secara lazy (di dalam fungsi) agar tidak
terjadi impor melingkar.
"""
import csv
import io
import calendar
from datetime import date, datetime, timedelta


def _dbx():
    import database
    return database


def _iso(v) -> str:
    return v.isoformat() if isinstance(v, (date, datetime)) else str(v)


def rekap_periode(awal, akhir) -> dict:
    """Rekap booking pada rentang tanggal booking [awal, akhir] (inklusif)."""
    dbx = _dbx()
    awal, akhir = _iso(awal), _iso(akhir)
    data = dbx.list_booking("j.tanggal BETWEEN ? AND ?", (awal, akhir))
    status = {s: 0 for s in dbx.STATUS_BOOKING}
    pendapatan = 0
    per_paket, pelanggan = {}, set()
    for b in data:
        status[b["status_booking"]] += 1
        if b["status_booking"] == "Selesai":
            pendapatan += b["harga"]
        if b["status_booking"] != "Dibatalkan":
            pelanggan.add(b["id_pelanggan"])
            p = per_paket.setdefault(b["nama_paket"], [0, 0])
            p[0] += 1
            if b["status_booking"] == "Selesai":
                p[1] += b["harga"]
    urut = sorted(per_paket.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))
    return {
        "awal": awal, "akhir": akhir,
        "total": len(data), "status": status, "pendapatan": pendapatan,
        "per_paket": [(nama, v[0], v[1]) for nama, v in urut],   # (paket, jumlah, pendapatan)
        "pelanggan_unik": len(pelanggan),
        "rows": data,
    }


def rekap_harian(awal, akhir) -> list:
    """Daftar per hari: [{'tanggal', 'booking', 'pendapatan'}], hari kosong tetap muncul (nol)."""
    data = rekap_periode(awal, akhir)
    per = {}
    for b in data["rows"]:
        if b["status_booking"] == "Dibatalkan":
            continue
        d = per.setdefault(b["tanggal"], {"booking": 0, "pendapatan": 0})
        d["booking"] += 1
        if b["status_booking"] == "Selesai":
            d["pendapatan"] += b["harga"]
    d0 = datetime.strptime(data["awal"], "%Y-%m-%d").date()
    d1 = datetime.strptime(data["akhir"], "%Y-%m-%d").date()
    hasil, d = [], d0
    while d <= d1 and (d - d0).days <= 400:
        v = per.get(d.isoformat(), {"booking": 0, "pendapatan": 0})
        hasil.append({"tanggal": d.isoformat(), **v})
        d += timedelta(days=1)
    return hasil


def rekap_saat_ini(hari=None) -> dict:
    """KPI kondisi saat ini; tidak dipengaruhi filter periode dasbor."""
    dbx = _dbx()
    hari = _iso(hari or date.today())
    menunggu = dbx.one(
        "SELECT COUNT(*) c FROM booking WHERE status_booking='Menunggu'")["c"]
    slot_tersedia = dbx.one(
        "SELECT COUNT(*) c FROM jadwal_studio WHERE tanggal=? AND status_jadwal='Tersedia'",
        (hari,))["c"]
    konfirmasi_mendatang = dbx.one(
        "SELECT COUNT(*) c FROM booking b JOIN jadwal_studio j ON j.id_jadwal=b.id_jadwal "
        "WHERE b.status_booking='Dikonfirmasi' AND j.tanggal>?",
        (hari,))["c"]
    return {
        "menunggu": menunggu,
        "slot_tersedia_hari_ini": slot_tersedia,
        "konfirmasi_mendatang": konfirmasi_mendatang,
    }


def periode_pembanding(awal, akhir, pilihan: str):
    """Kembalikan periode pembanding setara atau None untuk Semua waktu."""
    awal, akhir = date.fromisoformat(_iso(awal)), date.fromisoformat(_iso(akhir))
    if pilihan == "Semua waktu":
        return None
    if pilihan == "Bulan ini":
        bulan_lalu = awal.replace(day=1) - timedelta(days=1)
        mulai = bulan_lalu.replace(day=1)
        akhir_lalu = bulan_lalu.replace(day=min(akhir.day, bulan_lalu.day))
        return mulai, akhir_lalu
    if pilihan == "Tahun ini":
        tahun = awal.year - 1
        akhir_lalu = date(tahun, akhir.month,
                          min(akhir.day, calendar.monthrange(tahun, akhir.month)[1]))
        return date(tahun, 1, 1), akhir_lalu
    durasi = (akhir - awal).days + 1
    akhir_lalu = awal - timedelta(days=1)
    return akhir_lalu - timedelta(days=durasi - 1), akhir_lalu


def perubahan_persen(nilai: int, pembanding: int) -> str:
    """Format perubahan tanpa membagi nol."""
    if pembanding == 0:
        return "Pembanding nol - perubahan tidak dihitung."
    persen = (nilai - pembanding) / pembanding * 100
    return f"{persen:+.1f}% dibanding pembanding"


def prioritas_tindak_lanjut(hari=None, batas: int = 5) -> list:
    """Booking Menunggu terdekat yang perlu dikonfirmasi atau ditindaklanjuti."""
    dbx = _dbx()
    hari = _iso(hari or date.today())
    return dbx.rows(
        dbx.BOOKING_SQL +
        " WHERE b.status_booking='Menunggu' AND j.tanggal>=? "
        "ORDER BY j.tanggal, j.jam_mulai LIMIT ?",
        (hari, batas))


def csv_booking(rekap: dict) -> bytes:
    """Ekspor daftar booking pada rekap ke CSV (UTF-8 dengan BOM agar rapi di Excel)."""
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["ID", "Tanggal", "Jam", "Pelanggan", "Telepon", "Paket", "Harga", "Status", "No. Antrean"])
    for b in rekap["rows"]:
        w.writerow([b["id_booking"], b["tanggal"], f"{b['jam_mulai']}-{b['jam_selesai']}", b["nama_pelanggan"],
                    b["no_telepon"], b["nama_paket"], b["harga"], b["status_booking"], b["nomor_antrean"] or ""])
    return ("\ufeff" + out.getvalue()).encode("utf-8")
