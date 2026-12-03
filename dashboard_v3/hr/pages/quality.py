"""Halaman Kualitas Data (IT & Data, dosen)."""
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run

# Semua aturan validasi yang dapat menolak baris (etl/pipeline.py transform_trips). v1 hanya menampilkan aturan yang
# menolak > 0 baris sehingga terlihat "8 aturan tetapi hanya 4" (temuan SUS R17); v2 menampilkan semuanya, termasuk 0.
RULES = {
    'ride_id_kosong': 'T1 ID perjalanan kosong', 'ride_id_ganda': 'T1 ID perjalanan ganda',
    'timestamp_tidak_valid': 'T2 waktu tidak valid', 'durasi_kurang_1_menit': 'T3 durasi < 1 menit',
    'durasi_lebih_720_menit': 'T3 durasi > 12 jam', 'stasiun_atau_koordinat_kosong': 'T4 stasiun/lokasi kosong',
    'nilai_domain_tidak_valid': 'T5 jenis sepeda/pengguna tidak dikenal',
}
DERIVED = ('<b>T6</b> kunci tanggal, jam, dan cuaca · <b>T7</b> estimasi pendapatan · <b>T8</b> jarak dan '
           'perjalanan pulang-pergi. Ketiganya membentuk kolom baru, bukan menolak baris.')


# nama pemeriksaan dan tabel ditulis dengan bahasa sehari-hari (v3, heuristik H2); nama asli tetap di database
CHECKS = {
    'Setiap baris stg_trip ada di fact_trip': 'Semua data yang lolos pemeriksaan ikut tersimpan',
    'ride_id unik di fact_trip': 'Tidak ada perjalanan yang tercatat ganda',
    'Revenue atau jarak negatif': 'Tidak ada pendapatan atau jarak bernilai negatif',
    'Total departures fact_station_hourly = total fact_trip': 'Jumlah keberangkatan per stasiun = jumlah perjalanan',
    'Total arrivals = total departures (net flow global = 0)': 'Total kedatangan = total keberangkatan',
    'Revenue fact_trip = fact_station_hourly': 'Pendapatan per perjalanan = pendapatan per stasiun',
    'Trip dan revenue fact_route_monthly = fact_trip': 'Perjalanan dan pendapatan per rute = total perjalanan',
    'dim_station: tepat 1 versi current per station_id': 'Setiap stasiun punya tepat satu data terbaru',
    'dim_station: valid_from < valid_to': 'Masa berlaku data stasiun tidak terbalik',
    'dim_date tanpa tanggal yang terlewat': 'Tidak ada tanggal yang terlewat',
    'dim_weather tanpa jam yang terlewat': 'Tidak ada jam cuaca yang terlewat',
    'Jam cuaca hasil imputasi / Unknown': 'Jam cuaca yang diisi perkiraan atau tidak diketahui',
    'Perjalanan dengan cuaca Unknown': 'Perjalanan dengan cuaca tidak diketahui',
}
LEVEL = {'CRITICAL': 'Wajib lolos', 'WARNING': 'Peringatan', 'INFO': 'Informasi'}
MODE = {'full': 'Penuh', 'incremental': 'Tambah bulan baru', 'publish_cloud': 'Kirim ke versi online',
        'dr_drill': 'Uji pemulihan cadangan'}
TABLES = {'mart.trip_daily (perjalanan)': 'Rekap perjalanan per hari',
          'mart.station_hourly (keberangkatan)': 'Rekap stasiun per jam',
          'mart.route_monthly (perjalanan rute)': 'Rekap rute per bulan'}


def _check(name):
    name = str(name)
    if name.startswith('Durasi di luar batas'):
        return name.replace('Durasi di luar batas', 'Tidak ada durasi di luar batas').replace('-', '–')
    return CHECKS.get(name, name)


STATUS = {'SUCCESS': 'Sukses', 'SUCCESS_WITH_WARNINGS': 'Sukses (peringatan)', 'FAILED': 'Gagal', 'RUNNING': 'Berjalan'}


def _bool(v):
    return str(v).lower() in ('true', 't', '1')


def render():
    ui.header('Kualitas Data', 'Apakah angka di dashboard sesuai dengan data aslinya?')
    st.markdown('<div class="chips"><span class="chip"><span class="ms">info</span>Menampilkan hasil pembaruan data '
                'terakhir, sehingga filter periode dan pilihan data tidak berlaku di halaman ini.</span></div>',
                unsafe_allow_html=True)

    dq = run(Q.dq_latest())
    hist = run(Q.run_history())
    steps = run(Q.steps_latest())
    if dq.empty or steps.empty:
        ui.empty('Belum ada hasil pembaruan data.')
        return
    dq['Lolos'] = dq['passed'].map(_bool)
    step = {s.split(' ')[0]: r for s, r in zip(steps['step'], steps.itertuples())}
    src = step.get('E1').rows_out if 'E1' in step else None
    tr = step.get('T1-T8')
    load = step.get('L1')
    etl = hist[hist['run_mode'].isin(['full', 'incremental'])]
    last = etl.iloc[0] if not etl.empty else hist.iloc[0]

    n_ok = int(dq['Lolos'].sum())
    rejected = tr.rows_rejected if tr else None
    ui.kpis([
        dict(label='Pemeriksaan kualitas data lolos', value=f'{n_ok}/{len(dq)}', icon='verified',
             warm=n_ok != len(dq), sign=1 if n_ok == len(dq) else -1, sub=f"kode pembaruan {dq['batch_id'].iloc[0]}"),
        dict(label='Status pembaruan data terakhir', value=STATUS.get(last['status'], str(last['status'])), icon='sync',
             sign=1 if str(last['status']).startswith('SUCCESS') else -1,
             sub=f"{last['batch_id']} · {MODE.get(last['run_mode'], last['run_mode'])}"),
        dict(label='Data mentah', value=ui.num(src), icon='description', sub='baris di 12 file Citi Bike'),
        dict(label='Data dibuang', value=ui.num(rejected), icon='block', warm=True,
             sub=(f'{ui.pct(100 * rejected / src, 2)} dari data mentah · aturan T1–T5' if src and rejected is not None
                  else 'aturan pemeriksaan T1–T5')),
        dict(label='Data bersih tersimpan', value=ui.num(load.rows_out if load else None), icon='database',
             sub='dipakai seluruh dashboard'),
    ])

    # ---------------------------------------------------------- rekonsiliasi
    left, right = st.columns(2, gap='medium')
    with left, ui.card('rec'):
        ui.card_head('Kecocokan jumlah data di setiap tahap',
                     ui.explain('Banyaknya data perjalanan di setiap tahap pengolahan, dari file asli sampai data yang dipakai '
                                'dashboard.',
                                'Angkanya harus cocok: data asli dikurangi data yang dibuang = data yang tersimpan = '
                                'data di setiap tabel dashboard. Kotak hijau di bawah grafik berarti semuanya cocok.'))
        rows = run(Q.table_rows())
        rec = pd.DataFrame([
            ('File asli Citi Bike', src),
            ('Lolos pemeriksaan', tr.rows_out if tr else None),
            ('Tersimpan di gudang data', load.rows_out if load else None),
        ] + [(TABLES.get(n, n), v) for n, v in rows.itertuples(index=False, name=None)], columns=['Tahap', 'Baris'])
        rec['Baris'] = pd.to_numeric(rec['Baris'])
        fig = px.bar(rec, x='Baris', y='Tahap', orientation='h', text='Baris', color_discrete_sequence=[ui.TEAL])
        fig.update_traces(texttemplate='%{x:,.0f}', textposition='inside', insidetextanchor='end',
                          hovertemplate='<b>%{y}</b><br>%{x:,.0f} baris<extra></extra>')
        fig.update_yaxes(categoryorder='array', categoryarray=list(rec['Tahap'])[::-1], title='')
        ui.chart(fig, height=330, legend=False)
        ok = (src is not None and tr is not None and load is not None
              and src - (tr.rows_rejected or 0) == tr.rows_out == load.rows_out
              and (rows['baris'] == load.rows_out).all())
        (st.success if ok else st.error)(
            'Jumlah data cocok: data mentah − data dibuang = data tersimpan = total di setiap rekap dashboard.' if ok
            else 'Jumlah data tidak cocok. Periksa catatan pembaruan data.', icon=':material/rule:')
    with right, ui.card('rej'):
        ui.card_head('Data dibuang per aturan pemeriksaan (T1–T5)',
                     ui.explain('Banyaknya data perjalanan yang dibuang karena tidak memenuhi aturan pemeriksaan, misalnya '
                                'durasi kurang dari 1 menit atau stasiun kosong.',
                                'Oranye = ada data yang dibuang oleh aturan itu; abu-abu = aturan itu tidak membuang '
                                'data apa pun.', DERIVED))
        found = {k: int(v) for k, v in re.findall(r'([a-z_0-9]+):(\d+)', str(tr.message if tr else ''))}
        rej = pd.DataFrame([(label, found.pop(key, 0)) for key, label in RULES.items()]
                           + [(k.replace('_', ' '), v) for k, v in found.items()], columns=['Aturan', 'Baris'])
        rej['Status'] = rej['Baris'].map(lambda v: 'Ada data dibuang' if v else 'Tidak ada (0 baris)')
        fig = px.bar(rej, x='Baris', y='Aturan', orientation='h', text='Baris', color='Status',
                     color_discrete_map={'Ada data dibuang': ui.CASUAL, 'Tidak ada (0 baris)': '#b8c9c7'})
        fig.update_traces(texttemplate='%{x:,.0f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{y}</b><br>%{x:,.0f} baris dibuang<extra></extra>')
        fig.update_yaxes(categoryorder='array', categoryarray=list(rej['Aturan'])[::-1])
        ui.chart(fig, height=330)

    # ---------------------------------------------------------- hasil DQ
    dqc = ui.card('dq')
    with dqc:
        ui.card_head(f"Hasil pemeriksaan kualitas data (kode pembaruan {dq['batch_id'].iloc[0]})",
                     ui.explain('Daftar pemeriksaan otomatis yang dijalankan setiap kali data diperbarui, misalnya tidak ada '
                                'data ganda, tidak ada kolom penting yang kosong, dan jumlah data antar-tabel sama.',
                                'Kolom <b>Diharapkan</b> dan <b>Aktual</b> harus sama; tanda ✅ berarti lolos.'))
    t = dq[['check_name', 'severity', 'expected', 'actual', 'Lolos']].rename(columns={
        'check_name': 'Pemeriksaan', 'severity': 'Tingkat', 'expected': 'Diharapkan', 'actual': 'Aktual'})
    t['Lolos'] = t['Lolos'].map({True: '✅ Lolos', False: '❌ Gagal'})
    t['Pemeriksaan'] = t['Pemeriksaan'].map(_check)
    t['Tingkat'] = t['Tingkat'].map(lambda v: LEVEL.get(v, v))
    dqc.dataframe(t, hide_index=True, width='stretch')

    # ---------------------------------------------------------- riwayat run
    hc = ui.card('hist')
    with hc:
        ui.card_head('Riwayat pembaruan data', ui.explain('Catatan 15 kali terakhir data diperbarui (proses ETL), lengkap dengan waktu (WITA), lama proses, '
                                'dan jumlah data yang dibaca, dibuang, dan disimpan.',
                                ['Status <b>Sukses</b> berarti pembaruan data berjalan tanpa masalah.',
                                 'Jenis <b>Penuh</b> = semua bulan diolah ulang dari file asli; <b>Tambah bulan baru</b> = '
                                 'hanya bulan baru yang diolah.',
                                 'Jenis <b>Kirim ke versi online</b> = rekap dashboard disalin ke dashboard online. Tahap ini '
                                 'tidak membaca file asli, jadi kolom Bulan, Dibaca, dan Dibuang berisi tanda –, sedangkan '
                                 'Disimpan = jumlah baris rekap yang disalin.',
                                 'Jenis <b>Uji pemulihan cadangan</b> = latihan memulihkan data dari cadangan (backup); '
                                 'kolom jumlah data juga berisi tanda –.']))
    h = hist.copy()
    h['status'] = h['status'].map(lambda v: STATUS.get(v, v))
    h['run_mode'] = h['run_mode'].map(lambda v: MODE.get(v, v))
    h['months'] = h['months'].map(lambda v: 'Semua' if str(v).lower() == 'all' else v)
    for col in ('started_at', 'finished_at'):
        h[col] = pd.to_datetime(h[col], utc=True, errors='coerce').dt.tz_convert('Asia/Makassar').dt.strftime('%d/%m/%Y %H:%M')
    h = h.rename(columns={'batch_id': 'Kode pembaruan', 'status': 'Status', 'run_mode': 'Jenis', 'months': 'Bulan',
                          'rows_extracted': 'Dibaca', 'rows_rejected': 'Dibuang', 'rows_loaded': 'Disimpan',
                          'started_at': 'Mulai (WITA)', 'finished_at': 'Selesai (WITA)', 'duration_sec': 'Durasi (detik)'})
    # sel kosong ditulis "–" (bukan None), angka memakai titik ribuan dan koma desimal
    count_cols = ['Dibaca', 'Dibuang', 'Disimpan']
    sty = h.style.format({c: ui.num for c in count_cols} | {'Durasi (detik)': lambda v: ui.num(v, 1)}, na_rep='–')
    sty = sty.format(lambda v: '–' if v is None or pd.isna(v) else v, subset=['Bulan', 'Mulai (WITA)', 'Selesai (WITA)'])
    with hc:
        st.dataframe(sty, hide_index=True, width='stretch')
        ui.download(h, 'riwayat_pembaruan_data.xlsx', title='Riwayat pembaruan data HudsonRide')
