"""Filter per halaman (v2): tombol "Filter" di kanan atas setiap halaman membuka panel kecil (st.popover).

Alasan (HE G05/G06, SUS R01/R08/R12): di v1 filter global memenuhi sidebar, jauh dari grafik, dan pilihan
Periode mencampur tahun, kuartal, dan bulan dalam satu daftar panjang. Di v2:
  - Periode dipilih dua langkah: jenis periode (Setahun/Kuartal/Bulan/Rentang) lalu nilainya;
  - panel hanya menampilkan filter yang berlaku di halaman itu, ditambah filter khusus halaman (kota, cuaca, jam);
  - pilihan global (periode, pengguna, sepeda, hari) tetap tersimpan saat berpindah halaman;
  - chip di bawah judul menandai filter aktif dengan tanda centang.

Pola penyimpanan: nilai resmi disimpan di session_state[key]; widget memakai key '_w_<halaman>_' + key dan menyalin
nilainya lewat on_change. Dengan begitu nilai tidak hilang ketika halaman yang memuat widget ditinggalkan.
"""
from datetime import date

import pandas as pd
import streamlit as st

from hr import queries as Q
from hr import ui

KINDS = ['Setahun', 'Kuartal', 'Bulan', 'Rentang']
GLOBAL = ('f_kind', 'f_q', 'f_m', 'f_range', 'f_users', 'f_bikes', 'f_days')
NAMES = {'periode': 'periode', 'user': 'tipe pengguna', 'bike': 'jenis sepeda', 'day': 'jenis hari'}


def defaults(dmin, dmax):
    return {'f_kind': 'Setahun', 'f_q': 1, 'f_m': dmax.month, 'f_range': (dmin, dmax),
            'f_users': list(Q.USERS), 'f_bikes': list(Q.BIKES), 'f_days': list(Q.DAYS)}


def init(dmin, dmax, page_defaults=None):
    for k, v in {**defaults(dmin, dmax), **(page_defaults or {})}.items():
        st.session_state.setdefault(k, v)


REQUIRED = {'f_kind', 'f_q', 'exec_level'}   # pilihan tunggal yang tidak boleh kosong


def _wkey(key):
    # kunci widget dibuat per halaman: widget dengan key yang sama di halaman lain dianggap widget baru oleh
    # Streamlit dan sempat tampil kosong setelah pindah halaman
    return f"_w_{st.session_state.get('_page', '')}_{key}"


def _sync(key, wk):
    v = st.session_state[wk]
    if v is None and (key in REQUIRED or key.startswith('req_')):
        return   # klik ulang pada pilihan aktif: abaikan (nilai widget dikembalikan dari nilai resmi pada run berikutnya)
    st.session_state[key] = v


def _w(fn, label, key, **kw):
    """Widget yang menyimpan nilainya di session_state[key] (bertahan saat pindah halaman).
    Nilai widget selalu diisi ulang dari nilai resmi sebelum dirender, sehingga tampilan pilihan selalu sesuai."""
    wk = _wkey(key)
    st.session_state[wk] = st.session_state[key]
    return fn(label, key=wk, on_change=_sync, args=(key, wk), **kw)


def reset(keys_defaults):
    for k, v in keys_defaults.items():
        st.session_state[k] = v


# ------------------------------------------------------------------ periode
def period(dmin, dmax):
    """(start, end, label) dari nilai resmi di session_state."""
    year = dmin.year
    kind = st.session_state.get('f_kind') or 'Setahun'
    if kind == 'Kuartal':
        q = int(st.session_state.get('f_q') or 1)
        s, e = date(year, 3 * q - 2, 1), (pd.Timestamp(year, 3 * q, 1) + pd.offsets.MonthEnd(0)).date()
        label = f'Kuartal {ui.ROMAWI[q - 1]} {year}'
    elif kind == 'Bulan':
        m = int(st.session_state.get('f_m') or 1)
        s, e = date(year, m, 1), (pd.Timestamp(year, m, 1) + pd.offsets.MonthEnd(0)).date()
        label = f'{ui.BULAN[m - 1]} {year}'
    elif kind == 'Rentang':
        r = st.session_state.get('f_range')
        s, e = (r if isinstance(r, (tuple, list)) and len(r) == 2 else (dmin, dmax))
        label = f'{ui.date_label(s)} – {ui.date_label(e)}'
    else:
        s, e, label = dmin, dmax, f'Sepanjang {year}'
    return max(s, dmin), min(e, dmax), label


def _period_widgets(dmin, dmax):
    st.markdown('**Periode**')
    kind = _w(st.segmented_control, 'Jenis periode', 'f_kind', options=KINDS, label_visibility='collapsed')
    kind = kind or st.session_state['f_kind']
    if kind == 'Kuartal':
        _w(st.segmented_control, 'Kuartal', 'f_q', options=[1, 2, 3, 4],
           format_func=lambda q: f'Kuartal {ui.ROMAWI[q - 1]}')
    elif kind == 'Bulan':
        _w(st.selectbox, 'Bulan', 'f_m', options=list(range(1, 13)), format_func=lambda m: ui.BULAN[m - 1])
    elif kind == 'Rentang':
        _w(st.date_input, 'Rentang tanggal', 'f_range', min_value=dmin, max_value=dmax, format='DD/MM/YYYY')
    else:
        st.caption(f'Seluruh data {dmin.year} ({ui.date_label(dmin)} – {ui.date_label(dmax)}).')


def _pills(label, options, fmt, key, help=None):
    return _w(st.pills, label, key, options=list(options), selection_mode='multi', format_func=fmt, help=help)


# ------------------------------------------------------------------ panel per halaman
def panel(applies, dmin, dmax, page=None, page_keys=None):
    """Tombol Filter + panel. applies: subset {'periode','user','bike','day'} yang berlaku di halaman ini.
    page: fungsi tanpa argumen yang merender filter khusus halaman di dalam panel (memakai widget()).
    page_keys: {key: default} filter khusus halaman, ikut dikembalikan oleh tombol Reset."""
    box = st.container(key='filterbar')
    with box:
        if not applies and page is None:
            st.markdown('<span class="chip off"><span class="ms">filter_alt_off</span>Filter tidak berlaku di halaman ini</span>',
                        unsafe_allow_html=True)
            return
        with st.popover('Filter', icon=':material/tune:', help='Atur periode dan pilihan data untuk halaman ini'):
            if 'periode' in applies:
                _period_widgets(dmin, dmax)
            if 'user' in applies:
                _pills('Tipe pengguna', Q.USERS, ui.USER.get, 'f_users',
                       help='Member: pelanggan berlangganan. Casual: pengguna sekali jalan atau harian.')
            if 'bike' in applies:
                _pills('Jenis sepeda', Q.BIKES, ui.BIKE.get, 'f_bikes', help='Klasik: sepeda biasa. Listrik: e-bike.')
            if 'day' in applies:
                _pills('Jenis hari', Q.DAYS, ui.DAY.get, 'f_days',
                       help='Hari kerja: Senin–Jumat yang bukan hari libur. Akhir pekan: Sabtu–Minggu. '
                            'Hari libur: hari libur nasional Amerika Serikat. Pilih satu atau lebih.')
            skipped = [NAMES[k] for k in NAMES if k not in applies]
            if page is not None:
                st.divider()
                st.markdown('**Khusus halaman ini**')
                page()
            if skipped:
                st.caption('Tidak berlaku di halaman ini: ' + ', '.join(skipped) + '.')
            base = {k: v for k, v in defaults(dmin, dmax).items()}
            st.button('Kembalikan semua filter', icon=':material/restart_alt:', on_click=reset,
                      args=({**base, **(page_keys or {})},), width='stretch', type='secondary',
                      key=f"hr_reset_{st.session_state.get('_page', '')}")


def widget(fn, label, key, **kw):
    """Widget filter khusus halaman (dipanggil di dalam fungsi page pada panel())."""
    return _w(fn, label, key, **kw)


def chips(applies, extra=()):
    """Chip filter aktif dengan tanda centang, ditampilkan tepat di bawah judul (G06)."""
    f = st.session_state['flt']
    parts = {
        'periode': ('Periode', st.session_state['periode_label']),
        'user': ('Pengguna', _join(f.users, ui.USER, Q.USERS)),
        'bike': ('Sepeda', _join(f.bikes, ui.BIKE, Q.BIKES)),
        'day': ('Hari', _join(f.days, ui.DAY, Q.DAYS)),
    }
    out = [_chip(k, v) for key, (k, v) in parts.items() if key in applies]
    out += [_chip(k, v) for k, v in extra]
    skipped = [NAMES[k] for k in parts if k not in applies]
    if skipped:
        out.append('<span class="chip off"><span class="ms">block</span>Tidak berlaku: ' + ui.esc(', '.join(skipped)) + '</span>')
    st.markdown(f'<div class="chips">{"".join(out)}</div>', unsafe_allow_html=True)


def _join(values, names, every):
    return 'Semua' if set(values) == set(every) else ', '.join(names[v] for v in values)


def _chip(k, v):
    return f'<span class="chip"><span class="ms">check_circle</span>{ui.esc(k)} <b>{ui.esc(v)}</b></span>'


def missing():
    f = st.session_state['flt']
    return [n for n, v in (('tipe pengguna', f.users), ('jenis sepeda', f.bikes), ('jenis hari', f.days)) if not v]
