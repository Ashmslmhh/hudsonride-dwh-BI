# Dashboard HudsonRide v3: daftar perbaikan

v2 (`dashboard_v2/`) dibekukan sebagai versi yang dinilai pada Heuristic Evaluation versi 2. v3 (`dashboard_v3/`)
memakai data mart dan query yang sama; yang berubah hanya tampilan dan interaksi. Daftar perbaikan v1 → v2 tetap
ada di `CHANGELOG_v2.md`.

Kode sumber: **HE2** = temuan Heuristic Evaluation versi 2 (E1–E3), **M** = masukan responden lewat tangkapan layar
pada dashboard v2.

| No | Temuan pada v2 | Sumber | Heuristik Nielsen | Perbaikan di v3 | Berkas |
|---|---|---|---|---|---|
| 1 | Tabel "Ringkasan per kuartal" tersembunyi di menu lipat | M | H6 / H8 | Menjadi kartu tetap "Estimasi pendapatan per kuartal" dengan ikon (?) | `pages/revenue.py` |
| 2 | Menu lipat "Definisi KPI dan sumber data" di bawah halaman berulang dengan isi kartu | M | H8 | Dihapus dari semua halaman; definisi tetap ada di ikon (?) dan sisi belakang kartu KPI | `ui.py`, semua halaman |
| 3 | Penjelasan (?) pada "Peringkat stasiun" tertutup tabel (bug lapisan) | M | H8 / H10 | Pembungkus ikon (?) yang sedang disorot dinaikkan lapisannya sehingga gelembung selalu di atas tabel dan grafik | `ui.CSS` |
| 4 | Angka net flow sulit dibedakan antara defisit dan surplus | M | H1 / H2 | Net flow berwarna: merah = defisit, hijau = surplus; angka ribuan memakai titik; keterangan warna di ikon (?) | `pages/stations.py` |
| 5 | Sisi belakang kartu KPI terlalu banyak bagian (Definisi/Rumus/Sumber) | M | H8 | Satu paragraf penjelas ringkas, sumber data di akhir paragraf | `ui.KPI`, `ui.kpis()` |
| 6 | Kartu utama Ringkasan Eksekutif terlalu rapat di bagian bawah pada layar laptop | M | H8 | Tinggi kartu menyesuaikan isi, periode ditulis di baris sendiri, kartu utama dan kartu Porsi member satu grid dengan tinggi sama; ilustrasi sepeda diperkecil dan diberi ruang sendiri sehingga tidak menimpa teks dan ikon (?) | `pages/executive.py`, `ui.CSS` |
| 7 | Tampilan berbeda di ukuran layar laptop yang berbeda | M | H8 | Angka utama mengecil otomatis, ilustrasi dipudarkan bila kartu sempit, kartu bertumpuk di bawah 1150 px, 4 kartu KPI menjadi 2 × 2 di layar sempit | `ui.CSS` |
| 8 | Tombol "Kembalikan semua filter" kurang kontras | HE2 (E1) | H8 | Tombol bergaris dengan aksen merah; terisi merah saat disorot | `filters.panel()`, `ui.CSS` |
| 9 | Filter jam kurang fleksibel | HE2 (E1, E2) | H5 / H7 | Pilihan cepat rentang jam (sepanjang hari, berangkat kerja, siang, pulang kerja, malam) di samping Dari/Sampai jam; keterangan bahwa data cuaca tercatat per jam | `pages/weather.py` |
| 10 | Nama tabel teknis (mis. mart.station_hourly, fact_trip) dan istilah sistem tampil ke pengguna | M | H2 | Sisi belakang kartu KPI dipersingkat (maks. ±20 kata) dan sumber ditulis dengan bahasa sehari-hari (mis. "Data: rekap tiap stasiun per jam"); judul, label KPI, nama pemeriksaan, dan kolom tabel di halaman Kualitas Data memakai bahasa sehari-hari (mis. "Data dibuang", "Riwayat pembaruan data") | `ui.KPI`, `pages/quality.py` |
