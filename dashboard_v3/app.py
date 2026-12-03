"""Dashboard BI HudsonRide Bike Share, versi 2 (hasil perbaikan Heuristic Evaluation + SUS v1).

v1 (folder dashboard/) dibekukan sebagai pembanding. Perubahan v2 dicatat di CHANGELOG_v2.md.

Jalankan lokal: docker compose up -d dashboard-v2  ->  http://localhost:8502
Online: Streamlit Community Cloud, entrypoint dashboard_v2/app.py, kredensial Neon di Secrets bagian [postgres].
"""
import pandas as pd
import streamlit as st

from hr import filters as F
from hr import queries as Q
from hr import ui
from hr.db import run
from hr.pages import executive, quality, revenue, stations, weather

GITHUB = 'https://github.com/Ashmslmhh'
EMAIL = 'ashmasalimah@gmail.com'
# tautan tulis email lewat Gmail di tab baru (mailto: sering tidak membuka apa pun bila laptop tidak punya aplikasi email)
EMAIL_LINK = ('https://mail.google.com/mail/?view=cm&fs=1&to=' + EMAIL
              + '&su=Pertanyaan%20Dashboard%20HudsonRide')

st.set_page_config(page_title='HudsonRide BI', page_icon=':material/pedal_bike:', layout='wide',
                   initial_sidebar_state='expanded')
ui.apply_theme()
st.logo(str(ui.ASSETS / 'logo_full.svg'), icon_image=str(ui.ASSETS / 'logo_icon.svg'), size='large')


def connection_error(e):
    st.error('Dashboard belum dapat terhubung ke data. Biasanya database cloud sedang dinyalakan setelah lama '
             'tidak dipakai: tunggu beberapa detik lalu tekan **Coba lagi**.', icon=':material/database_off:')
    st.button('Coba lagi', icon=':material/refresh:', on_click=st.cache_data.clear)
    with st.expander('Detail teknis'):
        st.code(str(e)[:1500])
    st.stop()


# ------------------------------------------------------------------ koneksi dan rentang data
try:
    rng = run(Q.data_range()).iloc[0]
    fresh = run(Q.freshness())
except Exception as e:  # noqa: BLE001
    connection_error(e)

DMIN, DMAX = pd.Timestamp(rng['start']).date(), pd.Timestamp(rng['end']).date()
st.session_state['dmin'], st.session_state['dmax'] = DMIN, DMAX
if not fresh.empty:
    st.session_state['fresh_label'] = pd.Timestamp(fresh.iloc[0]['finished_at']).strftime('%d/%m/%Y %H:%M')

F.init(DMIN, DMAX)
start, end, label = F.period(DMIN, DMAX)
st.session_state['flt'] = Q.Filters(start, end, tuple(st.session_state['f_users'] or ()),
                                    tuple(st.session_state['f_bikes'] or ()), tuple(st.session_state['f_days'] or ()))
st.session_state['periode_label'] = label

# ------------------------------------------------------------------ navigasi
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

# ------------------------------------------------------------------ sidebar: profil + bantuan & kontak
avatar = ui.img_uri('avatar.jpg')
img = f'<img src="{avatar}" alt="">' if avatar else ''
with st.sidebar:
    st.markdown(f"""
<div class="prof" tabindex="0" aria-label="Bantuan dan kontak">
  <div class="prof-pop" role="dialog" aria-label="Bantuan dan kontak">
    <div class="pp-head">{img}<div><b>semingg</b><span>Pembuat dashboard HudsonRide</span></div></div>
    <p><b>Tentang dashboard:</b> memantau penggunaan sepeda sewa HudsonRide (data Citi Bike Jersey City 2024):
      permintaan per stasiun, pengaruh cuaca dan hari libur, rute, dan estimasi pendapatan.</p>
    <p>Ada pertanyaan, kendala, atau saran? Hubungi aku lewat:</p>
    <a class="pp-link" href="{GITHUB}" target="_blank" rel="noopener"><span class="ms">code</span>github.com/Ashmslmhh</a>
    <a class="pp-link" href="{EMAIL_LINK}" target="_blank" rel="noopener" title="Tulis email lewat Gmail"><span class="ms">mail</span>{EMAIL}</a>
    <div class="pp-tips"><b>Cara pakai singkat</b><ul>
      <li>Tombol <b>Filter</b> ada di kanan atas setiap halaman.</li>
      <li>Klik kartu angka untuk membaca rumus dan sumbernya.</li>
      <li>Arahkan kursor ke ikon <b>?</b> untuk penjelasan singkat.</li>
      <li>Klik titik atau batang pada grafik tren untuk melihat detailnya.</li></ul></div>
    <div class="pp-credit">Ilustrasi sepeda: <a href="https://www.freepik.com" target="_blank" rel="noopener">Freepik</a></div>
  </div>
  <div class="prof-card">{img}<div><b>semingg</b><small><span class="ms">help</span>Bantuan &amp; kontak</small></div>
    <span class="ms">expand_less</span></div>
</div>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ halaman (galat ditangani dengan ramah)
st.session_state['_page'] = getattr(nav, 'url_path', None) or getattr(nav, 'title', '') or 'home'
try:
    nav.run()
except Exception as e:  # noqa: BLE001  (st.stop dan st.rerun bukan turunan Exception, jadi tetap berjalan normal)
    st.error('Bagian ini gagal dimuat. Coba muat ulang halaman; bila masih terjadi, hubungi kontak di menu '
             '**Bantuan & kontak** pada sidebar.', icon=':material/sentiment_dissatisfied:')
    st.button('Muat ulang', icon=':material/refresh:', on_click=st.cache_data.clear)
    with st.expander('Detail teknis'):
        st.code(f'{type(e).__name__}: {e}'[:1500])
