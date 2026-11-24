"""Halaman Rute & Pendapatan (Finance, Planning, Marketing)."""
import plotly.express as px
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run


def render():
    f = st.session_state['flt']
    ui.header('Rute & Pendapatan', 'Rute dan segmen mana yang paling bernilai?')
    ui.filter_note({'periode', 'user', 'bike', 'day'})

    k = run(Q.trip_kpi(f)).iloc[0]
    if not k['trips']:
        ui.empty()
        return
    routes = run(Q.route_count(f)).iloc[0]['routes']

    rv = k['revenue']
    ui.kpis([
        dict(label='Estimasi pendapatan', value=ui.money(rv), icon='payments', sub='estimasi dari tarif 2024'),
        dict(label='Pendapatan member', value=ui.money(k['member_revenue']), icon='card_membership',
             help_key='Estimasi pendapatan', sub=(ui.pct(100 * k['member_revenue'] / rv) + ' dari total') if rv else None),
        dict(label='Pendapatan casual', value=ui.money(k['casual_revenue']), icon='person', tone='peach',
             help_key='Estimasi pendapatan', sub=(ui.pct(100 * k['casual_revenue'] / rv) + ' dari total') if rv else None),
        dict(label='Rata-rata per perjalanan', value=ui.money(rv / k['trips'], 2), icon='receipt_long',
             help_key='Estimasi pendapatan'),
        dict(label='Rute aktif', value=ui.num(routes), icon='route', help_key='Rute'),
    ])
    st.caption('Semua angka pendapatan adalah **estimasi** dari tarif Citi Bike 2024 (aturan T7), bukan pendapatan aktual.')

    rm = run(Q.revenue_month(f))
    rm['Bulan'] = rm['year_month'].map(ui.ym_label)
    rm['Pengguna'] = rm['user_type'].map(ui.USER)
    left, right = st.columns(2, gap='medium')
    with left, ui.card('rvline'):
        fig = px.line(rm, x='Bulan', y='revenue', color='Pengguna', markers=True, title='Tren estimasi pendapatan per bulan',
                      labels={'revenue': 'Estimasi pendapatan ($)', 'Bulan': ''}, color_discrete_map=ui.USER_COLORS)
        fig.update_traces(hovertemplate='%{x}<br>$%{y:,.0f}<extra>%{fullData.name}</extra>')
        ui.chart(fig)
    with right, ui.card('rvbar'):
        fig = px.bar(rm, x='Bulan', y='trips', color='Pengguna', title='Perjalanan per bulan: member dan casual',
                     labels={'trips': 'Perjalanan', 'Bulan': ''}, color_discrete_map=ui.USER_COLORS)
        fig.update_traces(hovertemplate='%{x}<br>%{y:,.0f} perjalanan<extra>%{fullData.name}</extra>')
        fig.update_layout(barmode='stack')
        ui.chart(fig)

    rc = ui.card('routes')
    rc.markdown('#### Rute teratas')
    rc.caption('Rute memakai granularitas bulan: periode dibulatkan ke bulan penuh dan filter jenis sepeda serta jenis hari '
               'tidak berlaku. Pendapatan rute mencakup semua tipe pengguna.')
    n = rc.select_slider('Jumlah rute', [10, 20, 50], value=20, key='rv_n')
    tr = run(Q.top_routes(f, n))
    with rc:
        _routes(tr)

    with st.expander('Ringkasan per kuartal'):
        rq = run(Q.revenue_quarter(f))
        if not rq.empty:
            pv = rq.pivot_table(index='quarter', columns='user_type', values='revenue', aggfunc='sum').fillna(0)
            pv = pv.rename(columns=ui.USER)
            pv['Total'] = pv.sum(axis=1)
            pv.index = [f'Kuartal {"I II III IV".split()[int(i) - 1]}' for i in pv.index]
            st.dataframe(pv.map(ui.money), width='stretch')

    ui.definitions(['Estimasi pendapatan', 'Rute'])


def _routes(tr):
    if tr.empty:
        ui.empty()
    else:
        t = tr.rename(columns={'start_station_name': 'Stasiun asal', 'end_station_name': 'Stasiun tujuan', 'trips': 'Perjalanan',
                               'member_trips': 'Member', 'casual_trips': 'Casual', 'revenue': 'Estimasi pendapatan ($)',
                               'avg_duration_min': 'Rata-rata durasi (menit)'})
        t.insert(0, 'No', range(1, len(t) + 1))
        st.dataframe(t, hide_index=True, width='stretch',
                     column_config={'Estimasi pendapatan ($)': st.column_config.NumberColumn(format='$%.2f')})
        ui.download(t, 'rute_teratas.csv')

