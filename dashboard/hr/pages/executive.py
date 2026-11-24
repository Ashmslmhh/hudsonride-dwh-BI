"""Halaman Ringkasan Eksekutif (CEO, COO)."""
import html

import plotly.express as px
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run


def render():
    f = st.session_state['flt']
    ui.header('Ringkasan Eksekutif', 'Apakah permintaan dan estimasi pendapatan sesuai rencana?')
    ui.filter_note({'periode', 'user', 'bike', 'day'})

    k = run(Q.trip_kpi(f)).iloc[0]
    if not k['trips']:
        ui.empty()
        return
    bal = run(Q.station_balance(f)).iloc[0]

    member_share = 100 * k['member_trips'] / k['trips']
    avg_day = k['trips'] / k['days'] if k['days'] else None
    tip = {key: html.escape(ui.KPI_DEF[key], quote=True) for key in
           ('Total perjalanan', 'Rata-rata per hari', 'Estimasi pendapatan', 'Porsi member', 'Stasiun defisit')}
    hero, side = st.columns([2, 1], gap='medium')
    hero.markdown(f"""
<div class="hero"><div class="hero-text">
  <div class="hero-label" title="{tip['Total perjalanan']}">Total perjalanan · {html.escape(st.session_state['periode_label'])} ⓘ</div>
  <div class="hero-value">{ui.num(k['trips'])}</div>
  <div class="hero-stats">
    <div class="hs" title="{tip['Rata-rata per hari']}"><span class="ms">calendar_month</span>
      <div><small>Rata-rata per hari ⓘ</small><b>{ui.num(avg_day)}</b></div></div>
    <div class="hs" title="{tip['Estimasi pendapatan']}"><span class="ms">payments</span>
      <div><small>Estimasi pendapatan ⓘ</small><b>{ui.money(k['revenue'])}</b></div></div>
  </div></div>
  <img src="{ui.svg_uri('bike.svg')}" alt="">
</div>""", unsafe_allow_html=True)
    side.markdown(f"""
<div class="peach">
  <div class="peach-label" title="{tip['Porsi member']}">Porsi member ⓘ</div>
  <div class="peach-row"><div class="peach-value">{ui.num(member_share, 1)}<span>%</span></div>{ui.gauge(member_share, ui.TEAL_DARK)}</div>
  <p>{ui.num(k['member_trips'])} perjalanan member dan {ui.num(k['casual_trips'])} perjalanan casual.</p>
  <div class="pill" title="{tip['Stasiun defisit']}"><span class="ms">warning</span>
    <div><b>{ui.num(bal['deficit'])} dari {ui.num(bal['active'])} stasiun</b> defisit (net flow &lt; 0) pada periode ini ⓘ</div></div>
</div>""", unsafe_allow_html=True)
    st.write('')

    with ui.card('trend'):
        _trend(f)

    left, right = st.columns(2, gap='medium')
    with left, ui.card('daytype'):
        dt = run(Q.by_day_type(f))
        dt['Jenis hari'] = dt['day_type'].map(ui.DAY)
        dt = dt.set_index('Jenis hari').reindex(list(ui.DAY.values())).reset_index().dropna(subset=['avg_per_day'])
        fig = px.bar(dt, x='Jenis hari', y='avg_per_day', text='avg_per_day', title='Rata-rata perjalanan per hari',
                     labels={'avg_per_day': 'Perjalanan per hari', 'Jenis hari': ''}, color='Jenis hari',
                     color_discrete_map=ui.DAY_COLORS, custom_data=['days'])
        fig.update_traces(texttemplate='%{y:,.0f}', hovertemplate='%{x}<br>%{y:,.1f} perjalanan/hari<br>%{customdata[0]} hari<extra></extra>')
        ui.chart(fig, legend=False)
        st.caption('Membandingkan semua jenis hari, sehingga filter jenis hari tidak dipakai pada grafik ini.')
    with right, ui.card('weather'):
        w = run(Q.weather_summary(f))
        w['Cuaca'] = w['weather_condition'].map(ui.WEATHER)
        w = w[w['weather_condition'] != 'Unknown']
        fig = px.bar(w, x='per_hour', y='Cuaca', orientation='h', text='per_hour', title='Perjalanan per jam menurut cuaca',
                     labels={'per_hour': 'Perjalanan per jam'}, color_discrete_sequence=[ui.TEAL], custom_data=['hours'])
        fig.update_traces(texttemplate='%{x:,.1f}', hovertemplate='%{y}<br>%{x:,.1f} perjalanan/jam<br>%{customdata[0]:,} jam observasi<extra></extra>')
        fig.update_yaxes(categoryorder='total ascending', title='')
        ui.chart(fig, legend=False)
        st.caption('Rata-rata jumlah perjalanan pada setiap jam dengan kondisi cuaca tersebut.')

    with ui.card('top'):
        top = run(Q.top_stations(f, 10))
        fig = px.bar(top, x='departures', y='station_name', orientation='h', text='departures',
                     title='10 stasiun dengan keberangkatan tertinggi',
                     labels={'departures': 'Keberangkatan', 'station_name': ''}, color_discrete_sequence=[ui.TEAL],
                     custom_data=['city'])
        fig.update_traces(texttemplate='%{x:,.0f}', hovertemplate='%{y} (%{customdata[0]})<br>%{x:,.0f} keberangkatan<extra></extra>')
        fig.update_yaxes(categoryorder='total ascending')
        ui.chart(fig, height=380, legend=False)

    ui.definitions(['Total perjalanan', 'Rata-rata per hari', 'Estimasi pendapatan', 'Porsi member', 'Stasiun defisit',
                    'Perjalanan per jam'])


def _trend(f):
    """Tren dengan drill-down bulan -> hari -> jam."""
    level = st.radio('Tingkat detail', ['Bulan', 'Hari', 'Jam'], horizontal=True, key='exec_level',
                     help='Pilih Hari untuk melihat satu bulan per hari, lalu Jam untuk melihat satu tanggal per jam.')
    months = run(Q.trend_month(f))
    if level == 'Bulan':
        df = months.assign(Bulan=months['year_month'].map(ui.ym_label))
        fig = px.area(df, x='Bulan', y='trips', markers=True, labels={'trips': 'Perjalanan', 'Bulan': ''},
                      title='Tren perjalanan per bulan', color_discrete_sequence=[ui.TEAL])
        fig.update_traces(hovertemplate='%{x}<br>%{y:,.0f} perjalanan<extra></extra>', line_width=3,
                          fillcolor='rgba(63,143,148,0.15)')
        ui.chart(fig, legend=False)
    elif level == 'Hari':
        ui.keep('exec_month', months['year_month'], months['year_month'].iloc[-1])
        ym = st.selectbox('Bulan', months['year_month'], format_func=lambda v: ui.ym_label(v, False), key='exec_month')
        df = run(Q.trend_day(f, ym))
        df['Jenis hari'] = df['day_type'].map(ui.DAY)
        fig = px.bar(df, x='full_date', y='trips', color='Jenis hari', labels={'trips': 'Perjalanan', 'full_date': ''},
                     title=f'Perjalanan per hari, {ui.ym_label(ym, False)}', color_discrete_map=ui.DAY_COLORS)
        fig.update_traces(hovertemplate='%{x|%d %b %Y}<br>%{y:,.0f} perjalanan<extra></extra>')
        ui.chart(fig)
    else:
        ui.keep_date('exec_day', f.start, f.end, f.end)
        day = st.date_input('Tanggal', min_value=f.start, max_value=f.end, key='exec_day', format='DD/MM/YYYY')
        df = run(Q.trend_hour(f, day))
        fig = px.bar(df, x='hour', y='trips', labels={'trips': 'Perjalanan', 'hour': 'Jam'},
                     title=f'Perjalanan per jam, {ui.date_label(day)}', color_discrete_sequence=[ui.TEAL])
        fig.update_xaxes(dtick=1)
        fig.update_traces(hovertemplate='Pukul %{x}.00<br>%{y:,.0f} perjalanan<extra></extra>')
        ui.chart(fig, legend=False)
