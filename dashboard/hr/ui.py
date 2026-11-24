"""Tema visual, label Bahasa Indonesia, format angka, dan komponen tampilan yang dipakai semua halaman.

Gaya: panel putih bersudut bulat di atas latar teal muda, sidebar teal tua, aksen peach.
"""
import base64
import html
import math
from pathlib import Path

import pandas as pd
import streamlit as st

ASSETS = Path(__file__).resolve().parent.parent / 'assets'
SHOW_AVATAR = True   # foto profil dekoratif di sidebar; ubah ke False untuk menyembunyikan

# ------------------------------------------------------------------ palet (konsisten di semua halaman)
TEAL_DARK = '#2f6f73'
TEAL = '#3f8f94'         # volume perjalanan
TEAL_LIGHT = '#84b0a9'
PEACH = '#f4c7b0'
ORANGE = '#d4672c'       # casual dan defisit (kontras ≥ 3:1 terhadap putih)
INK, MUTED, GRID = '#1f2d2e', '#64777a', '#e4ecea'

VOLUME = TEAL
MEMBER, CASUAL = TEAL_DARK, ORANGE
NEG, MID, POS = ORANGE, '#f3efe9', TEAL_DARK          # net flow: defisit oranye, surplus teal
DIVERGING = [[0, NEG], [0.5, MID], [1, POS]]
SEQUENTIAL = ['#f2f7f6', '#c4dcd8', '#84b0a9', '#3f8f94', '#1e4a4d']
USER_COLORS = {'Member': MEMBER, 'Casual': CASUAL}
DAY_COLORS = {'Hari kerja': TEAL, 'Akhir pekan': TEAL_LIGHT, 'Hari libur': ORANGE}
WEATHER_COLORS = [TEAL_DARK, TEAL, TEAL_LIGHT, '#b8c9c7', '#d6dfde', '#e8eeed']

# ------------------------------------------------------------------ label
USER = {'member': 'Member', 'casual': 'Casual'}
BIKE = {'Classic': 'Klasik', 'Electric': 'Listrik'}
DAY = {'Weekday': 'Hari kerja', 'Weekend': 'Akhir pekan', 'Holiday': 'Hari libur'}
WEATHER = {'Clear/Cloudy': 'Cerah/berawan', 'Light Rain': 'Hujan ringan', 'Heavy Rain': 'Hujan lebat',
           'Snow': 'Salju', 'Fog/Mist': 'Kabut', 'Unknown': 'Tidak diketahui'}
WEATHER_ORDER = list(WEATHER.values())
HARI = {'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu', 'Thursday': 'Kamis',
        'Friday': 'Jumat', 'Saturday': 'Sabtu', 'Sunday': 'Minggu'}
BULAN = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September',
         'Oktober', 'November', 'Desember']
BLN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']


def ym_label(ym, short=True):
    y, m = str(ym).split('-')
    return f'{(BLN if short else BULAN)[int(m) - 1]} {y}'


def date_label(d):
    d = pd.Timestamp(d)
    return f'{d.day} {BULAN[d.month - 1]} {d.year}'


# ------------------------------------------------------------------ format angka Indonesia
def num(v, dec=0):
    if v is None or pd.isna(v):
        return '–'
    s = f'{float(v):,.{dec}f}'
    return s.replace(',', '#').replace('.', ',').replace('#', '.')


def money(v, dec=0):
    return '–' if v is None or pd.isna(v) else f'${num(v, dec)}'


def pct(v, dec=1, sign=False):
    if v is None or pd.isna(v):
        return '–'
    s = num(v, dec)
    return (('+' if v > 0 else '') + s if sign else s) + '%'


# ------------------------------------------------------------------ CSS tema
CSS = """
<style>
/* Hanya mengatur elemen HTML buatan sendiri (kelas di bawah). Tata letak, sidebar, kartu, dan widget
   memakai komponen dan tema bawaan Streamlit (.streamlit/config.toml) agar tidak ada isi yang terpotong. */
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL@24,500,1&display=swap');
.ms { font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal; line-height: 1;
      letter-spacing: normal; text-transform: none; white-space: nowrap; direction: ltr;
      -webkit-font-smoothing: antialiased; font-feature-settings: 'liga';
      display: inline-block; width: 1em; height: 1em; overflow: hidden; vertical-align: middle; }

/* judul halaman */
.page-head { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
.page-head h1 { font-size: 1.9rem; font-weight: 800; color: #1f2d2e; margin: 0; padding: 0; letter-spacing: -.02em; }
.page-head p { color: #64777a; margin: 4px 0 0 0; font-size: .95rem; }
.fresh { display: inline-flex; align-items: center; gap: 6px; background: #f1f6f5; color: #2f6f73; border-radius: 999px;
         padding: 7px 14px; font-size: .8rem; font-weight: 600; white-space: nowrap; }
.fresh .ms { font-size: 16px; }

/* chip filter aktif */
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 6px 0; }
.chip { background: #f1f6f5; border-radius: 999px; padding: 5px 12px; font-size: .8rem; color: #1f2d2e; }
.chip b { color: #2f6f73; font-weight: 700; }
.chip.off { background: transparent; color: #64777a; border: 1px dashed #b8c9c7; }

/* kartu hero (gradasi teal -> peach) */
.hero { position: relative; border-radius: 24px; padding: 26px 28px; height: 260px; box-sizing: border-box; overflow: hidden;
        background: linear-gradient(115deg, #2f6f73 0%, #4f8f92 48%, #f2c2a8 100%); color: #ffffff; }
.hero-text { position: relative; z-index: 1; max-width: 60%; }
.hero-label { font-size: .95rem; font-weight: 600; opacity: .92; }
.hero-value { font-size: 3.8rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.05; margin: 6px 0 18px 0; }
.hero-stats { display: flex; gap: 26px; flex-wrap: wrap; }
.hs { display: flex; gap: 10px; align-items: center; }
.hs .ms { font-size: 20px; width: 20px; height: 20px; background: rgba(255,255,255,.18); border-radius: 10px; padding: 8px; box-sizing: content-box; }
.hs small { display: block; font-size: .74rem; opacity: .85; }
.hs b { font-size: 1.2rem; font-weight: 700; }
.hero img { position: absolute; right: 12px; bottom: 8px; width: 44%; max-width: 360px; }

/* kartu peach */
.peach { border-radius: 24px; padding: 22px 22px 18px 22px; height: 260px; box-sizing: border-box; overflow: hidden;
         background: #f8dccd; color: #1f2d2e; display: flex; flex-direction: column; }
.peach-label { font-weight: 700; font-size: .95rem; }
.peach-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 2px 0 4px 0; }
.peach-value { font-size: 3rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.1; }
.peach-value span { font-size: 1.4rem; font-weight: 700; }
.peach p { font-size: .8rem; color: #4a3b33; margin: 0 0 10px 0; }
.pill { margin-top: auto; background: #ffffff; border-radius: 14px; padding: 10px 12px; display: flex; gap: 10px;
        align-items: center; font-size: .8rem; line-height: 1.35; }
.pill .ms { color: #d4672c; font-size: 22px; flex: 0 0 auto; }

/* profil dan catatan di sidebar */
.side-profile { display: flex; align-items: center; gap: 12px; padding: 6px 2px; }
.side-profile img { width: 44px; height: 44px; border-radius: 50%; object-fit: cover; border: 3px solid rgba(255,255,255,.85); }
.side-profile b { display: block; font-size: .9rem; }
.side-profile small { opacity: .75; font-size: .75rem; }
.side-note { font-size: .74rem; line-height: 1.5; opacity: .85; }
.side-note a { color: #f4c7b0; }
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def svg_uri(name):
    data = (ASSETS / name).read_bytes()
    return 'data:image/svg+xml;base64,' + base64.b64encode(data).decode()


def img_uri(name, mime='image/jpeg'):
    path = ASSETS / name
    return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode() if path.exists() else None


# ------------------------------------------------------------------ plotly
def style(fig, height=340, legend=True):
    fig.update_layout(
        template='plotly_white', height=height, separators=',.',
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=6, r=6, t=44, b=6),
        font=dict(family='Plus Jakarta Sans, Segoe UI, sans-serif', size=13, color=INK),
        title_font=dict(size=15, color=INK), title_x=0, title_xanchor='left',
        hoverlabel=dict(font_size=13, bgcolor='#ffffff', bordercolor=GRID),
        showlegend=legend,
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1, title_text=''),
    )
    fig.update_xaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID)
    return fig


def chart(fig, height=340, legend=True):
    st.plotly_chart(style(fig, height, legend), width='stretch', theme=None, config={'displaylogo': False})


def card(name):
    """Kartu berbingkai bawaan Streamlit; padding dan lebar isi diatur Streamlit sehingga tidak ada yang keluar kotak."""
    return st.container(border=True, key=f'card_{name}')


def multi(label, options, fmt, key):
    """Pilihan ganda ringkas (pills); fallback ke multiselect pada Streamlit lama."""
    if hasattr(st, 'pills'):
        return st.pills(label, list(options), selection_mode='multi', format_func=fmt, key=key)
    return st.multiselect(label, list(options), format_func=fmt, key=key)


# ------------------------------------------------------------------ komponen halaman
def header(title, question):
    fresh = st.session_state.get('fresh_label')
    right = (f'<span class="fresh"><span class="ms">update</span>Data diperbarui {html.escape(fresh)}</span>' if fresh else '')
    st.markdown(f'<div class="page-head"><div><h1>{html.escape(title)}</h1><p>{html.escape(question)}</p></div>'
                f'{right}</div>', unsafe_allow_html=True)


def filter_note(applies, extra=None):
    """Chip filter aktif dan filter global yang tidak berlaku di halaman ini (H1 visibility of system status)."""
    f = st.session_state['flt']
    parts = {
        'periode': ('Periode', st.session_state['periode_label']),
        'user': ('Pengguna', ', '.join(USER[u] for u in f.users)),
        'bike': ('Sepeda', ', '.join(BIKE[b] for b in f.bikes)),
        'day': ('Hari', ', '.join(DAY[d] for d in f.days)),
    }
    names = {'periode': 'periode', 'user': 'tipe pengguna', 'bike': 'jenis sepeda', 'day': 'jenis hari'}
    chips = [f'<span class="chip">{k} <b>{html.escape(v)}</b></span>' for key, (k, v) in parts.items() if key in applies]
    chips += [f'<span class="chip">{html.escape(k)} <b>{html.escape(v)}</b></span>' for k, v in (extra or [])]
    skipped = [names[k] for k in parts if k not in applies]
    if skipped:
        chips.append(f'<span class="chip off">Tidak berlaku di halaman ini: {", ".join(skipped)}</span>')
    st.markdown(f'<div class="chips">{"".join(chips)}</div>', unsafe_allow_html=True)


def empty(msg='Tidak ada data untuk kombinasi filter ini. Perluas periode atau pilih filter lain di sidebar.'):
    st.warning(msg, icon=':material/search_off:')


KPI_DEF = {
    'Total perjalanan': 'Jumlah perjalanan (COUNT) pada filter aktif. Sumber: mart.trip_daily (dw.fact_trip).',
    'Rata-rata per hari': 'Total perjalanan ÷ jumlah tanggal pada filter aktif.',
    'Estimasi pendapatan': 'Jumlah estimated_revenue dari tarif Citi Bike 2024 (aturan T7). Bukan pendapatan aktual.',
    'Porsi member': 'Perjalanan member ÷ total perjalanan.',
    'Stasiun defisit': 'Jumlah stasiun dengan net flow < 0 (lebih banyak keberangkatan daripada kedatangan) pada periode.',
    'Perjalanan per jam': 'Jumlah perjalanan ÷ jumlah jam observasi dengan kondisi cuaca tersebut.',
    'Selisih libur vs hari kerja': '(rata-rata per hari libur − rata-rata per hari kerja) ÷ rata-rata per hari kerja.',
    'Net flow': 'Kedatangan − keberangkatan. Negatif: stasiun kehabisan sepeda; positif: kelebihan sepeda.',
    'Stasiun aktif': 'Stasiun dengan minimal satu keberangkatan atau kedatangan pada periode dan kota terpilih.',
    'Total keberangkatan': 'Jumlah keberangkatan dari stasiun pada filter aktif. Sumber: mart.station_hourly.',
    'Defisit terbesar': 'Net flow paling negatif pada periode: stasiun yang paling sering kehabisan sepeda.',
    'Rute': 'Pasangan stasiun asal–tujuan dengan minimal satu perjalanan pada periode.',
    'Status run': 'Status run ETL (full atau incremental) terakhir di audit.etl_run.',
    'Baris sumber': 'Baris perjalanan yang dibaca dari 12 file Citi Bike (tahap E1).',
    'Baris ditolak': 'Baris yang tidak lolos aturan transformasi T1–T8 dan disimpan di pipeline/rejected.',
    'Baris di fact_trip': 'Baris yang dimuat ke dw.fact_trip (tahap L1).',
    'Kualitas data': 'Jumlah pemeriksaan data quality (03_dq_checks.sql) yang lolos pada run terakhir.',
}


def kpis(items):
    """KPI sebagai st.metric berbingkai bawaan. items: dict(label, value, icon, sub=None, help_key=None). Maks. 5 per halaman."""
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        col.metric(it['label'], str(it['value']), delta=it.get('sub'), delta_color='off', delta_arrow='off',
                   help=KPI_DEF.get(it.get('help_key') or it['label']), icon=f":material/{it['icon']}:", border=True)


def gauge(value, color=TEAL_DARK, track='#ffffff'):
    """Setengah lingkaran 0–100% sebagai SVG (tanpa JavaScript)."""
    v = max(0.0, min(100.0, float(value or 0)))
    r, cx, cy = 42, 50, 50
    length = math.pi * r
    arc = f'M {cx - r} {cy} A {r} {r} 0 0 1 {cx + r} {cy}'
    return (f'<svg viewBox="0 0 100 56" width="120" height="68" aria-label="{v:.0f} persen">'
            f'<path d="{arc}" fill="none" stroke="{track}" stroke-width="10" stroke-linecap="round"/>'
            f'<path d="{arc}" fill="none" stroke="{color}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{length * v / 100:.1f} {length:.1f}"/></svg>')


def definitions(keys):
    with st.expander('Definisi KPI dan sumber data'):
        for k in keys:
            st.markdown(f'**{k}**: {KPI_DEF[k]}')


def download(df, name, label='Unduh tabel (CSV)'):
    st.download_button(label, df.to_csv(index=False).encode('utf-8'), file_name=name, mime='text/csv',
                       icon=':material/download:', type='tertiary')


def keep(key, options, default):
    """Pastikan nilai widget yang tersimpan masih valid setelah filter berubah (mencegah error widget)."""
    if st.session_state.get(key) not in list(options):
        st.session_state[key] = default


def keep_date(key, lo, hi, default):
    v = st.session_state.get(key)
    if v is None or not (lo <= v <= hi):
        st.session_state[key] = default
