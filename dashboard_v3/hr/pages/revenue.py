"""Halaman Rute & Pendapatan (Finance, Planning, Marketing)."""
import plotly.express as px
import streamlit as st

from hr import filters as F
from hr import queries as Q
from hr import ui
from hr.db import run

APPLIES = {'periode', 'user', 'bike', 'day'}


def render():
    dmin, dmax = st.session_state['dmin'], st.session_state['dmax']
    left, right = st.columns([4, 1], vertical_alignment='top')
    with left:
        ui.header('Rute & Pendapatan', 'Rute dan segmen mana yang paling bernilai?')
    with right:
        F.panel(APPLIES, dmin, dmax)
    F.chips(APPLIES)
    if F.missing():
        ui.empty(f"Pilih minimal satu {', '.join(F.missing())} lewat tombol Filter.")
        return
    f = st.session_state['flt']

    k = run(Q.trip_kpi(f)).iloc[0]
    if not k['trips']:
        ui.empty()
        return
    routes = run(Q.route_count(f)).iloc[0]['routes']

    rv = k['revenue']
    ui.kpis([
        dict(label='Estimasi pendapatan', value=ui.money(rv), icon='payments', sub='estimasi dari tarif 2024'),
        dict(label='Pendapatan member', value=ui.money(k['member_revenue']), icon='card_membership',
             sub=(ui.pct(100 * k['member_revenue'] / rv) + ' dari total') if rv else None),
        dict(label='Pendapatan casual', value=ui.money(k['casual_revenue']), icon='person', warm=True,
             sub=(ui.pct(100 * k['casual_revenue'] / rv) + ' dari total') if rv else None),
        dict(label='Rata-rata per perjalanan', value=ui.money(rv / k['trips'], 2), icon='receipt_long',
             sub='estimasi per perjalanan'),
        dict(label='Rute aktif', value=ui.num(routes), icon='route', sub='pasangan asal–tujuan'),
    ])

    rm = run(Q.revenue_month(f))
    rm['Bulan'], year = ui.month_labels(rm['year_month'])
    rm['Pengguna'] = rm['user_type'].map(ui.USER)
    left, right = st.columns(2, gap='medium')
    with left, ui.card('rvline'):
        ui.card_head(f'Tren estimasi pendapatan per bulan, {year}',
                     ui.explain('Perkiraan pendapatan setiap bulan dari pengguna <b>member</b> (berlangganan) dan '
                                '<b>casual</b> (sekali jalan).',
                                'Arahkan kursor ke satu bulan untuk membandingkan keduanya. Klik nama di legenda untuk '
                                'menyembunyikan salah satu garis.',
                                'Angka dihitung dari tarif resmi Citi Bike 2024, <b>bukan</b> uang yang benar-benar '
                                'diterima.'))
        fig = px.line(rm, x='Bulan', y='revenue', color='Pengguna', markers=True, line_shape='spline',
                      labels={'revenue': 'Estimasi pendapatan ($)', 'Bulan': ''}, color_discrete_map=ui.USER_COLORS)
        fig.update_traces(hovertemplate='<b>%{fullData.name} · %{x}</b><br>Estimasi pendapatan $%{y:,.0f}<extra></extra>', line_width=3,
                          marker=dict(size=8, line=dict(width=2, color='#ffffff')))
        ui.chart(fig)
    with right, ui.card('rvbar'):
        ui.card_head(f'Perjalanan per bulan: member dan casual, {year}',
                     ui.explain('Banyaknya perjalanan setiap bulan, dibagi menjadi member dan casual.',
                                'Tinggi seluruh batang = total perjalanan bulan itu; potongan warnanya menunjukkan porsi '
                                'masing-masing. Klik legenda untuk melihat satu jenis pengguna saja.'))
        fig = px.bar(rm, x='Bulan', y='trips', color='Pengguna', labels={'trips': 'Perjalanan', 'Bulan': ''},
                     color_discrete_map=ui.USER_COLORS)
        fig.update_traces(hovertemplate='%{fullData.name}: <b>%{y:,.0f}</b> perjalanan<extra></extra>')
        fig.update_layout(barmode='stack')
        ui.chart(fig)

    with ui.card('routes'):
        ctrl = ui.card_top('Rute teratas',
                           ui.explain('Pasangan stasiun asal → tujuan yang paling sering dilalui, beserta perkiraan pendapatannya.',
                                      'Baris teratas adalah rute paling populer. Pilih 10, 20, atau 50 rute di sebelah '
                                      'kanan; tabel bisa diunduh sebagai Excel.',
                                      'Data rute disimpan per bulan, jadi periode dibulatkan ke bulan penuh dan pilihan '
                                      'jenis sepeda serta jenis hari tidak berpengaruh.'))
        with ctrl:
            n = st.segmented_control('Jumlah rute', [10, 20, 50], default=20, key='rv_n',
                                     format_func=lambda v: f'{v} rute', label_visibility='collapsed') or 20
        tr = run(Q.top_routes(f, n))
        _routes(tr, n)

    with ui.card('quarter'):
        ui.card_head('Estimasi pendapatan per kuartal',
                     ui.explain('Perkiraan pendapatan setiap kuartal (tiga bulan) dari pengguna <b>member</b> dan '
                                '<b>casual</b>, beserta totalnya.',
                                'Bandingkan baris untuk melihat kuartal paling ramai; kolom Total = member + casual.',
                                'Angka dihitung dari tarif resmi Citi Bike 2024, <b>bukan</b> uang yang benar-benar '
                                'diterima.'))
        rq = run(Q.revenue_quarter(f))
        if rq.empty:
            ui.empty()
        else:
            pv = rq.pivot_table(index='quarter', columns='user_type', values='revenue', aggfunc='sum').fillna(0)
            pv = pv.rename(columns=ui.USER)
            pv['Total'] = pv.sum(axis=1)
            pv.index = [f'Kuartal {ui.ROMAWI[int(i) - 1]}' for i in pv.index]
            pv.index.name = 'Kuartal'
            st.dataframe(pv.map(ui.money), width='stretch')


def _routes(tr, n):
    if tr.empty:
        ui.empty()
        return
    t = tr.rename(columns={'start_station_name': 'Stasiun asal', 'end_station_name': 'Stasiun tujuan', 'trips': 'Perjalanan',
                           'member_trips': 'Member', 'casual_trips': 'Casual', 'revenue': 'Estimasi pendapatan ($)',
                           'avg_duration_min': 'Rata-rata durasi (menit)'})
    t.insert(0, 'No', range(1, len(t) + 1))
    st.dataframe(t, hide_index=True, width='stretch',
                 column_config={'Estimasi pendapatan ($)': st.column_config.NumberColumn(format='$%.2f'),
                                'Perjalanan': st.column_config.ProgressColumn(
                                    format='%d', min_value=0, max_value=int(t['Perjalanan'].max()))})
    ui.download(t, f'rute_teratas_{n}.xlsx', money_cols=('Estimasi pendapatan ($)',),
                title=f"{n} rute teratas · {st.session_state['periode_label']}")
