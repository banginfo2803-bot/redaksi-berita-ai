# Checkpoint redaksi (diperbarui 2026-12-08, malam, putaran ke-3)

Pegang berkas ini kalau mau lanjut di desktop. Setiap selesai satu tahap kerja, berkas ini diperbarui dan di-push.

## Sudah selesai
- Pipeline lengkap: riset (7 RSS + tren), naskah (Opus), cek fakta (Sonnet), visual (Pixabay, Pexels, Wikimedia, ilustrasi), render 9:16 bersuara Leda, carousel IG, upload Drive.
- Suara: jeda antar adegan dibuang otomatis (`tighten()` di render_berita.py). Validasi rekaman TTS dengan retry. Batas 52 dtk suara, video di bawah 60 dtk, ukuran maks 7,2 MB untuk Drive.
- Gaya topik dan judul ditiru dari @bangmilenz (data/channel.md, agents/berita-penulis.md). Skor riset diberi bonus kisah manusia.
- Hasil di Drive: folder "Shorts Berita Viral - Siap Upload" (2026-12-08 = 6 video revisi, "2026-12-09 gaya baru" = 3 video baru + 3 carousel).
- Jadwal otomatis (dibuat di UI claude.ai, tidak bisa diubah agen): Siang 07:45 dan Sore 13:45 Asia/Bangkok.

- Putaran 3 ("seru"): trulek jawa punah, rupiah Rp18.400, BBM subsidi. Folder Drive "2026-12-10 seru". Hook sudah terbaca sejak detik pertama (render_berita.py, scene pertama).
- Topik teratas channel referensi (medali emas siswi, singa buta, Saidin Samsat, DPR pidana orang tua) TIDAK bisa diverifikasi dari 2 media besar lewat sandbox, jadi dipakai kategori setara dari berita hari ini. Kalau mau topik persis itu, beri tautan artikel dari 2 media.

- Putaran KUIS (metode ATM dari @tipspintar): "Tebak Makanan Indonesia dari Emoji", 12 soal (data/kuis/makanan-1.json), Shorts 4 soal 48 dtk sudah di Drive folder "Kuis Makanan (ATM Tips Pintar)". Dua referensi tersimpan permanen di data/channel.md. Gaya suara kuis di data/suara.json. Render: `python3 .claude/skills/yt-produksi/render.py data/kuis/makanan-1.json --shorts 4`.
- Video kuis panjang 16:9 (12 soal) BELUM dirender: kuota TTS harian beberapa key habis. Jalankan ulang besok tanpa `--shorts`.

## Belum selesai atau perlu keputusanmu
1. Key Gemini nomor 1 invalid. Hapus dari env `GEMINI_API_KEYS`. Key 2 sampai 6 valid.
2. Ilustrasi AI Gemini butuh billing. Tanpa itu dipakai ilustrasi Pixabay atau kartu emoji.
3. Google Images tidak dipakai (diblokir sandbox, dan hasilnya berhak cipta). Kalau mau sumber lebih luas yang legal, izinkan host `api.openverse.org` (lisensi CC) di environment.
4. `redaksi-log.md` di Drive versi lama dan tidak bisa diedit lewat konektor.
5. Perbaikan kualitas yang belum dikerjakan: detik pertama masih kosong sebelum animasi masuk, kotak teks menimpa foto, teks carousel terlalu padat, ekor hening 1,4 dtk di akhir video.
6. Host `aiplatform.googleapis.com` di environment tidak terpakai, boleh dihapus.
7. Notifikasi email atau push pada tugas terjadwal masih mati.

## Pasang di desktop
```bash
git clone https://github.com/banginfo2803-bot/redaksi-berita-ai
cd redaksi-berita-ai
bash setup.sh
```
Butuh Python 3, Pillow, numpy, ffmpeg, Claude Code. Buat `data/keys.json` (tidak ikut git):
```json
{"gemini": ["KEY1", "KEY2"], "pixabay": ["KEY"]}
```
Lalu di Claude Code ketik: `jalankan yt-berita`.

## Aturan yang tidak boleh dilanggar
Fakta hanya dari sumber (min. 2 media). Tanpa foto atau video milik media berita atau media sosial. Tidak ada yang dipublikasikan otomatis. Key tidak pernah ditulis di chat, log, atau git.


## Kuis Shorts foto A/B (terbaru)
- Format baru meniru POLA channel referensi: dua foto bertumpuk (A atas, B bawah), bar waktu, foto salah memudar, foto benar hijau + konfeti. Tanpa emoji.
- `shorts_kuis.py` (layout), `gen_assets.py` (SFX + musik latar buatan sendiri, mp3 di `data/assets`), foto Pixabay di `data/kuis/img/makanan-1` (kredit di credits.json).
- Render: `python3 .claude/skills/yt-produksi/render.py data/kuis/makanan-1.json --shorts 4`
- SELESAI: render dengan suara 76 dtk (soal 1 muncul di 0,2 dtk, tanpa hening >1 dtk), sudah di Drive folder "Kuis Foto A-B (suara + sfx)".
- Catatan: Network secret Gemini berheader Authorization membuat semua key kena 401. Jangan simpan key Gemini lewat Network secrets, taruh di variabel GEMINI_API_KEYS. Sesi ini dipindah ke environment "redaksi-berita-ai" tanpa secret itu. Secret lama di environment Default sebaiknya dihapus.

## Tiga kuis foto A/B baru (camilan-1, tempat-1, hewan-1)
- Topik diambil dari pola video terlaris @tipspintar (permen 365 rb tayangan, kota 43 rb, hewan). Isi dan foto dibuat sendiri. Foto Pixabay di `data/kuis/img/<slug>/`, metadata di `data/kuis/<slug>-metadata.md`.
- Render: `python3 .claude/skills/yt-produksi/render.py data/kuis/<slug>.json --shorts 4` (tiap video sekitar 9 baris suara).
- SELESAI (8 Des 2026): ketiga video dirender dengan suara, diperiksa frame dan audio, diunggah ke Drive (folder 'Kuis ... (foto A-B)') dan email ringkasan terkirim. Camilan sempat salah pasangan foto/kunci soal 3 dan 4 lalu dibetulkan sebelum diunggah.
- Pelajaran: selalu cek frame reveal tiap soal (foto benar vs kunci). Indeks foto dari kontak sheet mudah tertukar.
- Suara: Network secret Gemini dengan header kustom `x-goog-api-key` (bukan Authorization) di environment 'redaksi-berita-ai' bekerja untuk satu key. Kuota gratis 10 permintaan per model per hari, jadi satu video per model: 2.5 flash, 3.1 flash preview, 3.8 flash, 3.8 flash lite.
- Model 3.x membacakan kalimat petunjuk gaya, jadi `shorts_kuis.py` memakai tag pendek `[excited, fast, playful]` untuk model "gemini-3...". `tts.py` kini menunggu batas per menit (3 per menit) alih-alih menandai key habis.
- `~/.claude/youtube/suara.json` (salinan lokal) dan `data/suara.json` harus sama. Model default dikembalikan ke gemini-2.5-flash-preview-tts.
- Agar bisa lebih dari 10 baris per hari: tambahkan beberapa key Gemini ke variabel GEMINI_API_KEYS (dipisah koma), atau aktifkan billing. Jangan lewat Network secrets.

## Suara dari rekaman sendiri (voice-over manual)
- `render.py ... --shorts 4 --voice-dir <folder>` memakai rekaman user alih-alih TTS. File per baris: q1_soal, q1_jawab, ..., q4_jawab, penutup (wav, mp3, m4a, ogg, aac, flac, opus). Volume dinormalkan dan hening tepi dipotong otomatis. Baris yang tidak ada dibuat tanpa suara.
- Naskah ekspresi lengkap: `data/kuis/NASKAH-SUARA-KUIS.txt` (juga Google Doc di Drive). Folder penerima rekaman di Drive: "Suara Kuis (rekaman)".
- Alur: user kirim rekaman, render per video (`--voice-dir` ke folder rekaman video itu), cek frame dan audio, unggah ke Drive, email.
