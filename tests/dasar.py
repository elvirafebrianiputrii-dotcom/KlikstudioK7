# -*- coding: utf-8 -*-
"""Kelas dasar tes: database sementara + akun Owner, Admin, dan Petugas siap pakai."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import database as dbx


class DasarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        dbx.DATABASE_URL = ""
        dbx.DB_PATH = Path(self.tmp.name) / "uji.db"
        dbx.init_db(seed_contoh=False)

        ok, msg = dbx.daftar_admin("owner_uji", "rahasia123")
        self.assertTrue(ok, msg)
        self.owner = dbx.autentikasi_admin("owner_uji", "rahasia123")
        self.assertIsNotNone(self.owner)
        self.assertEqual(self.owner["peran"], "Owner")
        self.assertEqual(self.owner["status_akun"], "Aktif")

        ok, msg = dbx.daftar_admin("admin_uji", "rahasia123")
        self.assertTrue(ok, msg)
        pending = dbx.autentikasi_admin("admin_uji", "rahasia123")
        self.assertEqual(pending["status_akun"], "Menunggu")
        ok, msg = dbx.setujui_akun(pending["id_admin"], "Admin", aktor=self.owner)
        self.assertTrue(ok, msg)
        self.admin = dbx.autentikasi_admin("admin_uji", "rahasia123")
        self.assertIsNotNone(self.admin)
        self.assertEqual(self.admin["peran"], "Admin")
        self.assertEqual(self.admin["status_akun"], "Aktif")

        ok, msg = dbx.simpan_akun("petugas_uji", "rahasia123", "Petugas", aktor=self.admin)
        self.assertTrue(ok, msg)
        self.kasir = dbx.autentikasi_admin("petugas_uji", "rahasia123")
        self.assertIsNotNone(self.kasir)
        self.assertEqual(self.kasir["peran"], "Petugas")

    def _paket(self):
        return dbx.rows("SELECT * FROM paket_foto ORDER BY durasi_sesi")[0]

    def _slots(self):
        ok, msg, n, _ = dbx.buat_slot_rentang(date(2026, 12, 10), date(2026, 12, 10),
                                              "09:00", "12:00", 60, 0, aktor=self.admin)
        self.assertTrue(ok, msg)
        self.assertEqual(n, 3)
        return dbx.slot_tersedia("2026-12-10", 30)
