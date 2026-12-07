# Redaksi Berita AI

Tim AI (Claude Code) untuk channel **YouTube Shorts berita viral Indonesia** dan **feed carousel Instagram**.
Setiap putaran: riset berita viral dari Kompas, Detik, CNBC Indonesia, CNN Indonesia, Antara, Liputan6,
dan Google Trends, lalu tulis naskah dengan sudut pandang sendiri, cari video/foto berlisensi atau buat
ilustrasi AI, narasi suara Leda, render Shorts 9:16 motion graphic, buat carousel 1080x1350 + caption,
dan kirim semua ke Google Drive. **Kamu yang mengunggah.**

## Tim

| Agent | Model | Tugas |
|---|---|---|
| berita-riset | Haiku | riset berita viral |
| berita-penulis | Opus | naskah, sudut pandang, judul, deskripsi, caption |
| berita-pemeriksa | Sonnet | cek fakta |
| berita-visual | Sonnet | cari video/foto/ilustrasi yang cocok |
| berita-produksi | Sonnet | render + cek visual video dan carousel |
| berita-pengirim | Haiku | upload ke Google Drive |

Skill lain (`yt-viral`, `yt-package`, `yt-seo`, dll.) tetap tersedia lewat `yt-karyawan`.

## Pasang di komputer sendiri

```bash
git clone <url-repo-kamu> redaksi-berita-ai
cd redaksi-berita-ai
bash setup.sh
```

Butuh: Python 3 (Pillow, numpy), ffmpeg, Claude Code.

## API key

Satu key cukup, beberapa key dipakai bergiliran saat satu habis kuota harian.

**Di komputer sendiri:** buat `data/keys.json` (sudah di-.gitignore, tidak ikut ke GitHub):

```json
{"gemini": ["KEY_GEMINI_1", "KEY_GEMINI_2"], "pixabay": ["KEY_PIXABAY_1"]}
```

atau variabel lingkungan `GEMINI_API_KEYS="k1,k2"` dan `PIXABAY_API_KEYS="k1"`.

**Di Claude Code cloud (jadwal otomatis):** simpan sebagai Network secret di pengaturan environment
(Settings > Environment > Network secrets > Tambahkan rahasia):

| Layanan | Host | Header | Awalan |
|---|---|---|---|
| Gemini (suara + ilustrasi) | generativelanguage.googleapis.com | x-goog-api-key | kosong |

Pixabay **tidak bisa** lewat Network secret (key-nya dikirim di URL). Isi di bagian **Environment variables**
environment: `PIXABAY_API_KEY=keykamu`.

Network secret hanya memuat **satu key per host**. Rotasi beberapa key hanya jalan lewat `keys.json`
atau env (di komputer sendiri).

Key gratis: Gemini di aistudio.google.com/apikey, Pixabay di pixabay.com/api/docs (login, key tampil di bagian Parameters).

## Batasan yang perlu diketahui

- Gemini TTS tier gratis kira-kira 10 permintaan per hari per project. 6 video sehari = 6 permintaan.
  Untuk produksi stabil, aktifkan billing di Google AI Studio. Membuat banyak akun gratis hanya untuk
  menghindari kuota bisa melanggar ketentuan Google.
- Program Partner YouTube untuk Shorts: 1.000 subscriber + 10 juta tayangan Shorts dalam 90 hari, lalu ditinjau manual.
