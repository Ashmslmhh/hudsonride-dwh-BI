# Dashboard HudsonRide v3: daftar perbaikan

v2 (`dashboard_v2/`) dibekukan sebagai versi yang dinilai pada Heuristic Evaluation versi 2. v3 (`dashboard_v3/`)
memakai data mart dan query yang sama; yang berubah hanya tampilan dan interaksi. Daftar perbaikan v1 → v2 tetap
ada di `CHANGELOG_v2.md`.

Kode sumber: **HE2** = temuan Heuristic Evaluation versi 2 (E1–E3; E3 menyampaikan rincian temuannya lewat pesan beserta
tangkapan layar dashboard v2). Hanya baris HE2 yang dilaporkan sebagai hasil evaluasi. **P** = penyempurnaan tampilan oleh
penulis (tanpa mengubah isi data); tidak dilaporkan sebagai temuan evaluasi.

| No | Temuan pada v2 | Sumber | Heuristik Nielsen | Perbaikan di v3 | Berkas |
|---|---|---|---|---|---|
| 1 | Tabel "Ringkasan per kuartal" tersembunyi di menu lipat | HE2 (E3) | H6 / H8 | Menjadi kartu tetap "Estimasi pendapatan per kuartal" dengan ikon (?) | `pages/revenue.py` |
| 2 | Menu lipat "Definisi KPI dan sumber data" di bawah halaman berulang dengan isi kartu | HE2 (E3) | H8 | Dihapus dari semua halaman; definisi tetap ada di ikon (?) dan sisi belakang kartu KPI | `ui.py`, semua halaman |
| 3 | Penjelasan (?) pada "Peringkat stasiun" tertutup tabel (bug lapisan) | HE2 (E3) | H8 / H10 | Pembungkus ikon (?) yang sedang disorot dinaikkan lapisannya sehingga gelembung selalu di atas tabel dan grafik | `ui.CSS` |
| 4 | Angka net flow sulit dibedakan antara defisit dan surplus | HE2 (E3) | H1 / H2 | Net flow berwarna: merah = defisit, hijau = surplus; angka ribuan memakai titik; keterangan warna di ikon (?) | `pages/stations.py` |
| 5 | Sisi belakang kartu KPI terlalu banyak bagian (Definisi/Rumus/Sumber) | HE2 (E3) | H8 | Satu paragraf penjelas ringkas, sumber data di akhir paragraf | `ui.KPI`, `ui.kpis()` |
| 6 | Kartu utama Ringkasan Eksekutif terlalu rapat di bagian bawah pada layar laptop | P | H8 | Tinggi kartu menyesuaikan isi, periode ditulis di baris sendiri, kartu utama dan kartu Porsi member satu grid dengan tinggi sama; ilustrasi sepeda diperkecil dan diberi ruang sendiri sehingga tidak menimpa teks dan ikon (?) | `pages/executive.py`, `ui.CSS` |
| 7 | Tampilan berbeda di ukuran layar laptop yang berbeda | P | H8 | Angka utama mengecil otomatis, ilustrasi dipudarkan bila kartu sempit, kartu bertumpuk di bawah 1150 px, 4 kartu KPI menjadi 2 × 2 di layar sempit | `ui.CSS` |
| 8 | Tombol "Kembalikan semua filter" kurang kontras | HE2 (E1) | H8 | Tombol bergaris dengan aksen merah; terisi merah saat disorot | `filters.panel()`, `ui.CSS` |
| 9 | Filter jam kurang fleksibel | HE2 (E1, E2) | H5 / H7 | Pilihan cepat rentang jam (sepanjang hari, berangkat kerja, siang, pulang kerja, malam) di samping Dari/Sampai jam; keterangan bahwa data cuaca tercatat per jam | `pages/weather.py` |
| 10 | Nama tabel teknis (mis. mart.station_hourly, fact_trip) dan istilah sistem tampil ke pengguna | HE2 (E3) | H2 | Sisi belakang kartu KPI dipersingkat (maks. ±20 kata) dan sumber ditulis dengan bahasa sehari-hari (mis. "Data: rekap tiap stasiun per jam"); judul, label KPI, nama pemeriksaan, dan kolom tabel di halaman Kualitas Data memakai bahasa sehari-hari (mis. "Data dibuang", "Riwayat pembaruan data") | `ui.KPI`, `pages/quality.py` |
| 11 | Elemen penting kurang menonjol; judul kartu kecil; kartu kurang tegas terhadap latar | P | H8 | Latar halaman bergradasi lembut teal–peach; kartu KPI bergaya kaca (glass) untuk angka kunci; kartu grafik/tabel solid putih dengan bayangan tetap; judul kartu 1,2rem tebal; ikon KPI, pilihan aktif (terisi teal), ikon (?), dan petunjuk lebih kontras | `ui.CSS` (blok "v3 · lapisan visual") |
| 12 | Ruang kosong di kartu KPI dan kartu Porsi member | P | H8 | Angka KPI membesar mengikuti lebar kartu (seragam per baris, mengikuti angka terpanjang, tidak pernah melewati tepi); angka dan keterangan diletakkan di tengah kartu; kalimat Porsi member dipecah menjadi dua baris berukuran lebih besar dengan penanda warna member/casual | `ui.kpis()`, `ui.CSS`, `pages/executive.py` |
| 13 | Tidak jelas fungsi kotak centang di kiri tabel peringkat dan "baris mana yang diklik" | P | H2 / H10 | Petunjuk diganti menjadi "Centang kotak di kiri nama stasiun untuk melihat detailnya"; ikon (?) menjelaskan kotak centang dan pengurutan kolom; kartu Detail stasiun menyebut asal pilihan (dari tabel, dari daftar, atau stasiun defisit terbesar sebagai awal) | `pages/stations.py` |
| 14 | Filter tipe pengguna tampak berlaku di Permintaan & Stasiun, padahal KPI, peta, peringkat, dan detail tidak berubah (kedatangan tidak tercatat per tipe pengguna, sehingga net flow tidak bisa dipisah) | P | H1 / H4 | Tipe pengguna dinyatakan "Tidak berlaku" di halaman ini dan tidak tampil di panel filter; semua isi halaman (termasuk heatmap) dihitung untuk semua pengguna; keterangan singkat di bawah chip; gelembung "stasiun defisit" di Ringkasan menyebut "semua pengguna" | `pages/stations.py`, `pages/executive.py` |
| 15 | Penjelasan (?) pada kartu KPI paling kiri tertutup sidebar saat sidebar terbuka | P | H8 | Posisi gelembung (?) dihitung saat disorot dan dijepit di antara tepi kanan sidebar dan tepi kanan layar, sehingga selalu utuh (juga di layar sempit atau zoom besar); gelembung yang sudah aman tidak digeser; perhitungan memperhitungkan efek perbesar ikon (?) saat disorot (1,12x) | `ui.PRINT_JS`, `ui.CSS` |
