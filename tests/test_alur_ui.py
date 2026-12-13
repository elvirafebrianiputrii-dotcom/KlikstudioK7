# -*- coding: utf-8 -*-
"""Tes alur UI end-to-end (Streamlit AppTest) memakai database sementara:
Sign Up -> persetujuan Owner -> login per peran -> halaman Laporan dan Uji.

    python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import database as dbx

M_LAPORAN = "\U0001F4CA  Dasbor & Laporan"
M_AKSES = "\U0001F510  Akses & Jejak"
M_UJI = "\U0001F9EA  Uji & Demo"
M_BOOKING = "\U0001F4DD  Booking"


class AlurUITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        lama = os.environ.get("KLIKSTUDIO_DB")
        os.environ["KLIKSTUDIO_DB"] = str(Path(self.tmp.name) / "ui.db")
        dbx.DB_PATH = Path(os.environ["KLIKSTUDIO_DB"])

        def pulihkan():
            if lama is None:
                os.environ.pop("KLIKSTUDIO_DB", None)
            else:
                os.environ["KLIKSTUDIO_DB"] = lama
        self.addCleanup(pulihkan)

    def _app(self, **state):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
        for k, v in state.items():
            at.session_state[k] = v
        at.run()
        self.assertFalse(at.exception, at.exception)
        return at

    def _signup(self, username, nama=""):
        at = self._app(auth_mode="Sign Up", auth_choice="Sign Up")
        f = {t.label: t for t in at.text_input}
        f["Username"].set_value(username)
        f["Nama lengkap (opsional)"].set_value(nama)
        f["Password"].set_value("rahasia123")
        f["Konfirmasi Password"].set_value("rahasia123")
        at.button[0].click().run()
        self.assertFalse(at.exception, at.exception)
        return at

    def _login(self, username, password="rahasia123"):
        at = self._app()
        f = {t.label: t for t in at.text_input}
        f["Username"].set_value(username)
        f["Password"].set_value(password)
        at.button[0].click().run()
        self.assertFalse(at.exception, at.exception)
        return at

    def test_alur_lengkap_signup_persetujuan_dan_peran(self):
        # 1. akun pertama otomatis Owner
        at = self._signup("owner_ui", "Pemilik")
        self.assertIn("Owner pertama", at.success[0].value)
        owner = self._login("owner_ui")
        self.assertEqual(owner.session_state["admin"]["peran"], "Owner")
        self.assertEqual(list(owner.radio[0].options), [M_LAPORAN, M_AKSES])

        # 2. pendaftar kedua tertahan sampai disetujui
        at = self._signup("petugas_ui")
        self.assertIn("menunggu persetujuan", at.success[0].value)
        tertahan = self._login("petugas_ui")
        self.assertFalse(tertahan.session_state["admin"])
        self.assertTrue(tertahan.warning)

        # 3. Owner menyetujui lewat halaman Akses & Jejak
        owner.session_state["menu"] = M_AKSES
        owner.run()
        setuju = [b for b in owner.button if "Setujui" in b.label]
        self.assertEqual(len(setuju), 1)
        setuju[0].click().run()
        self.assertFalse(owner.exception, owner.exception)

        # 4. Petugas bisa login, tidak punya tombol Batalkan
        petugas = self._login("petugas_ui")
        self.assertEqual(petugas.session_state["admin"]["peran"], "Petugas")
        self.assertEqual(len(petugas.radio[0].options), 3)
        self.assertEqual([b for b in petugas.button if "Batalkan" in b.label], [])
        petugas.session_state["menu"] = M_BOOKING
        petugas.run()
        self.assertFalse(petugas.exception, petugas.exception)

    def test_password_salah_ditolak_dan_login_dikunci(self):
        self._signup("owner_kunci")
        import keamanan
        keamanan.reset_gagal("owner_kunci")
        for _ in range(keamanan.MAKS_GAGAL):
            at = self._login("owner_kunci", "salah_terus")
            self.assertFalse(at.session_state["admin"])
        at = self._login("owner_kunci", "rahasia123")        # sandi benar pun ditolak saat terkunci
        self.assertFalse(at.session_state["admin"])
        self.assertIn("Terlalu banyak", at.error[0].value)
        keamanan.reset_gagal("owner_kunci")

    def test_halaman_laporan_dan_uji_dengan_data_simulasi(self):
        import seed_simulasi
        at = self._signup("owner_lap")
        dbx.init_db(seed_contoh=False)
        seed_simulasi.isi_simulasi(bulan=1, seed=3)
        owner = dbx.autentikasi_admin("owner_lap", "rahasia123")
        self.assertEqual(owner["peran"], "Owner")
        ok, msg = dbx.simpan_akun("admin_lap", "rahasia123", "Admin", aktor=owner)
        self.assertTrue(ok, msg)
        admin = dbx.autentikasi_admin("admin_lap", "rahasia123")
        at = self._app(admin=admin)
        for menu in at.radio[0].options:
            at.session_state["menu"] = menu
            at.run()
            self.assertFalse(at.exception, (menu, at.exception))
        at.session_state["menu"] = M_LAPORAN
        for periode in ["Bulan ini", "30 hari terakhir", "Tahun ini", "Semua waktu", "Pilih sendiri"]:
            at.run()
            at.selectbox(key="lp_periode").select(periode).run()
            self.assertFalse(at.exception, (periode, at.exception))
        at.session_state["menu"] = M_UJI
        at.run()
        [b for b in at.button if "pemeriksaan" in b.label][0].click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertIn("lulus", at.success[0].value)


if __name__ == "__main__":
    unittest.main()
