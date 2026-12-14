# -*- coding: utf-8 -*-
"""Tes hak akses: password, peran Owner/Admin/Petugas, persetujuan akun, jejak penolakan.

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


class HakAksesTest(DasarTest):
    def test_password_dihash_dan_login_menolak_sandi_salah(self):
        row = dbx.one("SELECT password_admin FROM admin WHERE username=?", ("owner_uji",))
        self.assertTrue(row["password_admin"].startswith("pbkdf2_sha256$"))
        self.assertNotIn("rahasia123", row["password_admin"])
        self.assertIsNone(dbx.autentikasi_admin("owner_uji", "sandi_salah"))

    def test_kasir_ditolak_aksi_admin_dan_tercatat_di_jejak(self):
        ok, msg = dbx.simpan_paket("Paket Uji", 45, 100000, aktor=self.kasir)
        self.assertFalse(ok)
        self.assertIn("Ditolak", msg)
        ok, msg = dbx.simpan_pelanggan("Budi", "081234567899", aktor=self.kasir)
        self.assertFalse(ok)
        ok, msg = dbx.simpan_akun("akun_lagi", "rahasia123", "Petugas", aktor=self.kasir)
        self.assertFalse(ok)

        jejak = dbx.list_jejak(50)
        self.assertTrue(any(j["aksi"] == "Akses ditolak" and j["username"] == "petugas_uji"
                            for j in jejak))

        slots = self._slots()
        paket = self._paket()
        ok, msg, _ = dbx.simpan_booking("Sari", "081234567803", paket["id_paket"],
                                        slots[2]["id_jadwal"], True, aktor=self.kasir)
        self.assertTrue(ok, msg)
        jejak = dbx.list_jejak(50)
        self.assertTrue(any(j["aksi"] == "Booking dibuat" and j["username"] == "petugas_uji"
                            for j in jejak))

    def test_petugas_tidak_boleh_membatalkan_hanya_admin(self):
        slots = self._slots()
        paket = self._paket()
        ok, msg, idb = dbx.simpan_booking("Tina", "081234567804", paket["id_paket"],
                                          slots[0]["id_jadwal"], True, aktor=self.kasir)
        self.assertTrue(ok, msg)

        ok, msg = dbx.ubah_status(idb, "Dibatalkan", aktor=self.kasir, alasan="Uji penolakan")
        self.assertFalse(ok)
        self.assertIn("Ditolak", msg)
        self.assertEqual(dbx.get_booking(idb)["status_booking"], "Dikonfirmasi")
        sisa = [s["id_jadwal"] for s in dbx.slot_tersedia("2026-12-10", paket["durasi_sesi"])]
        self.assertNotIn(slots[0]["id_jadwal"], sisa)

        ok, msg = dbx.ubah_status(idb, "Dibatalkan", aktor=self.admin, alasan="Uji pembatalan")
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.get_booking(idb)["status_booking"], "Dibatalkan")

    def test_pendaftar_menunggu_persetujuan_owner(self):
        ok, msg = dbx.daftar_admin("calon_admin", "rahasia123", nama="Calon Admin")
        self.assertTrue(ok, msg)
        calon = dbx.autentikasi_admin("calon_admin", "rahasia123")
        self.assertEqual(calon["status_akun"], "Menunggu")
        self.assertEqual(calon["peran"], "Petugas")
        self.assertEqual(calon["nama"], "Calon Admin")

        ok, msg = dbx.setujui_akun(calon["id_admin"], "Admin", aktor=self.admin)
        self.assertFalse(ok)
        self.assertIn("Ditolak", msg)

        ok, msg = dbx.setujui_akun(calon["id_admin"], "Admin", aktor=self.owner)
        self.assertTrue(ok, msg)
        aktif = dbx.autentikasi_admin("calon_admin", "rahasia123")
        self.assertEqual(aktif["status_akun"], "Aktif")
        self.assertEqual(aktif["peran"], "Admin")

        ok, msg = dbx.daftar_admin("calon_ditolak", "rahasia123")
        self.assertTrue(ok, msg)
        ditolak = dbx.autentikasi_admin("calon_ditolak", "rahasia123")
        ok, msg = dbx.tolak_akun(ditolak["id_admin"], aktor=self.owner)
        self.assertTrue(ok, msg)
        self.assertIsNone(dbx.autentikasi_admin("calon_ditolak", "rahasia123"))

    def test_ubah_profil_username_dan_nama(self):
        ok, msg, baru = dbx.ubah_profil(self.kasir, "petugas_ubah", "Ziyada")
        self.assertTrue(ok, msg)
        self.assertEqual(baru["username"], "petugas_ubah")
        self.assertEqual(baru["nama"], "Ziyada")
        self.assertIsNone(dbx.autentikasi_admin("petugas_uji", "rahasia123"))
        self.assertIsNotNone(dbx.autentikasi_admin("petugas_ubah", "rahasia123"))

        ok, msg, _ = dbx.ubah_profil(self.kasir, "owner_uji", "Bentrok")
        self.assertFalse(ok)
        self.assertIn("dipakai", msg)

        ok, msg, _ = dbx.ubah_profil(self.kasir, "nama ada spasi", "X")
        self.assertFalse(ok)

        ok, msg, _ = dbx.ubah_profil(None, "tanpa_sesi", "X")
        self.assertFalse(ok)

    def test_ganti_sandi_dan_kelola_akun_owner(self):
        ok, msg = dbx.ganti_sandi(self.kasir, "sandi_salah", "sandibaru123")
        self.assertFalse(ok)
        ok, msg = dbx.ganti_sandi(self.kasir, "rahasia123", "sandibaru123")
        self.assertTrue(ok, msg)
        self.assertIsNone(dbx.autentikasi_admin("petugas_uji", "rahasia123"))
        self.assertIsNotNone(dbx.autentikasi_admin("petugas_uji", "sandibaru123"))

        ok, msg = dbx.ubah_peran(self.kasir["id_admin"], "Admin", aktor=self.kasir)
        self.assertFalse(ok)
        ok, msg = dbx.ubah_peran(self.kasir["id_admin"], "Admin", aktor=self.owner)
        self.assertTrue(ok, msg)
        self.assertEqual(dbx.autentikasi_admin("petugas_uji", "sandibaru123")["peran"], "Admin")

        ok, msg = dbx.hapus_akun(self.owner["id_admin"], aktor=self.owner)
        self.assertFalse(ok)
        ok, msg = dbx.simpan_akun("petugas_baru", "rahasia123", "Petugas", aktor=self.owner)
        self.assertTrue(ok, msg)
        baru = dbx.autentikasi_admin("petugas_baru", "rahasia123")
        ok, msg = dbx.hapus_akun(baru["id_admin"], aktor=self.admin)
        self.assertFalse(ok)
        ok, msg = dbx.hapus_akun(baru["id_admin"], aktor=self.owner)
        self.assertTrue(ok, msg)
        self.assertIsNone(dbx.autentikasi_admin("petugas_baru", "rahasia123"))

        slots = self._slots()
        paket = self._paket()
        dbx.simpan_booking("Joko", "081234567805", paket["id_paket"],
                           slots[0]["id_jadwal"], True, aktor=self.kasir)
        ok, msg = dbx.hapus_akun(self.kasir["id_admin"], aktor=self.owner)
        self.assertFalse(ok)
        self.assertIn("booking", msg)

    def test_matriks_izin_per_peran(self):
        from keamanan import ADMIN, OWNER, PETUGAS, boleh
        o, a, p = ({"peran": x, "status_akun": "Aktif"} for x in (OWNER, ADMIN, PETUGAS))
        self.assertTrue(boleh(a, "booking_batal"))
        self.assertFalse(boleh(p, "booking_batal"))
        self.assertTrue(boleh(p, "booking_buat"))
        self.assertTrue(boleh(o, "akun_kelola"))
        self.assertFalse(boleh(a, "akun_kelola"))
        self.assertFalse(boleh(o, "booking_buat"))                 # Owner tidak operasional
        self.assertFalse(boleh({"peran": ADMIN, "status_akun": "Menunggu"}, "booking_buat"))
        self.assertFalse(boleh(None, "booking_buat"))
        self.assertFalse(boleh(a, "izin_tidak_ada"))

    def test_hash_password_unik_dan_terverifikasi(self):
        from keamanan import hash_password, verify_password
        h1, h2 = hash_password("rahasia123"), hash_password("rahasia123")
        self.assertNotEqual(h1, h2)                                # salt acak
        self.assertTrue(verify_password("rahasia123", h1))
        self.assertFalse(verify_password("salah", h1))
        self.assertFalse(verify_password("x", "bukan-hash"))

    def test_login_dibatasi_setelah_banyak_gagal(self):
        import keamanan as k
        k.reset_gagal("budi")
        for i in range(k.MAKS_GAGAL):
            self.assertFalse(k.terkunci("Budi", sekarang=1000.0 + i))
            k.catat_gagal("Budi", sekarang=1000.0 + i)
        self.assertTrue(k.terkunci("budi", sekarang=1010.0))
        self.assertFalse(k.terkunci("budi", sekarang=1000.0 + k.JENDELA_DETIK + 10))   # kunci kedaluwarsa
        k.reset_gagal("budi")

    def test_aksi_dengan_peran_lama_ditolak_setelah_peran_diturunkan(self):
        ok, _ = dbx.ubah_peran(self.admin["id_admin"], "Petugas", aktor=self.owner)
        self.assertTrue(ok)
        # self.admin masih membawa peran "Admin" di sesinya, tetapi DB sudah Petugas
        ok, msg = dbx.simpan_paket("Paket Gelap", 30, 1000, aktor=self.admin)
        self.assertFalse(ok)
        self.assertIn("Ditolak", msg)

    def test_username_sistem_dicadangkan(self):
        ok, msg = dbx.daftar_admin("sistem", "rahasia123")
        self.assertFalse(ok)
        self.assertIn("dicadangkan", msg)



if __name__ == "__main__":
    unittest.main()
