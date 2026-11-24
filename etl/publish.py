"""Publikasi data mart ke PostgreSQL cloud (Neon) untuk dashboard di Streamlit Community Cloud.

DWH, Airflow, dan backup tetap di server lokal. Yang dikirim ke cloud hanya schema mart (agregat yang
dibaca dashboard), disalin menjadi tabel biasa dengan nama dan kolom yang sama, sehingga query
dashboard tidak berubah. Penyalinan memakai \\copy (psql) dari DWH ke cloud.

  CLOUD_DATABASE_URL       connection string pemilik database Neon (dari .env, tidak di-commit)
  CLOUD_DASHBOARD_ROLE     role baca-saja di Neon untuk dashboard (default hr_dashboard, dibuat di konsol Neon)

Langkah (idempoten, aman diulang):
  1. buat schema mart_new di cloud, buat tabel sesuai kolom dan tipe objek mart lokal
  2. salin isi setiap objek, cocokkan jumlah baris lokal vs cloud
  3. buat indeks + ANALYZE
  4. dalam satu transaksi: hapus schema mart lama, ganti nama mart_new menjadi mart, beri hak SELECT ke role dashboard
Dashboard online tidak pernah melihat data setengah jadi karena pertukaran schema terjadi di langkah 4.
"""
import os
import subprocess
import time

from etl import pipeline as p

# objek mart yang dibaca dashboard (urutan = urutan salin)
OBJECTS = ['station', 'trip_daily', 'station_hourly', 'weather_hourly', 'route_monthly',
           'kpi_monthly', 'etl_run_history', 'dq_latest', 'etl_step_latest']
INDEXES = ['CREATE INDEX ON mart_new.trip_daily (full_date)',
           'CREATE INDEX ON mart_new.station_hourly (full_date, station_id)',
           'CREATE INDEX ON mart_new.route_monthly (year_month)']


def cloud_url():
    return os.environ.get('CLOUD_DATABASE_URL', '').strip()


def _ident(name):
    return '"' + name.replace('"', '""') + '"'


def _columns(obj):
    df = p.query("SELECT a.attname AS col, format_type(a.atttypid, a.atttypmod) AS typ "
                 f"FROM pg_attribute a WHERE a.attrelid = 'mart.{obj}'::regclass "
                 "AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum")
    return list(df.itertuples(index=False))


def _select(obj):
    # riwayat run: jangan ikutkan run publikasi yang sedang berjalan (statusnya masih RUNNING)
    if obj == 'etl_run_history':
        return f"SELECT * FROM mart.etl_run_history WHERE batch_id <> {p.lit(p.BATCH_ID)}"
    return f'SELECT * FROM mart.{obj}'


def _copy(obj, url):
    """Alirkan COPY dari DWH lokal langsung ke cloud tanpa file perantara."""
    src = subprocess.Popen(['psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-d', os.environ['PGDATABASE'],
                            '-c', f'\\copy ({_select(obj)}) TO STDOUT'],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    dst = subprocess.run(['psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', '-d', url,
                          '-c', f'\\copy mart_new.{obj} FROM STDIN'],
                         stdin=src.stdout, capture_output=True, text=True)
    src.stdout.close()
    src_err = src.stderr.read().decode(errors='replace')
    src.wait()
    if src.returncode != 0 or dst.returncode != 0:
        raise RuntimeError(f'salin mart.{obj} gagal: {(src_err or dst.stderr).strip()[-1500:]}')


def publish():
    """Tahap P1. Dilewati bila CLOUD_DATABASE_URL kosong (mis. saat dijalankan tanpa cloud)."""
    url = cloud_url()
    if not url:
        p.logger.info('Publikasi cloud dilewati (CLOUD_DATABASE_URL kosong)')
        return None
    role = os.environ.get('CLOUD_DASHBOARD_ROLE', 'hr_dashboard').strip() or 'hr_dashboard'
    with p.step('P1 publikasi mart ke cloud') as s:
        t0 = time.time()
        version = str(p.query('SHOW server_version', db=url).iloc[0, 0]).split()[0]
        p.psql('DROP SCHEMA IF EXISTS mart_new CASCADE; CREATE SCHEMA mart_new;', db=url)
        total, rows = 0, {}
        for obj in OBJECTS:
            cols = ', '.join(f'{_ident(c.col)} {c.typ}' for c in _columns(obj))
            p.psql(f'CREATE TABLE mart_new.{obj} ({cols})', db=url)
            _copy(obj, url)
            local = int(p.query(f'SELECT count(*) AS n FROM ({_select(obj)}) x').iloc[0, 0])
            cloud = int(p.query(f'SELECT count(*) AS n FROM mart_new.{obj}', db=url).iloc[0, 0])
            if local != cloud:
                raise ValueError(f'jumlah baris mart.{obj} tidak cocok: lokal {local:,}, cloud {cloud:,}')
            rows[obj] = cloud
            total += cloud
            p.logger.info(f'  mart.{obj}: {cloud:,} baris')
        p.psql('; '.join(INDEXES) + '; ANALYZE;', db=url)
        has_role = not p.query(f'SELECT 1 AS ok FROM pg_roles WHERE rolname = {p.lit(role)}', db=url).empty
        grant = (f'GRANT USAGE ON SCHEMA mart TO {_ident(role)}; '
                 f'GRANT SELECT ON ALL TABLES IN SCHEMA mart TO {_ident(role)};') if has_role else ''
        p.psql('DROP SCHEMA IF EXISTS mart CASCADE; ALTER SCHEMA mart_new RENAME TO mart; ' + grant,
               db=url, single_tx=True)
        if not has_role:
            p.logger.warning(f'Role {role} belum ada di cloud: buat di konsol Neon (Roles) lalu jalankan ulang')
        s['rows_in'] = total
        s['rows_out'] = total
        s['message'] = (f'{len(OBJECTS)} objek, {total:,} baris ke PostgreSQL {version} cloud '
                        f'dalam {time.time() - t0:.1f} s; hak baca: {role if has_role else "BELUM ADA"}')
    return rows
