#!/usr/bin/env python3
"""collect.py - ambil daftar video publik beberapa channel untuk yt-viral / yt-audit.

    python3 collect.py @TipsPintar @Prestasi-Id --limit 300 --out collected.json
    python3 collect.py --search "tebak gambar" --search "tebak emoji" --out found.json

Kenapa dua kali ambil: kalau YouTube diminta bahasa Indonesia, yt-dlp salah membaca
angka views ("4,1 jt" jadi 4). Jadi views diambil dari versi Inggris, judul dari versi
Indonesia, lalu digabung berdasarkan id video. Hanya daftar publik, tanpa login.
Butuh yt-dlp dan akses ke www.youtube.com.
"""
import json, subprocess, sys

def ytdlp(url, lang=None, limit=300):
    cmd = ["yt-dlp", "--flat-playlist", "-J", "--playlist-end", str(limit)]
    if lang: cmd += ["--extractor-args", f"youtube:lang={lang}"]
    r = subprocess.run(cmd + [url], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        sys.stderr.write(f"gagal: {url}\n{r.stderr[-400:]}\n"); return {}
    return json.loads(r.stdout)

def norm(c):
    if c.startswith("http"): return c.rstrip("/") + ("" if c.rstrip("/").endswith("/videos") else "/videos")
    if c.startswith("UC"): return f"https://www.youtube.com/channel/{c}/videos"
    return f"https://www.youtube.com/{c if c.startswith('@') else '@'+c}/videos"

def main():
    a = sys.argv[1:]; out = "collected.json"; limit = 300; searches = []; chans = []
    i = 0
    while i < len(a):
        if a[i] == "--out": out = a[i+1]; i += 2
        elif a[i] == "--limit": limit = int(a[i+1]); i += 2
        elif a[i] == "--search": searches.append(a[i+1]); i += 2
        else: chans.append(a[i]); i += 1
    if not chans and not searches: print(__doc__); sys.exit(1)
    if searches:
        found = {}
        for q in searches:
            d = ytdlp(f"ytsearch30:{q}", "id", 30)
            for x in d.get("entries", []):
                if x.get("channel_id"):
                    f = found.setdefault(x["channel_id"], {"channel": x.get("channel"), "hits": 0})
                    f["hits"] += 1
        rows = sorted(({"channel_id": k, **v} for k, v in found.items()), key=lambda r: -r["hits"])
        json.dump(rows, open(out, "w"), ensure_ascii=False, indent=1)
        for r in rows: print(f"{r['hits']:3}  {r['channel']}  {r['channel_id']}")
        return
    rows = []
    for c in chans:
        url = norm(c)
        en = ytdlp(url, None, limit); idn = ytdlp(url, "id", limit)
        views = {x["id"]: x.get("view_count") for x in en.get("entries", [])}
        name = idn.get("channel") or en.get("channel") or c
        n = 0
        for rank, x in enumerate(idn.get("entries", []) or en.get("entries", [])):
            v = views.get(x["id"])
            if v is None: continue
            rows.append({"channel": name, "title": x.get("title"), "views": v,
                         "url": f"https://youtu.be/{x['id']}", "duration": x.get("duration"),
                         "rank_new": rank}); n += 1
        print(f"{name}: {n} video")
    json.dump(rows, open(out, "w"), ensure_ascii=False)
    print(f"tersimpan {len(rows)} baris ke {out}  (rank_new 0 = paling baru)")

if __name__ == "__main__":
    main()
