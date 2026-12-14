# -*- coding: utf-8 -*-
"""Tes aturan bisnis inti: slot, bentrok jadwal, alur status booking, migrasi database.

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


class AturanBisnisTest(DasarTest):
    def test_slot_otomatis_dan_slot_manual_bertabrakan(self):
        slots = self._slots()
        self.assertEqual([s["jam_mulai"] for s in slots], ["09:00", "10:00", "11:00"])
        ok, msg = dbx.tambah_slot_manual("2026-12-10", "09:30", "10:30", aktor=self.admin)
        self.assertFalse(ok)
        self.assertIn("bertabrakan", msg)

    def test_alur_booking_nota_dan_aturan_status(self):
        slots = self._slots()
        paket = self._paket()
        ok, msg, idb = dbx.simpan_booking("Rina", "081234567801", paket["id_paket"],
                                          slots[0]["id_jadwal"], False, aktor=self.admin)
        self.assertTrue(ok, msg)

        b = dbx.get_booking(idb)
        self.assertEqual(b["status_booking"], "Menunggu")
        self.assertIsNone(b["nomor_antrean"])
        sisa = [s["id_jadwal"] for s in dbx.slot_tersedia("2026-12-10", paket["durasi_sesi"])]
        self.assertNotIn(slots[0]["id_jadwal"], sisa)

        ok, msg = dbx.ubah_status(idb, "Selesai", aktor=self.admin)
        self.assertFalse(ok)
        self.assertIn("Konfirmasi dulu", msg)

        ok, msg = dbx.ubah_status(idb, "Dikonfirmasi", aktor=self.admin)
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.get_booking(idb)["nomor_antrean"], 1)

        ok, msg = dbx.ubah_status(idb, "Selesai", aktor=self.admin)
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.get_booking(idb)["status_booking"], "Selesai")

        ok, msg = dbx.ubah_status(idb, "Dibatalkan", aktor=self.admin, alasan="Uji pembatalan")
        self.assertFalse(ok)
        self.assertIn("final", msg)

    def test_pembatalan_melepas_slot(self):
        slots = self._slots()
        paket = self._paket()
        ok, msg, idb = dbx.simpan_booking("Dimas", "081234567802", paket["id_paket"],
                                          slots[1]["id_jadwal"], True, aktor=self.kasir)
        self.assertTrue(ok, msg)
        ok, msg = dbx.ubah_status(idb, "Dibatalkan", aktor=self.admin, alasan="")
        self.assertFalse(ok)
        self.assertIn("Alasan", msg)
        ok, msg = dbx.ubah_status(idb, "Dibatalkan", aktor=self.admin, alasan="Uji pelepasan slot")
        self.assertTrue(ok, msg)
        b = dbx.get_booking(idb)
        self.assertEqual(b["dibatalkan_oleh"], self.admin["id_admin"])
        self.assertEqual(b["alasan_pembatalan"], "Uji pelepasan slot")
        self.assertIsNotNone(b["dibatalkan_pada"])
        self.assertEqual(b["pembuat_username"], "petugas_uji")
        self.assertEqual(b["pembatal_username"], "admin_uji")
        ok, msg = dbx.hapus_booking(idb, aktor=self.admin)
        self.assertFalse(ok)
        self.assertIn("tidak boleh dihapus", msg)
        self.assertEqual(dbx.get_booking(idb)["status_booking"], "Dibatalkan")
        sisa = [s["id_jadwal"] for s in dbx.slot_tersedia("2026-12-10", paket["durasi_sesi"])]
        self.assertIn(slots[1]["id_jadwal"], sisa)

    def test_database_lama_mendapat_kolom_peran(self):
        legacy = Path(self.tmp.name) / "lama.db"
        con = sqlite3.connect(legacy)
        con.execute("CREATE TABLE admin (id_admin INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "username TEXT NOT NULL UNIQUE, password_admin TEXT NOT NULL, nama TEXT)")
        con.execute("INSERT INTO admin (username, password_admin) VALUES ('lama','x')")
        con.commit()
        con.close()

        dbx.DB_PATH = legacy
        dbx.init_db(seed_contoh=False)
        akun = dbx.rows("SELECT username, role, status_akun FROM admin")
        self.assertEqual(akun, [{"username": "lama", "role": "Owner", "status_akun": "Aktif"}])


if __name__ == "__main__":
    unittest.main()
