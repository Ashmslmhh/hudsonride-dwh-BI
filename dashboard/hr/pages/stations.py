"""Halaman Permintaan & Stasiun (Operations, Planning)."""
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from hr import queries as Q
from hr import ui
from hr.db import run


def render():
    f = st.session_state['flt']
    ui.header('Permintaan & Stasiun', 'Stasiun mana yang kehabisan atau kelebihan sepeda dan kapan?')

    all_cities = run(Q.cities())['city'].tolist()
    cities = st.multiselect('Kota (filter halaman ini)', all_cities, default=all_cities, key='st_cities')
    if not cities:
        ui.empty('Pilih minimal satu kota.')
        return
    ui.filter_note({'periode', 'user', 'day'}, extra=[('Kota', ', '.join(cities))])

    flow = run(Q.station_flow(f, cities))
    if flow.empty:
        ui.empty()
        return
    flow['net_flow'] = flow['net_flow'].astype(float)
    worst = flow.sort_values('net_flow').iloc[0]

    ui.kpis([
        dict(label='Stasiun aktif', value=ui.num(len(flow)), icon='location_on'),
        dict(label='Stasiun defisit', value=ui.num((flow['net_flow'] < 0).sum()), icon='trending_down', tone='peach',
             sub=f"{ui.num((flow['net_flow'] > 0).sum())} stasiun surplus"),
        dict(label='Total keberangkatan', value=ui.num(flow['departures'].sum()), icon='pedal_bike'),
        dict(label='Defisit terbesar', value=ui.num(worst['net_flow']), icon='warning', tone='peach',
             sub=f"{worst['station_name']} ({worst['city']})"),
    ])

    # ---------------------------------------------------------- peta
    map_card = ui.card('map')
    lim = max(abs(flow['net_flow'].min()), abs(flow['net_flow'].max()), 1)
    m = flow.assign(Status=flow['net_flow'].apply(lambda v: 'Defisit' if v < 0 else ('Surplus' if v > 0 else 'Seimbang')),
                    ukuran=flow['departures'].clip(lower=1))
    fig = px.scatter_map(m, lat='latitude', lon='longitude', color='net_flow', size='ukuran', size_max=20,
                         color_continuous_scale=ui.DIVERGING, range_color=[-lim, lim], hover_name='station_name',
                         custom_data=['city', 'departures', 'arrivals', 'net_flow', 'Status'],
                         zoom=12, center=dict(lat=m['latitude'].mean(), lon=m['longitude'].mean()),
                         map_style='carto-positron', title='Peta net flow stasiun (oranye = defisit, teal = surplus)')
    fig.update_traces(hovertemplate='<b>%{hovertext}</b> (%{customdata[0]})<br>Keberangkatan %{customdata[1]:,}'
                                    '<br>Kedatangan %{customdata[2]:,}<br>Net flow %{customdata[3]:+,} (%{customdata[4]})<extra></extra>')
    fig.update_layout(coloraxis_colorbar=dict(title='Net flow'))
    with map_card:
        ui.chart(fig, height=460, legend=False)
        st.caption('Ukuran titik = jumlah keberangkatan. Net flow dihitung dari seluruh pengguna; '
                   'filter tipe pengguna hanya memengaruhi heatmap.')

    # ---------------------------------------------------------- heatmap jam x hari
    hm = run(Q.heatmap(f, cities))
    days = run(Q.heatmap_days(f)).set_index('day_name')['days']
    if not hm.empty:
        hm['avg'] = hm['trips'] / hm['day_name'].map(days)
        order = list(ui.HARI)
        pv = (hm.pivot_table(index='day_name', columns='hour', values='avg', aggfunc='sum')
                .reindex(index=order, columns=range(24)).fillna(0))
        pv.index = [ui.HARI[d] for d in pv.index]
        fig = px.imshow(pv, aspect='auto', color_continuous_scale=ui.SEQUENTIAL, labels=dict(x='Jam', y='', color='Rata-rata'),
                        title='Rata-rata keberangkatan per jam dan hari')
        fig.update_traces(hovertemplate='%{y}, pukul %{x}.00<br>%{z:,.1f} keberangkatan per hari<extra></extra>')
        fig.update_xaxes(dtick=1)
        with ui.card('heat'):
            ui.chart(fig, height=330, legend=False)

    # ---------------------------------------------------------- tabel defisit / surplus
    table_card = ui.card('rank')
    table_card.markdown('#### Peringkat stasiun menurut net flow')
    view = table_card.radio('Tampilkan', ['Defisit terbesar', 'Surplus terbesar'], horizontal=True, key='st_view')
    t = flow.sort_values('net_flow', ascending=(view == 'Defisit terbesar')).head(15)
    t = t[['station_id', 'station_name', 'city', 'departures', 'arrivals', 'net_flow']].rename(columns={
        'station_id': 'ID', 'station_name': 'Stasiun', 'city': 'Kota', 'departures': 'Keberangkatan',
        'arrivals': 'Kedatangan', 'net_flow': 'Net flow'})
    t.insert(0, 'No', range(1, len(t) + 1))
    with table_card:
        st.dataframe(t, hide_index=True, width='stretch',
                     column_config={'Net flow': st.column_config.NumberColumn(format='%+d')})
        ui.download(flow, 'net_flow_stasiun.csv', 'Unduh semua stasiun (CSV)')

    # ---------------------------------------------------------- detail stasiun
    detail = ui.card('detail')
    detail.markdown('#### Detail stasiun')
    names = flow.sort_values('station_name')
    options = names['station_id'].tolist()
    label = dict(zip(names['station_id'], names['station_name'] + ' (' + names['city'] + ')'))
    ui.keep('st_station', options, worst['station_id'])
    sid = detail.selectbox('Pilih stasiun', options, format_func=label.get, key='st_station')
    prof = run(Q.station_profile(f, sid))
    fig = go.Figure()
    fig.add_bar(x=prof['hour'], y=prof['departures'], name='Keberangkatan', marker_color=ui.NEG,
                hovertemplate='Pukul %{x}.00<br>%{y:,} keberangkatan<extra></extra>')
    fig.add_bar(x=prof['hour'], y=prof['arrivals'], name='Kedatangan', marker_color=ui.POS,
                hovertemplate='Pukul %{x}.00<br>%{y:,} kedatangan<extra></extra>')
    fig.update_layout(barmode='group', title=f'Keberangkatan dan kedatangan per jam: {label[sid]}',
                      xaxis_title='Jam', yaxis_title='Jumlah pada periode')
    fig.update_xaxes(dtick=1)
    with detail:
        ui.chart(fig, height=330)

    ui.definitions(['Net flow', 'Stasiun defisit'])
