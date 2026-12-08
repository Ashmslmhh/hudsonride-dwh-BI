# Folder data

Folder ini berisi dataset sumber dan hasil pipeline HudsonRide, sehingga proyek dapat dijalankan
ulang langsung setelah repository di-clone.

```
data/
├── Data_CitiBike/            12 file perjalanan JC-202401 ... JC-202412-citibike-tripdata.xlsx (1.052.451 baris)
├── Data_Weather.xlsx         NOAA Global Hourly stasiun KCDW (72409454743), 2024 (11.785 baris)
├── Data_Holiday.xlsx         Kaggle Global Public Holidays and Bank Holidays 2020-2026 (18.597 baris)
└── pipeline/                 hasil run ETL (dibuat ulang otomatis saat pipeline dijalankan)
    ├── raw/                  raw zone: salinan sumber dalam Parquet + _manifest.json
    ├── clean/                staging CSV: stg_date, stg_station, stg_weather, stg_trip.csv.gz
    ├── rejected/             baris yang ditolak validasi beserta aturan yang dilanggar
    ├── logs/                 log setiap run per BATCH_ID
    └── sql/                  salinan skrip SQL yang dijalankan pipeline
```

| Data | Sumber |
|---|---|
| Riwayat perjalanan Citi Bike Jersey City 2024 | https://citibikenyc.com/system-data (file `JC-2024MM-citibike-tripdata`) |
| Cuaca per jam NOAA KCDW | https://www.ncei.noaa.gov/access/search/data-search/global-hourly |
| Hari libur | Kaggle: Global Public Holidays and Bank Holidays 2020-2026 |
| Tarif HudsonRide | Asumsi, mengacu tarif Citi Bike Januari 2024 (tersimpan di `dim_user_type`) |

Catatan:

- `pipeline/clean/stg_trip.csv` berukuran 235 MB, melebihi batas 100 MB per file di GitHub, sehingga
  disimpan terkompresi sebagai `stg_trip.csv.gz` (1.041.566 baris bersih). Pipeline membuat ulang
  `stg_trip.csv` setiap kali dijalankan.
- `pipeline/backup/` (pg_dump, sekitar 90 MB per file) tidak di-commit karena dibuat ulang setelah
  setiap run yang lolos DQ check.
