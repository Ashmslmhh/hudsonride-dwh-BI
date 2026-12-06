"""Tema visual, label Bahasa Indonesia, format angka, dan komponen tampilan dashboard v2.

Perubahan dari v1 (hasil Heuristic Evaluation dan SUS v1, lihat CHANGELOG_v2.md):
  - kartu KPI HTML sendiri: tinggi sama, warna tanda (+ hijau, − merah), ikon (?) dengan gelembung info,
    dan kartu dapat dibalik (klik) untuk membaca rumus dan sumber;
  - tooltip grafik berteks gelap, legenda tidak lagi menimpa judul, zoom dengan scroll dimatikan;
  - unduhan tabel dalam format Excel (.xlsx) dengan kolom terpisah;
  - indikator muat kustom (roda sepeda) menggantikan indikator bawaan Streamlit;
  - animasi halus: kartu muncul bertahap, terangkat saat disorot, gelembung info membesar dari sudut (easy ease).
"""
import base64
import html
import io
import math
import re
from pathlib import Path

import pandas as pd
import streamlit as st

ASSETS = Path(__file__).resolve().parent.parent / 'assets'

# ------------------------------------------------------------------ palet (konsisten di semua halaman)
TEAL_DARK = '#2f6f73'
TEAL = '#3f8f94'         # volume perjalanan
TEAL_LIGHT = '#84b0a9'
PEACH = '#f4c7b0'
ORANGE = '#d4672c'       # casual dan defisit (kontras >= 3:1 terhadap putih)
INK, MUTED, GRID = '#1f2d2e', '#4a5f61', '#e4ecea'
UP, DOWN = '#17804f', '#c23a2b'   # tanda positif (hijau) dan negatif (merah) pada KPI

VOLUME = TEAL
MEMBER, CASUAL = TEAL_DARK, ORANGE
NEG, MID, POS = ORANGE, '#f3efe9', TEAL_DARK          # net flow: defisit oranye, surplus teal
DIVERGING = [[0, NEG], [0.5, MID], [1, POS]]
SEQUENTIAL = ['#f2f7f6', '#c4dcd8', '#84b0a9', '#3f8f94', '#1e4a4d']
USER_COLORS = {'Member': MEMBER, 'Casual': CASUAL}
DAY_COLORS = {'Hari kerja': TEAL, 'Akhir pekan': TEAL_LIGHT, 'Hari libur': ORANGE}
# warna cuaca dibuat jelas berbeda (temuan SUS R16: warna garis suhu hampir mirip)
WEATHER_COLORS = {'Cerah/berawan': TEAL_DARK, 'Hujan ringan': ORANGE, 'Hujan lebat': '#3d6fb4', 'Salju': '#8a5fb0',
                  'Kabut': '#9a7b4f', 'Tidak diketahui': '#9aa7a6'}
EASE = 'cubic-bezier(.42,0,.58,1)'   # easy ease (ease-in-out)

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
ROMAWI = ['I', 'II', 'III', 'IV']


def ym_label(ym, short=True, year=True):
    y, m = str(ym).split('-')
    name = (BLN if short else BULAN)[int(m) - 1]
    return f'{name} {y}' if year else name


def month_labels(series, short=True):
    """Label bulan untuk sumbu grafik: tahun disembunyikan bila semua bulan berada pada satu tahun (temuan RE-1).
    Mengembalikan (label, teks_tahun) agar tahun cukup ditulis sekali di judul kartu."""
    years = sorted({str(v)[:4] for v in series})
    one = len(years) == 1
    return series.map(lambda v: ym_label(v, short, year=not one)), (years[0] if one else f'{years[0]}–{years[-1]}')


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


def esc(v):
    return html.escape(str(v), quote=True)


def svg_uri(name):
    return 'data:image/svg+xml;base64,' + base64.b64encode((ASSETS / name).read_bytes()).decode()


def img_uri(name, mime='image/jpeg'):
    path = ASSETS / name
    return f'data:{mime};base64,' + base64.b64encode(path.read_bytes()).decode() if path.exists() else None


# ------------------------------------------------------------------ CSS
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL@24,500,1&display=swap');
:root { --ease: __EASE__; --out: cubic-bezier(.22,1,.36,1); --flip: cubic-bezier(.65,0,.35,1); --ink: #1f2d2e; --muted: #4a5f61; --teal: #2f6f73; --line: #dbe6e4; }
.ms { font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal; line-height: 1;
      letter-spacing: normal; text-transform: none; white-space: nowrap; direction: ltr;
      -webkit-font-smoothing: antialiased; font-feature-settings: 'liga';
      display: inline-block; width: 1em; height: 1em; overflow: hidden; vertical-align: middle; }

/* ---------- indikator muat kustom: roda sepeda berputar (menggantikan indikator bawaan Streamlit) ---------- */
[data-testid="stStatusWidget"] { display: none !important; }
[data-testid="stApp"]::before { content: ""; position: fixed; inset: 0; z-index: 999998; pointer-events: none;
    background: rgba(246, 250, 249, .55); backdrop-filter: blur(1.5px); opacity: 0; transition: opacity .4s var(--ease); }
[data-testid="stApp"]::after { content: ""; position: fixed; left: 50%; top: 50%; width: 64px; height: 64px;
    margin: -32px 0 0 -32px; z-index: 999999; pointer-events: none; border-radius: 50%;
    background: #ffffff url("__WHEEL__") center / 56px no-repeat; box-shadow: 0 10px 30px rgba(31,45,46,.18);
    opacity: 0; transform: scale(.6); transition: opacity .4s var(--ease), transform .49s var(--ease);
    animation: hr-spin 1s linear infinite; }
[data-testid="stApp"][data-test-script-state="running"]::before { opacity: 1; transition-delay: .45s; }
[data-testid="stApp"][data-test-script-state="running"]::after { opacity: 1; transform: scale(1); transition-delay: .45s; }
@keyframes hr-spin { to { rotate: 360deg; } }

/* teks penjelasan tidak pudar (temuan kontras R14–R16) */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted) !important; opacity: 1 !important; }

/* ---------- animasi kartu ---------- */
@keyframes hr-rise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
@keyframes hr-pop { from { opacity: 0; transform: scale(.55); } to { opacity: 1; transform: scale(1); } }
[class*="st-key-card_"] { position: relative; animation: hr-rise .77s var(--out) both; will-change: transform;
    transition: transform .5s var(--out), border-color .5s var(--out); }
/* bayangan sebagai lapisan terpisah: hanya opacity yang dianimasikan (lebih halus daripada animasi box-shadow) */
[class*="st-key-card_"]::after { content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
    box-shadow: 0 16px 36px rgba(31,45,46,.11); opacity: 0; transition: opacity .5s var(--out); }
[class*="st-key-card_"]:hover { z-index: 10; transform: translate3d(0, -3px, 0); border-color: #c9dbd8; }
[class*="st-key-card_"]:hover::after { opacity: 1; }
[class*="st-key-card_"]:focus-within { z-index: 10; }

/* ---------- grafik: "pop" tipis saat disorot ---------- */
/* kursor biasa di atas grafik (bukan tanda plus) */
.js-plotly-plot .plotly .nsewdrag, .js-plotly-plot .plotly .drag, .js-plotly-plot .plotly .cursor-crosshair,
.js-plotly-plot .plotly .cursor-pointer, .js-plotly-plot .plotly .main-svg { cursor: default !important; }
[data-testid="stPlotlyChart"] { border-radius: 14px; transition: transform .5s var(--out), background .5s var(--out); }
[data-testid="stPlotlyChart"]:hover { transform: translate3d(0, -2px, 0); background: #f7fbfa; }

/* toolbar grafik (Plotly + tombol layar penuh Streamlit): pil putih kecil, bukan bilah abu-abu */
.js-plotly-plot .plotly .modebar { opacity: 0; transition: opacity .42s var(--out); }
.js-plotly-plot:hover .plotly .modebar { opacity: 1; }
.js-plotly-plot .plotly .modebar { background: rgba(255,255,255,.96) !important; border: 1px solid #dbe6e4; border-radius: 999px;
    padding: 2px 6px; box-shadow: 0 6px 16px rgba(31,45,46,.10); top: 2px !important; right: 4px !important; }
.js-plotly-plot .plotly .modebar-group { background: transparent !important; padding: 0 !important; }
.js-plotly-plot .plotly .modebar-btn path { fill: #64777a !important; }
.js-plotly-plot .plotly .modebar-btn:hover path, .js-plotly-plot .plotly .modebar-btn.active path { fill: #2f6f73 !important; }
/* tombol layar penuh Streamlit dihilangkan dari toolbar grafik */
.js-plotly-plot .modebar-group:has(button[aria-label="Fullscreen"]), button[aria-label="Fullscreen"] { display: none !important; }
[data-testid="stElementContainer"]:has([data-testid="stPlotlyChart"]) [data-testid="stElementToolbar"] { display: none !important; }
/* peta: tombol zoom selalu terlihat */
.st-key-card_map .js-plotly-plot .plotly .modebar { opacity: 1; }
[data-testid="stElementToolbar"] { background: transparent !important; }
[data-testid="stElementToolbar"] > div, [data-testid="stElementToolbar"] button { background: rgba(255,255,255,.96) !important;
    border-radius: 999px !important; color: #4a5f61 !important; }
[data-testid="stElementToolbar"] > div { border: 1px solid #dbe6e4; box-shadow: 0 6px 16px rgba(31,45,46,.10); }
[data-testid="stElementToolbar"] button:hover { color: #2f6f73 !important; background: #eaf3f2 !important; }

/* ---------- cetak (menu titik tiga → Print) ---------- */
@page { size: A4 landscape; margin: 10mm; }
@media print {
  * { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important;
      animation: none !important; transition: none !important; }
  [data-testid="stSidebar"], [data-testid="stHeader"], [data-testid="stExpandSidebarButton"], .st-key-filterbar,
  .tip, .hint, .kflip, .kback, [data-testid="stExpander"], [data-testid="stDownloadButton"], [data-testid="stSegmentedControl"],
  [data-testid="stApp"]::before, [data-testid="stApp"]::after, [data-testid="stStatusWidget"] { display: none !important; }
  [data-testid="stAppViewContainer"], [data-testid="stMain"] { margin: 0 !important; padding: 0 !important; overflow: visible !important; }
  [data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; zoom: var(--print-zoom, .72); }
  .kinner, .kcard:hover .kinner, [class*="st-key-card_"], [class*="st-key-card_"]:hover, [data-testid="stPlotlyChart"],
  .hero, .peach { transform: none !important; }
  [class*="st-key-card_"]::after, .kfront::after { display: none !important; }
  .kface, [class*="st-key-card_"], .hero, .peach { box-shadow: none !important; }
  [class*="st-key-card_"], .kgrid, .hero, .peach, [data-testid="stHorizontalBlock"] { break-inside: avoid; page-break-inside: avoid; }
  .kcard { animation: none !important; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: .01ms !important; transition-duration: .01ms !important; }
}

/* jarak atas lebih rapat: header Streamlit dibuat transparan dan tidak menghalangi klik */
[data-testid="stMainBlockContainer"] { padding-top: 2.6rem !important; }
[data-testid="stHeader"] { background: transparent !important; pointer-events: none; }
[data-testid="stHeader"] [data-testid="stToolbar"] > *, [data-testid="stHeader"] button { pointer-events: auto; }
/* menu titik tiga: hanya "Print" (tema, rekam layar, dll. disembunyikan) */
[data-testid="stMainMenuList"] > :not([data-testid="stMainMenuItem-print"]) { display: none !important; }

/* ---------- tooltip grafik kustom (kartu putih membulat yang mengikuti kursor) ---------- */
/* kotak gabungan Plotly (.legend, grafik garis) selalu tampil; tooltip satuan diganti kartu kustom */
.hr-chart:not(.hr-unified) .hoverlayer .hovertext, .hr-chart:not(.hr-unified) .hoverlayer .axistext { opacity: 0 !important; }
.hr-unified .hoverlayer .legend rect.bg { rx: 12px; ry: 12px; filter: drop-shadow(0 10px 18px rgba(31,45,46,.16)); }
.hr-tt { position: fixed; left: 0; top: 0; z-index: 1000050; pointer-events: none; min-width: 150px; max-width: 280px;
         background: #ffffff; color: #1f2d2e; border: 1px solid #d7e6e3; border-radius: 14px; padding: 10px 13px;
         font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif; font-size: .8rem; line-height: 1.5;
         box-shadow: 0 14px 32px rgba(31,45,46,.16); opacity: 0; visibility: hidden;
         transition: transform .22s cubic-bezier(.22,1,.36,1), opacity .25s var(--out), visibility 0s linear .25s; }
.hr-tt.show { opacity: 1; visibility: visible; transition: transform .22s cubic-bezier(.22,1,.36,1), opacity .25s var(--out), visibility 0s; }
.hr-tt .it + .it { margin-top: 8px; padding-top: 8px; border-top: 1px solid #e4ecea; }
.hr-tt .hd { display: flex; align-items: center; gap: 7px; }
.hr-tt .hd b { font-size: .86rem; font-weight: 800; }
.hr-tt .hd i { width: 9px; height: 9px; border-radius: 50%; flex: 0 0 auto; }
.hr-tt .hd .nm { margin-left: auto; padding-left: 10px; color: #4a5f61; font-size: .74rem; font-weight: 600; }
.hr-tt div > div, .hr-tt .it > div:not(.hd) { color: #33484a; }
/* kotak penanda titik/sel yang sedang dibaca */
.js-plotly-plot .hr-band { position: absolute !important; left: 0; top: 0; pointer-events: none; z-index: 2;
           border-radius: 10px !important; background: rgba(47,111,115,.10) !important;
           border: 1.5px solid rgba(47,111,115,.55) !important; box-sizing: border-box; opacity: 0;
           transition: transform .22s cubic-bezier(.22,1,.36,1), width .22s cubic-bezier(.22,1,.36,1),
                       height .22s cubic-bezier(.22,1,.36,1), opacity .25s var(--out); }
.js-plotly-plot .hr-band.cell { border-radius: 6px !important; background: transparent !important;
           border: 2.5px solid #1f2d2e !important; box-shadow: 0 0 0 2px rgba(255,255,255,.95), 0 6px 14px rgba(31,45,46,.25); }
.js-plotly-plot .hr-band.show { opacity: 1; }
/* batang/garis lain meredup saat satu disorot */
.hr-chart .point, .hr-chart .trace.scatter { transition: opacity .35s var(--out); }
.hr-chart .point.hr-dim, .hr-chart .trace.scatter.hr-dim { opacity: .28 !important; }

[data-testid="stElementContainer"]:has(> iframe[height="0"]), [data-testid="stElementContainer"]:has(iframe[height="0"]) {
    position: absolute !important; width: 0 !important; height: 0 !important; overflow: hidden !important; margin: 0 !important; }

/* pilihan filter yang aktif diberi tanda centang, bukan hanya beda warna (temuan SUS R12, HE SB-1) */
button[data-variant="pills"][aria-pressed="true"] p::before,
button[data-variant="segmented_control"][aria-checked="true"] p::before {
    content: "✓"; display: inline-block; margin-right: 5px; font-weight: 800; color: #2f6f73; }
button[data-variant="pills"][aria-pressed="true"], button[data-variant="segmented_control"][aria-checked="true"] {
    font-weight: 700 !important; }
button[data-variant="pills"][aria-pressed="false"] p { color: #64777a; }

/* ---------- judul halaman ---------- */
.page-head h1 { font-size: 1.9rem; font-weight: 800; color: var(--ink); margin: 0; padding: 0; letter-spacing: -.02em; }
.page-head p { color: var(--muted); margin: 4px 0 0 0; font-size: .95rem; }
.fresh { display: inline-flex; align-items: center; gap: 4px; background: #eaf3f2; border: 1px solid #cfe2df;
         border-radius: 999px; padding: 4px 11px 4px 7px; font-size: .78rem; color: var(--ink); white-space: nowrap;
         margin: 12px 0 0 0; }
.fresh .ms { font-size: 15px; color: var(--teal); }
.fresh b { color: var(--teal); font-weight: 700; }
.st-key-filterbar { align-items: flex-end; }
.st-key-filterbar button { box-shadow: 0 6px 16px rgba(47,111,115,.18); transition: transform .4s var(--out), box-shadow .4s var(--out); }
.st-key-filterbar button:hover { transform: translateY(-2px); box-shadow: 0 10px 22px rgba(47,111,115,.25); }

[class*="st-key-hr_reset"] button { border: 1px solid #e3b3ab !important; background: #fdf1ef !important; color: #b23a2b !important;
    font-weight: 700; transition: background .35s var(--out), color .35s var(--out), border-color .35s var(--out); }
[class*="st-key-hr_reset"] button:hover { background: #c23a2b !important; border-color: #c23a2b !important; color: #ffffff !important; }
[class*="st-key-hr_reset"] button p { color: inherit !important; }

/* ---------- chip filter aktif ---------- */
.chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 14px 0; animation: hr-rise .63s var(--out) both; }
.chip { display: inline-flex; align-items: center; gap: 4px; background: #eaf3f2; border: 1px solid #cfe2df; border-radius: 999px;
        padding: 4px 11px 4px 7px; font-size: .78rem; color: var(--ink); }
.chip .ms { font-size: 15px; color: var(--teal); }
.chip b { color: var(--teal); font-weight: 700; }
.chip.off { background: #ffffff; color: var(--muted); border: 1px dashed #b8c9c7; }
.chip.off .ms { color: var(--muted); }

/* ---------- ikon (?) dan gelembung info: membesar dari sudut dengan easy ease ---------- */
.tip { position: relative; display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto;
       width: 20px; height: 20px; border-radius: 50%; background: #eaf3f2; color: var(--teal); font-size: 12px; font-weight: 800;
       cursor: help; outline: none; transition: background .4s var(--out), color .4s var(--out), transform .4s var(--out); }
.tip:hover, .tip:focus { background: var(--teal); color: #ffffff; transform: scale(1.12); }   /* skala ini dipakai juga di fitBubble (HOVER_SCALE) */
.tip .bubble { position: absolute; top: calc(100% + 8px); right: -8px; width: 290px; z-index: 80;
       background: #1f2d2e; color: #ffffff; border-radius: 14px; padding: 11px 13px; text-align: left;
       font-size: .84rem; font-weight: 500; line-height: 1.5; letter-spacing: 0; white-space: normal; cursor: default;
       box-shadow: 0 14px 30px rgba(31,45,46,.25);
       opacity: 0; visibility: hidden; transform: scale(.35); transform-origin: top right;
       transition: transform .53s var(--ease), opacity .4s var(--ease), visibility 0s linear .53s; }
.tip .bubble b { color: #f4c7b0; }
.tip .bubble .bx { display: block; }
.tip .bubble .bx + .bx { margin-top: 9px; }
.tip .bubble .ln { display: block; }
.tip .bubble .ln + .ln { margin-top: 5px; }
.tip .bubble .bx > b:first-child { display: block; font-size: .72rem; letter-spacing: .04em; text-transform: uppercase; color: #9fd0c9; }
.tip.left .bubble { right: auto; left: -8px; transform-origin: top left; }
.tip.up .bubble { top: auto; bottom: calc(100% + 8px); transform-origin: bottom right; }
.tip:hover .bubble, .tip:focus .bubble, .tip:focus-within .bubble {
       opacity: 1; visibility: visible; transform: scale(1); transition: transform .53s var(--ease), opacity .4s var(--ease), visibility 0s; }

/* gelembung (?) selalu di atas elemen berikutnya (mis. tabel peringkat stasiun): setiap pembungkus yang memuat
   ikon (?) yang sedang disorot dinaikkan lapisannya */
[class*="st-key-card_"] :is([data-testid="stHorizontalBlock"], [data-testid="stColumn"], [data-testid="stVerticalBlock"],
    [data-testid="stElementContainer"], [data-testid="stLayoutWrapper"], [data-testid="stMarkdown"]):has(.tip:hover, .tip:focus) {
    position: relative; z-index: 60; }

/* ---------- judul kartu grafik ---------- */
.chead { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin: 0 0 2px 0; min-height: 52px; position: relative; z-index: 5; }
.chead h4 { font-size: 1.02rem; font-weight: 700; color: var(--ink); margin: 0; padding: 0; line-height: 1.35; }
.chead small { display: block; color: var(--muted); font-size: .8rem; font-weight: 500; margin-top: 2px; }
.hint { display: inline-flex; align-items: center; gap: 4px; color: var(--teal); font-size: .76rem; font-weight: 700;
        background: #f3f8f7; border-radius: 999px; padding: 3px 10px 3px 6px; margin: 2px 0 0 0; }
.hint .ms { font-size: 15px; }

/* ---------- kartu KPI: tinggi sama, hover terangkat, klik untuk membalik ---------- */
.kgrid { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 14px; margin: 4px 0 16px 0; }
@media (max-width: 1100px) { .kgrid { grid-template-columns: repeat(min(var(--n), 3), minmax(0, 1fr)); } }
@media (max-width: 1100px) { .kgrid[style*="--n:4;"] { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 700px) { .kgrid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.kcard { position: relative; display: block; perspective: 1100px; cursor: pointer; margin: 0;
         animation: hr-rise .77s var(--out) both; animation-delay: calc(var(--i) * 70ms); }
.kcard:hover, .kcard:focus-within { z-index: 20; }
.kcard input { position: absolute; opacity: 0; pointer-events: none; width: 0; height: 0; }
.kinner { position: relative; height: 100%; transform-style: preserve-3d; transition: transform .85s var(--flip); will-change: transform; }
.kcard:hover .kinner { transform: translate3d(0, -4px, 0); }
.kcard input:checked + .kinner { transform: rotateY(180deg); }
.kface { backface-visibility: hidden; -webkit-backface-visibility: hidden; border-radius: 18px;
         padding: 15px 16px 14px 16px; display: flex; flex-direction: column; gap: 6px; min-height: 158px; height: 100%; box-sizing: border-box;
         background: #ffffff; border: 1px solid var(--line); box-shadow: 0 4px 14px rgba(31,45,46,.05);
         transition: border-color .5s var(--out); }
.kfront { position: relative; }
.kfront::after { content: ""; position: absolute; inset: -1px; border-radius: 18px; pointer-events: none;
         box-shadow: 0 16px 32px rgba(31,45,46,.13); opacity: 0; transition: opacity .5s var(--out); }
.kcard:hover .kfront::after { opacity: 1; }
.kcard:hover .kface { border-color: #c4d8d5; }
.ktop { display: flex; align-items: center; gap: 9px; }
.kico { flex: 0 0 auto; width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center;
        background: #e3efed; color: var(--teal); transition: transform .56s var(--out); }
.kico .ms { font-size: 20px; }
.kcard:hover .kico { transform: rotate(-8deg) scale(1.08); }
.kcard.warm .kico { background: #fbe4d8; color: #b24f1c; }
.klabel { flex: 1 1 auto; font-size: .84rem; font-weight: 700; color: var(--ink); line-height: 1.25; }
.kval { font-size: 1.75rem; font-weight: 800; color: var(--ink); letter-spacing: -.02em; line-height: 1.1;
        overflow-wrap: anywhere; }
.kval.up { color: __UP__; } .kval.down { color: __DOWN__; }
.ksub { font-size: .78rem; color: var(--muted); line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 2;
        -webkit-box-orient: vertical; overflow: hidden; }
.kdelta { display: inline-flex; align-items: center; gap: 2px; border-radius: 999px; padding: 2px 9px 2px 5px;
          font-size: .76rem; font-weight: 800; width: fit-content; }
.kdelta .ms { font-size: 16px; }
.kdelta.up { background: #e2f3ea; color: __UP__; } .kdelta.down { background: #fbe5e2; color: __DOWN__; }
.kdelta.flat { background: #eef2f2; color: var(--muted); }
.kflip { margin-top: auto; display: inline-flex; align-items: center; gap: 3px; font-size: .7rem; font-weight: 700; color: var(--teal); }
.kflip .ms { font-size: 14px; transition: transform .56s var(--out); }
.kcard:hover .kflip .ms { transform: rotate(180deg); }
.kback { position: absolute; inset: 0; transform: rotateY(180deg); background: #2f6f73; border-color: #2f6f73; color: #ffffff;
         gap: 4px; padding: 13px 15px; overflow-y: auto; scrollbar-width: thin; }
.kback .klabel { color: #ffffff; }
.kback p { margin: 0; font-size: .78rem; line-height: 1.5; color: #ffffff; }
.kback p b { color: #ffd9c6; }
.kback .ksrc { color: #ffd9c6; }
.kback .kflip { color: #ffd9c6; }

/* ---------- kartu hero dan peach (Ringkasan Eksekutif) ---------- */
.hero-row { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: 2rem; align-items: stretch; margin-bottom: 1rem; }
@media (max-width: 1150px) { .hero-row { grid-template-columns: minmax(0, 1fr); gap: 1rem; } .hero-row .peach { min-height: 0; } .hero-row .peach .pill { margin-top: 14px; } }
.hero { position: relative; border-radius: 24px; padding: 26px 28px 28px 28px; min-height: 270px; box-sizing: border-box;
        display: flex; flex-direction: column; container-type: inline-size;
        background: linear-gradient(115deg, #2f6f73 0%, #4f8f92 48%, #f2c2a8 100%); color: #ffffff;
        animation: hr-rise .84s var(--out) both; transition: box-shadow .49s var(--out), transform .49s var(--out); }
.hero:hover { box-shadow: 0 18px 40px rgba(47,111,115,.28); transform: translateY(-3px); }
.hero-clip { position: absolute; inset: 0; border-radius: 24px; overflow: hidden; pointer-events: none; }
.hero-text { position: relative; z-index: 2; flex: 1 1 auto; display: flex; flex-direction: column;
             max-width: calc(100% - min(34cqw, 290px) - 8px); }
/* sepeda (40cqw, maks. 340px) sedikit lebih lebar dari ruang yang disisihkan teks (34cqw); aman karena angka dan
   baris rata-rata selalu lebih pendek dari kotak teks: jarak ke sepeda diukur ≥ 55px pada lebar 1366–1920px */
.hero-period { font-size: .82rem; font-weight: 600; opacity: .9; margin-top: 3px; }
.hero-label { display: flex; align-items: center; gap: 8px; font-size: .95rem; font-weight: 700; }
.hero-value { font-size: clamp(2.5rem, 4.6vw, 3.6rem); font-weight: 800; letter-spacing: -.03em; line-height: 1.05; margin: 8px 0 18px 0; }
.hero-stats { display: flex; gap: 14px 24px; flex-wrap: wrap; margin-top: auto; }
/* kartu hero sangat sempit (ponsel): ilustrasi disembunyikan, teks memakai seluruh lebar */
@container (max-width: 420px) { .hero-text { max-width: 100%; } .hero-clip img { display: none; } }
.hs { display: flex; gap: 10px; align-items: center; }
.hs > .ms { font-size: 20px; width: 20px; height: 20px; background: rgba(255,255,255,.2); border-radius: 10px; padding: 8px; box-sizing: content-box; }
.hs small { display: flex; align-items: center; gap: 6px; font-size: .76rem; font-weight: 600; color: #ffffff; }
.hs b { font-size: 1.2rem; font-weight: 800; }
.hero .tip { background: rgba(255,255,255,.22); color: #ffffff; }
.hero .tip:hover, .hero .tip:focus { background: #ffffff; color: var(--teal); }
.hero-clip img { position: absolute; right: 12px; bottom: 10px; width: min(40cqw, 340px); max-width: none;
        transition: transform 1.12s var(--out); }
.hero:hover .hero-clip img { transform: translateX(-14px) rotate(-1.5deg); }

.peach { position: relative; border-radius: 24px; padding: 22px 22px 18px 22px; min-height: 270px; box-sizing: border-box;
         background: #f8dccd; color: var(--ink); display: flex; flex-direction: column;
         animation: hr-rise .84s var(--out) both; animation-delay: .08s;
         transition: box-shadow .49s var(--out), transform .49s var(--out); }
.peach:hover { box-shadow: 0 18px 40px rgba(212,103,44,.20); transform: translateY(-3px); }
.peach-label { display: flex; align-items: center; justify-content: space-between; font-weight: 800; font-size: .95rem; }
.peach-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 2px 0 4px 0; }
.peach-value { font-size: 2.9rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.1; }
.peach-value span { font-size: 1.4rem; font-weight: 700; }
.peach p { font-size: .8rem; color: #3b2d25; margin: 0 0 10px 0; }
.gauge path.fill { animation: hr-gauge 1.68s var(--out) both; }
@keyframes hr-gauge { from { stroke-dasharray: 0 400; } }
.pill { position: relative; margin-top: auto; background: #ffffff; border-radius: 14px; padding: 10px 12px; display: flex; gap: 10px;
        align-items: center; font-size: .8rem; line-height: 1.35; cursor: pointer; outline: none;
        transition: box-shadow .42s var(--out), transform .42s var(--out); }
.pill:hover, .pill:focus { box-shadow: 0 10px 24px rgba(178,79,28,.22); transform: translateY(-2px); }
.pill > .ms { color: #d4672c; font-size: 22px; flex: 0 0 auto; }
.pill > .ms.go { color: var(--teal); font-size: 18px; margin-left: auto; transition: transform .49s var(--out); }
.pill:hover > .ms.go, .pill:focus > .ms.go { transform: translateX(3px) rotate(90deg); }
.pill .bubble { position: absolute; left: 0; right: 0; bottom: calc(100% + 10px); z-index: 80; background: #1f2d2e; color: #ffffff;
        border-radius: 16px; padding: 13px 14px; font-size: .8rem; line-height: 1.45; cursor: default;
        box-shadow: 0 16px 34px rgba(31,45,46,.28);
        opacity: 0; visibility: hidden; transform: scale(.35); transform-origin: bottom left;
        transition: transform .56s var(--ease), opacity .4s var(--ease), visibility 0s linear .56s; }
.pill:hover .bubble, .pill:focus .bubble, .pill:focus-within .bubble { opacity: 1; visibility: visible; transform: scale(1);
        transition: transform .56s var(--ease), opacity .4s var(--ease), visibility 0s; }
.pill .bubble ol { margin: 6px 0 6px 18px; padding: 0; }
.pill .bubble li { margin: 2px 0; }
.pill .bubble b { color: #f4c7b0; }

/* ---------- profil sidebar + panel bantuan & kontak ---------- */
/* sidebar mengisi tinggi layar: navigasi di atas, profil di bawah (tidak ada ruang kosong di bawah profil) */
[data-testid="stSidebarContent"] { display: flex; flex-direction: column; }
[data-testid="stSidebarUserContent"] { overflow: visible; margin-top: auto; padding-bottom: 1.25rem !important; }
/* logo HudsonRide lebih besar */
[data-testid="stSidebarHeader"] { padding-top: 1.1rem; padding-bottom: .6rem; }
[data-testid="stSidebarLogo"] { height: 3.1rem !important; max-width: 100% !important; }
/* menu navigasi: lega secukupnya */
[data-testid="stSidebarNavItems"] li { margin: 3px 0; }
[data-testid="stSidebarNavLink"] { min-height: 42px; padding: 8px 12px !important; border-radius: 13px !important;
    transition: background .4s var(--out), transform .4s var(--out); }
[data-testid="stSidebarNavLink"]:hover { transform: translateX(3px); }
[data-testid="stSidebarNavLink"] span { font-size: .98rem !important; }
[data-testid="stNavSectionHeader"] { margin-top: 1rem !important; margin-bottom: .25rem !important; font-size: .78rem !important;
    letter-spacing: .06em; text-transform: uppercase; }
/* profil sedikit lebih tinggi dari tepi bawah */
[data-testid="stSidebarUserContent"] { padding-bottom: 2.6rem !important; }

/* sidebar ditutup = rel ikon per halaman (layar >= 768px). Tombol buka ada di dalam rel, nama halaman muncul
   sebagai label kecil saat ikon disorot, avatar tetap bulat. */
@keyframes hr-fade-in { from { opacity: 0; transform: translate3d(-6px, 0, 0); } to { opacity: 1; transform: none; } }
@keyframes hr-fade { from { opacity: 0; } to { opacity: 1; } }
@media (min-width: 768px) {
  [data-testid="stSidebar"] { transition: min-width .55s var(--out), max-width .55s var(--out), width .55s var(--out) !important;
      will-change: width; }
  /* saat dibuka: label, judul seksi, logo, dan teks profil muncul perlahan setelah sidebar melebar */
  [data-testid="stSidebar"][data-collapsed="false"] [data-testid="stSidebarNavLink"] > span:nth-child(2),
  [data-testid="stSidebar"][data-collapsed="false"] [data-testid="stNavSectionHeader"],
  [data-testid="stSidebar"][data-collapsed="false"] [data-testid="stSidebarHeader"],
  [data-testid="stSidebar"][data-collapsed="false"] .prof-card > div,
  [data-testid="stSidebar"][data-collapsed="false"] .prof-card > .ms { animation: hr-fade-in .45s var(--out) .18s both; }
  /* saat ditutup: ikon rel dan tombol buka muncul perlahan */
  [data-testid="stSidebar"][data-collapsed="true"] [data-testid="stSidebarNavLink"],
  [data-testid="stSidebar"][data-collapsed="true"] .prof-card { animation: hr-fade .4s var(--out) .12s both; }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stExpandSidebarButton"] { animation: hr-fade .4s var(--out) .12s both; }
  /* label tidak dipecah ke banyak baris selama sidebar sedang melebar/menyempit */
  [data-testid="stSidebarNavLink"] > span:nth-child(2), [data-testid="stNavSectionHeader"] { white-space: nowrap; overflow: hidden; }
  [data-testid="stSidebarContent"] { overflow-x: hidden; }
  [data-testid="stSidebar"][data-collapsed="true"] { transform: none !important; width: 76px !important; min-width: 76px !important;
      max-width: 76px !important; overflow: visible !important; }
  [data-testid="stSidebar"][data-collapsed="true"] > div { width: 76px !important; overflow: visible !important; }
  [data-collapsed="true"] [data-testid="stSidebarContent"] { overflow: visible !important; padding: 4.4rem 0 0 0 !important; }
  [data-collapsed="true"] [data-testid="stSidebarNavLink"] > span:nth-child(2) { overflow: visible; }
  [data-collapsed="true"] [data-testid="stSidebarHeader"], [data-collapsed="true"] [data-testid="stNavSectionHeader"],
  [data-collapsed="true"] .prof-card > div, [data-collapsed="true"] .prof-card > .ms { display: none !important; }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stHeaderLogo"] { display: none !important; }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stHeader"] { z-index: 999992 !important; }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stExpandSidebarButton"] {
      position: fixed !important; left: 19px !important; top: 18px; width: 38px !important; height: 38px !important; z-index: 1000002;
      margin: 0 !important; padding: 0 !important; box-sizing: border-box;
      border-radius: 12px !important; background: rgba(255,255,255,.12) !important; display: grid !important; place-items: center;
      transition: background .4s var(--out), transform .4s var(--out); }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stExpandSidebarButton"]:hover {
      background: rgba(255,255,255,.24) !important; transform: scale(1.06); }
  body:has([data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stExpandSidebarButton"] span { color: #ffffff !important; }
  /* semua elemen rel berporos di tengah rel (x = 38px): tombol buka, ikon halaman, avatar */
  [data-collapsed="true"] [data-testid="stSidebarNav"] { padding: 0 !important; margin: 0 !important; width: 76px; }
  [data-collapsed="true"] [data-testid="stSidebarNavItems"] { padding: 0 !important; margin: 0 !important; width: 76px; }
  [data-collapsed="true"] [data-testid="stSidebarNavItems"] > div { padding: 0 !important; margin: 0 !important; }
  [data-collapsed="true"] [data-testid="stSidebarNavItems"] li { margin: 6px 0; padding: 0 !important; width: 76px;
      display: flex; justify-content: center; }
  [data-collapsed="true"] [data-testid="stSidebarNavLink"] { position: relative; justify-content: center; width: 48px; height: 48px;
      min-height: 48px; padding: 0 !important; border-radius: 14px !important; margin: 0 !important; gap: 0 !important; }
  [data-collapsed="true"] [data-testid="stSidebarNavLink"] > span:first-child { margin: 0 !important; transform: scale(1.15); }
  [data-collapsed="true"] [data-testid="stSidebarNavLink"] > span:nth-child(2) { position: absolute; left: calc(100% + 14px); top: 50%;
      transform: translate(-6px, -50%) scale(.9); transform-origin: left center; white-space: nowrap; background: #1f2d2e;
      color: #ffffff !important; padding: 6px 12px; border-radius: 10px; font-size: .85rem !important; font-weight: 600;
      box-shadow: 0 10px 22px rgba(31,45,46,.25); opacity: 0; visibility: hidden; pointer-events: none; z-index: 1000003;
      transition: opacity .4s var(--ease), transform .42s var(--ease), visibility 0s linear .42s; }
  [data-collapsed="true"] [data-testid="stSidebarNavLink"]:hover > span:nth-child(2) { opacity: 1; visibility: visible;
      transform: translate(0, -50%) scale(1); transition: opacity .4s var(--ease), transform .42s var(--ease), visibility 0s; }
  [data-collapsed="true"] [data-testid="stSidebarNavSeparator"] { margin: 1rem 14px !important; width: 48px; }
  [data-collapsed="true"] [data-testid="stSidebarUserContent"] { padding: 0 0 2.6rem 0 !important; width: 76px; }
  [data-collapsed="true"] [data-testid="stSidebarUserContent"] * { margin-left: 0; }
  [data-collapsed="true"] .prof { display: flex; justify-content: center; width: 76px; margin: 0; }
  [data-collapsed="true"] .prof-card { justify-content: center; padding: 4px; width: 48px; height: 48px; box-sizing: border-box;
      margin: 0 auto; border-radius: 50%; }
  [data-collapsed="true"] .prof-card img { flex: 0 0 38px; width: 38px; height: 38px; }
  [data-collapsed="true"] .prof-pop { width: 290px; right: auto; left: 14px; bottom: calc(100% + 14px); }
}
.prof { position: relative; outline: none; margin-top: 6px; }
.prof-card { display: flex; align-items: center; gap: 11px; padding: 9px 10px; border-radius: 16px; cursor: pointer;
             background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.18);
             transition: background .42s var(--out), transform .42s var(--out); }
.prof:hover .prof-card, .prof:focus-within .prof-card { background: rgba(255,255,255,.2); transform: translateY(-2px); }
.prof-card img { width: 42px; height: 42px; border-radius: 50%; object-fit: cover; border: 2px solid #f4c7b0;
                 transition: transform .63s var(--out); }
.prof:hover .prof-card img { transform: rotate(-10deg) scale(1.06); }
.prof-card b { display: block; font-size: .95rem; color: #ffffff; }
.prof-card small { display: flex; align-items: center; gap: 3px; font-size: .74rem; color: #ffe3d5; font-weight: 600; }
.prof-card small .ms { font-size: 14px; }
.prof-card > .ms { margin-left: auto; color: #f4c7b0; font-size: 20px; transition: transform .56s var(--out); }
.prof:hover .prof-card > .ms, .prof:focus-within .prof-card > .ms { transform: rotate(180deg); }
.prof-pop { position: absolute; left: 0; right: 0; bottom: calc(100% + 10px); z-index: 1000; background: #ffffff; color: var(--ink);
            border-radius: 20px; padding: 16px; box-shadow: 0 20px 44px rgba(10,30,32,.35);
            opacity: 0; visibility: hidden; transform: scale(.3); transform-origin: bottom left;
            transition: transform .59s var(--ease), opacity .4s var(--ease), visibility 0s linear .59s; }
.prof:hover .prof-pop, .prof:focus-within .prof-pop { opacity: 1; visibility: visible; transform: scale(1);
            transition: transform .59s var(--ease), opacity .4s var(--ease), visibility 0s; }
.pp-head { display: flex; align-items: center; gap: 11px; padding-bottom: 10px; border-bottom: 1px solid #e4ecea; }
.pp-head img { width: 48px; height: 48px; border-radius: 50%; object-fit: cover; border: 2px solid #84b0a9; }
.pp-head b { display: block; font-size: 1rem; color: var(--ink); }
.pp-head span { font-size: .76rem; color: var(--muted); }
.prof-pop p { font-size: .8rem; color: var(--ink); margin: 10px 0 8px 0; line-height: 1.45; }
.pp-link { display: flex; align-items: center; gap: 9px; padding: 8px 10px; margin: 5px 0; border-radius: 12px; background: #f1f6f5;
           color: var(--ink) !important; text-decoration: none !important; font-size: .78rem; font-weight: 600;
           transition: background .4s var(--out), transform .4s var(--out); word-break: break-word; }
.pp-link .ms { font-size: 18px; color: var(--teal); }
.pp-link:hover { background: #dcebe8; transform: translateX(3px); }
.pp-tips { margin-top: 10px; font-size: .76rem; color: var(--ink); line-height: 1.45; }
/* daftar dengan titik buatan sendiri (indentasi pasti, tidak menempel ke tepi panel) */
.prof-pop .pp-tips ul { list-style: none !important; margin: 6px 0 0 0 !important; padding: 0 !important; }
.prof-pop .pp-tips li { position: relative; margin: 0 0 5px 0 !important; padding: 0 0 0 16px !important; }
.prof-pop .pp-tips li::before { content: ""; position: absolute; left: 3px; top: .62em; width: 6px; height: 6px; border-radius: 50%;
    background: #84b0a9; }
.pp-credit { margin-top: 10px; padding-top: 8px; border-top: 1px solid #e4ecea; font-size: .72rem; color: var(--muted); line-height: 1.45; }
.pp-credit a { color: var(--teal) !important; font-weight: 700; }
/* ===================================================================================================
   v3 · lapisan visual: latar bergradasi lembut, kartu KPI "glass", kartu grafik solid berbayang,
   judul kartu lebih besar, dan kontras lebih tinggi untuk elemen penting.
   Prinsip: glass untuk angka kunci (sedikit teks, tebal); isi padat (grafik/tabel) tetap di kartu solid putih.
   =================================================================================================== */
:root { --ink: #132526; --muted: #3c5153; --teal: #2a676b; --teal-deep: #1f5155; --line: #d3e2df;
        --shadow-card: 0 14px 34px rgba(19,37,38,.10), 0 3px 8px rgba(19,37,38,.06);
        --shadow-lift: 0 22px 46px rgba(19,37,38,.16), 0 4px 10px rgba(19,37,38,.08); }

/* latar halaman: gradasi teal–peach yang tenang, menjadi "kaca" di balik kartu KPI */
[data-testid="stMain"] {
    background:
      radial-gradient(1100px 560px at 4% -8%, rgba(47,111,115,.30), transparent 62%),
      radial-gradient(900px 560px at 102% 2%, rgba(242,194,168,.55), transparent 60%),
      radial-gradient(900px 700px at 55% 112%, rgba(132,176,169,.22), transparent 60%),
      linear-gradient(180deg, #edf4f3 0%, #f4f7f6 100%);
    background-attachment: fixed; }

/* kartu grafik/tabel: solid putih + bayangan tetap (lebih tegas), sudut lebih bulat, ruang dalam lebih lega */
[class*="st-key-card_"] { background: #ffffff !important; border: 1px solid #d6e4e1 !important; border-radius: 20px !important;
    box-shadow: var(--shadow-card); padding: 1.15rem 1.3rem 1.05rem 1.3rem !important; }
[class*="st-key-card_"]::after { box-shadow: var(--shadow-lift); border-radius: 20px; }
[class*="st-key-card_"]:hover { border-color: #b9d1cd !important; }

/* judul kartu lebih besar dan tegas; anak judul tetap terbaca */
.chead { min-height: 56px; }
.chead h4 { font-size: 1.2rem; font-weight: 800; letter-spacing: -.012em; color: var(--ink); line-height: 1.3; }
.chead small { font-size: .84rem; color: var(--muted); margin-top: 4px; }
/* jarak judul → anak judul → petunjuk "Klik …" lebih lega (tidak menempel) */
.chead .hint { margin-top: 9px; padding: 4px 11px 4px 7px; }
.chead h4 + .hint { margin-top: 7px; }
.page-head h1 { font-size: 2.05rem; color: var(--ink); }
.page-head p { color: var(--muted); }

/* ---------- kartu KPI "glass" ---------- */
.kgrid { gap: 16px; }
.kface { border-radius: 20px; padding: 17px 18px 15px 18px; gap: 7px; min-height: 152px; }
.kfront { background: linear-gradient(140deg, rgba(255,255,255,.74) 0%, rgba(255,255,255,.42) 100%);
          border: 1px solid rgba(255,255,255,.95);
          box-shadow: 0 12px 30px rgba(19,37,38,.11), 0 2px 6px rgba(19,37,38,.06), inset 0 1px 0 rgba(255,255,255,.95);
          -webkit-backdrop-filter: blur(18px) saturate(1.5); backdrop-filter: blur(18px) saturate(1.5); }
.kfront::after { border-radius: 20px; box-shadow: var(--shadow-lift); }
.kcard:hover .kface.kfront { border-color: #ffffff; }
.kback { border-radius: 20px; background: linear-gradient(150deg, #2a676b 0%, #1f5155 100%); border-color: #1f5155;
         box-shadow: 0 12px 30px rgba(19,37,38,.18); }
.kico { width: 36px; height: 36px; border-radius: 12px; background: var(--teal); color: #ffffff;
        box-shadow: 0 6px 14px rgba(42,103,107,.28); }
.kcard.warm .kico { background: #c45a2c; color: #ffffff; box-shadow: 0 6px 14px rgba(196,90,44,.28); }
.klabel { font-size: .9rem; font-weight: 800; color: var(--ink); letter-spacing: -.005em; }
.kval { font-size: 2.1rem; font-weight: 800; color: var(--ink); letter-spacing: -.025em; }
.ksub { font-size: .8rem; color: var(--muted); }
.kdelta { font-size: .78rem; padding: 3px 10px 3px 6px; }
.kdelta.up { background: #d2eedf; color: #0e6a3f; } .kdelta.down { background: #f8d8d3; color: #a52b1f; }
.kflip { color: var(--teal-deep); font-weight: 800; }

/* kartu utama dan kartu Porsi member: bayangan tetap */
.hero { box-shadow: 0 16px 38px rgba(31,81,85,.26), 0 3px 8px rgba(31,81,85,.10); }
.peach { box-shadow: 0 14px 34px rgba(178,79,28,.14), 0 3px 8px rgba(178,79,28,.06); }

/* elemen penting lebih kontras: pilihan aktif terisi teal, ikon (?) dan petunjuk lebih pekat */
button[data-variant="segmented_control"][aria-checked="true"], button[data-variant="pills"][aria-pressed="true"] {
    background: var(--teal) !important; border-color: var(--teal) !important; color: #ffffff !important;
    box-shadow: 0 4px 12px rgba(42,103,107,.25); }
button[data-variant="segmented_control"][aria-checked="true"] p, button[data-variant="pills"][aria-pressed="true"] p,
button[data-variant="segmented_control"][aria-checked="true"] p::before, button[data-variant="pills"][aria-pressed="true"] p::before {
    color: #ffffff !important; }
button[data-variant="pills"][aria-pressed="false"] p, button[data-variant="segmented_control"][aria-checked="false"] p { color: #3c5153; }
.tip { background: #d9ebe8; color: var(--teal-deep); }
.hint { background: #e0efec; color: var(--teal-deep); }
.chip { background: rgba(255,255,255,.75); border-color: #c4dad6; color: var(--ink); }
.chip b, .chip .ms { color: var(--teal-deep); }
.fresh { background: rgba(255,255,255,.75); border-color: #c4dad6; }

/* isi kartu mengisi ruang kosong: angka membesar mengikuti lebar kartu (tidak pernah melewati tepi),
   blok angka + keterangan berada di tengah antara judul dan "Klik untuk penjelasan".
   0,8 em per karakter = lebar angka Plus Jakarta Sans ExtraBold (diukur dari tampilan asli), sehingga tidak meluber */
.kface { container-type: inline-size; }
.kmid { flex: 1 1 auto; display: flex; flex-direction: column; justify-content: center; gap: 6px; min-width: 0; padding: 4px 0; }
.kfront .kval { font-size: clamp(1.3rem, calc(100cqw / (var(--len, 6) * .8)), 2.75rem); white-space: nowrap; overflow-wrap: normal; }
.kfront .ksub { font-size: .86rem; line-height: 1.4; }
.kfront .kflip { margin-top: 4px; }

/* kartu utama: judul lebih besar, angka total sebesar mungkin tanpa masuk ke area ilustrasi sepeda.
   Pembagi 7,4 = lebar 9 karakter angka (mis. 1.041.566) dalam Plus Jakarta Sans ExtraBold ≈ 7,1 em, ditambah ruang aman */
.hero-label { font-size: 1.22rem; font-weight: 800; letter-spacing: -.01em; }
.hero-period { font-size: .92rem; margin-top: 4px; }
.hero-value { font-size: clamp(2.8rem, calc((100cqw - min(34cqw, 290px) - 8px) / 7.4), 110px); line-height: .95; margin: 10px 0 14px 0; }
/* tiga blok isi: judul di atas, angka 25px di bawah judul, rata-rata/pendapatan menempel di bawah kartu.
   Pada kartu selebar ±750px jaraknya: atas 26, judul→angka 16, angka→rata-rata ±38, bawah 28 (diukur di Streamlit) */
.hero-text { justify-content: flex-start; gap: 0; }
.hero-text .hero-value { margin-top: 16px; }                    /* judul → angka: 16px, angka lebih dekat ke atas */
.hero-text .hero-stats { margin-top: auto; padding-top: 12px; }  /* rata-rata/pendapatan di bawah, min. 12px dari angka */
.hero-value { margin: 0; }
.hero-stats { margin-top: 0; }

/* kartu Porsi member: dua baris (member / casual) berukuran lebih besar agar mengisi ruang */
.peach-value { font-size: clamp(2.6rem, 3.6vw, 3.3rem); }
.peach-split { display: grid; gap: 7px; margin: 6px 0 16px 0; font-size: 1rem; color: #3b2d25; line-height: 1.3; }
.peach-split b { font-size: 1.12rem; font-weight: 800; color: var(--ink); margin-right: 3px; }
.peach-split i { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 8px; vertical-align: 1px; }

@media print {
  [data-testid="stMain"] { background: #ffffff !important; }
  .kfront { background: #ffffff !important; backdrop-filter: none !important; border: 1px solid #d3e2df !important; }
  [class*="st-key-card_"] { box-shadow: none !important; }
}
</style>
"""


PRINT_JS = """<script>
(function () {
  if (window.__hrUI) return; window.__hrUI = true;

  // ---------- cetak: perkecil konten agar grafik selebar layar muat di kertas A4 landscape ----------
  window.addEventListener('beforeprint', function () {
    var m = document.querySelector('[data-testid="stMainBlockContainer"]');
    if (!m) return;
    var w = m.getBoundingClientRect().width - 2 * parseFloat(getComputedStyle(m).paddingLeft || 0);
    document.documentElement.style.setProperty('--print-zoom', Math.min(1, 1040 / Math.max(w, 1)).toFixed(3));
  });

  // ---------- gelembung (?) tidak tertutup sidebar dan tidak keluar layar ----------
  // Saat disorot, ikon (?) membesar 1,12x (lihat CSS .tip:hover) dan gelembung di dalamnya ikut membesar dari titik
  // tengah ikon. Posisi gelembung dihitung dengan memperhitungkan skala itu, lalu dijepit di antara tepi kanan sidebar
  // dan tepi kanan layar, sehingga selalu utuh di kartu paling kiri, layar sempit, maupun saat zoom browser besar.
  var HOVER_SCALE = 1.12;
  function fitBubble(t) {
    var b = t.querySelector('.bubble'); if (!b) return;
    b.style.left = ''; b.style.right = ''; b.style.width = '';
    var s = HOVER_SCALE;
    var sb = document.querySelector('[data-testid="stSidebar"]');
    var minX = (sb ? Math.max(0, sb.getBoundingClientRect().right) : 0) + 8;
    var maxX = document.documentElement.clientWidth - 8;
    var rr = t.getBoundingClientRect(), cx = rr.left + rr.width / 2;   // titik tengah tidak berubah oleh skala
    var wt = t.offsetWidth;                                           // lebar ikon tanpa skala
    var w0 = b.offsetWidth || 290;
    var w = Math.min(w0, Math.max(160, (maxX - minX) / s));
    var opensRight = t.classList.contains('left');                   // .left = gelembung membuka ke kanan dari ikon
    var x = opensRight ? -8 : wt + 8 - w;                             // posisi bawaan (koordinat lokal ikon)
    var vis = cx + s * (x - wt / 2);                                  // tepi kiri gelembung yang terlihat
    var fixed = Math.min(Math.max(vis, minX), maxX - s * w);
    if (Math.abs(fixed - vis) < 1 && w === w0) return;                // posisi bawaan sudah aman
    b.style.width = w + 'px';
    b.style.right = 'auto';
    b.style.left = ((fixed - cx) / s + wt / 2) + 'px';
  }
  function tipOf(e) { return e.target && e.target.closest ? e.target.closest('.tip') : null; }
  document.addEventListener('mouseover', function (e) {
    var t = tipOf(e); if (t && !(e.relatedTarget && t.contains(e.relatedTarget))) fitBubble(t);
  }, true);
  document.addEventListener('focusin', function (e) { var t = tipOf(e); if (t) fitBubble(t); }, true);

  // ---------- hover grafik: kartu tooltip melayang + batang/garis lain meredup ----------
  var tip = document.createElement('div');
  tip.className = 'hr-tt';
  document.body.appendChild(tip);
  var hideTimer = null;

  function pointColor(p) {
    if (!p || !p.fullData) return '';
    var m = p.fullData.marker || {}, c = m.color;
    if (Array.isArray(c)) c = c[p.pointNumber];
    if (typeof c !== 'string' && p.fullData.line) c = p.fullData.line.color;
    return typeof c === 'string' ? c : '';
  }
  function lines(gd, pts) {
    // ambil isi tooltip bawaan Plotly (sudah diformat oleh hovertemplate) lalu tampilkan sebagai kartu HTML
    var out = [];
    gd.querySelectorAll('.hoverlayer .hovertext').forEach(function (h, i) {
      var color = pointColor((pts || [])[i]);
      var rows = [];
      h.querySelectorAll('text.nums tspan.line').forEach(function (t) { rows.push(t.textContent); });
      if (!rows.length) { var t = h.querySelector('text.nums'); if (t) rows.push(t.textContent); }
      var name = h.querySelector('text.name');
      out.push({color: color, rows: rows, name: name ? name.textContent : ''});
    });
    return out;
  }
  function esc(s) { return String(s).replace(/[&<>]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]; }); }
  function render(items) {
    return items.map(function (it) {
      var head = it.rows[0] || '';
      var rest = it.rows.slice(1).map(function (r) { return '<div>' + esc(r) + '</div>'; }).join('');
      var dot = it.color ? '<i style="background:' + it.color + '"></i>' : '';
      var nm = it.name ? '<span class="nm">' + esc(it.name) + '</span>' : '';
      return '<div class="it"><div class="hd">' + dot + '<b>' + esc(head) + '</b>' + nm + '</div>' + rest + '</div>';
    }).join('');
  }
  function place(e) {
    var r = tip.getBoundingClientRect(), x = e.clientX + 16, y = e.clientY - r.height - 14;
    if (x + r.width > innerWidth - 8) x = e.clientX - r.width - 16;
    if (y < 8) y = e.clientY + 18;
    tip.style.transform = 'translate3d(' + Math.round(x) + 'px,' + Math.round(y) + 'px,0)';
  }
  function dim(gd, pts) {
    var full = gd._fullData || [];
    var bars = full.filter(function (t) { return t.type === 'bar'; }).map(function (t) { return t.index; });
    var scat = full.filter(function (t) { return t.type === 'scatter'; }).map(function (t) { return t.index; });
    var hovered = {};
    pts.forEach(function (p) { hovered[p.curveNumber + ':' + p.pointNumber] = 1; hovered['c' + p.curveNumber] = 1; });
    gd.querySelectorAll('.barlayer .trace.bars').forEach(function (tr, k) {
      var cn = bars[k];
      tr.querySelectorAll('.point').forEach(function (pt, i) {
        pt.classList.toggle('hr-dim', !hovered[cn + ':' + i]);
        pt.classList.toggle('hr-on', !!hovered[cn + ':' + i]);
      });
    });
    var lineTraces = gd.querySelectorAll('.scatterlayer .trace.scatter');
    if (lineTraces.length > 1) {
      lineTraces.forEach(function (tr, k) { tr.classList.toggle('hr-dim', !hovered['c' + scat[k]]); });
    }
  }
  // kotak penanda (segi empat) yang melompat ke titik/sel yang dibaca: kolom vertikal untuk grafik garis/titik,
  // kotak sel untuk heatmap. Diagram batang tidak memakainya (batangnya sendiri sudah disorot).
  function band(gd, pts) {
    var p = pts && pts[0];
    if (!p || !p.bbox || !p.fullData || p.fullData.type !== 'heatmap') { hideBand(gd); return; }
    var host = gd.querySelector('.svg-container');
    if (!host) return;
    if (!gd.__band || !gd.__band.isConnected) {
      gd.__band = document.createElement('div'); gd.__band.className = 'hr-band'; host.appendChild(gd.__band);
    }
    var el = gd.__band, size = gd._fullLayout._size, left, top, w, h;
    if (p.fullData.type === 'heatmap') {
      left = p.bbox.x0; top = p.bbox.y0; w = p.bbox.x1 - p.bbox.x0; h = p.bbox.y1 - p.bbox.y0;
      el.classList.add('cell');
    } else {
      var cx = (p.bbox.x0 + p.bbox.x1) / 2, gap = Infinity;
      var xs = (gd.calcdata[p.curveNumber] || []).map(function (c) { return p.xaxis.c2p(c.x); })
               .filter(function (v) { return isFinite(v); }).sort(function (a, b) { return a - b; });
      for (var i = 1; i < xs.length; i++) { var d = xs[i] - xs[i - 1]; if (d > .5 && d < gap) gap = d; }
      w = isFinite(gap) ? Math.max(14, Math.min(gap * .9, 90)) : 28;
      left = cx - w / 2; top = size.t; h = size.h;
      el.classList.remove('cell');
    }
    el.style.width = w + 'px'; el.style.height = h + 'px';
    el.style.transform = 'translate3d(' + left + 'px,' + top + 'px,0)';
    el.classList.add('show');
  }
  function hideBand(gd) { if (gd.__band) gd.__band.classList.remove('show'); }
  function undim(gd) { hideBand(gd); gd.querySelectorAll('.hr-dim, .hr-on').forEach(function (el) { el.classList.remove('hr-dim', 'hr-on'); }); }

  function attach(gd) {
    if (gd.__hr || typeof gd.on !== 'function') return;
    gd.__hr = true;
    gd.classList.add('hr-chart');
    gd.on('plotly_hover', function (ev) {
      clearTimeout(hideTimer);
      var unified = ((gd._fullLayout || {}).hovermode || '').indexOf('unified') >= 0;
      gd.classList.toggle('hr-unified', unified);
      if (unified) { tip.classList.remove('show'); return; }   // grafik garis memakai kotak gabungan + garis titik-titik
      requestAnimationFrame(function () {
        var items = lines(gd, ev.points);
        if (!items.length) return;
        tip.innerHTML = render(items);
        tip.classList.add('show');
        if (ev.event) place(ev.event);
        dim(gd, ev.points || []);
        band(gd, ev.points || []);
      });
    });
    gd.on('plotly_unhover', function () {
      undim(gd);
      hideTimer = setTimeout(function () { tip.classList.remove('show'); }, 60);
    });
    gd.addEventListener('mousemove', function (e) { if (tip.classList.contains('show')) place(e); });
    gd.addEventListener('mouseleave', function () { undim(gd); tip.classList.remove('show'); });
  }
  function scan() { document.querySelectorAll('.js-plotly-plot').forEach(attach); }
  new MutationObserver(function () { scan(); }).observe(document.body, {childList: true, subtree: true});
  setInterval(scan, 1500);
  scan();
})();
</script>"""


def apply_theme():
    css = (CSS.replace('__EASE__', EASE).replace('__UP__', UP).replace('__DOWN__', DOWN)
           .replace('__WHEEL__', svg_uri('wheel.svg')))
    st.markdown(css, unsafe_allow_html=True)
    _inject_js(PRINT_JS)


def _inject_js(script_html):
    """Jalankan JavaScript di halaman utama dashboard.

    st.html tidak menjalankan <script> di semua versi Streamlit, jadi skrip dimasukkan lewat iframe komponen
    (setinggi 0) yang menambahkan elemen <script> ke dokumen induk. Skrip dijaga dengan penanda global sehingga
    hanya berjalan sekali per tab, walaupun halaman dirender ulang."""
    import json
    import streamlit.components.v1 as components
    code = script_html.replace('<script>', '').replace('</script>', '')
    loader = ('<script>(function(){try{var d=window.parent.document;if(window.parent.__hrUI)return;'
              'var s=d.createElement("script");s.textContent=' + json.dumps(code).replace('</', '<\\/') + ';'
              'd.head.appendChild(s);}catch(e){console.warn("HudsonRide UI script", e);}})();</script>')
    components.html(loader, height=0)


# ------------------------------------------------------------------ komponen kecil
def tip(text, cls=''):
    """Ikon (?) kecil; gelembung info muncul saat disorot, diketuk (mobile), atau difokus dengan Tab."""
    return f'<span class="tip {cls}" tabindex="0" aria-label="Info">?<span class="bubble">{text}</span></span>'


def explain(isi, baca=None, catatan=None):
    """Isi gelembung (?) kartu dalam bahasa sehari-hari: apa isinya, cara membacanya, dan catatan bila perlu.
    Setiap bagian boleh berupa list/tuple: tiap butir tampil di baris sendiri (mis. satu istilah per baris)."""
    def body(v):
        # teks biasa dipecah per kalimat agar setiap penjelasan mulai di baris baru
        items = v if isinstance(v, (list, tuple)) else re.split(r'(?<=[.!?)])\s+(?=[A-Z<])', v)
        return ''.join(f'<span class="ln">{x}</span>' for x in items if x)
    out = f'<span class="bx"><b>Apa ini?</b> {body(isi)}</span>'
    if baca:
        out += f'<span class="bx"><b>Cara membaca</b> {body(baca)}</span>'
    if catatan:
        out += f'<span class="bx"><b>Catatan</b> {body(catatan)}</span>'
    return out


def card(name):
    """Kartu berbingkai bawaan Streamlit dengan animasi muncul dan efek terangkat (lihat CSS st-key-card_).
    height='stretch': kartu yang berdampingan dalam satu baris kolom sama tinggi."""
    try:
        return st.container(border=True, key=f'card_{name}', height='stretch')
    except TypeError:   # Streamlit lama tanpa height='stretch'
        return st.container(border=True, key=f'card_{name}')


def card_head(title, info=None, sub=None, hint=None):
    """Judul kartu grafik + ikon (?) berisi penjelasan (menggantikan caption panjang di bawah grafik)."""
    right = tip(info) if info else ''
    sub_html = f'<small>{sub}</small>' if sub else ''
    hint_html = (f'<span class="hint"><span class="ms">touch_app</span>{esc(hint)}</span>' if hint else '')
    st.markdown(f'<div class="chead"><div><h4>{esc(title)}</h4>{sub_html}{hint_html}</div>{right}</div>',
                unsafe_allow_html=True)


class _CtrlRow:
    """Wadah kontrol rata kanan; ikon (?) ditambahkan paling kanan saat blok `with` selesai."""

    def __init__(self, box, info):
        self.box, self.info = box, info

    def __enter__(self):
        self.box.__enter__()
        return self.box

    def __exit__(self, *exc):
        if self.info and exc[0] is None:
            st.markdown(tip(self.info), unsafe_allow_html=True, width='content')
        return self.box.__exit__(*exc)


def card_top(title, info=None, sub=None, hint=None):
    """Kepala kartu yang memiliki kontrol (mis. Bulan/Hari/Jam): judul di kiri, lalu kontrol dan ikon (?) rata kanan.
    Pakai: `with ui.card_top(...):` lalu render widget kontrol di dalamnya."""
    head, ctrl = st.columns([6, 5], vertical_alignment='center', gap='small')
    with head:
        card_head(title, sub=sub, hint=hint)
    with ctrl:
        box = st.container(horizontal=True, horizontal_alignment='right', vertical_alignment='center', gap='small')
    return _CtrlRow(box, info)


def header(title, question):
    """Judul halaman (kiri). Tombol Filter dirender oleh filters.panel() di kolom kanan."""
    fresh = st.session_state.get('fresh_label')
    badge = (f'<span class="fresh"><span class="ms">update</span>Data diperbarui <b>{esc(fresh)}</b></span>' if fresh else '')
    st.markdown(f'<div class="page-head"><h1>{esc(title)}</h1><p>{esc(question)}</p>{badge}</div>',
                unsafe_allow_html=True)


def empty(msg='Tidak ada data untuk kombinasi filter ini. Buka tombol Filter dan perluas pilihan.'):
    st.warning(msg, icon=':material/search_off:')


# ------------------------------------------------------------------ definisi KPI (gelembung info dan sisi belakang kartu)
# d = definisi singkat (gelembung ?), f = cara hitung, s = sumber, n = catatan (opsional)
KPI = {
    'Total perjalanan': dict(d='Banyaknya perjalanan sepeda pada filter aktif.',
                             f='COUNT perjalanan', s='mart.trip_daily (dw.fact_trip)'),
    'Rata-rata per hari': dict(d='Rata-rata perjalanan dalam satu hari.',
                               f='Total perjalanan ÷ jumlah tanggal pada filter', s='mart.trip_daily'),
    'Estimasi pendapatan': dict(d='Perkiraan pendapatan dari tarif Citi Bike 2024, bukan pendapatan aktual.',
                                f='Jumlah estimated_revenue (aturan T7)', s='mart.trip_daily',
                                n='Tarif: biaya buka kunci + biaya per menit sesuai tipe pengguna dan jenis sepeda.'),
    'Porsi member': dict(d='Bagian perjalanan yang dilakukan member berlangganan.',
                         f='Perjalanan member ÷ total perjalanan', s='mart.trip_daily'),
    'Stasiun defisit': dict(d='Banyaknya stasiun yang cenderung kehabisan sepeda: sepeda yang diambil lebih banyak daripada yang dikembalikan.',
                            f='Jumlah stasiun dengan net flow < 0', s='mart.station_hourly'),
    'Stasiun aktif': dict(d='Banyaknya stasiun yang dipakai minimal sekali (ada sepeda diambil atau dikembalikan) pada periode dan kota terpilih.',
                          f='Jumlah stasiun dengan keberangkatan atau kedatangan > 0', s='mart.station_hourly'),
    'Total keberangkatan': dict(d='Banyaknya sepeda yang diambil dari semua stasiun, sama dengan banyaknya perjalanan yang dimulai.',
                                f='SUM keberangkatan', s='mart.station_hourly'),
    'Defisit terbesar': dict(d='Stasiun yang paling kekurangan sepeda. Contoh −120: selama periode ini 120 sepeda lebih banyak diambil daripada dikembalikan.',
                             f='Net flow paling negatif (kedatangan − keberangkatan)', s='mart.station_hourly',
                             n='Angka negatif = sepeda perlu diantar ke stasiun ini.'),
    'Per jam saat cerah': dict(d='Rata-rata banyaknya perjalanan dalam satu jam saat cuaca cerah atau berawan.',
                               f='Perjalanan ÷ jumlah jam cerah/berawan', s='mart.weather_hourly (NOAA)'),
    'Per jam saat hujan ringan': dict(d='Rata-rata banyaknya perjalanan dalam satu jam saat hujan ringan.',
                                      f='Perjalanan ÷ jumlah jam hujan ringan', s='mart.weather_hourly (NOAA)'),
    'Pengaruh hujan ringan': dict(
        d='Seberapa berubah jumlah perjalanan saat hujan ringan dibanding saat cerah pada jam yang sama. Contoh −40% = perjalanan turun 40%.',
        f='Per jam hujan ÷ per jam cerah pada jam yang sama (dibobot jumlah jam hujan) − 1',
        s='mart.weather_hourly (NOAA)',
        n='Dibandingkan per jam yang sama karena malam hari lebih sering cerah dan sepi; '
          'tanpa penyesuaian ini hujan tampak "menaikkan" perjalanan.'),
    'Selisih libur vs hari kerja': dict(d='Seberapa ramai hari libur dibanding hari kerja biasa. Contoh −20% = hari libur 20% lebih sepi.',
                                        f='(rata-rata hari libur − rata-rata hari kerja) ÷ rata-rata hari kerja',
                                        s='mart.trip_daily'),
    'Pendapatan member': dict(d='Estimasi pendapatan dari perjalanan member.', f='Jumlah estimated_revenue member',
                              s='mart.trip_daily'),
    'Pendapatan casual': dict(d='Estimasi pendapatan dari pengguna sekali jalan (casual).',
                              f='Jumlah estimated_revenue casual', s='mart.trip_daily'),
    'Rata-rata per perjalanan': dict(d='Estimasi pendapatan rata-rata untuk satu perjalanan.',
                                     f='Estimasi pendapatan ÷ total perjalanan', s='mart.trip_daily'),
    'Rute aktif': dict(d='Pasangan stasiun asal–tujuan yang dilalui minimal satu perjalanan.',
                       f='Jumlah pasangan asal–tujuan dengan perjalanan > 0', s='mart.route_monthly',
                       n='Memakai bulan penuh; filter jenis sepeda dan jenis hari tidak berlaku.'),
    'Pemeriksaan kualitas data lolos': dict(d='Berapa pemeriksaan otomatis yang lolos saat data terakhir kali diperbarui.',
                                            f='Pemeriksaan lolos ÷ semua pemeriksaan', s='sql/03_dq_checks.sql'),
    'Status pembaruan data terakhir': dict(d='Apakah proses pembaruan data (ETL) terakhir berhasil.',
                                    f='Status di audit.etl_run', s='mart.etl_run_history'),
    'Data mentah': dict(d='Banyaknya data perjalanan di 12 file asli Citi Bike sebelum dibersihkan.', f='Baris keluar tahap E1',
                         s='mart.etl_step_latest'),
    'Data dibuang': dict(d='Data perjalanan yang dibuang karena tidak lolos pemeriksaan, misalnya durasi kurang dari 1 menit atau stasiun kosong.',
                          f='Jumlah baris ditolak tahap T1–T8', s='mart.etl_step_latest',
                          n='T6–T8 adalah aturan pembentukan kolom, bukan penolakan baris.'),
    'Data bersih tersimpan': dict(d='Banyaknya data perjalanan bersih yang disimpan di gudang data dan dipakai dashboard.', f='Baris keluar tahap L1',
                               s='mart.etl_step_latest'),
}

# p = paragraf penjelas di sisi belakang kartu KPI (v3): pendek, tanpa nama tabel; sumber ditulis dengan bahasa sehari-hari
for _k, _p in {
    'Total perjalanan': 'Jumlah perjalanan sepeda sesuai filter yang dipilih. Data: rekap perjalanan per hari.',
    'Rata-rata per hari': 'Total perjalanan dibagi jumlah hari pada periode terpilih. Data: rekap perjalanan per hari.',
    'Estimasi pendapatan': 'Perkiraan dari tarif Citi Bike 2024, bukan uang yang benar-benar diterima. Data: rekap perjalanan per hari.',
    'Porsi member': 'Persentase perjalanan oleh member berlangganan; sisanya pengguna casual. Data: rekap perjalanan per hari.',
    'Stasiun defisit': 'Stasiun yang sepedanya lebih banyak diambil daripada dikembalikan, jadi mudah kehabisan. Data: rekap tiap stasiun per jam.',
    'Stasiun aktif': 'Stasiun yang dipakai minimal sekali untuk mengambil atau mengembalikan sepeda. Data: rekap tiap stasiun per jam.',
    'Total keberangkatan': 'Jumlah sepeda yang diambil dari semua stasiun pada periode terpilih. Data: rekap tiap stasiun per jam.',
    'Defisit terbesar': 'Stasiun yang paling kekurangan sepeda; −120 berarti 120 sepeda lebih banyak diambil daripada dikembalikan. Data: rekap tiap stasiun per jam.',
    'Per jam saat cerah': 'Rata-rata perjalanan dalam satu jam saat cerah atau berawan. Data: cuaca dan perjalanan per jam.',
    'Per jam saat hujan ringan': 'Rata-rata perjalanan dalam satu jam saat hujan ringan. Data: cuaca dan perjalanan per jam.',
    'Pengaruh hujan ringan': 'Perubahan perjalanan saat hujan ringan dibanding cerah pada jam yang sama; −40% berarti turun 40%. Data: cuaca dan perjalanan per jam.',
    'Selisih libur vs hari kerja': 'Seberapa ramai hari libur dibanding hari kerja; −20% berarti hari libur 20% lebih sepi. Data: rekap perjalanan per hari.',
    'Pendapatan member': 'Estimasi pendapatan dari perjalanan member berlangganan. Data: rekap perjalanan per hari.',
    'Pendapatan casual': 'Estimasi pendapatan dari pengguna sekali jalan atau harian. Data: rekap perjalanan per hari.',
    'Rata-rata per perjalanan': 'Estimasi pendapatan dibagi jumlah perjalanan. Data: rekap perjalanan per hari.',
    'Rute aktif': 'Pasangan stasiun asal–tujuan yang dilalui minimal sekali, dihitung per bulan penuh. Data: rekap rute per bulan.',
    'Pemeriksaan kualitas data lolos': 'Pemeriksaan otomatis yang lolos saat data terakhir diperbarui. Data: hasil pemeriksaan otomatis.',
    'Status pembaruan data terakhir': 'Apakah proses pembaruan data terakhir berhasil. Data: catatan setiap pembaruan data.',
    'Data mentah': 'Jumlah data perjalanan di 12 file asli Citi Bike sebelum dibersihkan. Data: catatan pembaruan terakhir.',
    'Data dibuang': 'Data perjalanan yang tidak lolos pemeriksaan, misalnya durasi di bawah 1 menit. Data: catatan pembaruan terakhir.',
    'Data bersih tersimpan': 'Data perjalanan bersih yang disimpan dan dipakai seluruh dashboard. Data: catatan pembaruan terakhir.',
}.items():
    KPI[_k]['p'] = _p


def kpi_info(key):
    k = KPI.get(key, {})
    return k.get('d', '')


def kpis(items):
    """Baris kartu KPI (maks. 5 per halaman), tinggi sama dalam satu baris.

    items: dict(label, value, icon, sub=None, info=None, sign=None, delta=None, warm=False)
      sign  : angka bertanda; >0 hijau dengan panah naik, <0 merah dengan panah turun (temuan CK-1)
      delta : teks pada pil berwarna (mis. '+3,2%'); bila kosong, nilai utama yang diberi warna
    Klik kartu untuk membaliknya (satu paragraf penjelas); klik lagi untuk kembali."""
    cards = []
    # ukuran angka seragam dalam satu baris: mengikuti angka terpanjang agar semua muat tanpa menyentuh tepi kartu
    longest = max([len(str(it['value'])) + (1 if it.get('delta') is None and it.get('sign') not in (None, 0)
                                            and not pd.isna(it.get('sign')) else 0) for it in items] + [4])
    for i, it in enumerate(items):
        key = it.get('info') or it['label']
        k = KPI.get(key, {})
        sign = it.get('sign')
        tone = '' if sign is None or pd.isna(sign) or sign == 0 else ('up' if sign > 0 else 'down')
        arrow = {'up': 'arrow_upward', 'down': 'arrow_downward'}.get(tone, 'remove')
        if it.get('delta') is not None:
            delta = f'<span class="kdelta {tone or "flat"}"><span class="ms">{arrow}</span>{esc(it["delta"])}</span>'
            val_cls = ''
        else:
            delta = ''
            val_cls = tone
        val_icon = (f'<span class="ms" style="font-size:.8em;vertical-align:-.06em">{arrow}</span>'
                    if val_cls in ('up', 'down') else '')
        sub = f'<div class="ksub">{esc(it["sub"])}</div>' if it.get('sub') else ''
        text, _, src = (k.get('p') or k.get('d', '')).partition(' Data: ')
        back = f'<p>{esc(text)}' + (f' <span class="ksrc">Data: {esc(src)}</span>' if src else '') + '</p>'
        warm = ' warm' if it.get('warm') else ''
        cards.append(
            f'<label class="kcard{warm}" style="--i:{i}"><input type="checkbox" aria-label="Balik kartu {esc(it["label"])}">'
            f'<div class="kinner">'
            f'<div class="kface kfront"><div class="ktop"><span class="kico"><span class="ms">{esc(it["icon"])}</span></span>'
            f'<span class="klabel">{esc(it["label"])}</span>{tip(esc(k.get("d", "")))}</div>'
            f'<div class="kmid"><div class="kval {val_cls}">'
            f'{val_icon}{esc(it["value"])}</div>{delta}{sub}</div>'
            f'<span class="kflip"><span class="ms">cached</span>Klik untuk penjelasan</span></div>'
            f'<div class="kface kback"><div class="ktop"><span class="klabel">{esc(it["label"])}</span></div>{back}'
            f'<span class="kflip"><span class="ms">cached</span>Klik untuk kembali</span></div>'
            f'</div></label>')
    st.markdown(f'<div class="kgrid" style="--n:{len(items)}; --len:{longest}">{"".join(cards)}</div>',
                unsafe_allow_html=True)


def gauge(value, color=TEAL_DARK, track='#ffffff'):
    """Setengah lingkaran 0–100% sebagai SVG; terisi dengan animasi saat halaman dibuka."""
    v = max(0.0, min(100.0, float(value or 0)))
    r, cx, cy = 42, 50, 50
    length = math.pi * r
    arc = f'M {cx - r} {cy} A {r} {r} 0 0 1 {cx + r} {cy}'
    return (f'<svg class="gauge" viewBox="0 0 100 56" width="120" height="68" aria-label="{v:.0f} persen">'
            f'<path d="{arc}" fill="none" stroke="{track}" stroke-width="10" stroke-linecap="round"/>'
            f'<path class="fill" d="{arc}" fill="none" stroke="{color}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{length * v / 100:.1f} {length:.1f}"/></svg>')


# ------------------------------------------------------------------ plotly
# Grafik tanpa toolbar (zoom/geser/layar penuh dihapus): roda mouse tetap menggulir halaman dan seret tidak
# men-zoom. Hanya peta (hr/mapview.py) yang punya tombol zoom.
PLOT_CONFIG = {'displaylogo': False, 'scrollZoom': False, 'displayModeBar': False, 'showTips': False, 'locale': 'id'}


def style(fig, height=340, legend=True, hover='closest'):
    types = {getattr(t, 'type', None) for t in getattr(fig, 'data', ())}
    # garis/titik: tooltip satu per titik + garis bantu titik-titik vertikal & horizontal yang membentuk tanda +
    crosshair = hover == 'closest' and bool(types) and not types & {'bar', 'heatmap'}
    fig.update_layout(
        template='plotly_white', height=height, separators=',.',
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        title=None,
        # legenda di kiri atas area plot; judul grafik ada di kartu (HTML), sehingga tidak ada teks bertumpuk
        margin=dict(l=6, r=22, t=40 if legend else 12, b=6),
        font=dict(family='Plus Jakarta Sans, Segoe UI, sans-serif', size=13, color=INK),
        hoverlabel=dict(font=dict(size=13, color=INK, family='Plus Jakarta Sans, Segoe UI, sans-serif'),
                        bgcolor='#ffffff', bordercolor=TEAL_LIGHT, align='left'),
        showlegend=legend,
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='left', x=0, title_text='',
                    itemclick='toggle', itemdoubleclick='toggleothers', font=dict(size=12, color=INK)),
        barcornerradius=6,
        transition=dict(duration=650, easing='cubic-in-out'),
        hovermode=hover, hoverdistance=40, spikedistance=40,
        modebar=dict(bgcolor='rgba(255,255,255,0.96)', color='#64777a', activecolor=TEAL_DARK),
        dragmode=False,
    )
    axis = dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, automargin=True,
                title_font=dict(size=12, color=MUTED), tickfont=dict(size=12, color=INK),
                showspikes=False)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if crosshair:
        # garis bantu tipis & samar melintang di titik yang disorot (vertikal + horizontal = tanda +)
        spike = dict(showspikes=True, spikemode='across', spikesnap='data', spikedash='dot', spikethickness=1,
                     spikecolor='rgba(31,45,46,0.45)')
        fig.update_xaxes(**spike)
        fig.update_yaxes(**spike)
    _widen_bars(fig)
    _wrap_category_ticks(fig)
    return fig


def _wrap_label(text, width=9):
    """'Cerah/berawan' -> 'Cerah/<br>berawan', 'Hujan ringan' -> 'Hujan<br>ringan' (label panjang jadi 2 baris)."""
    t = str(text)
    if len(t) <= width:
        return t
    if '/' in t:
        a, b = t.split('/', 1)
        return f'{a}/<br>{b}'
    if ' ' in t:
        a, b = t.split(' ', 1)
        return f'{a}<br>{b}'
    return t


def _wrap_category_ticks(fig):
    """Label kategori di sumbu x yang panjang dipecah dua baris dan ditulis datar (tidak miring/bertabrakan)."""
    cats = []
    for t in getattr(fig, 'data', ()):
        if getattr(t, 'type', None) != 'bar' or getattr(t, 'orientation', None) == 'h':
            continue
        xs = t.x if t.x is not None else []
        if not all(isinstance(v, str) for v in xs):
            return
        cats += [v for v in xs if v not in cats]
    if cats and any(len(c) > 9 for c in cats):
        fig.update_xaxes(tickmode='array', tickvals=cats, ticktext=[_wrap_label(c) for c in cats], tickangle=0)
        # Plotly memakai ticktext (yang sudah dipecah 2 baris) untuk %{x} di tooltip, sehingga nama kategori ikut
        # terpecah dan hanya separuhnya tebal. Tooltip diarahkan ke nama asli lewat hovertext.
        for t in fig.data:
            if getattr(t, 'type', None) == 'bar' and getattr(t, 'orientation', None) != 'h':
                t.update(hovertext=list(t.x))
                if t.hovertemplate:
                    t.update(hovertemplate=t.hovertemplate.replace('%{x}', '%{hovertext}'))


def _widen_bars(fig):
    """Batang lebih lebar. px.bar dengan color = kategori sumbu membuat satu trace per kategori, dan Plotly
    menyiapkan slot berdampingan untuk setiap trace sehingga tiap batang menjadi kurus. Bila kategori antar-trace
    tidak saling beririsan (mis. warna per jenis hari atau per cuaca), slot itu dihapus sehingga batang memenuhi
    lebarnya. Grafik bertumpuk/berkelompok (kategori sama di beberapa trace) tidak diubah."""
    bars = [t for t in getattr(fig, 'data', ()) if getattr(t, 'type', None) == 'bar']
    fig.update_layout(bargap=0.28)
    for t in bars:
        t.update(textfont=dict(size=12))
    if len(bars) < 2:
        return
    seen, disjoint = set(), True
    for t in bars:
        cats = getattr(t, 'y' if t.orientation == 'h' else 'x')
        cats = {str(c) for c in (cats if cats is not None else [])}
        if seen & cats:
            disjoint = False
            break
        seen |= cats
    if disjoint:
        for t in bars:
            t.update(offsetgroup='', alignmentgroup='')
        fig.update_layout(barmode='relative')


def chart(fig, height=340, legend=True, key=None, on_select=None, hover='closest'):
    """Grafik Plotly. on_select (callback) membuat titik/batang dapat diklik untuk drill-down."""
    kw = {}
    if on_select is not None:
        kw = dict(key=key, on_select=on_select, selection_mode='points')
    elif key:
        kw = dict(key=key)
    return st.plotly_chart(style(fig, height, legend, hover), width='stretch', theme=None, config=PLOT_CONFIG, **kw)


def picked(key):
    """Titik pertama yang diklik pada grafik/tabel (dari session_state widget), atau None."""
    ev = st.session_state.get(key)
    try:
        pts = ev['selection']['points']
    except (KeyError, TypeError):
        try:
            pts = ev.selection.points
        except AttributeError:
            return None
    return pts[0] if pts else None


# ------------------------------------------------------------------ unduhan Excel
def to_xlsx(df, sheet='Data', money_cols=(), title=None):
    """DataFrame -> .xlsx: header tebal berwarna, lebar kolom otomatis, baris judul dibekukan, filter kolom.
    Menggantikan CSV v1 yang terbaca satu kolom di Excel berlokal Indonesia (temuan RP-2)."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    buf = io.BytesIO()
    start = 2 if title else 0
    with pd.ExcelWriter(buf, engine='openpyxl') as xw:
        df.to_excel(xw, index=False, sheet_name=sheet[:31], startrow=start)
        ws = xw.sheets[sheet[:31]]
        if title:
            ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=12, color='1F2D2E')
        hdr = start + 1
        for c in range(1, df.shape[1] + 1):
            cell = ws.cell(row=hdr, column=c)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='2F6F73')
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for c, col in enumerate(df.columns, start=1):
            letter = get_column_letter(c)
            values = [str(col)] + [str(v) for v in df[col].head(500)]
            ws.column_dimensions[letter].width = min(max(len(v) for v in values) + 3, 48)
            if pd.api.types.is_numeric_dtype(df[col]):
                fmt = ('"$"#,##0.00' if col in money_cols else
                       ('#,##0' if pd.api.types.is_integer_dtype(df[col]) else '#,##0.0'))
                for r in range(hdr + 1, hdr + 1 + len(df)):
                    ws.cell(row=r, column=c).number_format = fmt
        ws.freeze_panes = ws.cell(row=hdr + 1, column=1)
        ws.auto_filter.ref = f'A{hdr}:{get_column_letter(df.shape[1])}{hdr + len(df)}'
    return buf.getvalue()


def download(df, name, label='Unduh tabel (Excel)', money_cols=(), title=None):
    st.download_button(label, to_xlsx(df, money_cols=money_cols, title=title), file_name=name,
                       mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                       icon=':material/download:', type='tertiary', on_click='ignore')


def keep(key, options, default):
    """Pastikan nilai widget yang tersimpan masih valid setelah filter berubah (mencegah error widget)."""
    if st.session_state.get(key) not in list(options):
        st.session_state[key] = default


def keep_date(key, lo, hi, default):
    v = st.session_state.get(key)
    if v is None or not (lo <= v <= hi):
        st.session_state[key] = default
