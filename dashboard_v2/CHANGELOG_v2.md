# Dashboard HudsonRide v2: daftar perbaikan

v1 (`dashboard/`) dibekukan sebagai versi yang dievaluasi. v2 (`dashboard_v2/`) memakai data mart dan query yang
sama; yang berubah hanya tampilan dan interaksi. Kode temuan: G = gabungan Heuristic Evaluation (3 evaluator),
R = komentar responden SUS v1, D = permintaan desain pemilik dashboard.

| No | Temuan v1 | Sumber | Heuristik Nielsen | Perbaikan di v2 | Berkas |
|---|---|---|---|---|---|
| 1 | Judul grafik suhu bertumpuk dengan legenda | G01 (E2 CK-1), R03, R05 | H1 / H8 | Judul grafik dipindah ke kepala kartu (HTML); legenda di kiri atas area plot | `hr/ui.py` `style()`, `card_head()` |
| 2 | Unduhan CSV terbaca satu kolom di Excel | G02 (E3 RP-2) | H7 | Unduhan diganti Excel (.xlsx): header berwarna, lebar kolom otomatis, baris judul dibekukan, filter kolom, format angka | `ui.to_xlsx()`, `download()` |
| 3 | Perubahan/selisih KPI tidak diberi warna | G03 (E3 CK-1) | H1 | Nilai bertanda: positif hijau dengan panah naik, negatif merah dengan panah turun | `ui.kpis(sign=...)` |
| 4 | Teks tooltip grafik tidak terbaca | G04 (E2 PS-1), R02, R06, R15, R17 | H1 | Tooltip berlatar putih dengan teks gelap (#1f2d2e), judul tebal | `ui.style()` hoverlabel |
| 5 | Filter kota memenuhi lebar halaman | G05 (E3 PS-2) | H3 / H8 | Filter kota pindah ke panel Filter sebagai pilihan ringkas (pills) | `pages/stations.py` |
| 6 | Status filter aktif kurang jelas | G06 (E2 SB-1), R08 | H1 | Chip filter aktif dengan tanda centang di bawah judul; filter yang tidak berlaku ditandai | `filters.chips()` |
| 7 | Ukuran kartu KPI tidak sama | G07 (E3 PS-1, RP-1) | H8 | Kartu KPI HTML dalam grid: tinggi sama dalam satu baris, proporsional | `ui.kpis()` |
| 8 | Tahun berulang di sumbu tren | G08 (E3 RE-1) | H8 | Bila data satu tahun, sumbu hanya menulis bulan; tahun ditulis sekali di judul | `ui.month_labels()` |
| 9 | Kontras/warna kartu KPI seragam | G09 (E1 PS-1), R14–R16 | H8 | Ikon berlatar warna, angka lebih tebal, kartu peringatan bernuansa oranye, teks penjelasan tidak pudar | `ui.CSS` |
| 10 | Slider jam terasa lambat | G10 (E1 CK-1) | H7 | Slider diganti dua pilihan "Dari jam" dan "Sampai jam" | `pages/weather.py` |
| 11 | Periode mencampur tahun, kuartal, bulan dalam satu daftar | R01, R12 | H4 / H6 | Periode dipilih dua langkah: Setahun / Kuartal / Bulan / Rentang, lalu nilainya | `filters._period_widgets()` |
| 12 | Filter jauh dari grafik di sidebar, halaman terasa penuh | R01, R03, R12 | H8 | Tombol Filter di kanan atas setiap halaman membuka panel; hanya filter yang berlaku di halaman itu yang tampil | `filters.panel()` |
| 13 | Hanya 4 dari "8 aturan" penolakan tampil | R17 | H1 / H2 | Semua aturan validasi T1–T5 tampil termasuk yang 0 baris; dijelaskan bahwa T6–T8 aturan pembentukan kolom | `pages/quality.py` |
| 14 | Grafik ter-zoom tanpa sengaja saat scroll | R18 | H3 | Roda mouse selalu menggulir halaman; toolbar zoom/geser/layar penuh dihapus dari grafik. Hanya peta yang bisa di-zoom, lewat tombol + / − beranimasi (atau Ctrl + scroll) | `ui.PLOT_CONFIG`, `hr/mapview.py` |
| 15 | Aplikasi sempat crash | R09 | H9 | Galat ditangkap dengan pesan ramah + tombol muat ulang; cache dibatasi 300 hasil | `app.py`, `hr/db.py` |
| 16 | Ikon (?) kecil, istilah/singkatan tidak jelas | R03, R04 | H10 | Ikon (?) lebih besar dengan gelembung penjelasan; kartu KPI dapat dibalik (klik) untuk rumus dan sumber; istilah DQ ditulis lengkap | `ui.tip()`, `ui.kpis()` |
| 17 | "+62,6% saat hujan ringan" menyesatkan | analisis data | H2 | KPI diganti "Pengaruh hujan ringan" yang dibandingkan pada jam yang sama (dibobot jumlah jam hujan); tanda dan ikon mengikuti hasil | `pages/weather.py hour_adjusted()` |
| 18 | Hapus keterangan tahun bila sudah difilter | D (RE-1) | H8 | Sama dengan no. 8 | – |
| 19 | Indikator muat bawaan Streamlit | D | – | Indikator muat kustom: roda sepeda berputar (muncul setelah 0,45 detik agar tidak berkedip) | `ui.CSS`, `assets/wheel.svg` |
| 20 | Profil sidebar | D | H10 | Profil "semingg" + panel Bantuan & kontak (GitHub, email, cara pakai singkat, kredit data dan ilustrasi) yang membesar dari sudut dengan easy ease | `app.py` |
| 21 | Ikon peringatan di kartu Porsi member tidak bisa diapa-apakan | D | H1 / H10 | Kotak peringatan dapat disorot/diklik: menampilkan penjelasan dan 3 stasiun defisit terbesar | `pages/executive.py` |
| 22 | Kartu dan grafik terasa kaku | D | – | Kartu muncul bertahap dan terangkat saat disorot; grafik beranimasi saat filter berubah, sudut batang membulat, garis tren halus | `ui.CSS`, `ui.style()` |
| 23 | Grafik kurang interaktif | D | H7 | Klik titik bulan → grafik harian; klik batang hari → grafik per jam; klik baris peringkat stasiun → detail stasiun; klik legenda untuk memilah | `pages/executive.py`, `pages/stations.py` |

| 24 | Peta net flow sulit dibaca (skala warna pucat, istilah teknis) | D, R03, R04 | H2 / H8 | Peta Leaflet: 3 kategori (kekurangan / seimbang / kelebihan sepeda) dengan legenda pil yang bisa diklik, titik membesar saat disorot, tooltip berbahasa sehari-hari, klik titik untuk mendekat | `hr/mapview.py` |
| 25 | Penjelasan kartu terlalu teknis | D, R03, R04 | H2 / H10 | Setiap ikon (?) berisi "Apa ini? / Cara membaca / Catatan" dalam bahasa sehari-hari, termasuk arti net flow | `ui.explain()`, semua halaman |
| 26 | Sidebar tertutup hilang total | D | H6 | Sidebar tertutup menyisakan rel ikon tiap halaman dan avatar bantuan | `ui.CSS` |
| 27 | Pilihan filter aktif hanya dibedakan warna | R12, HE SB-1 | H1 | Pilihan aktif diberi tanda centang dan huruf tebal; pilihan nonaktif berwarna abu-abu | `ui.CSS` |
| 28 | Arti "Jenis hari" membingungkan | R01 | H2 / H10 | Ikon bantuan pada filter Tipe pengguna, Jenis sepeda, dan Jenis hari menjelaskan setiap pilihan | `filters.panel()` |
| 29 | Warna garis cuaca hampir sama | R16 | H8 | Setiap cuaca punya warna yang jelas berbeda | `ui.WEATHER_COLORS` |
| 30 | Pengguna tidak tahu dashboard ini tentang apa | R10 | H10 | Kalimat pengantar di bawah judul Ringkasan Eksekutif dan di panel Bantuan & kontak | `pages/executive.py`, `app.py` |
| 31 | Sulit membandingkan hari libur dengan hari kerja | R07 (tugas 4) | H6 | Grafik hari libur menampilkan selisih (%) terhadap rata-rata hari kerja langsung | `pages/weather.py` |
| 32 | Tooltip heatmap buram | HE E2 PS-1 | H1 | Tooltip kartu putih bertulisan gelap di semua grafik; batang/garis lain meredup saat disorot | `ui.PRINT_JS` |

Yang tidak berubah: data mart, query (`hr/queries.py`), jumlah KPI per halaman (3–5), urutan halaman, dan palet warna.
