"""Halaman Cuaca & Kalender (Operations, Marketing)."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from hr import filters as F
from hr import queries as Q
from hr import ui
from hr.db import run

APPLIES = {'periode', 'user', 'day'}
CONDITIONS = list(ui.WEATHER)
DEFAULT_CONDS = [c for c in CONDITIONS if c != 'Unknown']
HOURS = list(range(24))
PAGE_KEYS = {'w_conds': DEFAULT_CONDS, 'w_h0': 0, 'w_h1': 23}
# pilihan cepat rentang jam (v3, HE v2: filter jam lebih fleksibel); jam tetap bisa diatur bebas lewat Dari/Sampai
HOUR_PRESETS = {'Sepanjang hari': (0, 23), 'Berangkat kerja': (7, 9), 'Siang': (11, 14), 'Pulang kerja': (16, 19),
                'Malam': (20, 23)}


def _apply_preset(wk):
    v = st.session_state.get(wk)
    if v in HOUR_PRESETS:
        st.session_state['w_h0'], st.session_state['w_h1'] = HOUR_PRESETS[v]


def _hour_presets():
    wk = f"_w_{st.session_state.get('_page', '')}_w_hpreset"
    cur = tuple(sorted((int(st.session_state['w_h0']), int(st.session_state['w_h1']))))
    st.session_state[wk] = next((k for k, v in HOUR_PRESETS.items() if v == cur), None)
    st.pills('Rentang jam', list(HOUR_PRESETS), key=wk, on_change=_apply_preset, args=(wk,),
             format_func=lambda k: f'{k} ({HOUR_PRESETS[k][0]:02d}–{HOUR_PRESETS[k][1]:02d})',
             help='Pilih rentang jam yang umum, atau atur sendiri lewat Dari jam dan Sampai jam. '
                  'Data cuaca tercatat per jam, jadi rentang selalu memakai jam penuh.')


def hour_adjusted(hrs, cond, base='Clear/Cloudy'):
    """Perubahan perjalanan per jam pada `cond` dibanding `base` pada jam yang sama (0–23).

    Rata-rata semua jam bias karena jam malam lebih sering cerah dan sepi. Di sini setiap jam dibandingkan dengan
    jam yang sama, lalu dibobot jumlah jam `cond`: sum(n_cond[h] * mean_cond[h]) / sum(n_cond[h] * mean_base[h]) - 1.
    Jam tanpa observasi cerah diabaikan. Mengembalikan persen atau None."""
    if hrs.empty:
        return None
    h = hrs.assign(hour=pd.to_datetime(hrs['obs_datetime']).dt.hour)
    g = h[h['weather_condition'].isin([cond, base])].groupby(['hour', 'weather_condition'])['trips'].agg(['mean', 'count'])
    if g.empty:
        return None
    g = g.unstack()
    if (('mean', cond) not in g.columns) or (('mean', base) not in g.columns):
        return None
    t = pd.DataFrame({'c': g[('mean', cond)], 'b': g[('mean', base)], 'n': g[('count', cond)]}).dropna()
    den = (t['n'] * t['b']).sum()
    return 100 * ((t['n'] * t['c']).sum() / den - 1) if den else None


def _label_levels(dates, values, gap_days=50):
    """Tingkat label (0 atau 1) pada grafik hari libur: titik yang tanggalnya berdekatan dan berada di sisi yang sama
    (sama-sama naik atau turun) diberi tingkat bergantian sehingga labelnya bertumpuk ke atas/bawah, tidak bertabrakan."""
    levels, last = [], {}
    for i, (d, v) in enumerate(zip(dates, values)):
        side = v >= 0
        prev = last.get(side)
        lvl = 0
        if prev is not None and (d - dates.iloc[prev]).days < gap_days:
            lvl = 1 - levels[prev]
        levels.append(lvl)
        last[side] = i
    return levels


def render():
    dmin, dmax = st.session_state['dmin'], st.session_state['dmax']
    F.init(dmin, dmax, PAGE_KEYS)

    def page_filters():
        F.widget(st.pills, 'Kondisi cuaca', 'w_conds', options=CONDITIONS, selection_mode='multi',
                 format_func=ui.WEATHER.get)
        _hour_presets()
        a, b = st.columns(2)
        with a:
            F.widget(st.selectbox, 'Dari jam', 'w_h0', options=HOURS, format_func=lambda h: f'{h:02d}.00')
        with b:
            F.widget(st.selectbox, 'Sampai jam', 'w_h1', options=HOURS, format_func=lambda h: f'{h:02d}.59')
        st.caption('Data cuaca tercatat per jam, jadi rentang memakai jam penuh (contoh: 16.00 sampai 19.59).')

    left, right = st.columns([4, 1], vertical_alignment='top')
    with left:
        ui.header('Cuaca & Kalender', 'Seberapa besar cuaca dan hari libur menurunkan permintaan?')
    with right:
        F.panel(APPLIES, dmin, dmax, page=page_filters, page_keys=PAGE_KEYS)

    conds = [c for c in (st.session_state['w_conds'] or []) if c in CONDITIONS]
    h0, h1 = sorted((int(st.session_state['w_h0']), int(st.session_state['w_h1'])))
    cond_label = 'Semua' if set(conds) >= set(DEFAULT_CONDS) else ', '.join(ui.WEATHER[c] for c in conds) or '–'
    F.chips(APPLIES, extra=[('Cuaca', cond_label), ('Jam', f'{h0:02d}.00–{h1:02d}.59')])
    if F.missing():
        ui.empty(f"Pilih minimal satu {', '.join(F.missing())} lewat tombol Filter.")
        return
    if not conds:
        ui.empty('Pilih minimal satu kondisi cuaca lewat tombol Filter.')
        return
    f = st.session_state['flt']

    ws = run(Q.weather_summary(f, conds, h0, h1))
    dt = run(Q.by_day_type(f)).set_index('day_type')
    if ws.empty:
        ui.empty()
        return
    hrs = run(Q.weather_hours(f, conds, h0, h1))
    per = ws.set_index('weather_condition')['per_hour']
    clear, light = per.get('Clear/Cloudy'), per.get('Light Rain')
    wk, hol = (dt['avg_per_day'].get('Weekday'), dt['avg_per_day'].get('Holiday'))
    adj = hour_adjusted(hrs, 'Light Rain')
    hol_diff = 100 * (hol - wk) / wk if wk and hol is not None and not pd.isna(hol) else None

    ui.kpis([
        dict(label='Per jam saat cerah', value=ui.num(clear, 1), icon='sunny', sub='perjalanan per jam cerah/berawan'),
        dict(label='Per jam saat hujan ringan', value=ui.num(light, 1), icon='rainy', sub='perjalanan per jam hujan ringan'),
        dict(label='Pengaruh hujan ringan', icon='umbrella', value=ui.pct(adj, sign=True), sign=adj,
             sub='dibanding cerah pada jam yang sama' if adj is not None else 'pilih cerah/berawan dan hujan ringan'),
        dict(label='Selisih libur vs hari kerja', icon='event_busy', value=ui.pct(hol_diff, sign=True), sign=hol_diff,
             sub='rata-rata perjalanan per hari'),
    ])

    left, right = st.columns(2, gap='medium')
    with left, ui.card('wbar'):
        ui.card_head('Rata-rata perjalanan per jam menurut cuaca',
                     ui.explain('Rata-rata banyaknya perjalanan dalam satu jam untuk setiap kondisi cuaca.',
                                'Batang lebih tinggi = pada cuaca itu orang lebih banyak bersepeda.',
                                'Angka ini belum memperhitungkan jam (malam hari sering cerah tetapi sepi). Untuk '
                                'perbandingan yang adil lihat kartu <b>Pengaruh hujan ringan</b> di atas.'))
        ws['Cuaca'] = ws['weather_condition'].map(ui.WEATHER)
        fig = px.bar(ws, x='Cuaca', y='per_hour', text='per_hour', color='Cuaca',
                     labels={'per_hour': 'Perjalanan per jam', 'Cuaca': ''},
                     color_discrete_map=ui.WEATHER_COLORS,
                     custom_data=['hours', 'trips'], category_orders={'Cuaca': ui.WEATHER_ORDER})
        fig.update_traces(texttemplate='%{y:,.1f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{x}</b><br>%{y:,.1f} perjalanan/jam<br>%{customdata[0]:,} jam, '
                                        '%{customdata[1]:,} perjalanan<extra></extra>')
        ui.chart(fig, legend=False)
    with right, ui.card('wtemp'):
        ui.card_head('Suhu dan rata-rata perjalanan per jam',
                     ui.explain('Rata-rata banyaknya perjalanan dalam satu jam pada setiap rentang suhu (per 2 °C), '
                                'dipisah menurut cuaca.',
                                'Garis yang naik ke kanan berarti makin hangat, makin banyak orang bersepeda. Bandingkan '
                                'garis cerah dengan garis hujan pada suhu yang sama untuk melihat pengaruh hujan. Klik nama '
                                'cuaca di legenda untuk menyembunyikan garisnya.',
                                'Rentang suhu dengan kurang dari 5 jam pengamatan tidak digambar agar garis tidak menyesatkan.'),
                     hint='Klik legenda untuk memilah')
        t = hrs.dropna(subset=['temperature_c']).copy()
        t['suhu'] = (t['temperature_c'] // 2 * 2 + 1).astype(float)
        g = (t.groupby(['weather_condition', 'suhu'])['trips'].agg(['mean', 'count']).reset_index())
        g = g[g['count'] >= 5]
        g['Cuaca'] = g['weather_condition'].map(ui.WEATHER)
        fig = px.line(g, x='suhu', y='mean', color='Cuaca', markers=True, line_shape='spline',
                      labels={'suhu': 'Suhu (°C)', 'mean': 'Perjalanan per jam'}, custom_data=['count'],
                      category_orders={'Cuaca': ui.WEATHER_ORDER},
                      color_discrete_map=ui.WEATHER_COLORS)
        fig.update_traces(line_width=3, marker=dict(size=7, line=dict(width=1.5, color='#ffffff')),
                          hovertemplate='<b>%{fullData.name}, sekitar %{x:.0f} °C</b><br>%{y:,.1f} perjalanan per jam'
                                        '<br>%{customdata[0]:,} jam pengamatan<extra></extra>')
        fig.update_xaxes(ticksuffix=' °C', title='Suhu', hoverformat='.0f')
        ui.chart(fig)

    left, right = st.columns(2, gap='medium')
    with left, ui.card('wday'):
        ui.card_head('Rata-rata perjalanan per hari menurut jenis hari',
                     ui.explain('Rata-rata banyaknya perjalanan dalam satu hari pada hari kerja, akhir pekan, dan hari libur.',
                                'Batang lebih tinggi = hari itu lebih ramai.',
                                'Pilihan jenis hari, cuaca, dan jam di Filter tidak berpengaruh di sini karena grafik '
                                'ini membandingkan semua jenis hari.'))
        d = dt.reset_index()
        d['Jenis hari'] = d['day_type'].map(ui.DAY)
        d = d.set_index('Jenis hari').reindex(list(ui.DAY.values())).reset_index().dropna(subset=['avg_per_day'])
        fig = px.bar(d, x='Jenis hari', y='avg_per_day', text='avg_per_day',
                     labels={'avg_per_day': 'Perjalanan per hari', 'Jenis hari': ''}, color='Jenis hari',
                     color_discrete_map=ui.DAY_COLORS, custom_data=['days'])
        fig.update_traces(texttemplate='%{y:,.0f}', textposition='outside', cliponaxis=False,
                          hovertemplate='<b>%{x}</b><br>%{y:,.1f} perjalanan/hari<br>%{customdata[0]} hari<extra></extra>')
        ui.chart(fig, legend=False)
    with right, ui.card('wholiday'):
        ui.card_head('Hari libur dibanding hari kerja biasa',
                     ui.explain('Seberapa ramai setiap hari libur nasional Amerika Serikat dibanding rata-rata hari kerja '
                                'biasa, diurutkan menurut tanggal.',
                                'Garis tengah (0%) = sama ramainya dengan hari kerja. Titik <b>merah di bawah</b> = hari libur '
                                'itu lebih sepi (contoh −80% = perjalanan hanya seperlima hari kerja). Titik <b>hijau di '
                                'atas</b> = lebih ramai. Arahkan kursor ke titik untuk nama hari liburnya.'))
        hd = run(Q.holidays(f))
        if hd.empty or not wk:
            ui.empty('Tidak ada hari libur pada periode ini.')
        else:
            hd = hd.assign(tgl=pd.to_datetime(hd['full_date'])).sort_values('tgl')
            hd['beda'] = 100 * (hd['trips'] - wk) / wk
            hd['warna'] = hd['beda'].map(lambda v: ui.UP if v >= 0 else ui.DOWN)
            hd['label'] = hd['beda'].map(lambda v: ui.pct(v, 0, sign=True))
            hd['nama'] = hd.apply(lambda r: f"{r['holiday_name']} · {r['tgl'].day} {ui.BLN[r['tgl'].month - 1]}", axis=1)
            fig = go.Figure()
            for r in hd.itertuples():   # batang tipis dari garis 0% ke titik (lollipop)
                fig.add_scatter(x=[r.tgl, r.tgl], y=[0, r.beda], mode='lines', line=dict(color=r.warna, width=3),
                                hoverinfo='skip', showlegend=False)
            fig.add_scatter(x=hd['tgl'], y=hd['beda'], mode='markers', cliponaxis=False,
                            marker=dict(size=13, color=hd['warna'], line=dict(width=2, color='#ffffff')),
                            customdata=hd[['nama', 'trips']].values, showlegend=False,
                            hovertemplate='<b>%{customdata[0]}</b><br>%{customdata[1]:,.0f} perjalanan'
                                          '<br>%{y:+.0f}% dibanding hari kerja biasa<extra></extra>')
            for r, lvl in zip(hd.itertuples(), _label_levels(hd['tgl'], hd['beda'])):
                up = r.beda >= 0
                fig.add_annotation(x=r.tgl, y=r.beda, text=r.label, showarrow=False, font=dict(size=11, color=ui.INK),
                                   yshift=(1 if up else -1) * (15 + 15 * lvl), bgcolor='rgba(255,255,255,0.85)',
                                   borderpad=1)
            fig.add_hline(y=0, line_color=ui.TEAL_DARK, line_width=1.5,
                          annotation_text=f'= hari kerja ({ui.num(wk)}/hari)',
                          annotation_position='bottom right', annotation_font=dict(size=11, color=ui.TEAL_DARK))
            lo, hi = float(hd['beda'].min()), float(hd['beda'].max())
            fig.update_yaxes(title='Dibanding hari kerja (%)', ticksuffix='%', zeroline=False,
                             range=[min(lo, 0) - 30, max(hi, 0) + 32])
            y0 = int(hd['tgl'].dt.year.min())
            months = pd.date_range(f'{y0}-01-01', periods=12, freq='MS')
            fig.update_xaxes(hoverformat='%d/%m/%Y')
            fig.update_xaxes(title='', tickvals=months, ticktext=ui.BLN, tickangle=0,
                             range=[pd.Timestamp(f'{y0}-01-01') - pd.Timedelta(days=24),
                                    pd.Timestamp(f'{y0}-12-31') + pd.Timedelta(days=24)])
            ui.chart(fig, legend=False)
