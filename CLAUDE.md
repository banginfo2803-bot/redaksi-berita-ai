# Redaksi Berita AI

Repo ini berisi tim AI untuk channel YouTube Shorts berita viral Indonesia + feed carousel Instagram.

## Wajib di awal setiap sesi

```bash
bash setup.sh
```

Ini memasang skill dan agent ke `~/.claude` dan menautkan `~/.claude/youtube` ke folder `data/`.

## Putaran redaksi (sesi terjadwal)

1. Jalankan `bash setup.sh`.
2. Di Google Drive, cari file `redaksi-terpakai.txt` di folder "Shorts Berita Viral - Siap Upload".
   Kalau ada, salin isinya ke `data/berita/terpakai.txt` supaya topik lama tidak diulang.
3. Pakai skill `yt-berita` dan jalankan satu putaran (3 Shorts + carousel sesuai jumlah di prompt jadwal) memakai subagent
   `berita-*` sesuai tabel di SKILL.md. Model tiap subagent sudah diatur, jangan dikerjakan sendiri.
4. Setelah upload, perbarui `redaksi-terpakai.txt` di Drive (buat bila belum ada) dengan isi
   terbaru `data/berita/terpakai.txt`, dan tambahkan ringkasan putaran ke `redaksi-log.md` di Drive.
5. Jangan commit atau push hasil render. Jangan publikasikan apa pun ke YouTube atau Instagram.

## Aturan keras

- Jangan pernah menulis, mencetak, atau meminta API key di chat, log, commit, atau file yang masuk git.
- Jangan memakai foto atau video dari situs berita atau media sosial, meski diberi kredit.
- Semua fakta harus ada di artikel sumber, minimal 2 media.

## Catatan orkestrator

- Jalankan subagent di foreground (`run_in_background: false`) dan berurutan sesuai alur, supaya putaran
  tidak terputus di tengah. Satu putaran harus selesai sampai laporan akhir dalam satu sesi.
- Kirim ke subagent path file, bukan isi file, supaya hemat token.
