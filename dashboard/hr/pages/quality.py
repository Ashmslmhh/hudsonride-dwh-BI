"""Halaman Kualitas Data (IT & Data, dosen)."""
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run

RULES = {
    'ride_id_kosong': 'T1 ride_id kosong', 'ride_id_ganda': 'T1 ride_id ganda',
    'timestamp_tidak_valid': 'T2 timestamp tidak valid', 'durasi_kurang_1_menit': 'T3 durasi < 1 menit',
    'durasi_lebih_720_menit': 'T3 durasi > 12 jam', 'stasiun_atau_koordinat_kosong': 'T4 stasiun/koordinat kosong',
    'nilai_domain_tidak_valid': 'T5 nilai domain tidak valid',
}


STATUS = {'SUCCESS': 'Sukses', 'SUCCESS_WITH_WARNINGS': 'Sukses (peringatan)', 'FAILED': 'Gagal', 'RUNNING': 'Berjalan'}


def _bool(v):
    return str(v).lower() in ('true', 't', '1')


def render():
    ui.header('Kualitas Data', 'Apakah angka di dashboard sesuai dengan sumber dan data warehouse?')
    st.info('Halaman ini menampilkan hasil pipeline ETL terakhir, sehingga filter di sidebar tidak berlaku.',
            icon=':material/info:')

    dq = run(Q.dq_latest())
    hist = run(Q.run_history())
    steps = run(Q.steps_latest())
    if dq.empty or steps.empty:
        ui.empty('Belum ada hasil pipeline ETL di data warehouse.')
        return
    dq['Lolos'] = dq['passed'].map(_bool)
    step = {s.split(' ')[0]: r for s, r in zip(steps['step'], steps.itertuples())}
    src = step.get('E1').rows_out if 'E1' in step else None
    tr = step.get('T1-T8')
    load = step.get('L1')
    etl = hist[hist['run_mode'].isin(['full', 'incremental'])]
    last = etl.iloc[0] if not etl.empty else hist.iloc[0]

    n_ok = int(dq['Lolos'].sum())
    ui.kpis([
        dict(label='Pemeriksaan DQ lolos', value=f'{n_ok}/{len(dq)}', icon='verified', help_key='Kualitas data',
             tone='teal' if n_ok == len(dq) else 'peach', sub=f"run {dq['batch_id'].iloc[0]}"),
        dict(label='Status run ETL terakhir', value=STATUS.get(last['status'], str(last['status'])), icon='sync',
             help_key='Status run', sub=f"{last['batch_id']} · {last['run_mode']}"),
        dict(label='Baris sumber', value=ui.num(src), icon='description', help_key='Baris sumber', sub='12 file Citi Bike'),
        dict(label='Baris ditolak', value=ui.num(tr.rows_rejected if tr else None), icon='block', tone='peach',
             help_key='Baris ditolak', sub='aturan T1–T8'),
        dict(label='Baris di fact_trip', value=ui.num(load.rows_out if load else None), icon='database',
             help_key='Baris di fact_trip', sub='tahap L1'),
    ])

    # ---------------------------------------------------------- rekonsiliasi
    left, right = st.columns(2, gap='medium')
    with left, ui.card('rec'):
        rows = run(Q.table_rows())
        rec = pd.DataFrame([
            ('Sumber (file Citi Bike)', src),
            ('Lolos transformasi', tr.rows_out if tr else None),
            ('Dimuat ke dw.fact_trip', load.rows_out if load else None),
        ] + list(rows.itertuples(index=False, name=None)), columns=['Tahap', 'Baris'])
        rec['Baris'] = pd.to_numeric(rec['Baris'])
        fig = px.bar(rec, x='Baris', y='Tahap', orientation='h', text='Baris', title='Rekonsiliasi sumber → staging → DWH → data mart',
                     color_discrete_sequence=[ui.TEAL])
        fig.update_traces(texttemplate='%{x:,.0f}', hovertemplate='%{y}<br>%{x:,.0f} baris<extra></extra>')
        fig.update_yaxes(categoryorder='array', categoryarray=list(rec['Tahap'])[::-1], title='')
        ui.chart(fig, height=330, legend=False)
        ok = (src is not None and tr is not None and load is not None
              and src - (tr.rows_rejected or 0) == tr.rows_out == load.rows_out
              and (rows['baris'] == load.rows_out).all())
        (st.success if ok else st.error)(
            'Rekonsiliasi cocok: sumber − ditolak = staging = fact_trip = total di setiap data mart.' if ok
            else 'Rekonsiliasi tidak cocok. Periksa log ETL.', icon=':material/rule:')
    with right, ui.card('rej'):
        rej = pd.DataFrame([(RULES.get(k, k.replace('_', ' ')), int(v))
                            for k, v in re.findall(r'([a-z_0-9]+):(\d+)', str(tr.message if tr else ''))],
                           columns=['Aturan', 'Baris'])
        if rej.empty:
            ui.empty('Tidak ada baris yang ditolak.')
        else:
            fig = px.bar(rej, x='Baris', y='Aturan', orientation='h', text='Baris', title='Baris ditolak per aturan transformasi',
                         color_discrete_sequence=[ui.CASUAL])
            fig.update_traces(texttemplate='%{x:,.0f}', hovertemplate='%{y}<br>%{x:,.0f} baris<extra></extra>')
            fig.update_yaxes(categoryorder='total ascending', title='')
            ui.chart(fig, height=330, legend=False)

    # ---------------------------------------------------------- hasil DQ
    dqc = ui.card('dq')
    dqc.markdown(f"#### Hasil pemeriksaan data quality (run {dq['batch_id'].iloc[0]})")
    t = dq[['check_name', 'severity', 'expected', 'actual', 'Lolos']].rename(columns={
        'check_name': 'Pemeriksaan', 'severity': 'Tingkat', 'expected': 'Diharapkan', 'actual': 'Aktual'})
    t['Lolos'] = t['Lolos'].map({True: '✅ Lolos', False: '❌ Gagal'})
    dqc.dataframe(t, hide_index=True, width='stretch')

    # ---------------------------------------------------------- riwayat run
    hc = ui.card('hist')
    hc.markdown('#### Riwayat run pipeline')
    h = hist.copy()
    h['status'] = h['status'].map(lambda v: STATUS.get(v, v))
    for col in ('started_at', 'finished_at'):
        h[col] = pd.to_datetime(h[col], utc=True, errors='coerce').dt.tz_convert('Asia/Makassar').dt.strftime('%d/%m/%Y %H:%M')
    h = h.rename(columns={'batch_id': 'BATCH_ID', 'status': 'Status', 'run_mode': 'Mode', 'months': 'Bulan',
                          'rows_extracted': 'Dibaca', 'rows_rejected': 'Ditolak', 'rows_loaded': 'Dimuat',
                          'started_at': 'Mulai (WITA)', 'finished_at': 'Selesai (WITA)', 'duration_sec': 'Durasi (detik)'})
    with hc:
        st.dataframe(h, hide_index=True, width='stretch')
        ui.download(h, 'riwayat_run_etl.csv')
    ui.definitions(['Kualitas data'])
