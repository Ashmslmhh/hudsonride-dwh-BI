"""Dashboard BI HudsonRide Bike Share (versi 1).

Tata letak memakai komponen bawaan Streamlit: sidebar (bisa ditutup dan diubah lebarnya dengan menyeret tepinya),
navigasi halaman, kartu berbingkai, dan metrik. Warna, font, dan sudut diatur di .streamlit/config.toml.

Jalankan lokal: streamlit run app.py   (koneksi lewat PGHOST, PGUSER=hr_dashboard, PGPASSWORD, PGDATABASE)
Online: Streamlit Community Cloud, entrypoint dashboard/app.py, kredensial Neon di Secrets bagian [postgres].
"""
from datetime import date

import pandas as pd
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run
from hr.pages import executive, quality, revenue, stations, weather

st.set_page_config(page_title='HudsonRide BI', page_icon=':material/pedal_bike:', layout='wide',
                   initial_sidebar_state='expanded')
ui.apply_theme()
st.logo(str(ui.ASSETS / 'logo_full.svg'), icon_image=str(ui.ASSETS / 'logo_icon.svg'), size='large')

# ------------------------------------------------------------------ koneksi
try:
    rng = run(Q.data_range()).iloc[0]
    fresh = run(Q.freshness())
except Exception as e:  # noqa: BLE001
    st.error('Dashboard tidak dapat terhubung ke data mart. Coba muat ulang halaman dalam beberapa detik '
             '(database cloud sedang dinyalakan bila lama tidak dipakai). Di Docker lokal: pastikan container '
             'postgres berjalan dan pipeline ETL sudah dijalankan minimal sekali.', icon=':material/database_off:')
    with st.expander('Detail teknis'):
        st.code(str(e))
    st.stop()

DMIN, DMAX = pd.Timestamp(rng['start']).date(), pd.Timestamp(rng['end']).date()
YEAR = DMIN.year
if not fresh.empty:
    st.session_state['fresh_label'] = pd.Timestamp(fresh.iloc[0]['finished_at']).strftime('%d/%m/%Y %H:%M')

# ------------------------------------------------------------------ pilihan periode
PERIODS = {f'Sepanjang {YEAR}': (DMIN, DMAX)}
for qn in range(4):
    PERIODS[f'Kuartal {"I II III IV".split()[qn]} {YEAR}'] = (date(YEAR, 3 * qn + 1, 1),
                                                           (pd.Timestamp(YEAR, 3 * qn + 3, 1) + pd.offsets.MonthEnd(0)).date())
for m in range(1, 13):
    PERIODS[f'{ui.BULAN[m - 1]} {YEAR}'] = (date(YEAR, m, 1), (pd.Timestamp(YEAR, m, 1) + pd.offsets.MonthEnd(0)).date())
CUSTOM = 'Rentang tanggal khusus'

DEFAULTS = {'f_periode': f'Sepanjang {YEAR}', 'f_range': (DMIN, DMAX), 'f_users': list(Q.USERS),
            'f_bikes': list(Q.BIKES), 'f_days': list(Q.DAYS)}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset_filters():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


# ------------------------------------------------------------------ navigasi (sidebar bawaan Streamlit)
nav = st.navigation({
    'Dashboard': [
        st.Page(executive.render, title='Ringkasan Eksekutif', icon=':material/dashboard:', url_path='ringkasan', default=True),
        st.Page(stations.render, title='Permintaan & Stasiun', icon=':material/location_on:', url_path='stasiun'),
        st.Page(weather.render, title='Cuaca & Kalender', icon=':material/partly_cloudy_day:', url_path='cuaca'),
        st.Page(revenue.render, title='Rute & Pendapatan', icon=':material/payments:', url_path='pendapatan'),
    ],
    'Data': [
        st.Page(quality.render, title='Kualitas Data', icon=':material/fact_check:', url_path='kualitas-data'),
    ],
}, position='sidebar', expanded=True)

# ------------------------------------------------------------------ filter global (sidebar)
with st.sidebar:
    st.subheader('Filter', divider=False)
    periode = st.selectbox('Periode', list(PERIODS) + [CUSTOM], key='f_periode')
    if periode == CUSTOM:
        picked = st.date_input('Rentang tanggal', min_value=DMIN, max_value=DMAX, key='f_range', format='DD/MM/YYYY')
        start, end = (picked if isinstance(picked, (tuple, list)) and len(picked) == 2 else (DMIN, DMAX))
        label = f'{ui.date_label(start)} – {ui.date_label(end)}'
    else:
        start, end = PERIODS[periode]
        label = periode
    users = ui.multi('Tipe pengguna', Q.USERS, ui.USER.get, 'f_users')
    bikes = ui.multi('Jenis sepeda', Q.BIKES, ui.BIKE.get, 'f_bikes')
    days = ui.multi('Jenis hari', Q.DAYS, ui.DAY.get, 'f_days')
    st.button('Reset filter', on_click=reset_filters, icon=':material/restart_alt:', width='stretch')

    st.divider()
    avatar = ui.img_uri('avatar.jpg') if ui.SHOW_AVATAR else None
    if avatar:
        st.markdown(f'<div class="side-profile"><img src="{avatar}" alt=""><div><b>Ashma Salimah</b>'
                    '<small>Analis BI</small></div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="side-note">Data: Citi Bike Jersey City {YEAR}, NOAA, kalender libur AS<br>'
                'Ilustrasi sepeda: <a href="https://www.freepik.com" target="_blank">Freepik</a></div>',
                unsafe_allow_html=True)

st.session_state['flt'] = Q.Filters(start, end, tuple(users or ()), tuple(bikes or ()), tuple(days or ()))
st.session_state['periode_label'] = label

missing = [n for n, v in (('tipe pengguna', users), ('jenis sepeda', bikes), ('jenis hari', days)) if not v]
if missing:
    st.warning(f"Pilih minimal satu {', '.join(missing)} di sidebar untuk menampilkan data.", icon=':material/tune:')
    st.stop()
nav.run()
