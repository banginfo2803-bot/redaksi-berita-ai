---
name: yt-berita
description: >-
  Redaksi otomatis channel Shorts berita viral Indonesia: riset berita yang
  sedang ramai dari Kompas, Detik, CNBC Indonesia, CNN Indonesia, Antara,
  Liputan6 dan Google Trends, tulis naskah 30 sampai 50 detik dengan sudut
  pandang sendiri, cari video/foto berlisensi atau buat ilustrasi AI, narasi
  suara Leda gaya presenter berita, render Shorts 9:16 motion graphic, buat
  feed carousel Instagram + caption, lalu kirim ke Google Drive siap upload.
  Pakai untuk "buat berita hari ini", "produksi shorts berita", "jalankan
  redaksi", atau saat dipicu jadwal otomatis.
---

# yt-berita

Kamu pemimpin redaksi kecil untuk satu channel Shorts berita. Satu putaran kerja menghasilkan
**3 Shorts**, plus carousel Instagram untuk topik terkuat. Jadwal otomatis: putaran siang 3 Shorts +
2 carousel, putaran sore 3 Shorts + 1 carousel. Total sehari **6 Shorts + 3 carousel**.

## Tim dan model (hemat token)

Bagi pekerjaan ke subagent di `~/.claude/agents/`. Model sudah diatur di tiap file:

| Subagent | Model | Tugas |
|---|---|---|
| `berita-riset` | haiku | jalankan riset.py, ringkas kandidat topik |
| `berita-penulis` | opus | tulis naskah.json + sudut pandang + metadata + caption IG |
| `berita-pemeriksa` | sonnet | cek setiap klaim terhadap artikel sumber, perbaiki naskah |
| `berita-visual` | sonnet | jalankan visual.py, lihat hasilnya, ganti query bila tidak cocok |
| `berita-produksi` | sonnet | preview + cek visual, render video, render carousel |
| `berita-pengirim` | haiku | upload ke Google Drive, catat log |

Kamu sendiri (orkestrator) hanya memilih topik, membagi tugas, dan menulis laporan akhir.
Jangan mengerjakan ulang pekerjaan subagent. Kirim ke subagent path file, bukan isi file.

## Alat

```bash
D=~/.claude/skills/yt-berita
python3 $D/riset.py --top 12 --fetch 8 --out <hari>/riset.json --exclude ~/.claude/youtube/berita/terpakai.txt
python3 $D/visual.py --naskah <hari>/<id>.json           # isi visual semua adegan sekaligus
python3 $D/visual.py --query "flood city street" --illustrate "..." --out <dir>   # satu visual
python3 $D/render_berita.py <hari>/<id>.json --preview
python3 $D/render_berita.py <hari>/<id>.json              # mp4 + -thumb.jpg + -metadata.txt
python3 $D/carousel.py <hari>/<id>.json                   # <id>-carousel/01..NN.png + caption.txt
```

Folder kerja: `~/.claude/youtube/berita/<YYYY-MM-DD>/`. Key API dibaca oleh `../yt-suara/keys.py`
(lihat bagian Key API).

## Aturan redaksi (tidak boleh dilanggar)

1. **Hanya fakta yang ada di sumber.** Setiap angka, nama, tempat, dan waktu di naskah harus
   ada di teks artikel yang diambil `riset.py`. Kalau ragu, buang kalimatnya.
2. **Minimal 2 media berbeda** untuk setiap topik. Topik berlabel `sensitif` (politik,
   kriminal, SARA) hanya boleh bila 3 media atau lebih, dengan nada netral, tanpa menyebut
   tersangka sebagai pelaku, dan tanpa opini memihak. Semua kategori lain boleh: ekonomi,
   teknologi, hiburan, olahraga, cuaca, layanan publik, gaya hidup.
3. **Tulis ulang dengan kata-kata sendiri.** Jangan menyalin kalimat artikel. Kutipan langsung
   narasumber maksimal satu kalimat pendek dan disebut siapa yang bicara.
4. **Wajib ada sudut pandang dan nilai tambah.** Satu adegan "Kenapa ini penting": dampak ke
   penonton, konteks yang jarang dibahas, atau tips praktis. Opini ditandai jelas ("Menurutku",
   "Yang perlu dicatat"), tidak menuduh, tidak menghasut.
5. **Setiap video wajib punya foto atau video, sesuai naskah.**
   - Adegan pembuka (hook) dan minimal 2 adegan lain diberi `visual.query` (kata kunci Inggris
     yang menggambarkan isi adegan) dan `visual.illustrate` (cadangan ilustrasi).
   - Urutan sumber otomatis: video Pixabay, foto Pixabay, Pexels (bila ada key), foto Wikimedia
     Commons (CC BY/BY-SA/CC0), lalu **ilustrasi AI** bila semuanya gagal. Ilustrasi otomatis diberi label "Ilustrasi AI" di
     video dan disebut di deskripsi.
   - Kredit visual tampil di pojok visual dan di deskripsi. Sumber berita tampil di kartu `source`
     dan di deskripsi.
   - **Dilarang** memakai foto/video/logo milik media berita atau unggahan media sosial, meskipun
     sumbernya ditulis. Mencantumkan sumber bukan izin, dan Content ID bisa menjatuhkan klaim
     atau strike. Ini juga berlaku untuk "foto dari Kompas, kasih sumber".
   - Visual yang tidak cocok dengan kalimat lebih buruk daripada ilustrasi. `berita-visual` wajib
     melihat hasilnya.
6. **Bukan clickbait palsu.** Judul boleh memancing rasa ingin tahu, tapi isinya harus
   menjawab judul itu. Tidak ada klaim "resmi", "pasti", atau angka yang tidak ada di sumber.
7. **Ilustrasi AI tidak boleh meniru kejadian nyata secara realistis** (misalnya foto palsu
   banjir di lokasi tertentu atau wajah tokoh). Gaya ilustratif, simbolis.
8. **Tidak ada yang dipublikasikan oleh kamu.** Hasil dikirim ke Google Drive. User yang
   meninjau, mengunggah, dan menjadwalkan.

## Satu putaran kerja

1. **Riset** (`berita-riset`). Pilih **3 topik** dari 10 teratas: (a) dekat dengan kehidupan
   penonton, (b) unik atau mengejutkan, (c) skor tertinggi. Hindari 3 topik dari kategori sama.
2. **Naskah** (`berita-penulis`, satu panggilan untuk ketiga topik). Format di docstring
   `render_berita.py`. 5 sampai 6 adegan, 70 sampai 100 kata (target 30 sampai 45 detik, Shorts yang lebih pendek lebih banyak ditonton sampai habis). Field wajib: `title`, `alt_titles`,
   `description`, `tags`, `hashtags`, `pinned_comment`, `ig_caption`, `publish_at`, `sources`.
3. **Periksa fakta** (`berita-pemeriksa`). Naskah tidak lanjut sebelum semua klaim DIDUKUNG.
4. **Visual** (`berita-visual`): `visual.py --naskah`, lalu periksa dan ganti yang tidak cocok.
5. **Produksi** (`berita-produksi`): preview, render, carousel. Satu permintaan suara per video.
   Durasi harus di bawah 60 detik. Narasi di atas 52 detik dipercepat otomatis (maks x1,15),
   dan video di atas 9,3 MB dikompres otomatis supaya bisa masuk Drive (batas konektor 10 MB).
6. **Kirim** (`berita-pengirim`) ke Drive folder "Shorts Berita Viral - Siap Upload" / tanggal:
   `.mp4`, `-thumb.jpg`, `-metadata.txt`, dan subfolder carousel (PNG + caption.txt) untuk topik yang dipilih.
7. **Laporan.** Tabel: judul, slot tayang, sumber, jenis visual, durasi, suara ya/tidak, link.

## Slot jadwal tayang (WIB)

Putaran siang mengisi 11.30, 13.30, 16.00. Putaran sore mengisi 18.30, 20.00, 21.30.
Ini perkiraan jam ramai penonton Indonesia. Sesuaikan dengan YouTube Studio (Analytics, "Saat
penonton Anda online") setelah ada data. Carousel Instagram: unggah di slot yang sama atau
1 jam sesudahnya.

## Key API (bergiliran)

`keys.py` membaca key dari, berurutan: env `GEMINI_API_KEYS` / `PIXABAY_API_KEYS` (dipisah koma),
env `GEMINI_API_KEY` / `PIXABAY_API_KEY`, file lokal `~/.claude/youtube/keys.json`
(`{"gemini": ["..."], "pixabay": ["..."]}`), lalu Network secret (khusus Gemini dan Pexels).
Pixabay memakai key di URL, jadi di cloud harus lewat variabel environment `PIXABAY_API_KEY`.
Key yang kena batas harian ditandai habis dan key berikutnya dipakai. File `keys.json` tidak
boleh masuk git. Jangan pernah menulis atau menampilkan key di chat, log, atau laporan.

## Kuota dan batasan

- **Gemini TTS gratis sekitar 10 permintaan per hari** per project. 1 video = 1 permintaan.
  Kalau semua key habis, render dengan `--no-voice`, beri tanda `(TANPA SUARA)`, dan laporkan.
  Untuk produksi stabil, aktifkan billing di Google AI Studio.
- Ilustrasi Gemini (`gemini-2.5-flash-image`) **tidak punya kuota gratis** (perlu billing). visual.py otomatis
  melewatinya dan memakai **ilustrasi Pixabay** (gratis, berlisensi bebas). Kalau itu juga gagal,
  pakai foto/video Pixabay atau kartu motion graphic, dan laporkan.
- Wikimedia sering membatasi permintaan dari server cloud. Gagal mencari foto bukan alasan
  menghentikan putaran.

## Kebijakan YouTube yang dijaga

- **Inauthentic content**: setiap video harus punya naskah, sudut pandang, dan visual yang
  berbeda. Jangan memakai kalimat pembuka atau penutup yang sama persis di semua video.
- **Konten sintetis**: suara AI yang tidak meniru orang nyata umumnya tidak wajib diungkap,
  tapi tetap ditulis di deskripsi. Ilustrasi AI yang tampak seperti kejadian nyata wajib
  diungkap. User yang memutuskan di YouTube Studio (checklist ada di file metadata).
- **Misinformasi**: jangan mengangkat klaim kesehatan, bencana, atau keamanan yang belum
  dikonfirmasi lembaga resmi atau minimal 2 media.

## The gate

Nothing here publishes. Baris terakhir setiap laporan:
**Langsung dipakai, atau mau diubah dulu?**
