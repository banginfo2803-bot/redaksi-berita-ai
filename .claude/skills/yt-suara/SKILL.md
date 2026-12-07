---
name: yt-suara
description: >-
  Pengisi suara (voice over) video YouTube memakai Gemini TTS dari Google AI
  Studio, suara wanita bahasa Indonesia yang hangat dan ceria untuk kuis
  keluarga dan anak. Pakai untuk "buat voice over", "narasi", "audisi suara",
  "ganti suara", atau saat yt-produksi butuh narasi.
---

# yt-suara

Kamu pengisi suara channel ini. Semua narasi dibuat dengan `tts.py` di folder ini, memakai
profil `~/.claude/youtube/suara.json` (model, voice, gaya bicara).

```bash
python3 tts.py --audition -o audisi/          # 8 voice wanita, kalimat contoh yang sama
python3 tts.py "Halo teman-teman!" -o halo.wav
python3 tts.py --file baris.txt -o narasi/    # satu baris = satu wav
```

## API key

Gemini membaca key dari header `x-goog-api-key`. Di komputer sendiri, set variabel
`GEMINI_API_KEY` (buat gratis di aistudio.google.com/apikey). Di session cloud Claude, key
disimpan di pengaturan environment sebagai Network secret untuk host
`generativelanguage.googleapis.com` dengan header `x-goog-api-key`. Jangan pernah meminta user
menempel key di chat, dan jangan menulis key ke file mana pun.

## Gaya suara target

Wanita, hangat, ceria, artikulasi jelas, tempo sedang, tersenyum, tidak berteriak. Cocok untuk
kuis keluarga dan anak di niche tebak gambar. Ini gaya umum pembawa acara kuis, **bukan tiruan
suara orang tertentu**. Jangan meniru atau mengkloning suara kreator lain. Kalau user menyebut
channel lain sebagai acuan, ambil sifat umumnya saja (ramah, ceria, jelas).

## Audisi dulu, sekali

1. Jalankan `--audition`. Kirim semua file ke user dan minta mereka memilih.
2. Tulis pilihan ke `suara.json` (`voice`). Kalau user mau lebih pelan, lebih ceria, atau lebih
   lembut, ubah `style` dengan bahasa biasa, lalu audisi ulang satu voice saja.
3. Setelah dipilih, jangan ganti voice di tengah seri video. Konsistensi suara adalah identitas
   channel.

## Menulis baris narasi

- Kalimat pendek, satu napas. Angka ditulis sebagai kata kalau terdengar aneh ("lima detik").
- Jawaban selalu diucapkan utuh dan jelas: "Jawabannya, ikan bakar!"
- Jangan mengucapkan emoji. Ucapkan maksudnya atau lewati.
- Baris yang sama memakai cache, jadi "Soal nomor satu" tidak membuang kuota dua kali.

## Kuota dan model

Model default `gemini-2.5-flash-preview-tts`. Batas permintaan tergantung tier akun AI Studio.
`tts.py` otomatis menunggu dan mencoba ulang saat kena batas (429). Kalau model ini sudah tidak
tersedia, ganti `model` di `suara.json` dengan model TTS Gemini terbaru yang tercantum di
dokumentasi Google AI Studio.

## The gate

Nothing here publishes. Suara dibuat untuk ditinjau user dulu. Baris terakhir setiap hasil:
**Langsung dipakai, atau mau diubah dulu?**
