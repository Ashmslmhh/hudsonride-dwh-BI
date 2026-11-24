"""Halaman Cuaca & Kalender (Operations, Marketing)."""
import plotly.express as px
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run

CONDITIONS = list(ui.WEATHER)


def render():
    f = st.session_state['flt']
    ui.header('Cuaca & Kalender', 'Seberapa besar cuaca dan hari libur menurunkan permintaan?')

    c1, c2 = st.columns([2, 1])
    conds = c1.multiselect('Kondisi cuaca (filter halaman ini)', CONDITIONS, default=[c for c in CONDITIONS if c != 'Unknown'],
                           format_func=ui.WEATHER.get, key='w_conds')
    h0, h1 = c2.slider('Rentang jam (filter halaman ini)', 0, 23, (0, 23), key='w_hours',
                       help='Contoh jam pulang kerja: 16–19.')
    if not conds:
        ui.empty('Pilih minimal satu kondisi cuaca.')
        return
    ui.filter_note({'periode', 'user', 'day'},
                   extra=[('Cuaca', ', '.join(ui.WEATHER[c] for c in conds)), ('Jam', f'{h0:02d}.00–{h1:02d}.59')])

    ws = run(Q.weather_summary(f, conds, h0, h1))
    dt = run(Q.by_day_type(f)).set_index('day_type')
    if ws.empty:
        ui.empty()
        return
    per = ws.set_index('weather_condition')['per_hour']
    clear, light = per.get('Clear/Cloudy'), per.get('Light Rain')
    wk, hol = (dt['avg_per_day'].get('Weekday'), dt['avg_per_day'].get('Holiday'))

    ui.kpis([
        dict(label='Per jam saat cerah', value=ui.num(clear, 1), icon='sunny', help_key='Perjalanan per jam',
             sub='perjalanan per jam'),
        dict(label='Per jam saat hujan ringan', value=ui.num(light, 1), icon='rainy', help_key='Perjalanan per jam',
             sub='perjalanan per jam'),
        dict(label='Perubahan saat hujan ringan', icon='trending_down', tone='peach', help_key='Perjalanan per jam',
             value=ui.pct(100 * (light - clear) / clear, sign=True) if clear and light is not None else '–',
             sub='dibanding cerah/berawan'),
        dict(label='Selisih libur vs hari kerja', icon='event_busy', tone='peach',
             value=ui.pct(100 * (hol - wk) / wk, sign=True) if wk and hol is not None else '–',
             sub='rata-rata perjalanan per hari'),
    ])

    left, right = st.columns(2, gap='medium')
    with left, ui.card('wbar'):
        ws['Cuaca'] = ws['weather_condition'].map(ui.WEATHER)
        fig = px.bar(ws, x='Cuaca', y='per_hour', text='per_hour', title='Rata-rata perjalanan per jam menurut cuaca',
                     labels={'per_hour': 'Perjalanan per jam', 'Cuaca': ''}, color_discrete_sequence=[ui.VOLUME],
                     custom_data=['hours', 'trips'], category_orders={'Cuaca': ui.WEATHER_ORDER})
        fig.update_traces(texttemplate='%{y:,.1f}',
                          hovertemplate='%{x}<br>%{y:,.1f} perjalanan/jam<br>%{customdata[0]:,} jam, %{customdata[1]:,} perjalanan<extra></extra>')
        ui.chart(fig, legend=False)
    with right, ui.card('wscatter'):
        hrs = run(Q.weather_hours(f, conds, h0, h1))
        hrs['Cuaca'] = hrs['weather_condition'].map(ui.WEATHER)
        fig = px.scatter(hrs, x='temperature_c', y='trips', color='Cuaca', opacity=0.45,
                         labels={'temperature_c': 'Suhu (°C)', 'trips': 'Perjalanan per jam'},
                         title='Suhu dan jumlah perjalanan per jam', category_orders={'Cuaca': ui.WEATHER_ORDER},
                         color_discrete_sequence=[ui.TEAL_DARK, ui.ORANGE, ui.TEAL_LIGHT, '#8a6e5f', '#b8c9c7', '#d6dfde'])
        fig.update_traces(marker=dict(size=5), hovertemplate='%{x:.1f} °C<br>%{y} perjalanan<extra></extra>')
        ui.chart(fig)

    left, right = st.columns(2, gap='medium')
    with left, ui.card('wday'):
        d = dt.reset_index()
        d['Jenis hari'] = d['day_type'].map(ui.DAY)
        d = d.set_index('Jenis hari').reindex(list(ui.DAY.values())).reset_index().dropna(subset=['avg_per_day'])
        fig = px.bar(d, x='Jenis hari', y='avg_per_day', text='avg_per_day', title='Rata-rata perjalanan per hari menurut jenis hari',
                     labels={'avg_per_day': 'Perjalanan per hari', 'Jenis hari': ''}, color='Jenis hari',
                     color_discrete_map=ui.DAY_COLORS, custom_data=['days'])
        fig.update_traces(texttemplate='%{y:,.0f}', hovertemplate='%{x}<br>%{y:,.1f} perjalanan/hari<br>%{customdata[0]} hari<extra></extra>')
        ui.chart(fig, legend=False)
    with right, ui.card('wholiday'):
        hd = run(Q.holidays(f))
        if hd.empty:
            ui.empty('Tidak ada hari libur pada periode ini.')
        else:
            hd['Hari libur'] = hd.apply(lambda r: f"{r['holiday_name']} ({ui.date_label(r['full_date'])})", axis=1)
            fig = px.bar(hd, x='trips', y='Hari libur', orientation='h', text='trips',
                         title='Perjalanan pada setiap hari libur', labels={'trips': 'Perjalanan', 'Hari libur': ''},
                         color_discrete_sequence=[ui.CASUAL])
            fig.update_traces(texttemplate='%{x:,.0f}', hovertemplate='%{y}<br>%{x:,.0f} perjalanan<extra></extra>')
            fig.update_yaxes(categoryorder='total descending')
            if wk:
                fig.add_vline(x=wk, line_dash='dash', line_color=ui.TEAL_DARK,
                              annotation_text=f'Rata-rata hari kerja: {ui.num(wk)}', annotation_position='top right')
            ui.chart(fig, height=max(300, 34 * len(hd) + 120), legend=False)
    st.caption('Dua grafik bawah membandingkan jenis hari: memakai filter periode, tipe pengguna, dan jenis sepeda, '
               'tetapi tidak memakai filter jenis hari, kondisi cuaca, dan jam.')

    ui.definitions(['Perjalanan per jam', 'Selisih libur vs hari kerja'])
