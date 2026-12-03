"""Halaman Permintaan & Stasiun (Operations, Planning)."""
import dataclasses

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from hr import filters as F
from hr import mapview
from hr import queries as Q
from hr import ui
from hr.db import run

# v3: filter tipe pengguna TIDAK berlaku di halaman ini. Data mart stasiun hanya memisah keberangkatan per tipe
# pengguna, tidak memisah kedatangan, sehingga net flow (dan semua KPI turunannya) selalu untuk semua pengguna.
# Agar seluruh halaman konsisten, heatmap juga dihitung untuk semua pengguna.
APPLIES = {'periode', 'day'}


def _select_station():
    """Klik baris tabel peringkat -> stasiun itu tampil di Detail stasiun."""
    ev = st.session_state.get('st_rank_tbl')
    try:
        rows = ev['selection']['rows']
    except (KeyError, TypeError):
        rows = getattr(getattr(ev, 'selection', None), 'rows', [])
    ids = st.session_state.get('_st_rank_ids', [])
    if rows and rows[0] < len(ids):
        st.session_state['st_station'] = ids[rows[0]]
        st.session_state['_st_table_sid'] = ids[rows[0]]


def render():
    dmin, dmax = st.session_state['dmin'], st.session_state['dmax']
    all_cities = run(Q.cities())['city'].tolist()
    F.init(dmin, dmax, {'st_cities': all_cities})

    def page_filters():
        F.widget(st.pills, 'Kota', 'st_cities', options=all_cities, selection_mode='multi')

    left, right = st.columns([4, 1], vertical_alignment='top')
    with left:
        ui.header('Permintaan & Stasiun', 'Stasiun mana yang kehabisan atau kelebihan sepeda dan kapan?')
    with right:
        F.panel(APPLIES, dmin, dmax, page=page_filters, page_keys={'st_cities': all_cities})
    cities = [c for c in (st.session_state['st_cities'] or []) if c in all_cities]
    F.chips(APPLIES, extra=[('Kota', 'Semua' if len(cities) == len(all_cities) else ', '.join(cities) or '–')])
    if F.missing():
        ui.empty(f"Pilih minimal satu {', '.join(F.missing())} lewat tombol Filter.")
        return
    if not cities:
        ui.empty('Pilih minimal satu kota lewat tombol Filter.')
        return
    f = dataclasses.replace(st.session_state['flt'], users=tuple(Q.USERS))   # semua pengguna (lihat APPLIES)
    st.caption('Halaman ini selalu menghitung **semua pengguna** (member dan casual), karena kedatangan sepeda di '
               'setiap stasiun tidak tercatat per tipe pengguna sehingga net flow tidak bisa dipisah.')

    flow = run(Q.station_flow(f, cities))
    if flow.empty:
        ui.empty()
        return
    flow['net_flow'] = flow['net_flow'].astype(float)
    worst = flow.sort_values('net_flow').iloc[0]
    n_def, n_sur = int((flow['net_flow'] < 0).sum()), int((flow['net_flow'] > 0).sum())

    ui.kpis([
        dict(label='Stasiun aktif', value=ui.num(len(flow)), icon='location_on', sub=f'di {len(cities)} kota terpilih'),
        dict(label='Stasiun defisit', value=ui.num(n_def), icon='trending_down', warm=True,
             sub=f'{ui.num(n_sur)} stasiun surplus, {ui.num(len(flow) - n_def - n_sur)} seimbang'),
        dict(label='Total keberangkatan', value=ui.num(flow['departures'].sum()), icon='pedal_bike',
             sub='sepeda diambil dari stasiun'),
        dict(label='Defisit terbesar', value=ui.num(worst['net_flow']), icon='warning', warm=True,
             sign=worst['net_flow'], sub=f"{worst['station_name']} ({worst['city']})"),
    ])

    # ---------------------------------------------------------- peta
    with ui.card('map'):
        ui.card_head('Peta net flow stasiun',
                     ui.explain('Setiap titik adalah satu stasiun. Warnanya menunjukkan <b>net flow</b> stasiun itu '
                                'selama periode terpilih; titik makin besar = stasiun makin ramai.',
                                ['<b>Keberangkatan</b> = sepeda diambil dari stasiun.',
                                 '<b>Kedatangan</b> = sepeda dikembalikan ke stasiun.',
                                 '<b>Net flow</b> = kedatangan − keberangkatan.',
                                 '<b>Defisit</b> (oranye, net flow minus): sepeda lebih banyak diambil; stasiun cenderung '
                                 'kehabisan sehingga perlu diantar sepeda.',
                                 '<b>Surplus</b> (teal, net flow plus): sepeda menumpuk di stasiun.',
                                 '<b>Seimbang</b> (abu-abu): selisihnya kecil (≤ 5% dari keberangkatan).'],
                                ['Arahkan kursor ke titik untuk rincian, klik titik untuk mendekat.',
                                 'Klik legenda untuk menyembunyikan satu kategori.',
                                 'Zoom dengan tombol + / − (atau Ctrl + scroll).']),
                     hint='Zoom: tombol + / − di pojok peta')
        mapview.station_map(flow)

    # ---------------------------------------------------------- heatmap jam x hari
    hm = run(Q.heatmap(f, cities))
    days = run(Q.heatmap_days(f)).set_index('day_name')['days']
    if not hm.empty:
        hm['avg'] = hm['trips'] / hm['day_name'].map(days)
        order = list(ui.HARI)
        pv = (hm.pivot_table(index='day_name', columns='hour', values='avg', aggfunc='sum')
                .reindex(index=order, columns=range(24)).fillna(0))
        pv.index = [ui.HARI[d] for d in pv.index]
        with ui.card('heat'):
            ui.card_head('Rata-rata keberangkatan per jam dan hari',
                         ui.explain('Rata-rata banyaknya sepeda yang diambil pada setiap jam (kolom) untuk setiap hari dalam '
                                    'seminggu (baris).',
                                    'Kotak makin gelap = jam itu makin ramai. Pada hari kerja biasanya terlihat dua jam '
                                    'sibuk: pagi saat berangkat dan sore saat pulang kerja.'))
            fig = px.imshow(pv, aspect='auto', color_continuous_scale=ui.SEQUENTIAL,
                            labels=dict(x='Jam', y='', color='Rata-rata'))
            fig.update_traces(hovertemplate='<b>%{y}, pukul %{x}.00</b><br>%{z:,.1f} keberangkatan per hari<extra></extra>',
                              xgap=2, ygap=2)
            fig.update_xaxes(dtick=1)
            fig.update_layout(coloraxis_colorbar=dict(thickness=12))
            ui.chart(fig, height=330, legend=False)

    # ---------------------------------------------------------- tabel peringkat (klik baris -> detail)
    with ui.card('rank'):
        ctrl = ui.card_top('Peringkat stasiun menurut net flow',
                           ui.explain('Daftar stasiun yang paling kekurangan atau paling kelebihan sepeda.',
                                      ['<b>Net flow</b> = sepeda yang dikembalikan ke stasiun dikurangi sepeda yang diambil.',
                                       '<b>Minus</b> = stasiun kekurangan sepeda (contoh: −120 = kurang 120 sepeda selama '
                                       'periode).',
                                       '<b>Plus</b> = sepeda menumpuk di stasiun itu.',
                                       'Warna angka: <b>merah</b> = defisit, <b>hijau</b> = surplus.'],
                                      ['Kotak kecil di kiri setiap baris adalah <b>tombol pilih</b>. Centang satu '
                                       'stasiun, lalu pola per jamnya tampil di kartu <b>Detail stasiun</b> tepat di '
                                       'bawah tabel.',
                                       'Klik judul kolom untuk mengurutkan tabel; kolom <b>No</b> tetap menunjukkan '
                                       'peringkat aslinya.']),
                           hint='Centang kotak di kiri nama stasiun untuk melihat detailnya')
        with ctrl:
            view = st.segmented_control('Tampilkan', ['Defisit terbesar', 'Surplus terbesar'], key='st_view',
                                        default='Defisit terbesar', label_visibility='collapsed') or 'Defisit terbesar'
        t = flow.sort_values('net_flow', ascending=(view == 'Defisit terbesar')).head(15)
        st.session_state['_st_rank_ids'] = t['station_id'].tolist()
        t = t[['station_id', 'station_name', 'city', 'departures', 'arrivals', 'net_flow']].rename(columns={
            'station_id': 'ID', 'station_name': 'Stasiun', 'city': 'Kota', 'departures': 'Keberangkatan',
            'arrivals': 'Kedatangan', 'net_flow': 'Net flow'})
        t.insert(0, 'No', range(1, len(t) + 1))
        # net flow berwarna: merah = defisit (kekurangan sepeda), hijau = surplus (sepeda menumpuk)
        thousand = lambda v: f'{v:,.0f}'.replace(',', '.')
        sty = (t.style.format({'Keberangkatan': thousand, 'Kedatangan': thousand,
                               'Net flow': lambda v: f'{v:+,.0f}'.replace(',', '.').replace('-', '−')})
               .map(lambda v: f'color: {ui.DOWN if v < 0 else ui.UP if v > 0 else "#4a5f61"}; font-weight: 700',
                    subset=['Net flow']))
        # lebar kolom: No, ID, Kota, dan angka dibuat ringkas; kolom Stasiun diberi lebar tetap 380px karena lebar
        # otomatis Streamlit dibatasi sehingga nama terpanjang ("Hoboken Terminal - River St & Hudson Pl") terpotong
        st.dataframe(sty, hide_index=True, width='stretch', key='st_rank_tbl', on_select=_select_station,
                     selection_mode='single-row',
                     column_config={'No': st.column_config.NumberColumn('No', width=48),
                                    'ID': st.column_config.TextColumn('ID', width=76),
                                    'Stasiun': st.column_config.TextColumn('Stasiun', width=380),
                                    'Kota': st.column_config.TextColumn('Kota', width=110),
                                    'Keberangkatan': st.column_config.NumberColumn('Keberangkatan', width=118),
                                    'Kedatangan': st.column_config.NumberColumn('Kedatangan', width=108),
                                    'Net flow': st.column_config.NumberColumn('Net flow', width=92)})
        out = flow[['station_id', 'station_name', 'city', 'departures', 'arrivals', 'net_flow']].sort_values('net_flow')
        out = out.rename(columns={'station_id': 'ID', 'station_name': 'Stasiun', 'city': 'Kota',
                                  'departures': 'Keberangkatan', 'arrivals': 'Kedatangan', 'net_flow': 'Net flow'})
        out['Net flow'] = out['Net flow'].astype(int)
        ui.download(out, 'net_flow_stasiun.xlsx', 'Unduh semua stasiun (Excel)',
                    title=f"Net flow stasiun · {st.session_state['periode_label']}")

    # ---------------------------------------------------------- detail stasiun
    with ui.card('detail'):
        names = flow.sort_values('station_name')
        options = names['station_id'].tolist()
        label = dict(zip(names['station_id'], names['station_name'] + ' (' + names['city'] + ')'))
        ui.keep('st_station', options, worst['station_id'])
        sid = st.session_state['st_station']
        if st.session_state.get('_st_table_sid') == sid:
            src = 'Dipilih dari tabel peringkat di atas'
        elif sid == worst['station_id']:
            src = 'Awalnya menampilkan stasiun dengan defisit terbesar; pilih stasiun lain di tabel atau di kanan'
        else:
            src = 'Dipilih dari daftar di kanan'
        ctrl = ui.card_top(f'Detail stasiun: {label[sid]}', sub=src, info=
                           ui.explain('Banyaknya sepeda yang diambil (oranye) dan dikembalikan (teal) di stasiun ini pada setiap jam.',
                                      'Jika batang oranye lebih tinggi dari teal pada jam tertentu, pada jam itu '
                                      'stasiun cenderung kehabisan sepeda. Ganti stasiun lewat pilihan di sebelah kanan.'))
        with ctrl:
            st.selectbox('Pilih stasiun', options, format_func=label.get, key='st_station',
                         label_visibility='collapsed', width=300,
                         on_change=lambda: st.session_state.pop('_st_table_sid', None))
        prof = run(Q.station_profile(f, sid))
        fig = go.Figure()
        fig.add_bar(x=prof['hour'], y=prof['departures'], name='Keberangkatan', marker_color=ui.NEG,
                    hovertemplate='<b>Pukul %{x}.00</b><br>%{y:,} keberangkatan<extra></extra>')
        fig.add_bar(x=prof['hour'], y=prof['arrivals'], name='Kedatangan', marker_color=ui.POS,
                    hovertemplate='<b>Pukul %{x}.00</b><br>%{y:,} kedatangan<extra></extra>')
        fig.update_layout(barmode='group', xaxis_title='Jam', yaxis_title='Jumlah pada periode')
        fig.update_xaxes(dtick=1)
        ui.chart(fig, height=330)
