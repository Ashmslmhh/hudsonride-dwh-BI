# HudsonRide Bike Share – Data Warehouse dan Dashboard BI

Proyek UAS Kecerdasan Bisnis (Bidang Manajemen Teknologi Informasi), Universitas Lambung Mangkurat.
Pipeline ETL memuat data perjalanan Citi Bike Jersey City 2024, cuaca per jam NOAA, dan kalender hari
libur ke data warehouse PostgreSQL berbentuk **galaxy schema** (6 dimensi, 3 fakta), lalu menyajikannya
melalui data mart per stakeholder.

```
Data sumber (data/) ──► raw zone ──► transform T1–T17 ──► staging (stg) ──► DWH (dw) ──► data mart (mart) ──► dashboard
                         _manifest     Python/pandas        CSV + \copy       1 transaksi     materialized view
                                                                            + rekonsiliasi
   Airflow DAG hudsonride_etl: prepare → extract → transform → load_dw → dq_checks → build_mart → backup_dw → finish → publish_cloud
                                                                                          (salinan mart ke Neon ──► dashboard online)
   + hudsonride_weather_daily (harian) dan hudsonride_holiday_yearly (tahunan)
```

## Isi repository

| Folder/berkas | Isi |
|---|---|
| `notebooks/ETL_HudsonRide_DWH.ipynb` | Notebook ETL untuk Google Colab (sumber logika ETL) |
| `etl/pipeline.py` | Modul ETL yang **dihasilkan dari notebook** (`tools/make_pipeline.py`); logika identik |
| `etl/__main__.py` | CLI: `python -m etl run`, `python -m etl run --months 2024-12`, `python -m etl dr-drill` |
| `dags/hudsonride_etl.py` | DAG bulanan (tanggal 8, 02.00 New York): ETL penuh, retry 3×, run gagal ditandai FAILED |
| `dags/hudsonride_sources.py` | DAG `hudsonride_weather_daily` (harian 03.00) dan `hudsonride_holiday_yearly` (2 Januari 01.30) |
| `dags/hudsonride_common.py` | Retry, pool `hudsonride`, notifikasi email GAGAL/PERINGATAN |
| `sql/01_schema.sql` … `03_dq_checks.sql` | Schema stg/dw/audit, load satu transaksi, 14 pemeriksaan kualitas data |
| `sql/04_rbac.sql` | Role `hr_admin`, `hr_etl`, `hr_analyst`, `hr_dashboard` dan hak aksesnya |
| `sql/05_datamart.sql` | Data mart: `trip_daily`, `station_hourly`, `weather_hourly`, `route_monthly`, `kpi_monthly`, `dq_latest`, `etl_step_latest` |
| `sql/hudsonride_dw_schema*.sql` | DDL schema dw (PostgreSQL) dan versi MySQL Workbench untuk menggambar ERD |
| `dashboard/` | Dashboard Streamlit 5 halaman; hanya membaca schema `mart` sebagai `hr_dashboard` |
| `docker-compose.yml`, `docker/` | PostgreSQL 16, pgAdmin 4, Airflow 2.10 (LocalExecutor), dashboard Streamlit |
| `data/` | Dataset sumber, raw zone, staging, baris ditolak, dan log pipeline; lihat `data/README.md` |

## Menjalankan dengan Docker (Windows 10/11)

Prasyarat: Docker Desktop (WSL 2) berjalan, Git, RAM ≥ 8 GB.

1. **Periksa data.** `Data_CitiBike/`, `Data_Weather.xlsx`, dan `Data_Holiday.xlsx` sudah tersedia di folder `data/`
   setelah clone (lihat `data/README.md`); tidak perlu mengunduh ulang.
2. **Buat file `.env`.** Di PowerShell, dari folder repository:
   ```powershell
   Copy-Item .env.example .env
   notepad .env        # ganti semua password
   ```
3. **Nyalakan stack.** Build pertama memerlukan sekitar 5–10 menit:
   ```powershell
   docker compose up -d --build
   docker compose ps   # postgres & pgadmin "healthy/running", airflow-init "exited (0)"
   ```
4. **Jalankan ETL lewat Airflow.** Buka http://localhost:8080 (login sesuai `AIRFLOW_ADMIN_USER`/`AIRFLOW_ADMIN_PASSWORD`),
   aktifkan DAG `hudsonride_etl`, lalu klik **Trigger DAG**. Untuk incremental pilih **Trigger DAG w/ config**
   dan isi `run_months` = `2024-12`. Lihat progres di tab **Graph**; log tiap task ada di tab **Logs**.
5. **Lihat database di pgAdmin.** Buka http://localhost:5050, server **HudsonRide DWH** sudah terdaftar
   (password = `POSTGRES_PASSWORD`). Schema: `stg`, `dw`, `audit`, `mart`.
6. **Buka dashboard.** http://localhost:8501. Dashboard membaca schema `mart`, jadi jalankan ETL (langkah 4)
   minimal sekali. Lima halaman: Ringkasan Eksekutif, Permintaan & Stasiun, Cuaca & Kalender, Rute & Pendapatan,
   Kualitas Data. Perubahan kode di `dashboard/` langsung terbaca (klik **Rerun** di pojok kanan atas).

### Perintah lain

```powershell
# ETL langsung tanpa Airflow (di dalam container)
docker compose exec airflow-scheduler python -m etl run
docker compose exec airflow-scheduler python -m etl run --months 2024-12

# DR drill: restore backup terbaru ke database uji dan ukur RTO (butuh hak DBA)
docker compose exec -e PGUSER=hr_admin -e PGPASSWORD=<POSTGRES_PASSWORD> airflow-scheduler python -m etl dr-drill --fresh-backup

# Uji hak akses: dashboard hanya boleh membaca schema mart
docker compose exec postgres psql -U hr_dashboard -d hudsonride_dw -c "SELECT * FROM mart.kpi_monthly LIMIT 3;"
docker compose exec postgres psql -U hr_dashboard -d hudsonride_dw -c "SELECT count(*) FROM dw.fact_trip;"   # ditolak

# Bangun ulang data mart saja (mis. setelah 05_datamart.sql berubah), tanpa menjalankan ETL penuh
docker compose exec airflow-scheduler psql -d hudsonride_dw -f /opt/airflow/project/sql/05_datamart.sql

# Log dashboard bila halaman error
docker compose logs -f dashboard

# Hentikan stack (data tetap tersimpan di volume)
docker compose down
# Hapus semua data dan mulai dari nol (role dibuat ulang dari .env)
docker compose down -v
```

Hasil pipeline tersimpan di `data/pipeline/`: `raw/` (salinan sumber + manifest), `clean/` (staging CSV),
`rejected/` (baris ditolak beserta aturannya), `logs/` (log per BATCH_ID), `backup/` (pg_dump, 7 terakhir).

## Jadwal dan notifikasi

| DAG | Jadwal (America/New_York) | Isi |
|---|---|---|
| `hudsonride_weather_daily` | Harian 03.00 | Periksa file cuaca NOAA, perbarui raw zone (E2) |
| `hudsonride_holiday_yearly` | 2 Januari 01.30 | Periksa kalender hari libur, perbarui raw zone (E3) |
| `hudsonride_etl` | Tanggal 8 setiap bulan, 02.00 | ETL penuh: extract → transform → load → DQ → data mart → backup → publikasi mart ke cloud |

Semua task memakai pool `hudsonride` (1 slot) sehingga ketiga DAG tidak berjalan bersamaan. Setiap task
di-retry 3 kali; bila tetap gagal, run ditandai FAILED di `audit.etl_run` dan **email notifikasi** dikirim
ke `HR_ALERT_EMAIL`. Email juga dikirim bila run selesai dengan peringatan DQ.

Mengaktifkan email (Gmail): aktifkan Verifikasi 2 Langkah, buat App Password di
https://myaccount.google.com/apppasswords, lalu isi `.env`:

```
HR_ALERT_EMAIL=alamat.penerima@gmail.com
SMTP_USER=akun.pengirim@gmail.com
SMTP_PASSWORD=apppasswordtanpaspasi
```

Terapkan dengan `docker compose up -d`, lalu uji kirim:

```powershell
docker compose exec airflow-scheduler python -c "from hudsonride_common import send_alert; send_alert('Uji notifikasi', ['Email notifikasi HudsonRide berfungsi.'])"
```

## Hak akses (RBAC)

| Role | Pengguna | Hak |
|---|---|---|
| `hr_admin` | DBA | Superuser container: manajemen role, restore, DR drill |
| `hr_etl` | Airflow / pipeline | Pemilik schema `stg`, `dw`, `audit`, `mart` di `hudsonride_dw`; tanpa superuser, CREATEDB, CREATEROLE |
| `hr_analyst` | Data Analyst, Data Steward | SELECT pada `dw`, `audit`, `mart` |
| `hr_dashboard` | Aplikasi dashboard | SELECT hanya pada schema `mart` |

Di database cloud (Neon) hanya ada schema `mart`. Dashboard online memakai role `hr_dashboard` milik Neon yang
juga hanya mendapat SELECT pada `mart`; penulisan dilakukan oleh pemilik database lewat `python -m etl publish-cloud`.

## Dashboard online (Streamlit Community Cloud + Neon)

DWH, Airflow, dan backup tetap di server lokal. Yang dikirim ke cloud hanya schema `mart` (agregat, sekitar
110 MB), disalin menjadi tabel dengan nama dan kolom yang sama sehingga kode dashboard tidak berubah.

```
DWH lokal (Docker) ── publish_cloud ──► Neon PostgreSQL (schema mart) ◄── Streamlit Community Cloud (dashboard/app.py)
```

1. **Neon.** Daftar di https://neon.com (login GitHub), buat project region *AWS US East* (dekat server
   Streamlit). Di menu **Roles** buat role `hr_dashboard` dan simpan password-nya. Di tombol **Connect**
   salin connection string role pemilik (`neondb_owner`) dengan **Connection pooling dimatikan** ke `.env`
   sebagai `CLOUD_DATABASE_URL`.
2. **Publikasi mart pertama kali.** `docker compose up -d` (agar variabel baru terbaca), lalu
   `docker compose exec airflow-scheduler python -m etl publish-cloud`. Berikutnya tahap ini berjalan
   otomatis sebagai task terakhir DAG `hudsonride_etl`.
3. **Streamlit Community Cloud.** Login https://share.streamlit.io dengan GitHub → *Create app* → pilih
   repository ini, branch `main`, main file `dashboard/app.py`, URL misalnya `hudsonride`. Di *Advanced
   settings* pilih Python 3.12 dan isi **Secrets** sesuai `dashboard/.streamlit/secrets.toml.example`
   (role `hr_dashboard`, `sslmode = "require"`).
4. Tema dibaca dari `.streamlit/config.toml` di root repository (Community Cloud hanya membaca file di root);
   file ini salinan `dashboard/.streamlit/config.toml`, jadi ubah keduanya bila tema berubah.

### Dashboard versi 2

`dashboard/` adalah versi 1 yang dibekukan (dipakai untuk Heuristic Evaluation dan SUS v1). Perbaikan dari hasil
evaluasi ada di `dashboard_v2/` (daftar lengkap di `dashboard_v2/CHANGELOG_v2.md`).

- Lokal: `docker compose up -d --build dashboard-v2` → http://localhost:8502 (v1 tetap di :8501).
- Online: di share.streamlit.io buat app kedua dari repository dan branch yang sama, main file
  `dashboard_v2/app.py`, Python 3.12, isi Secrets yang sama dengan app v1. Kedua app membaca Neon yang sama.

### Dashboard versi 3

`dashboard_v2/` dibekukan setelah Heuristic Evaluation versi 2. Perbaikan dari HE versi 2 dan masukan responden ada
di `dashboard_v3/` (daftar di `dashboard_v3/CHANGELOG_v3.md`). SUS sesudah perbaikan dijalankan pada versi ini.

- Lokal: `docker compose up -d --build dashboard-v3` → http://localhost:8503.
- Online: buat app ketiga dari repository dan branch yang sama, main file `dashboard_v3/app.py`, Secrets sama.

Aplikasi tidur bila 12 jam tidak dikunjungi dan Neon mematikan compute saat idle; kunjungan pertama setelah itu
butuh beberapa detik. Buka dashboard sekali sebelum membagikan link ke responden.

## Menjalankan di Google Colab

Upload `notebooks/ETL_HudsonRide_DWH.ipynb`, letakkan data di `MyDrive/UTS_BI`, lalu **Runtime → Run all**.
Notebook memasang PostgreSQL di runtime Colab dan menulis hasil ke `MyDrive/UTS_BI/pipeline`.

## Mengubah logika ETL

Notebook adalah sumber logika. Setelah mengubah notebook, bangun ulang modul:

```powershell
python tools/make_pipeline.py notebooks/ETL_HudsonRide_DWH.ipynb etl/pipeline.py
```

## Masalah umum

| Gejala | Penyelesaian |
|---|---|
| `port is already allocated` pada 5432 | Ada PostgreSQL lain di laptop. Isi `PG_PORT=5433` di `.env` |
| Airflow lambat / container berhenti | Tutup aplikasi berat; Docker Desktop → Settings → Resources, beri memori ≥ 6 GB |
| `Sumber trip tidak lengkap: 11 file` | Salah satu file `JC-2024MM` belum ada di `data/Data_CitiBike` |
| Password di `.env` diganti setelah stack pernah jalan | Role dibuat sekali saat volume baru; jalankan `docker compose down -v` lalu `up` lagi |
| `/bin/bash^M: bad interpreter` | Skrip tersimpan dengan akhir baris CRLF; `git config core.autocrlf false` lalu clone ulang |

## Sumber data dan lisensi

Data perjalanan © Lyft Bikes and Scooters (Citi Bike System Data), cuaca © NOAA NCEI, hari libur dari Kaggle.
Tarif dan estimasi pendapatan adalah **asumsi** untuk keperluan analisis.
