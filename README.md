# PSD - Probabilitas dan Statistika Data

Repo mata kuliah PSD (Sains Data): materi kuliah, tugas per pertemuan, tugas kelompok, dan **AutoMatch** - aplikasi dashboard Streamlit untuk analisis pasar mobil bekas DKI Jakarta (scraping OLX + model regresi harga).

## Struktur Repo

```text
PSD/
├── Dashboard/                  # Aplikasi Streamlit "AutoMatch" (detail: Dashboard/README.md)
│   ├── app.py                  # Entry point - 6 halaman: Beranda, Ikhtisar Pasar,
│   │                           #   Analisis Pasar (eksplorasi), Data & Model, Cek Mobil,
│   │                           #   dan Kesimpulan
│   ├── pages/                  # Kode tiap halaman dashboard
│   ├── src/                    # Modul inti: data_loader, preprocessing, modeling,
│   │                           #   car_search, api_handler, supabase_store, UI
│   ├── assets/                 # Ikon/logo, foto hero, GeoJSON peta DKI
│   ├── data/                   # Dataset CSV (aktif + historis + snapshot OLX)
│   ├── models/                 # Model terlatih (.joblib) + metrik (JSON)
│   ├── tests/                  # pytest (unit + regression test)
│   ├── scripts/                # Utilitas dev (import data, smoke test, linter)
│   ├── supabase/               # Migrasi SQL (opsional, penyimpanan snapshot)
│   ├── requirements.txt        # Dependensi Python untuk Streamlit Cloud
│   └── _archive/               # Arsip kode/halaman versi lama (tidak dipakai app)
├── Pertemuan 2/                # Tugas individu: scraping data mobil bekas (R)
├── Pertemuan 3/                # Tugas individu: web scraping + regex (ipynb)
├── Data Pertemuan 2/           # Dataset latihan pertemuan 2 (hp, mobil, cuaca)
├── PPT Kuliah/                 # Slide kuliah K1-K6 + cheatsheet UTS
├── Tugas Kelompok/              # Tugas kelompok (Kelompok 9)
│   ├── Pertemuan 2-5/          # Pengerjaan per pertemuan (scraping → filtering)
│   ├── Data Jakarta Fix/       # Workspace utama: scraping, preprocessing, laporan
│   │                           #   (salinan data mentah Excel disimpan di sini)
│   ├── AYO/ FINAL/ Revisian/   # Iterasi laporan analisis K2-K6
│   ├── Fog/ Foog/ Infog/       # Iterasi audit anomali + hasil analisis
│   ├── Infografis/             # Infografis + output grafik & tabel
│   └── *.pdf                   # Laporan final (Kelompok 9.pdf, Infografis)
├── PSD.Rproj                   # Marker project RStudio
└── README.md
```

## Menjalankan Dashboard (lokal)

```bash
cd Dashboard
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Buka `http://localhost:8501`. Opsional: salin `.env.example` ke `.env` dan isi kredensial Supabase bila ingin sinkronisasi snapshot; tanpa itu app tetap jalan offline dari CSV lokal.

## Deploy ke Streamlit Cloud

1. Buka [share.streamlit.io](https://share.streamlit.io) → **New app**.
2. Repo: `DzulfikarNajib/PSD`, branch: `main`, main file path: `Dashboard/app.py`.
3. `requirements.txt` otomatis dibaca dari folder `Dashboard/`.
4. (Opsional) Secrets: `SUPABASE_URL` + `SUPABASE_SECRET_KEY` untuk menyimpan snapshot refresh; set `AUTOMATCH_OFFLINE=1` untuk memaksa mode offline.

> Catatan: Streamlit Cloud meng-clone SELURUH repo tiap deploy. Repo ini sudah dibersihkan dari file duplikat supaya clone lebih cepat; jangan menaruh file besar yang tidak dipakai app di dalam folder `Dashboard/`.

## Data di Dashboard

| File | Fungsi |
| --- | --- |
| `Dashboard/data/olx_jakarta_mobil_bekas_full.csv` | Dataset aktif (hasil scraping + preprocessing) |
| `Dashboard/data/PSD_DATA_MOBIL_JAKARTA_FULL.csv` | Arsip historis (seed awal dari Excel) |
| `Dashboard/data/olx_live.csv` + `olx_history.csv` | Snapshot hasil refresh manual OLX |
| `Tugas Kelompok/Data Jakarta Fix/K1_9_Tugas3/(Data Mentah) PSD_DATA_MOBIL_JAKARTA_FULL.xlsx` | Satu salinan data mentah Excel (sumber asli) |

## Catatan pembersihan repo (2026-12-07)

Repo pernah berisik: 58 file `.xlsx` dengan banyak salinan identik (13 salinan `PSD_DATA_MOBIL_JAKARTA_FULL.xlsx`), zip yang isinya sama dengan folder yang sudah ada, file duplikat html/Rmd, `.RDataTmp`, folder `.agents/` (skill AI yang tidak dipakai app), dan 3 asset dashboard tak terpakai. Pembersihan ini menghapus duplikat byte-identik (copy asli tetap dipertahankan, tidak ada data yang hilang) dan file sampah.

Semua file yang dihapus tetap tersimpan di git history dan bisa dikembalikan:

```bash
git log --diff-filter=D --summary    # daftar file yang pernah dihapus
git checkout <commit>^ -- "path/file" # kembalikan file dari commit sebelum penghapusan
```

## Konvensi commit

Format: `type(scope): deskripsi singkat`. Contoh yang dipakai di repo ini: `feat(dashboard): ...`, `fix(ui): ...`, `polish(ui): ...`, `chore: ...`.
