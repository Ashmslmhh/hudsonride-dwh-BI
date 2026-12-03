"""Peta stasiun interaktif (Leaflet) untuk halaman Permintaan & Stasiun.

Alasan tidak memakai peta Plotly: zoom Plotly melompat tanpa animasi dan tombolnya ikut toolbar umum. Di sini:
  - zoom halus (animasi Leaflet) lewat tombol + / − dan tombol kembali ke tampilan awal;
  - roda mouse TIDAK men-zoom peta, jadi scroll halaman tidak terganggu (Ctrl + roda tetap bisa untuk zoom);
  - warna titik berupa 3 kategori yang mudah dibaca (kekurangan / seimbang / kelebihan sepeda) dengan legenda pil;
  - titik membesar saat disorot dan menampilkan ringkasan stasiun dalam bahasa sehari-hari.
Leaflet (unpkg) dan peta dasar Esri dimuat dari internet oleh browser pengguna.
"""
import json
import math

import streamlit.components.v1 as components

from hr import ui

COLORS = {'kurang': ui.ORANGE, 'seimbang': '#9aaeac', 'lebih': ui.TEAL_DARK}


def _status(net, dep):
    # seimbang bila selisih <= 5% dari keberangkatan (atau <= 2 sepeda) agar stasiun kecil tidak salah kategori
    tol = max(2, 0.05 * max(dep, 0))
    if net < -tol:
        return 'kurang'
    if net > tol:
        return 'lebih'
    return 'seimbang'


def station_map(flow, height=470):
    mx = max(float(flow['departures'].max()), 1.0)
    pts = []
    for r in flow.itertuples():
        net, dep, arr = float(r.net_flow), float(r.departures), float(r.arrivals)
        pts.append({
            'lat': float(r.latitude), 'lon': float(r.longitude), 'n': str(r.station_name), 'c': str(r.city),
            'd': int(dep), 'a': int(arr), 'f': int(net), 's': _status(net, dep),
            'r': round(5 + 15 * math.sqrt(max(dep, 0) / mx), 1),
        })
    data = json.dumps(pts, ensure_ascii=False).replace('</', '<\\/')
    colors = json.dumps(COLORS)
    html = (TEMPLATE.replace('__DATA__', data).replace('__COLORS__', colors).replace('__H__', str(height))
            .replace('__EASE__', ui.EASE))
    components.html(html, height=height + 4)


TEMPLATE = r"""<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
  html, body { margin: 0; padding: 0; background: transparent; font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif; }
  #wrap { position: relative; height: __H__px; border-radius: 16px; overflow: hidden; border: 1px solid #dbe6e4; }
  #map { position: absolute; inset: 0; background: #eef3f2; }
  .leaflet-container { font-family: inherit; }
  .leaflet-control-attribution { font-size: 10px; background: rgba(255,255,255,.8) !important; border-radius: 8px 0 0 0; }
  /* legenda pil (kiri bawah) */
  .legend { position: absolute; left: 14px; bottom: 14px; z-index: 500; display: flex; gap: 14px; align-items: center;
            background: rgba(255,255,255,.96); border-radius: 999px; padding: 9px 16px; font-size: 13px; font-weight: 600;
            color: #1f2d2e; box-shadow: 0 8px 22px rgba(31,45,46,.14); }
  .legend span { display: inline-flex; align-items: center; gap: 7px; cursor: pointer; transition: opacity .45s cubic-bezier(.22,1,.36,1); user-select: none; }
  .legend span.off { opacity: .35; }
  .legend i { width: 11px; height: 11px; border-radius: 50%; display: inline-block; }
  /* tombol zoom pil (kanan bawah) */
  .zoom { position: absolute; right: 14px; bottom: 14px; z-index: 500; display: flex; background: rgba(255,255,255,.96);
          border-radius: 999px; box-shadow: 0 8px 22px rgba(31,45,46,.14); overflow: hidden; }
  .zoom button { width: 44px; height: 40px; border: 0; background: transparent; font-size: 20px; font-weight: 700; color: #1f2d2e;
                 cursor: pointer; transition: background .4s cubic-bezier(.22,1,.36,1), transform .4s cubic-bezier(.22,1,.36,1); font-family: inherit; }
  .zoom button + button { border-left: 1px solid #e4ecea; }
  .zoom button:hover { background: #eaf3f2; color: #2f6f73; }
  .zoom button:active { transform: scale(.88); }
  .zoom button.home { display: grid; place-items: center; }
  .note { position: absolute; top: 12px; left: 50%; transform: translate(-50%, -8px); z-index: 500; background: #1f2d2e; color: #fff;
          font-size: 12px; font-weight: 600; padding: 6px 12px; border-radius: 999px; opacity: 0; pointer-events: none;
          transition: opacity .45s cubic-bezier(.22,1,.36,1), transform .45s cubic-bezier(.22,1,.36,1); }
  .note.show { opacity: 1; transform: translate(-50%, 0); }
  /* tooltip */
  .leaflet-tooltip.tt { max-width: 260px; white-space: normal; background: #ffffff; color: #1f2d2e; border: 1px solid #cfe2df; border-radius: 12px; padding: 9px 12px;
          box-shadow: 0 12px 26px rgba(31,45,46,.18); font-size: 12.5px; line-height: 1.5; }
  .leaflet-tooltip.tt:before { display: none; }
  .tt b { font-size: 13.5px; }
  .tt .st { display: inline-block; margin-top: 4px; padding: 2px 9px; border-radius: 999px; font-weight: 700; font-size: 12px; }
  @keyframes pop { from { opacity: 0; transform: scale(.4); } to { opacity: 1; transform: scale(1); } }
  .leaflet-overlay-pane svg path.pt { transform-box: fill-box; transform-origin: center; animation: pop .8s cubic-bezier(.22,1,.36,1) both; }
</style></head><body>
<div id="wrap"><div id="map"></div>
  <div class="note" id="note">Zoom: tombol + / − atau Ctrl + scroll</div>
  <div class="legend" id="legend">
    <span data-s="kurang"><i style="background:#d4672c"></i>Defisit</span>
    <span data-s="seimbang"><i style="background:#9aaeac"></i>Seimbang</span>
    <span data-s="lebih"><i style="background:#2f6f73"></i>Surplus</span>
  </div>
  <div class="zoom"><button id="zin" title="Perbesar">+</button><button id="zout" title="Perkecil">−</button>
    <button id="zhome" class="home" title="Kembali ke semua stasiun"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v9.5h13V10"/></svg></button></div>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const PTS = __DATA__, COL = __COLORS__;
const LABEL = {kurang: 'Defisit', seimbang: 'Seimbang', lebih: 'Surplus'};
const BG = {kurang: '#fbe4d8', seimbang: '#eef2f2', lebih: '#e2f0ee'};
const fmt = v => Math.abs(v).toLocaleString('id-ID');
const map = L.map('map', {zoomControl: false, scrollWheelZoom: false, zoomSnap: 0.25, zoomDelta: 0.75,
                          wheelPxPerZoomLevel: 120, zoomAnimation: true, fadeAnimation: true, markerZoomAnimation: true});
// peta dasar abu-abu terang Esri (tanpa API key); ubin CARTO raster kini meminta API key
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
  maxZoom: 16, attribution: 'Peta dasar &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors'}).addTo(map);
L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}', {
  maxZoom: 16, opacity: .85}).addTo(map);
const groups = {kurang: L.layerGroup().addTo(map), seimbang: L.layerGroup().addTo(map), lebih: L.layerGroup().addTo(map)};
let active = null;
const reset = mk => { mk.setStyle({weight: 1.5, fillOpacity: .82}); mk.setRadius(mk.options.r0); };
const order = [...PTS].sort((a, b) => b.r - a.r);   // titik kecil digambar terakhir agar tetap bisa disorot
order.forEach(p => {
  const m = L.circleMarker([p.lat, p.lon], {radius: p.r, color: '#ffffff', weight: 1.5, fillColor: COL[p.s],
                                           fillOpacity: .82, className: 'pt'});
  const sign = p.f > 0 ? '+' : (p.f < 0 ? '−' : '');
  m.bindTooltip(`<b>${p.n}</b> · ${p.c}<br>Keberangkatan: <b>${fmt(p.d)}</b><br>Kedatangan: <b>${fmt(p.a)}</b>`
    + `<br>Net flow: <b>${sign}${fmt(p.f)}</b> <span class="st" style="background:${BG[p.s]};color:${COL[p.s]}">${LABEL[p.s]}</span>`,
    {className: 'tt', direction: 'top', offset: [0, -p.r], opacity: 1});
  // satu tooltip saja: tutup yang lama saat pindah titik, tutup saat kursor menjauh
  m.on('mouseover', () => {
    if (active && active !== m) { active.closeTooltip(); reset(active); }
    active = m; m.setStyle({weight: 3, fillOpacity: 1}); m.setRadius(m.options.r0 * 1.35); m.openTooltip();
  });
  m.on('mouseout', () => { m.closeTooltip(); reset(m); if (active === m) active = null; });
  m.options.r0 = p.r;
  m.on('click', () => map.flyTo([p.lat, p.lon], Math.max(map.getZoom(), 15), {duration: 1.1, easeLinearity: .15}));
  groups[p.s].addLayer(m);
});
const bounds = L.latLngBounds(PTS.map(p => [p.lat, p.lon])).pad(0.08);
map.fitBounds(bounds, {animate: false, maxZoom: 15});
const home = () => map.flyToBounds(bounds, {duration: 1.1, easeLinearity: .15});
document.getElementById('zin').onclick = () => map.flyTo(map.getCenter(), map.getZoom() + 1, {duration: .75, easeLinearity: .15});
document.getElementById('zout').onclick = () => map.flyTo(map.getCenter(), map.getZoom() - 1, {duration: .75, easeLinearity: .15});
document.getElementById('zhome').onclick = home;
// klik legenda untuk menyembunyikan/menampilkan kategori
document.querySelectorAll('#legend span').forEach(el => el.onclick = () => {
  const g = groups[el.dataset.s];
  if (map.hasLayer(g)) { map.removeLayer(g); el.classList.add('off'); } else { map.addLayer(g); el.classList.remove('off'); }
});
// Ctrl + roda = zoom halus; roda biasa tetap menggulir halaman (muncul petunjuk singkat)
const note = document.getElementById('note'); let t;
document.getElementById('wrap').addEventListener('mouseleave', () => { if (active) { active.closeTooltip(); reset(active); active = null; } });
map.on('movestart zoomstart', () => { if (active) { active.closeTooltip(); reset(active); active = null; } });
document.getElementById('wrap').addEventListener('wheel', e => {
  if (e.ctrlKey) { e.preventDefault(); map.flyTo(map.getCenter(), map.getZoom() + (e.deltaY < 0 ? .5 : -.5), {duration: .45, easeLinearity: .2});
  } else { note.classList.add('show'); clearTimeout(t); t = setTimeout(() => note.classList.remove('show'), 1400); }
}, {passive: false});
</script></body></html>"""
