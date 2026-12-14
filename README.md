<p align="center">
  <img src="assets/logo_wordmark_transparent.png" alt="KlikStudio" width="420">
</p>

<p align="center">
  <b>Sistem administrasi booking studio foto</b><br>
  Jadwal, paket, pelanggan, booking, nota antrean, dan laporan dalam satu aplikasi.
</p>

<p align="center">
  <a href="https://klikstudio---salin-pscwkvyfmxkuqxkiccxosm.streamlit.app/">🌐 Buka aplikasi live</a>
</p>

---

# 📷 KlikStudio

**KlikStudio** adalah aplikasi web untuk mengelola operasional studio foto: mengatur slot jam, mencatat booking pelanggan, memantau status pesanan, menerbitkan nota antrean, dan melihat laporan pendapatan. Dibuat dengan **Streamlit** dan database **SQLite** yang dibuat otomatis saat pertama kali dijalankan.

Seluruh antarmuka menggunakan **Bahasa Indonesia**. Ada tiga peran: **Owner** (laporan dan akses akun), **Admin** (operasional penuh), dan **Petugas** (booking dan nota harian).

> **Aturan jadwal:** satu slot hanya bisa dipakai satu booking aktif. Slot yang bertabrakan ditolak otomatis, dan slot kembali tersedia jika booking dibatalkan.

## 👥 Kelompok 7

| Nama | NIM | Peran dalam tim |
|---|---|---|
| Elvalena Destyananta | 4.52.24.3.08 | Dokumentasi |
| Elvira Febriani Putri | 4.52.24.3.09 | Pengembang aplikasi |
| Nadilah Nur Adha | 4.52.24.3.19 | Pengujian |
| Ziyada Ilma Rizqina | 4.52.24.3.29 | Ketua tim |

---

## ✨ Fitur utama

| Halaman | Isi |
|---|---|
| 🏠 **Beranda** | Booking yang menunggu konfirmasi, slot tersedia hari ini, pintasan menu, dan jadwal hari ini. |
| 🗓️ **Kelola Studio** | Jam operasional, slot otomatis untuk satu tanggal atau rentang, slot manual, buka/tutup tanggal, dan paket foto. |
| 👥 **Data Pelanggan** | Cari, tambah, ubah, dan hapus pelanggan dengan validasi nomor telepon (unik). |
| 📝 **Booking** | Booking baru dengan slot yang disaring sesuai durasi paket, plus riwayat, filter, ubah status, edit, dan hapus. |
| 🎟️ **Nota Antrean** | Nota per tanggal, pratinjau, dan unduh `.txt`. Nomor antrean mulai dari 001 setiap tanggal booking. |
| 📊 **Dasbor & Laporan** | Rekap per periode: total booking, pendapatan, status, paket terlaris, pelanggan unik, grafik, dan ekspor CSV. |
| 🔐 **Akses & Jejak** | Persetujuan pendaftar baru, tambah akun, ubah peran, hapus akun, dan jejak aktivitas. |
| 🧪 **Uji & Demo** | Pemeriksaan kesehatan data dan penyiapan data demo. |

**Alur status booking**

```
Menunggu  →  Dikonfirmasi  →  Selesai
    ↓              ↓
       Dibatalkan
```

`Selesai` dan `Dibatalkan` bersifat final. Nota antrean terbit saat booking **Dikonfirmasi**. Pendapatan dihitung hanya dari booking **Selesai**.

---

## 🔐 Hak akses per peran

KlikStudio memiliki tiga peran utama:

- **Owner** — mengelola akun, persetujuan pendaftar, peran pengguna, dan melihat laporan.
- **Admin** — mengelola operasional studio, pelanggan, booking, jadwal, serta laporan.
- **Petugas** — mencatat booking, mengelola booking harian, dan menerbitkan nota antrean.

### Akun demo untuk URL live

Gunakan akun simulasi berikut untuk menguji setiap peran pada URL live. Password ini hanya untuk demonstrasi dan bukan password produksi.

| Username | Sandi simulasi | Peran |
|---|---|---|
| `owner_demo` | `Demo1234` | Owner |
| `admin_demo` | `Demo1234` | Admin |
| `petugas_demo` | `Demo1234` | Petugas |

Pada URL live dengan auto-seed aktif, tiga akun demo sudah dibuat otomatis. Jika auto-seed tidak aktif dan database masih kosong, daftar `owner_demo` terlebih dahulu melalui **Sign Up**; akun pertama otomatis menjadi Owner. Setelah itu daftar `admin_demo` dan `petugas_demo`, lalu setujui keduanya dari menu **Akses & Jejak** sebagai Owner.

| Menu | Owner | Admin | Petugas |
|---|:---:|:---:|:---:|
| Beranda | | ✅ | ✅ |
| Kelola Studio | | ✅ | |
| Data Pelanggan | | ✅ | |
| Booking | | ✅ | ✅ |
| Nota Antrean | | ✅ | ✅ |
| Dasbor & Laporan | ✅ | ✅ | |
| Akses & Jejak | ✅ | ✅ (terbatas) | |
| Uji & Demo | | ✅ | |

- **Akun pertama** yang mendaftar otomatis menjadi **Owner**. Akun berikutnya berstatus *Menunggu* sampai Owner menyetujui dan menetapkan perannya.
- **Petugas tidak boleh membatalkan booking.** Hanya Admin yang boleh.
- Admin hanya bisa menambah akun Petugas. Menyetujui pendaftar, mengubah peran, dan menghapus akun hanya untuk Owner.
- Hak akses dicek di lapisan database (bukan hanya dengan menyembunyikan menu). Aksi yang ditolak tercatat di jejak aktivitas.
- Password disimpan sebagai hash **PBKDF2-SHA256**, dan login dikunci sementara setelah 5 kali salah.

Detail lengkap ada di [`docs/02_rancangan_akses_dan_dasbor.pdf`](docs/02_rancangan_akses_dan_dasbor.pdf).

---

## 🖼️ Tampilan aplikasi

**Halaman login (Sign In / Sign Up)**

![Login](docs/screenshot/login.png)

**Beranda**

![Beranda](docs/screenshot/beranda.png)

**Booking**

![Booking](docs/screenshot/booking.png)

**Nota Antrean**

![Nota Antrean](docs/screenshot/nota-antrean.png)

**Dasbor & Laporan**

![Dasbor & Laporan](docs/screenshot/laporan.png)

**Akses & Jejak**

![Akses & Jejak](docs/screenshot/akses-jejak.png)

---

## 🧰 Versi dan teknologi

| Komponen | Versi / kebutuhan |
|---|---|
| Python | 3.12 (sesuai ketentuan UAS) |
| Streamlit | 1.40 atau lebih baru (`streamlit>=1.40`) |
| SQLite | Modul bawaan Python |
| pandas | Versi yang dipasang oleh `requirements.txt` |
| Pillow | Versi yang dipasang oleh `requirements.txt` |

---

## 🗂️ Struktur proyek

```
KlikStudio/
├── .gitignore
├── README.md
├── requirements.txt
├── app.py                  # tampilan (Streamlit) dan navigasi per peran
├── database.py             # database SQLite + aturan bisnis + cek hak akses
├── keamanan.py             # hash password, matriks izin per peran, pembatas login
├── laporan.py              # rekap periode, rekap harian, ekspor CSV
├── seed_simulasi.py        # pengisi data simulasi multi-periode
├── assets/                 # logo KlikStudio
├── .streamlit/config.toml  # tema terang
├── tests/
│   ├── dasar.py            # kelas dasar tes (DB sementara + akun Owner/Admin/Petugas)
│   ├── test_hak_akses.py   # hak akses, password, persetujuan akun
│   ├── test_laporan.py     # laporan, data demo, kesehatan data, simulasi
│   ├── test_database.py    # slot, bentrok jadwal, alur status, migrasi
│   ├── test_app_smoke.py   # smoke test tampilan per peran
│   └── test_alur_ui.py     # alur UI end-to-end
└── docs/
    ├── ERD/
    │   └── ERD_KlikStudio.svg
    ├── 01_erd_dan_kamus_data.pdf
    ├── 02_rancangan_akses_dan_dasbor.pdf
    ├── 03_hasil_pengujian.pdf
    ├── 04_panduan_pengguna.pdf
    ├── bangun_dokumen.py   # membangun ulang keempat PDF dari kode
    └── screenshot/         # screenshot aplikasi
```

`database.py`, `keamanan.py`, dan `laporan.py` tidak memakai Streamlit, jadi aturan bisnis bisa diuji terpisah.

---

## 🚀 Cara menjalankan

### 1. Buka folder proyek di VS Code

Buka terminal VS Code, lalu masuk ke folder proyek:

```bash
cd "C:\Users\NAMA\Downloads\KlikStudio"
```

### 2. (Disarankan) Buat virtual environment `.venv`

```bash
python -m venv .venv
```

Aktifkan:

```bash
# Windows
.venv\Scripts\activate

# Mac / Linux
source .venv/bin/activate
```

### 3. Install dependensi

```bash
pip install -r requirements.txt
```

### 4. Mulai dari database kosong

Saat pertama dijalankan, aplikasi membuat `klikstudio_app.db` secara otomatis. Untuk memulai ulang dari database kosong, hentikan aplikasi lalu hapus file `klikstudio_app.db` dari folder proyek:

```bash
# Windows PowerShell
Remove-Item .\klikstudio_app.db

# Mac / Linux
rm -f klikstudio_app.db
```

Jika `KLIKSTUDIO_DB` dipakai untuk menentukan lokasi database, hapus file pada path tersebut. Setelah itu jalankan aplikasi dan daftar akun pertama; akun tersebut otomatis menjadi Owner.

### 5. Jalankan aplikasi

```bash
streamlit run app.py
```

Buka `http://localhost:8501` di browser.

### 6. Daftar dan masuk

1. Pilih **Sign Up**, isi username (3–32 karakter: huruf, angka, underscore) dan password (minimal 8 karakter).
2. Akun pertama otomatis menjadi **Owner**. Akun berikutnya menunggu persetujuan Owner di menu *Akses & Jejak*.
3. Pilih **Sign In**, lalu masuk ke dashboard.

> File database `klikstudio_app.db` dibuat otomatis dan diabaikan Git. Hapus file itu (saat aplikasi mati) untuk mereset semua data.
> Lokasi database bisa diganti lewat variabel lingkungan `KLIKSTUDIO_DB`.

### 7. Mengisi data simulasi multi-periode

Agar laporan terlihat bermakna, isi data beberapa bulan:

```bash
python seed_simulasi.py              # 3 bulan ke belakang + 7 hari ke depan
python seed_simulasi.py --bulan 6    # 6 bulan
python seed_simulasi.py --ulang      # hapus data simulasi lama lalu buat ulang
```

Pelanggan simulasi memakai nomor berawalan `08990`, sehingga data asli tidak pernah dihapus. Tanpa `--ulang`, skrip berhenti jika data simulasi sudah ada, dan meminta konfirmasi bila database sudah berisi data asli. Hasilnya selalu sama untuk `--seed` yang sama.

Pada URL live, aplikasi otomatis menyiapkan tiga akun demo dan data simulasi lintas 3 bulan bila database belum memiliki booking. Jadi dosen dapat langsung membuka URL live tanpa menjalankan skrip seed.

> ⚠️ **Streamlit Community Cloud** menyimpan file SQLite di penyimpanan sementara. Data bisa hilang saat aplikasi di-deploy ulang atau restart. Untuk presentasi, siapkan data lewat menu *Uji & Demo* atau jalankan simulasi lagi.

---

## 🧪 Menjalankan tes

Jalankan pytest:

```bash
python -m pip install pytest
python -m pytest -v
```

Tes memakai database sementara, jadi data asli tidak tersentuh. Cakupan: alur booking, bentrok slot, aturan status, pembatalan, hak akses per peran, persetujuan akun, rekap laporan, data simulasi, dan alur tampilan dari Sign Up sampai login per peran.

---

## 📚 Dokumentasi

| Dokumen | Isi |
|---|---|
| [`01_erd_dan_kamus_data.pdf`](docs/01_erd_dan_kamus_data.pdf) | ERD, relasi, kamus data tiap tabel |
| [`02_rancangan_akses_dan_dasbor.pdf`](docs/02_rancangan_akses_dan_dasbor.pdf) | Matriks hak akses, mekanisme keamanan, rancangan dasbor |
| [`03_hasil_pengujian.pdf`](docs/03_hasil_pengujian.pdf) | Hasil seluruh tes, simulasi data, pemeriksaan kesehatan data |
| [`04_panduan_pengguna.pdf`](docs/04_panduan_pengguna.pdf) | Panduan memakai aplikasi per peran |

Setelah menambah screenshot di `docs/screenshot/` (nama berkas ada di bagian akhir `docs/bangun_dokumen.py`), bangun ulang PDF dengan:

```bash
pip install reportlab
python docs/bangun_dokumen.py
```

---

## 🎨 Tema

Warna utama: krem hangat `#F3EFEA` dengan aksen perunggu `#9C7A54`. Jika file logo di `assets/` tidak ada, aplikasi memakai logo cadangan.

---

## 📖 Sumber dan Alat Bantu

### Sumber rujukan

- Dokumentasi resmi [Streamlit](https://docs.streamlit.io/) untuk struktur aplikasi web dan komponen antarmuka.
- Dokumentasi resmi [Python](https://docs.python.org/3/) untuk sintaks, modul bawaan, dan SQLite.
- Dokumentasi resmi [SQLite](https://www.sqlite.org/docs.html) untuk desain dan operasi database.
- Dokumentasi resmi [pandas](https://pandas.pydata.org/docs/) dan [Pillow](https://pillow.readthedocs.io/) untuk pengolahan data serta aset gambar.
- Dokumen rancangan dan pengujian yang tersedia dalam folder [`docs/`](docs/) sebagai sumber spesifikasi proyek.

### Alat bantu AI

- **GitHub Copilot** digunakan sebagai alat bantu untuk menyusun dan memeriksa README serta menyelaraskan penjelasan teknis dengan source code.
- Isi teknis, perintah, versi, struktur folder, dan fitur diperiksa terhadap berkas proyek. AI tidak menggantikan pengujian aplikasi; hasil akhir tetap divalidasi melalui tes dan jalur penggunaan aplikasi.
