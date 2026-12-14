# -*- coding: utf-8 -*-
"""Tes laporan: rekap periode, pendapatan, data demo, kesehatan data, dan seed simulasi.

    python -m unittest discover -s tests -v
"""
import sqlite3
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import database as dbx
from dasar import DasarTest


class LaporanTest(DasarTest):
    def test_rekap_periode_cocok_dengan_transaksi(self):
        slots = self._slots()
        paket = self._paket()
        dbx.simpan_booking("Rina", "081234567801", paket["id_paket"],
                           slots[0]["id_jadwal"], True, aktor=self.admin)
        dbx.simpan_booking("Dimas", "081234567802", paket["id_paket"],
                           slots[1]["id_jadwal"], False, aktor=self.admin)

        rina = next(b for b in dbx.list_booking("j.tanggal='2026-12-10'")
                    if b["nama_pelanggan"] == "Rina")
        ok, msg = dbx.ubah_status(rina["id_booking"], "Selesai", aktor=self.admin)
        self.assertTrue(ok, msg)

        r = dbx.rekap_periode("2026-12-10", "2026-12-10")
        self.assertEqual(r["total"], 2)
        self.assertEqual(r["status"]["Selesai"], 1)
        self.assertEqual(r["status"]["Menunggu"], 1)
        self.assertEqual(r["pendapatan"], rina["harga"])
        self.assertEqual(r["pendapatan"],
                         sum(b["harga"] for b in r["rows"] if b["status_booking"] == "Selesai"))
        self.assertEqual(r["per_paket"][0][0], paket["nama_paket"])
        self.assertEqual(r["pelanggan_unik"], 2)

    def test_siapkan_demo_lengkap_idempoten_dan_kasir_ditolak(self):
        ok, msg, _ = dbx.siapkan_demo(aktor=self.kasir)
        self.assertFalse(ok)
        self.assertIn("Ditolak", msg)
        self.assertEqual(dbx.one("SELECT COUNT(*) c FROM booking")["c"], 0)

        ok, msg, _ = dbx.siapkan_demo(aktor=self.admin)
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.one("SELECT COUNT(*) c FROM booking")["c"], 3)
        self.assertEqual(dbx.one("SELECT COUNT(*) c FROM nota_antrean")["c"], 2)
        self.assertEqual(dbx.one("SELECT COUNT(*) c FROM booking WHERE status_booking='Selesai'")["c"], 1)
        self.assertGreater(dbx.rekap_periode("0000-01-01", "9999-12-31")["pendapatan"], 0)

        ok, msg, _ = dbx.siapkan_demo(aktor=self.admin)
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.one("SELECT COUNT(*) c FROM booking")["c"], 3)

    def test_akun_demo_dibuat_dan_bisa_login(self):
        self.assertEqual(dbx.siapkan_akun_demo(), 3)
        self.assertEqual(dbx.autentikasi_admin("owner_demo", "Demo1234")["peran"], "Owner")
        self.assertEqual(dbx.autentikasi_admin("admin_demo", "Demo1234")["peran"], "Admin")
        self.assertEqual(dbx.autentikasi_admin("petugas_demo", "Demo1234")["peran"], "Petugas")

    def test_cek_kesehatan_tanpa_gagal_setelah_demo(self):
        dbx.siapkan_demo(aktor=self.admin)
        hasil = dbx.cek_kesehatan()
        self.assertTrue(hasil)
        self.assertEqual([h for h in hasil if h["status"] == "Gagal"], [])

        dbx.catat_uji(self.admin, "uji otomatis")
        self.assertEqual(dbx.list_jejak(5)[0]["aksi"], "Uji aplikasi dijalankan")

    def test_rekap_harian_dan_csv(self):
        import laporan
        slots = self._slots()
        paket = self._paket()
        ok, _, idb = dbx.simpan_booking("Rina", "081234567801", paket["id_paket"],
                                        slots[0]["id_jadwal"], True, aktor=self.admin)
        dbx.ubah_status(idb, "Selesai", aktor=self.admin)
        harian = laporan.rekap_harian("2026-12-09", "2026-12-11")
        self.assertEqual([h["tanggal"] for h in harian], ["2026-12-09", "2026-12-10", "2026-12-11"])
        self.assertEqual([h["pendapatan"] for h in harian], [0, paket["harga"], 0])
        self.assertEqual(sum(h["booking"] for h in harian), 1)
        data = laporan.csv_booking(laporan.rekap_periode("2026-12-10", "2026-12-10")).decode("utf-8-sig")
        self.assertIn("Rina", data)
        self.assertEqual(len(data.strip().splitlines()), 2)       # header + 1 baris

    def test_pembanding_setara_dan_kpi_saat_ini(self):
        import laporan
        awal, akhir = laporan.periode_pembanding(
            date(2026, 12, 1), date(2026, 12, 14), "Bulan ini")
        self.assertEqual((awal, akhir), (date(2026, 11, 1), date(2026, 11, 14)))
        self.assertIn("Pembanding nol", laporan.perubahan_persen(10, 0))
        self.assertEqual(laporan.periode_pembanding(
            date(2026, 12, 1), date(2026, 12, 14), "Semua waktu"), None)

        slots = self._slots()
        paket = self._paket()
        dbx.simpan_booking("Rina", "081234567801", paket["id_paket"],
                           slots[0]["id_jadwal"], False, aktor=self.admin)
        saat_ini = laporan.rekap_saat_ini(date(2026, 12, 10))
        self.assertEqual(saat_ini["menunggu"], 1)
        self.assertEqual(len(laporan.prioritas_tindak_lanjut(date(2026, 12, 10))), 1)

    def test_booking_batal_tidak_dihitung_pendapatan_dan_pelanggan_unik(self):
        import laporan
        slots = self._slots()
        paket = self._paket()
        _, _, idb = dbx.simpan_booking("Rina", "081234567801", paket["id_paket"],
                                       slots[0]["id_jadwal"], False, aktor=self.admin)
        dbx.ubah_status(idb, "Dibatalkan", aktor=self.admin, alasan="Uji laporan")
        r = laporan.rekap_periode(date(2026, 12, 10), date(2026, 12, 10))   # menerima objek date
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["status"]["Dibatalkan"], 1)
        self.assertEqual(r["pendapatan"], 0)
        self.assertEqual(r["pelanggan_unik"], 0)
        self.assertEqual(r["per_paket"], [])

    def test_simulasi_multi_periode_konsisten_dan_idempoten(self):
        import seed_simulasi as sim
        h = sim.isi_simulasi(bulan=2, seed=7, hari_ini=date(2026, 12, 13))
        self.assertGreater(h["booking"], 50)
        self.assertGreater(h["pendapatan"], 0)
        self.assertEqual(h["status"]["gagal"], 0)
        self.assertEqual([x for x in dbx.cek_kesehatan() if x["status"] == "Gagal"], [])
        # laporan per bulan cocok dengan total periode
        import laporan
        laporan_total = 0
        for awal, akhir in [("2026-10-14", "2026-11-13"), ("2026-11-14", "2026-12-20")]:
            laporan_total += laporan.rekap_periode(awal, akhir)["pendapatan"]
        total = laporan.rekap_periode("2026-10-14", "2026-12-20")["pendapatan"]
        self.assertEqual(laporan_total, total)
        # data simulasi bisa dihapus tanpa menyentuh data lain
        dbx.simpan_pelanggan("Pelanggan Asli", "081355550000", aktor=self.admin)
        sim.hapus_simulasi()
        self.assertEqual(sim.jumlah_simulasi(), 0)
        self.assertIsNotNone(dbx.cari_pelanggan("081355550000"))
        self.assertEqual([x for x in dbx.cek_kesehatan() if x["status"] == "Gagal"], [])

    def test_simulasi_hasil_sama_untuk_seed_sama(self):
        import seed_simulasi as sim
        a = sim.isi_simulasi(bulan=1, seed=11, hari_ini=date(2026, 12, 13))
        sim.hapus_simulasi()
        b = sim.isi_simulasi(bulan=1, seed=11, hari_ini=date(2026, 12, 13))
        self.assertEqual((a["booking"], a["pendapatan"]), (b["booking"], b["pendapatan"]))



if __name__ == "__main__":
    unittest.main()
