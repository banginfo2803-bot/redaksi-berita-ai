#!/usr/bin/env python3
"""visual.py - cari visual yang cocok dengan naskah: video/foto stok, foto berlisensi, atau ilustrasi AI.

    python3 visual.py --query "factory workers" --out vis/s1             # urutan otomatis
    python3 visual.py --query "rain flood city" --kind video --out vis/s2
    python3 visual.py --illustrate "ilustrasi pabrik baterai dimatikan karena serangan siber" --out vis/s3
    python3 visual.py --naskah naskah.json     # isi visual SEMUA adegan yang punya "query"/"illustrate"

Urutan sumber (berhenti di yang pertama berhasil):
  1. Pixabay video (kind=video atau auto)    Pixabay Content License: gratis, boleh komersial
  2. Pixabay foto                             Pixabay Content License
  3. Pexels video / foto (bila ada key)       lisensi Pexels
  4. Wikimedia Commons foto                   CC BY / CC BY-SA / CC0 / public domain (NC & ND dibuang)
  5. Ilustrasi AI Gemini (--illustrate)       diberi label "Ilustrasi AI" di video (butuh billing)
  6. Ilustrasi Pixabay (vektor/gambar)        gratis, diberi label "Ilustrasi"

Hasil: <out>/visual.(mp4|jpg|png) + <out>/visual.json berisi type, file, credit, source, label.
TIDAK mengambil foto/video dari situs berita atau media sosial: mencantumkan sumber bukan izin.

Key: PIXABAY_API_KEY(S) / PEXELS_API_KEY(S) / GEMINI_API_KEY(S) atau ~/.claude/youtube/keys.json, atau Network secret.
"""
import base64, html, json, os, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-suara"))
import keys as K  # noqa: E402

UA = "yt-berita/1.0 (pencarian visual berlisensi bebas untuk video berita)"
CTX = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
OK_LIC = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? ?[1-4]\.0|cc by(-sa)?|attribution|cc-by)", re.I)
IMG_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")

def req(url, headers=None, data=None, binary=False, tries=3):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(r, timeout=60, context=CTX) as f:
                b = f.read(); return b if binary else b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and i < tries - 1: time.sleep(4 * (i + 1)); continue
            raise

def strip(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

# ---------- Pixabay ----------
def pixabay(query, kind, image_type="photo"):
    """Key Pixabay dikirim di URL, jadi wajib dari env/keys.json. Tanpa key: lewati."""
    q = query[:100]
    for key in K.usable("pixabay"):
        try:
            if kind == "video":
                d = json.loads(req("https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
                    {"key": key, "q": q, "safesearch": "true", "per_page": 15, "lang": "en"})))
                for v in d.get("hits", []):
                    if not (4 <= v.get("duration", 0) <= 60): continue
                    vs = v.get("videos", {})
                    f = next((vs[k] for k in ("medium", "large", "small") if vs.get(k, {}).get("url") and (vs[k].get("height") or 0) >= 540), None)
                    if f:
                        return {"type": "video", "url": f["url"], "credit": f"Video: {v.get('user', 'Pixabay')} / Pixabay",
                                "source": v.get("pageURL"), "license": "Pixabay Content License"}
            else:
                d = json.loads(req("https://pixabay.com/api/?" + urllib.parse.urlencode(
                    {"key": key, "q": q, "image_type": image_type, "orientation": "horizontal", "safesearch": "true",
                     "per_page": 15, "min_width": 1000, "lang": "en"})))
                for p in d.get("hits", []):
                    ill = image_type != "photo"
                    return {"type": "photo", "url": p.get("largeImageURL") or p["webformatURL"],
                            "credit": f"{'Ilustrasi' if ill else 'Foto'}: {p.get('user', 'Pixabay')} / Pixabay", "source": p.get("pageURL"),
                            "license": "Pixabay Content License", **({"label": "Ilustrasi"} if ill else {})}
            return None
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 429): K.mark_exhausted("pixabay", key, 3600 if e.code == 429 else 86400); continue
            raise
    return None

# ---------- Pexels ----------
def pexels(query, kind):
    for key in K.usable("pexels"):
        try:
            if kind == "video":
                d = json.loads(req("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
                    {"query": query, "orientation": "portrait", "per_page": 10, "size": "medium"}), {"Authorization": key}))
                for v in d.get("videos", []):
                    if not (4 <= v.get("duration", 0) <= 40): continue
                    files = sorted([f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 960],
                                   key=lambda f: f.get("height") or 9999)
                    if files:
                        f = files[0]
                        return {"type": "video", "url": f["link"], "credit": f"Video: {v['user']['name']} / Pexels",
                                "source": v.get("url"), "license": "Lisensi Pexels"}
            else:
                d = json.loads(req("https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
                    {"query": query, "orientation": "landscape", "per_page": 10}), {"Authorization": key}))
                for p in d.get("photos", []):
                    return {"type": "photo", "url": p["src"]["large2x"], "credit": f"Foto: {p['photographer']} / Pexels",
                            "source": p.get("url"), "license": "Lisensi Pexels"}
            return None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): K.mark_exhausted("pexels", key, 3600 if e.code == 429 else 86400); continue
            raise
    return None

# ---------- Wikimedia ----------
def wikimedia(query):
    q = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
         "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 960}
    d = json.loads(req("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(q)))
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
        lic = strip(m.get("LicenseShortName", {}).get("value", ""))
        if not OK_LIC.search(lic) or re.search(r"\bNC\b|\bND\b|non-?commercial|no-?deriv", lic, re.I): continue
        if ii.get("mime") not in ("image/jpeg", "image/png") or (ii.get("width") or 0) < 800: continue
        author = strip(m.get("Artist", {}).get("value", ""))[:50] or "Wikimedia Commons"
        return {"type": "photo", "url": ii.get("thumburl") or ii.get("url"), "credit": f"Foto: {author} / {lic} via Wikimedia",
                "source": ii.get("descriptionurl"), "license": lic}
    return None

# ---------- Ilustrasi AI ----------
def illustrate(prompt, out_png):
    full = ("Create a clean, modern editorial illustration for a vertical news video, soft 3D / flat style, "
            "bright and friendly colors, no text, no logos, no watermarks, no real identifiable people, "
            "symbolic and clearly illustrative (not photorealistic). Subject: " + prompt)
    body = json.dumps({"contents": [{"parts": [{"text": full}]}],
                       "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "4:3"}}}).encode()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{IMG_MODEL}:generateContent"
    plain = json.dumps({"contents": [{"parts": [{"text": full + " Wide landscape composition, 4:3."}]}],
                        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}).encode()
    import time as _t
    if K._state().get("gemini-image:all", 0) > _t.time():
        sys.stderr.write("  [ilustrasi] kuota gambar Gemini nol/habis, dilewati\n"); return None
    for key in K.usable("gemini"):
        d = None
        for b in (body, plain):
            try:
                d = json.loads(req(url, {"Content-Type": "application/json", "x-goog-api-key": key}, data=b, tries=2)); break
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:300]; low = msg.lower()
                if e.code == 400 and ("api key not valid" in low or "api_key_invalid" in low):
                    K.mark_exhausted("gemini", key, 7 * 86400); sys.stderr.write("  [ilustrasi] key tidak valid, coba key berikutnya\n"); break
                if e.code == 400 and b is body: sys.stderr.write("  [ilustrasi] 400, coba lagi tanpa imageConfig\n"); continue
                if e.code == 429 and ("free_tier" in low or "limit: 0" in low or "quota" in low):
                    K.mark_exhausted("gemini-image", "all", 6 * 3600); sys.stderr.write("  [ilustrasi] kuota gambar Gemini habis (butuh billing), pindah ke Pixabay\n"); return None
                if e.code in (400, 401, 403, 429): K.mark_exhausted("gemini-image", key, 6 * 3600); sys.stderr.write(f"  [ilustrasi] {e.code}: {msg[:160]}\n"); break
                raise
        if d is None: continue
        for part in d.get("candidates", [{}])[0].get("content", {}).get("parts", []):
            if "inlineData" in part:
                open(out_png, "wb").write(base64.b64decode(part["inlineData"]["data"]))
                return {"type": "photo", "file": out_png, "credit": "Ilustrasi AI (Gemini)", "source": "", "license": "", "label": "Ilustrasi AI"}
    return None

def fetch(found, out):
    ext = ".mp4" if found["type"] == "video" else (".png" if found["url"].lower().endswith(".png") else ".jpg")
    fn = os.path.join(out, "visual" + ext)
    open(fn, "wb").write(req(found["url"], binary=True)); found["file"] = fn; return found

def find(q, kind, out, ill):
    os.makedirs(out, exist_ok=True); res = None; log = []
    if q:
        vid = kind in ("auto", "video"); pho = kind in ("auto", "photo")
        steps = ([("Pixabay video", lambda: pixabay(q, "video"))] if vid else []) + \
                ([("Pixabay foto", lambda: pixabay(q, "photo"))] if pho else []) + \
                ([("Pexels video", lambda: pexels(q, "video"))] if vid else []) + \
                ([("Pexels foto", lambda: pexels(q, "photo")), ("Wikimedia", lambda: wikimedia(q))] if pho else [])
        for name, fn in steps:
            try:
                r = fn()
                if r: res = fetch(r, out); log.append(f"{name}: ok"); break
                log.append(f"{name}: tidak ada hasil")
            except Exception as e: log.append(f"{name}: gagal ({str(e)[:80]})")
    if res is None and ill:
        try:
            res = illustrate(ill, os.path.join(out, "visual.png")); log.append("Ilustrasi AI: " + ("ok" if res else "gagal"))
        except Exception as e: log.append(f"Ilustrasi AI: gagal ({str(e)[:80]})")
    if res is None and (q or ill):
        # cadangan gratis: ilustrasi vektor/gambar Pixabay (berlisensi bebas)
        for qq in [x for x in (q, " ".join((ill or "").split()[:4])) if x]:
            try:
                r = pixabay(qq, "photo", image_type="illustration")
                if r: res = fetch(r, out); log.append("Ilustrasi Pixabay: ok"); break
                log.append(f"Ilustrasi Pixabay ({qq[:30]}): tidak ada hasil")
            except Exception as e: log.append(f"Ilustrasi Pixabay: gagal ({str(e)[:80]})")
    if res:
        res["query"] = q; res["file"] = os.path.basename(res["file"])
        json.dump(res, open(os.path.join(out, "visual.json"), "w"), ensure_ascii=False, indent=1)
    return res, log

def naskah_mode(path):
    """Isi visual setiap adegan. Adegan dengan visual {"query":..., "illustrate":..., "kind":...} diganti
    {"from": "vis/sN"}. Kalau semua sumber gagal, adegan diberi emoji cadangan (visual.fallback_emoji)."""
    n = json.load(open(path, encoding="utf-8")); base = os.path.dirname(os.path.abspath(path))
    vis_dir = os.path.splitext(os.path.basename(path))[0] + "-vis"; got = 0
    for i, sc in enumerate(n["scenes"], 1):
        v = sc.get("visual", {})
        if not (v.get("query") or v.get("illustrate")) or v.get("from"): continue
        rel = f"{vis_dir}/s{i}"
        res, log = find(v.get("query"), v.get("kind", "auto"), os.path.join(base, rel), v.get("illustrate"))
        print(f"  adegan {i}: " + "; ".join(log))
        if res:
            got += 1; sc["visual"] = {"from": rel, "query": v.get("query"), "illustrate": v.get("illustrate")}
        else:
            sc["visual"] = {"type": "emoji", "q": v.get("fallback_emoji", "📰"), "query": v.get("query"), "illustrate": v.get("illustrate")}
    json.dump(n, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  {got} adegan mendapat video/foto/ilustrasi. Naskah diperbarui: {path}")
    if got == 0: print("  PERINGATAN: video ini belum punya satu pun foto/video. Coba query lain."); sys.exit(2)

def main():
    a = sys.argv[1:]
    if "--naskah" in a: naskah_mode(a[a.index("--naskah") + 1]); return
    def opt(k, d=None):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    q, kind, out, ill = opt("--query"), opt("--kind", "auto"), opt("--out", "visual"), opt("--illustrate")
    if not q and not ill: print(__doc__); sys.exit(1)
    res, log = find(q, kind, out, ill)
    for l in log: print("  " + l)
    if res: print(f"  -> {os.path.join(out, res['file'])}  [{res['credit']}]")
    else:
        print("  -> tidak ada visual. Pakai motion graphic (stat/point/emoji).")
        sys.exit(2)

if __name__ == "__main__":
    main()
