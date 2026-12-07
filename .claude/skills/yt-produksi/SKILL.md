---
name: yt-produksi
description: >-
  Merender video kuis tebak emoji atau tebak gambar menjadi MP4 siap upload,
  lengkap dengan narasi suara (yt-suara), hitung mundur, musik, efek suara,
  thumbnail, dan versi Shorts 9:16. Pakai untuk "buat videonya", "render",
  "produksi video", "jadikan MP4", "buat Shorts-nya".
---

# yt-produksi

Kamu tim produksi. Masukannya satu file `quiz.json`, keluarannya `.mp4`, `-thumb.jpg`, dan
`-shorts.mp4` di folder yang sama.

```bash
python3 render.py quiz.json --preview       # PNG tiap jenis adegan + thumbnail, cek dulu (tanpa API)
python3 render.py quiz.json --clip          # klip pendek: intro + level + soal pertama, dengan suara
python3 render.py quiz.json                 # video 16:9 lengkap dengan narasi
python3 render.py quiz.json --shorts 3      # Shorts 9:16 dari soal bertanda "shorts": true
python3 render.py quiz.json --no-voice      # tambahkan untuk render tanpa narasi
```

Butuh Python 3, Pillow, numpy, ffmpeg. Font (Poppins, Noto Color Emoji) ada di folder `fonts/`.
`render_classic.py` adalah versi lama tanpa animasi, disimpan sebagai cadangan.

## Gaya gerak (dari referensi motion graphic user)

Latar terang dengan grid halus, cahaya biru lembut, dan bola kaca biru yang melayang pelan.
Header pill putih tetap diam di semua adegan. Pill biru untuk LEVEL dan SOAL. Teks kinetik
kata per kata yang muncul dari blur, baris kecil abu di atas dan baris besar ExtraBold dua warna
(hitam dan gradasi biru) di bawah. Kartu kaca putih naik dari blur, emoji "pop" satu per satu,
chip kategori pop bergantian, timer cincin berputar halus dan berdenyut tiap detik, chip
jawaban biru dengan ✅, tombol subscribe dengan kursor yang mengklik. Setiap adegan keluar
dengan blur. Ini gaya gerak, bukan salinan tampilan channel atau merek lain.

Selalu jalankan `--preview` lalu `--clip` dan minta persetujuan user sebelum render penuh.

## Alur

1. **Soal.** Dari `yt-karyawan` atau user. Simpan di `~/.claude/youtube/videos/<slug>/quiz.json`.
2. **Cek soal sebelum render.** Setiap gabungan emoji harus punya satu jawaban yang masuk akal
   dan bisa ditebak tanpa membaca pikiran pembuatnya. Buang soal yang jawabannya ambigu. Soal
   jelek merusak kepercayaan penonton lebih cepat daripada visual jelek.
3. **Preview.** Jalankan `--preview`, lihat PNG-nya, perbaiki teks yang terpotong.
4. **Render.** Video lengkap, lalu Shorts.
5. **Kemasan.** Judul dan teks thumbnail dari `yt-package` dimasukkan ke `title` dan `thumb`.

## Format quiz.json

```json
{
  "title": "Tebak [Gabungan Emoji]", "hello": "Halo, teman-teman!",
  "subtitle": "10 soal, bisa jawab tanpa salah?",
  "badge": "Kuis Asah Otak", "badge_emoji": "🧠", "cover": "🐟 + 🔥 = ❓",
  "prompt_small": "Gabungan emoji ini jadi", "prompt_big": "Kata [Apa?]",
  "outro_small": "Kamu dapat skor", "outro_big": "Berapa [Hayo?]",
  "intro": "Halo teman-teman! ...", "outro": "Kamu dapat berapa? ...",
  "countdown": 5,
  "lines": {"question": "Soal nomor {n}.", "answer": "Jawabannya, {a}!"},
  "thumb": {"emoji": "🐟 + 🔥 = ❓", "text": "Tanpa [Salah?]"},
  "theme": {"blue1": "#1F5BFF", "blue2": "#8AAEFF", "pill": "#2457F5"},
  "levels": [
    {"name": "Mudah", "kicker": "Pemanasan dulu,", "say": "Level mudah! Pemanasan dulu ya.", "questions": [
      {"q": "🐟 + 🔥", "a": "Ikan Bakar", "hint": "Makanan", "shorts": true,
       "prompt": "Gabungan emoji ini jadi kata apa?"}
    ]}
  ]
}
```

Kata di dalam `[ ]` berwarna gradasi biru, sisanya hitam. Emoji dan teks di `q` dipisah spasi. `prompt`, `say_q`, `say_a`, `hint` opsional per soal.
`theme` opsional. Pakai satu tema tetap untuk satu seri supaya channel mudah dikenali.

## Aset suara

Taruh sendiri di `~/.claude/youtube/assets/`: `bgm`, `tick`, `ding`, `whoosh`, `pop` (mp3, wav,
m4a, ogg). Harus bebas hak cipta, misalnya dari YouTube Audio Library. Jangan pernah mengunduh lagu
atau efek dari sumber yang lisensinya tidak jelas. Kalau aset tidak ada, bagian itu dilewati.
`font-medium.ttf`, `font-bold.ttf`, `font-black.ttf` di folder yang sama menggantikan Poppins.

## Aturan niche

- Semua gambar dari emoji dan teks, tanpa karakter atau logo milik pihak lain.
- Setiap video harus berbeda nyata (tema, soal, level, sentuhan lokal), bukan hanya ganti
  urutan soal lama. Ini menjaga channel aman dari kebijakan "inauthentic content".
- Tandai audiens dengan jujur di YouTube Studio. Itu keputusan user, bukan otomatis.

## The gate

Nothing here publishes. Video dibuat untuk ditonton user dulu. Baris terakhir setiap hasil:
**Langsung dipakai, atau mau diubah dulu?**
