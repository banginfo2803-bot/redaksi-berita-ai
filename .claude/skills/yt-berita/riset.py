#!/usr/bin/env python3
"""riset.py - cari berita yang sedang viral dari beberapa media Indonesia, lalu urutkan.

    python3 riset.py                       # tampilkan 15 topik teratas
    python3 riset.py --top 10 --out riset.json --fetch 6
                                           # simpan JSON + ambil isi artikel 6 topik teratas
    python3 riset.py --exclude terpakai.txt
                                           # lewati topik yang sudah pernah dibuat (satu kata kunci per baris)

Sinyal viral yang dipakai, semuanya dari halaman publik:
  1. jumlah MEDIA BERBEDA yang memuat cerita yang sama (bobot terbesar)
  2. masuk halaman terpopuler / tren (Kompas Tren, Detik Terpopuler)
  3. cocok dengan kata kunci Google Trends Indonesia (dengan perkiraan volume pencarian)
  4. kebaruan (jam sejak terbit)
Semua kategori ikut. Topik politik dan kriminal hanya lolos bila dimuat minimal 3 media.
Hanya membaca judul, ringkasan, dan isi untuk bahan naskah. Isi artikel tidak boleh disalin ke video.
"""
import html, json, os, re, ssl, sys, time, urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
RSS = [
    ("Detik", "https://news.detik.com/rss"),
    ("CNBC Indonesia", "https://www.cnbcindonesia.com/rss"),
    ("CNN Indonesia", "https://www.cnnindonesia.com/rss"),
    ("Antara", "https://www.antaranews.com/rss/terkini.xml"),
    ("Liputan6", "https://feed.liputan6.com/rss/news"),
    ("Liputan6", "https://feed.liputan6.com/rss/bisnis"),
    ("Liputan6", "https://feed.liputan6.com/rss/showbiz"),
]
POPULAR = [
    ("Kompas", "https://www.kompas.com/tren", r'href="(https://www\.kompas\.com/[a-z]+/read/20\d\d/[^"]+)"'),
    ("Kompas", "https://www.kompas.com/", r'href="(https://www\.kompas\.com/[a-z]+/read/20\d\d/[^"]+)"'),
    ("Liputan6", "https://www.liputan6.com/", r'href="(https://www\.liputan6\.com/[a-z-]+/read/\d+/[^"?#]+)"'),
    ("Detik", "https://www.detik.com/terpopuler", r'href="(https://[a-z]+\.detik\.com/[a-z-]+/d-\d+/[^"?]+)"'),
]
TRENDS = "https://trends.google.com/trending/rss?geo=ID"
SENSITIF = re.compile(r"\b(pilkada|pemilu|capres|partai|dpr|kpk|korupsi|tersangka|polisi|polda|polres|bunuh|tewas|"
                      r"pembunuhan|pencurian|perampokan|narkoba|ditangkap|penangkapan|demo|unjuk rasa|sidang|vonis|"
                      r"pemerkosaan|pencabulan|teror|sara)\b", re.I)
STOP = set("""yang dan di ke dari ini itu untuk dengan pada dalam akan ada adalah karena juga tidak bisa jadi
oleh atau saat setelah sebelum lebih soal kata begini begitu ini ini simak cek berikut hingga usai jelang
para kian masih sudah telah baru buat bagi tak bakal lagi apa siapa kenapa mengapa bagaimana kapan mana
viral video foto terbaru terkini hari ini besok kemarin resmi warga netizen ramai heboh 2024 2025 2026 rp""".split())

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "id-ID,id;q=0.9"})
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read().decode("utf-8", "replace")

def clean(s):
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s or "", flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()

def parse_rss(src, xml):
    out = []
    for it in re.findall(r"<item\b.*?</item>", xml, re.S):
        g = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1]
        title, link, desc, pub = clean(g("title")), clean(g("link")), clean(g("description"))[:400], clean(g("pubDate"))
        img = (re.search(r'<enclosure[^>]+url="([^"]+)"', it) or re.search(r'<img[^>]+src="([^"]+)"', it) or [None, ""])[1]
        try: ts = parsedate_to_datetime(pub).astimezone(timezone.utc).timestamp() if pub else None
        except Exception: ts = None
        if title and link: out.append({"source": src, "title": title, "url": link, "summary": desc, "ts": ts, "popular": False, "image": img})
    return out

def slug_title(url):
    s = url.rstrip("/").split("/")[-1]
    s = re.sub(r"^\d+[-.]?", "", s); s = re.sub(r"\.html?$", "", s)
    return s.replace("-", " ").strip().capitalize()

def parse_popular(src, page, pat):
    out, seen = [], set()
    for m in re.finditer(pat, page):
        u = m.group(1).split("?")[0]
        if u in seen: continue
        seen.add(u)
        out.append({"source": src, "title": slug_title(u), "url": u, "summary": "", "ts": None, "popular": True, "image": ""})
    return out

def parse_trends(xml):
    out = []
    for it in re.findall(r"<item>.*?</item>", xml, re.S):
        t = clean((re.search(r"<title>(.*?)</title>", it, re.S) or [None, ""])[1]).lower()
        tr = (re.search(r"<ht:approx_traffic>([^<]+)", it) or [None, "0"])[1]
        n = int(re.sub(r"[^\d]", "", tr) or 0)
        if t: out.append((t, n))
    return out

def toks(s):
    w = re.findall(r"[a-z0-9]+", s.lower())
    return {x for x in w if len(x) > 2 and x not in STOP}

def cluster(items):
    """Kelompokkan per cerita. Artikel dibandingkan dengan artikel PERTAMA (seed) tiap kelompok,
    supaya kata kunci tidak merembet dan berita berbeda tidak tercampur."""
    groups = []
    for it in items:
        tk = toks(it["title"]); best, bs = None, 0
        for g in groups:
            inter = len(tk & g["seed"]); j = inter / (len(tk | g["seed"]) or 1)
            if (inter >= 3 and j >= 0.2) or (inter >= 2 and j >= 0.3):
                if j > bs: best, bs = g, j
        if best: best["items"].append(it); best["tokens"] |= tk
        else: groups.append({"items": [it], "seed": tk, "tokens": set(tk)})
    return groups

HUMAN = re.compile(r"\b(bocah|siswi|siswa|ibu|nenek|kakek|warga|pedagang|pelajar|guru|petugas|medali|juara|harga|mahal|viral|nyamar|ternyata|korban|selamat|haru|dipuji|diundang)\b", re.I)

def score(groups, trends, now):
    res = []
    for g in groups:
        srcs = {i["source"] for i in g["items"]}
        pop = any(i["popular"] for i in g["items"])
        tr_hit = [(k, n) for k, n in trends if toks(k) and toks(k) <= g["tokens"] | toks(" ".join(i["title"] for i in g["items"]))]
        ts = [i["ts"] for i in g["items"] if i["ts"]]
        age_h = (now - max(ts)) / 3600 if ts else 6
        s = len(srcs) * 10 + (6 if pop else 0) + sum(4 + min(6, n // 1000) for _, n in tr_hit) - min(age_h, 24) * 0.5
        text = " ".join(i["title"] + " " + i["summary"] for i in g["items"])
        s += min(8, 2 * len(set(m.lower() for m in HUMAN.findall(text))))
        sens = bool(SENSITIF.search(text))
        if sens and len(srcs) < 3: continue
        main = max(g["items"], key=lambda i: (bool(i["summary"]), len(i["title"])))
        res.append({"score": round(s, 1), "sources": sorted(srcs), "n_sources": len(srcs), "popular": pop,
                    "trends": [k for k, _ in tr_hit], "age_hours": round(age_h, 1), "sensitive": sens,
                    "headline": main["title"], "keywords": sorted(g["tokens"])[:12],
                    "articles": [{k: i[k] for k in ("source", "title", "url", "summary", "image")} for i in g["items"]]})
    return sorted(res, key=lambda r: -r["score"])

def article_text(url):
    try: page = get(url)
    except Exception as e: return f"(gagal ambil: {e})"
    page = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    ps = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S)]
    ps = [p for p in ps if len(p) > 60 and not re.search(r"baca juga|simak|copyright|hak cipta|ikuti kami|download|klik", p, re.I)]
    return "\n".join(ps[:25])

def main():
    a = sys.argv[1:]
    def opt(n, d=None):
        if n in a: i = a.index(n); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    top, out, fetch, excl = int(opt("--top", 15)), opt("--out"), int(opt("--fetch", 0)), opt("--exclude")
    items, errs = [], []
    for src, url in RSS:
        try: items += parse_rss(src, get(url))
        except Exception as e: errs.append(f"{src}: {e}")
    for src, url, pat in POPULAR:
        try: items += parse_popular(src, get(url), pat)
        except Exception as e: errs.append(f"{src} populer: {e}")
    try: trends = parse_trends(get(TRENDS))
    except Exception as e: trends = []; errs.append(f"Google Trends: {e}")
    seen, uniq = set(), []
    for i in items:
        if i["url"] not in seen: seen.add(i["url"]); uniq.append(i)
    used = set()
    if excl and os.path.exists(excl): used = {l.strip().lower() for l in open(excl, encoding="utf-8") if l.strip()}
    now = time.time()
    res = score(cluster(uniq), trends, now)
    if used: res = [r for r in res if not any(u in r["headline"].lower() for u in used)]
    res = res[:top]
    for r in res[:fetch]:
        for art in r["articles"][:3]:
            art["text"] = article_text(art["url"])
    meta = {"generated": datetime.now(timezone.utc).isoformat(), "n_articles": len(uniq), "trends": trends[:20], "errors": errs}
    if out: json.dump({"meta": meta, "topics": res}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n  {len(uniq)} artikel dari {len({i['source'] for i in uniq})} media, {len(trends)} tren Google\n")
    for k, r in enumerate(res, 1):
        flag = " [sensitif]" if r["sensitive"] else ""
        print(f"  {k:2}. {r['score']:5.1f}  {r['n_sources']} media{' +populer' if r['popular'] else ''}"
              f"{' +trends:' + ','.join(r['trends']) if r['trends'] else ''}  {r['age_hours']}j{flag}")
        print(f"      {r['headline'][:110]}")
        print(f"      {', '.join(r['sources'])}")
    if errs: print("\n  gagal: " + "; ".join(errs))
    if out: print(f"\n  tersimpan: {out}")

if __name__ == "__main__":
    main()
