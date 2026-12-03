"""Halaman Ringkasan Eksekutif (CEO, COO)."""
import pandas as pd
import plotly.express as px
import streamlit as st

from hr import filters as F
from hr import queries as Q
from hr import ui
from hr.db import run

APPLIES = {'periode', 'user', 'bike', 'day'}
LEVELS = ['Bulan', 'Hari', 'Jam']


def render():
    dmin, dmax = st.session_state['dmin'], st.session_state['dmax']
    st.session_state.setdefault('exec_level', 'Bulan')
    left, right = st.columns([4, 1], vertical_alignment='top')
    with left:
        ui.header('Ringkasan Eksekutif', 'Dashboard penggunaan sepeda sewa HudsonRide (Jersey City dan sekitarnya). '
                                         'Apakah permintaan dan estimasi pendapatan sesuai rencana?')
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
    bal = run(Q.station_balance(f)).iloc[0]
    worst = run(Q.station_flow(f)).sort_values('net_flow').head(3)

    member_share = 100 * k['member_trips'] / k['trips']
    avg_day = k['trips'] / k['days'] if k['days'] else None
    info = {key: ui.esc(ui.kpi_info(key)) for key in
            ('Total perjalanan', 'Rata-rata per hari', 'Estimasi pendapatan', 'Porsi member')}
    hero_html = (
        f'<div class="hero"><div class="hero-clip"><img src="{ui.svg_uri("bike.svg")}" alt=""></div>'
        f'<div class="hero-text">'
        f'<div class="hero-head"><div class="hero-label">Total perjalanan {ui.tip(info["Total perjalanan"], "left")}</div>'
        f'<div class="hero-period">{ui.esc(st.session_state["periode_label"])}</div></div>'
        f'<div class="hero-value">{ui.num(k["trips"])}</div><div class="hero-stats">'
        f'<div class="hs"><span class="ms">calendar_month</span><div><small>Rata-rata per hari '
        f'{ui.tip(info["Rata-rata per hari"], "left")}</small><b>{ui.num(avg_day)}</b></div></div>'
        f'<div class="hs"><span class="ms">payments</span><div><small>Estimasi pendapatan '
        f'{ui.tip(info["Estimasi pendapatan"], "left")}</small><b>{ui.money(k["revenue"])}</b></div></div>'
        f'</div></div></div>')

    top3 = ''.join(f'<li>{ui.esc(r.station_name)} ({ui.esc(r.city)}): <b>{ui.num(r.net_flow)}</b></li>'
                   for r in worst.itertuples() if r.net_flow < 0)
    bubble = (f'<span class="bubble"><b>Stasiun defisit</b>: keberangkatan lebih banyak daripada kedatangan, '
              f'sehingga sepeda perlu diantar ke sana. Dihitung dari semua pengguna (member dan casual).'
              + (f'<br>Defisit terbesar pada periode ini:<ol>{top3}</ol>' if top3 else '<br>')
              + 'Detail per stasiun ada di menu <b>Permintaan &amp; Stasiun</b>.</span>')
    peach_html = (
        f'<div class="peach"><div class="peach-label">Porsi member {ui.tip(info["Porsi member"])}</div>'
        f'<div class="peach-row"><div class="peach-value">{ui.num(member_share, 1)}<span>%</span></div>'
        f'{ui.gauge(member_share, ui.TEAL_DARK)}</div>'
        f'<div class="peach-split">'
        f'<div><i style="background:{ui.MEMBER}"></i><b>{ui.num(k["member_trips"])}</b> perjalanan member</div>'
        f'<div><i style="background:{ui.CASUAL}"></i><b>{ui.num(k["casual_trips"])}</b> perjalanan casual</div></div>'
        f'<div class="pill" tabindex="0"><span class="ms">warning</span>'
        f'<div><b>{ui.num(bal["deficit"])} dari {ui.num(bal["active"])} stasiun</b> defisit pada periode ini</div>'
        f'<span class="ms go">expand_less</span>{bubble}</div></div>')
    st.markdown(f'<div class="hero-row">{hero_html}{peach_html}</div>', unsafe_allow_html=True)

    with ui.card('trend'):
        _trend(f)

    left, right = st.columns(2, gap='medium')
    with left, ui.card('daytype'):
        ui.card_head('Rata-rata perjalanan per hari menurut jenis hari',
                     ui.explain('Rata-rata banyaknya perjalanan dalam satu hari, dipisah menurut hari kerja, akhir pekan, dan '
                                'hari libur.',
                                'Batang lebih tinggi = hari itu sepeda lebih ramai dipakai.',
                                'Grafik ini sengaja membandingkan semua jenis hari, jadi pilihan <b>jenis hari</b> di '
                                'Filter tidak berpengaruh di sini.'))
        dt = run(Q.by_day_type(f))
        dt['Jenis hari'] = dt['day_type'].map(ui.DAY)
        dt = dt.set_index('Jenis hari').reindex(list(ui.DAY.values())).reset_index().dropna(subset=['avg_per_day'])
        fig = px.bar(dt, x='Jenis hari', y='avg_per_day', text='avg_per_day',
                     labels={'avg_per_day': 'Perjalanan per hari', 'Jenis hari': ''}, color='Jenis hari',
                     color_discrete_map=ui.DAY_COLORS, custom_data=['days'])
        fig.update_traces(texttemplate='%{y:,.0f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{x}</b><br>%{y:,.1f} perjalanan/hari<br>%{customdata[0]} hari<extra></extra>')
        ui.chart(fig, legend=False)
    with right, ui.card('weather'):
        ui.card_head('Perjalanan per jam menurut cuaca',
                     ui.explain('Rata-rata banyaknya perjalanan dalam satu jam, dikelompokkan menurut cuaca saat itu '
                                '(cerah, hujan, salju, kabut).',
                                'Batang lebih panjang = pada cuaca itu orang lebih banyak bersepeda.',
                                'Malam hari lebih sering cerah tetapi sepi, jadi angka ini belum adil untuk '
                                'membandingkan cuaca. Perbandingan yang adil ada di menu <b>Cuaca &amp; Kalender</b>.'))
        w = run(Q.weather_summary(f))
        w['Cuaca'] = w['weather_condition'].map(ui.WEATHER)
        w = w[w['weather_condition'] != 'Unknown']
        fig = px.bar(w, x='per_hour', y='Cuaca', orientation='h', text='per_hour',
                     labels={'per_hour': 'Perjalanan per jam', 'Cuaca': ''}, color_discrete_sequence=[ui.TEAL],
                     custom_data=['hours'])
        fig.update_traces(texttemplate='%{x:,.1f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{y}</b><br>%{x:,.1f} perjalanan/jam<br>%{customdata[0]:,} jam observasi<extra></extra>')
        fig.update_yaxes(categoryorder='total ascending')
        ui.chart(fig, legend=False)

    with ui.card('top'):
        ui.card_head('10 stasiun dengan keberangkatan tertinggi',
                     ui.explain('Sepuluh stasiun tempat sepeda paling sering diambil (keberangkatan) pada periode terpilih.',
                                'Stasiun teratas adalah yang paling sibuk dan paling perlu dijaga stok sepedanya.'))
        top = run(Q.top_stations(f, 10))
        fig = px.bar(top, x='departures', y='station_name', orientation='h', text='departures',
                     labels={'departures': 'Keberangkatan', 'station_name': ''}, color='departures',
                     color_continuous_scale=ui.SEQUENTIAL[1:], custom_data=['city'])
        fig.update_traces(texttemplate='%{x:,.0f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{y}</b> (%{customdata[0]})<br>%{x:,.0f} keberangkatan<extra></extra>')
        fig.update_yaxes(categoryorder='total ascending')
        fig.update_layout(coloraxis_showscale=False)
        ui.chart(fig, height=380, legend=False)


# ------------------------------------------------------------------ tren dengan drill-down (klik grafik)
def _to_day():
    p = ui.picked('exec_click_month')
    if p and p.get('customdata'):
        st.session_state['exec_month'] = p['customdata'][0]
        st.session_state['exec_level'] = 'Hari'


def _to_hour():
    p = ui.picked('exec_click_day')
    if p and p.get('customdata'):
        st.session_state['exec_day'] = pd.Timestamp(p['customdata'][0]).date()
        st.session_state['exec_level'] = 'Jam'


def _trend(f):
    """Tren bulan -> hari -> jam. Klik titik bulan untuk masuk ke harian, klik batang hari untuk masuk ke per jam."""
    level = st.session_state.get('exec_level') or 'Bulan'
    months = run(Q.trend_month(f))
    if level == 'Bulan':
        df = months.copy()
        df['Bulan'], year = ui.month_labels(df['year_month'])
        ctrl = ui.card_top(f'Tren perjalanan per bulan, {year}',
                           ui.explain('Banyaknya perjalanan sepeda setiap bulan.',
                                      'Garis naik = bulan itu lebih ramai. <b>Klik salah satu titik bulan</b> untuk '
                                      'melihat rincian per hari pada bulan itu.'), hint='Klik titik untuk detail harian')
        with ctrl:
            _level_control()
        fig = px.area(df, x='Bulan', y='trips', markers=True, labels={'trips': 'Perjalanan', 'Bulan': ''},
                      color_discrete_sequence=[ui.TEAL], custom_data=['year_month', 'days'], line_shape='spline')
        fig.update_traces(hovertemplate='<b>%{x}</b><br>%{y:,.0f} perjalanan<br>%{customdata[1]} hari<extra></extra>',
                          line_width=3, marker=dict(size=10, line=dict(width=2, color='#ffffff')),
                          fillcolor='rgba(63,143,148,0.15)')
        # sedikit ruang di kiri/kanan agar label bulan pertama tidak menabrak angka 0 sumbu Y
        fig.update_xaxes(range=[-0.35, len(df) - 0.65])
        ui.chart(fig, legend=False, key='exec_click_month', on_select=_to_day)
    elif level == 'Hari':
        ui.keep('exec_month', months['year_month'], months['year_month'].iloc[-1])
        ym = st.session_state['exec_month']
        ctrl = ui.card_top(f'Perjalanan per hari, {ui.ym_label(ym, False)}',
                           ui.explain('Banyaknya perjalanan setiap hari pada bulan terpilih. Warna batang menunjukkan hari kerja, '
                                      'akhir pekan, atau hari libur.',
                                      '<b>Klik satu batang</b> untuk melihat rincian per jam pada tanggal itu. Pilih '
                                      '<b>Bulan</b> untuk kembali.'), hint='Klik batang untuk detail per jam')
        with ctrl:
            st.selectbox('Bulan', months['year_month'], format_func=lambda v: ui.ym_label(v, False),
                         key='exec_month', label_visibility='collapsed', width=160)
            _level_control()
        df = run(Q.trend_day(f, ym))
        df['Jenis hari'] = df['day_type'].map(ui.DAY)
        df['tgl'] = df['full_date'].astype(str)
        fig = px.bar(df, x='full_date', y='trips', color='Jenis hari', labels={'trips': 'Perjalanan', 'full_date': ''},
                     color_discrete_map=ui.DAY_COLORS, custom_data=['tgl'])
        fig.update_traces(hovertemplate='<b>%{x|%d %b}</b><br>%{y:,.0f} perjalanan<extra>%{fullData.name}</extra>')
        fig.update_xaxes(tickformat='%d', dtick=86400000 * 2)
        ui.chart(fig, key='exec_click_day', on_select=_to_hour)
    else:
        ui.keep_date('exec_day', f.start, f.end, f.end)
        day = st.session_state['exec_day']
        ctrl = ui.card_top(f'Perjalanan per jam, {ui.date_label(day)}',
                           ui.explain('Banyaknya sepeda yang diambil pada setiap jam di tanggal terpilih.',
                                      'Batang tinggi = jam sibuk. Ganti tanggal di sebelah kanan, atau pilih <b>Bulan</b> '
                                      'untuk kembali ke tren bulanan.'))
        with ctrl:
            st.date_input('Tanggal', min_value=f.start, max_value=f.end, key='exec_day', format='DD/MM/YYYY',
                          label_visibility='collapsed', width=150)
            _level_control()
        df = run(Q.trend_hour(f, day))
        fig = px.bar(df, x='hour', y='trips', labels={'trips': 'Perjalanan', 'hour': 'Jam'},
                     color_discrete_sequence=[ui.TEAL])
        fig.update_xaxes(dtick=1)
        fig.update_traces(hovertemplate='<b>Pukul %{x}.00</b><br>%{y:,.0f} perjalanan<extra></extra>')
        ui.chart(fig, legend=False)


def _level_control():
    F.widget(st.segmented_control, 'Tingkat detail', 'exec_level', options=LEVELS, label_visibility='collapsed')
