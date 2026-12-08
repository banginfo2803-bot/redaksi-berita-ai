#!/usr/bin/env python3
"""render_berita.py - render Shorts berita 9:16 dari naskah.json dengan motion graphic + suara Leda.

    python3 render_berita.py naskah.json --preview     # PNG tiap adegan (tanpa API)
    python3 render_berita.py naskah.json               # MP4 1080x1920 + thumbnail + metadata.txt
    python3 render_berita.py naskah.json --no-voice

Memakai mesin gerak dari ../yt-produksi/render.py (latar kaca terang, teks kinetik dari blur,
kartu kaca, pop) dan ../yt-suara/tts.py (Leda, gaya presenter berita).

naskah.json:
{
  "id": "2026-12-08-01", "badge": "Berita Viral", "badge_emoji": "📰", "label": "TERKINI",
  "title": "judul YouTube", "description": "...", "tags": ["..."],
  "scenes": [
    {"small": "Kabar terkini,", "big": "Pabrik Baterai LG [Berhenti]", "say": "narasi adegan ini",
     "visual": {"type": "photo", "file": "vis/01.jpg", "credit": "Foto: ... / CC BY-SA 4.0"}},
    {"visual": {"type": "stat", "value": "21 MW", "label": "kapasitas listrik"}, ...},
    {"visual": {"type": "source", "media": "CNBC Indonesia", "headline": "...", "date": "8 Des 2026"}, ...},
    {"visual": {"type": "emoji", "q": "🏭 ⚡ ❌"}, ...},
    {"visual": {"type": "point", "items": ["poin 1", "poin 2"]}, ...},
    {"visual": {"query": "flooded street rain", "illustrate": "...", "fallback_emoji": "🌧️"}, ...}  -> diisi visual.py --naskah jadi {"from": "<id>-vis/sN"}
  ],
  "sources": [{"media": "CNBC Indonesia", "title": "...", "url": "..."}],
  "cta": "Follow buat berita viral berikutnya",
  "alt_titles": [], "hashtags": ["#shorts"], "pinned_comment": "...", "ig_caption": "...", "publish_at": "..."
}
"""
import json, math, os, re, shutil, subprocess, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-produksi"))
sys.path.insert(0, os.path.join(HERE, "..", "yt-suara"))
import render as R  # noqa: E402

W, H = 1080, 1920
MAX_VOICE = 52.0          # detik narasi maksimum (video Shorts harus di bawah 60 dtk)
MAX_BYTES = 7_200_000     # batas aman upload konektor Drive: 10 MB SETELAH base64 (+33%), jadi file asli maks ~7,3 MB
NEWS_STYLE = ("Read aloud in Indonesian as a sweet, warm and friendly young female news presenter. "
              "Clear and articulate, calm confident pace, light smile in the voice, trustworthy, "
              "not dramatic, not shouting:")

def wrap_lines(text, weight, size, max_w):
    f = R.font(weight, size); words = text.split(); lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) <= max_w or not cur: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def text_block(text, weight, size, color, max_w, line_gap=1.25, align="left"):
    lines = wrap_lines(text, weight, size, max_w); f = R.font(weight, size)
    h = int(size * line_gap * len(lines) + size * 0.3)
    im = Image.new("RGBA", (int(max_w), h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = 0 if align == "left" else (max_w - f.getlength(ln)) / 2
        d.text((x, i * size * line_gap), ln, font=f, fill=R.rgb(color))
    return im

def rounded_photo(path, w, h, r=30):
    im = ImageOps.fit(Image.open(path).convert("RGB"), (w, h), Image.LANCZOS).convert("RGBA")
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    im.putalpha(m); return im

class KenBurns(R.El):
    """Foto dalam kartu yang perlahan membesar selama adegan, dengan kredit di bawahnya."""
    def __init__(s, path, cx, cy, w, h, t_in, credit=None, label=None):
        s.label = label
        s.src = ImageOps.fit(Image.open(path).convert("RGB"), (int(w * 1.12), int(h * 1.12)), Image.LANCZOS)
        s.w, s.h, s.credit, s.pad = w, h, credit, 60
        super().__init__(R.card_img(w + 24, h + 24 + (54 if credit else 0), r=38), cx, cy, t_in, kind="rise")
        s._orig = s.img.copy()
    def draw(s, im, t, end):
        prog = R.clamp((t - s.t_in) / max(0.1, end - s.t_in)); k = 1.0 + 0.1 * prog
        sw, sh = int(s.w * 1.12 / k), int(s.h * 1.12 / k)
        ox, oy = (s.src.width - sw) // 2, (s.src.height - sh) // 2
        ph = s.src.crop((ox, oy, ox + sw, oy + sh)).resize((s.w, s.h), Image.BILINEAR).convert("RGBA")
        m = Image.new("L", (s.w, s.h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, s.w - 1, s.h - 1], 28, fill=255)
        ph.putalpha(m); card = s._orig.copy(); card.alpha_composite(ph, (s.pad + 12, s.pad + 12))
        if s.credit:
            ImageDraw.Draw(card).text((s.pad + 24, s.pad + 12 + s.h + 14), s.credit[:70], font=R.font("medium", 24), fill=R.rgb(R.THEME["soft"]))
        if s.label:
            lp = R.pill_img(s.label, 24, (11, 16, 32, 210), (255, 255, 255, 255))
            card.alpha_composite(lp, (s.pad + 12, s.pad + 12))
        s.img = card; super().draw(im, t, end)

def build_kb(path, cx, cy, w, h, t_in, credit, label=None): return KenBurns(path, cx, cy, w, h, t_in, credit, label)

class VideoCard(R.El):
    """Klip video stok di dalam kartu, dibaca frame demi frame lewat ffmpeg (hemat memori), diulang bila habis."""
    def __init__(s, path, cx, cy, w, h, t_in, credit=None, label=None):
        s.path, s.w, s.h, s.credit, s.label, s.pad = path, w, h, credit, label, 60
        super().__init__(R.card_img(w + 24, h + 24 + (54 if credit else 0), r=38), cx, cy, t_in, kind="rise")
        s._orig = s.img.copy(); s.proc = None; s.last = None
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 28, fill=255); s.mask = m
    def __getstate__(s):
        d = dict(s.__dict__); d["proc"] = None; return d
    def _open(s):
        vf = f"scale={s.w}:{s.h}:force_original_aspect_ratio=increase,crop={s.w}:{s.h},fps={R.FPS}"
        s.proc = subprocess.Popen(["ffmpeg", "-v", "quiet", "-i", s.path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
    def _next(s):
        n = s.w * s.h * 3
        for _ in range(2):
            if s.proc is None: s._open()
            b = s.proc.stdout.read(n)
            if len(b) == n: return Image.frombytes("RGB", (s.w, s.h), b)
            s.proc.wait(); s.proc = None
        return s.last
    def draw(s, im, t, end):
        if t >= s.t_in - 0.01:
            fr = s._next()
            if fr is not None: s.last = fr
        card = s._orig.copy()
        if s.last is not None:
            ph = s.last.convert("RGBA"); ph.putalpha(s.mask); card.alpha_composite(ph, (s.pad + 12, s.pad + 12))
        if s.credit:
            ImageDraw.Draw(card).text((s.pad + 24, s.pad + 12 + s.h + 14), s.credit[:70], font=R.font("medium", 24), fill=R.rgb(R.THEME["soft"]))
        if s.label:
            card.alpha_composite(R.pill_img(s.label, 24, (11, 16, 32, 210), (255, 255, 255, 255)), (s.pad + 12, s.pad + 12))
        s.img = card; R.El.draw(s, im, t, end)

class Caption:
    """Subtitle per kelompok kata (maks. lebar layar), disinkronkan kira-kira dengan panjang narasi."""
    def __init__(s, text, t0, dur, y, size=50):
        f = R.font("bold", size); maxw = W * 0.84; chunks, cur = [], []
        for w in text.split():
            if cur and (f.getlength(" ".join(cur + [w])) > maxw or len(cur) >= 5):
                chunks.append(" ".join(cur)); cur = []
            cur.append(w)
            if re.search(r"[.,!?:]$", w): chunks.append(" ".join(cur)); cur = []
        if cur: chunks.append(" ".join(cur))
        total = sum(len(c) + 3 for c in chunks) or 1; t = t0; s.parts = []
        for c in chunks:
            d = dur * (len(c) + 3) / total; s.parts.append((t, t + d, c)); t += d
        s.y, s.size, s._cache = y, size, {}
    def draw(s, im, t, end):
        for a, b, c in s.parts:
            if a <= t < b:
                if c not in s._cache:
                    f = R.font("bold", s.size); tw = f.getlength(c); pad = 26
                    box = Image.new("RGBA", (int(tw + pad * 2), int(s.size * 1.85)), (0, 0, 0, 0)); d = ImageDraw.Draw(box)
                    d.rounded_rectangle([0, 0, box.width - 1, box.height - 1], 24, fill=(11, 16, 32, 225))
                    d.text((pad, box.height / 2), c, font=f, fill=(255, 255, 255, 255), anchor="lm")
                    s._cache[c] = box
                bx = s._cache[c]; k = 1 + 0.06 * (1 - R.clamp((t - a) / 0.12))
                if k != 1: bx = bx.resize((int(bx.width * k), int(bx.height * k)), Image.BILINEAR)
                im.alpha_composite(bx, (int(W / 2 - bx.width / 2), int(s.y - bx.height / 2))); return

def visual_els(v, t0, cy):
    """Elemen visual di tengah layar sesuai tipe."""
    els, ev = [], []
    if v.get("from") and os.path.exists(os.path.join(v["from"], "visual.json")):
        d = v["from"]; v = {**json.load(open(os.path.join(d, "visual.json"))), **{k: x for k, x in v.items() if k != "from"}}
        if v.get("file") and not os.path.exists(v["file"]): v["file"] = os.path.join(d, os.path.basename(v["file"]))
    typ = v.get("type", "emoji"); cw = int(W * 0.86)
    if typ == "video" and v.get("file") and os.path.exists(v["file"]):
        els.append(VideoCard(v["file"], W / 2, cy + 70, cw, int(cw * 0.8), t0, v.get("credit"), v.get("label")))
    elif typ == "photo" and v.get("file") and os.path.exists(v["file"]):
        els.append(build_kb(v["file"], W / 2, cy + 20, cw, int(cw * 0.75), t0, v.get("credit"), v.get("label")))
    elif typ == "stat":
        num = R.word_img(v["value"], "black", 170, R.THEME["ink"], grad=True)
        if num.width > cw * 0.85: num = num.resize((int(cw * 0.85), int(num.height * cw * 0.85 / num.width)))
        lab = text_block(v.get("label", ""), "medium", 38, R.THEME["soft"], cw * 0.82, align="center")
        ch = num.height + lab.height + 110
        els.append(R.El(R.card_img(cw, ch), W / 2, cy, t0, kind="rise"))
        top = cy - ch / 2
        els.append(R.El(num, W / 2, top + 45 + num.height / 2, t0 + 0.25, kind="pop")); ev.append((t0 + 0.25, "sfx", "pop", 0.4))
        els.append(R.El(lab, W / 2, top + 55 + num.height + lab.height / 2, t0 + 0.45, kind="blur"))
    elif typ == "source":
        inner = cw - 80
        head = text_block(v.get("headline", ""), "bold", 46, R.THEME["ink"], inner)
        ch = head.height + 190; card = R.card_img(cw, ch); els.append(R.El(card, W / 2, cy, t0, kind="rise"))
        top = cy - ch / 2
        pill = R.pill_img(v.get("media", "Sumber"), 26, R.rgb(R.THEME["pill"]), (255, 255, 255, 255), dot=(255, 255, 255, 255))
        els.append(R.El(pill, W / 2 - inner / 2 + pill.width / 2 - 30, top + 62, t0 + 0.2, kind="pop"))
        els.append(R.El(head, W / 2, top + 105 + head.height / 2, t0 + 0.35, kind="blur"))
        foot = text_block(("Sumber: " + v.get("media", "")) + (" · " + v["date"] if v.get("date") else ""), "medium", 28, R.THEME["soft"], inner)
        els.append(R.El(foot, W / 2, top + ch - 50, t0 + 0.5, kind="blur"))
    elif typ == "point":
        items = v.get("items", [])[:4]; y = cy - (len(items) - 1) * 95
        for i, it in enumerate(items):
            p = R.pill_img(it, 34, R.rgb("#FFFFFF"), R.rgb(R.THEME["ink"]), dot=R.rgb(["#2457F5", "#2DBE6C", "#FFB020", "#FF4D6D"][i % 4]), weight="bold")
            if p.width > W * 0.92: p = p.resize((int(W * 0.92), int(p.height * W * 0.92 / p.width)))
            ti = t0 + 0.2 + i * 0.25; els.append(R.El(p, W / 2, y, ti, kind="pop")); ev.append((ti, "sfx", "pop", 0.3)); y += 190
    else:
        q = v.get("q", "📰"); toks = q.split(); eh = 200
        card = R.card_img(cw, 420); els.append(R.El(card, W / 2, cy, t0, kind="rise"))
        imgs = [R.emoji_img(x, eh) if R.is_emoji(x) else R.word_img(x, "black", int(eh * 0.7), R.THEME["ink"]) for x in toks]
        gap = 40; tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1); x = W / 2 - tot / 2
        for i, im in enumerate(imgs):
            ti = t0 + 0.3 + i * 0.15; els.append(R.El(im, x + im.width / 2, cy, ti, kind="pop")); x += im.width + gap
            ev.append((ti, "sfx", "pop", 0.3))
    return els, ev

def header(n):
    hp = R.pill_img(n.get("badge", "Berita Viral"), 28, R.rgb("#FFFFFF"), R.rgb(R.THEME["ink"]), emoji=n.get("badge_emoji", "📰"))
    return hp

def scene(n, sc, idx, total, narr, first=False, last=False):
    els = [R.El(header(n), W / 2, 110, 0.0 if first else -10.0, t_out=10 ** 9)]
    events = [(0.0, "sfx", "whoosh", 0.4)]
    lab = n.get("label", "TERKINI") if first else f"{idx}/{total}"
    els.append(R.El(R.pill_img(lab, 26, R.rgb(R.THEME["warn"] if first else R.THEME["pill"]), (255, 255, 255, 255),
                               dot=(255, 255, 255, 255) if first else None), W / 2, 200, 0.1, kind="pop"))
    t = 0.0 if first else 0.2   # hook: teks sudah muncul sejak detik pertama
    s1, s2 = (0.03, 0.06) if first else (0.08, 0.13)
    if sc.get("small"):
        a, t = R.words_line(sc["small"], "medium", 46, R.THEME["soft"], 300, W, t, stagger=s1); els += a
    if sc.get("big"):
        b, t = R.words_line(sc["big"], "black", 96 if len(sc["big"]) < 22 else 80, R.THEME["ink"], 400, W, t, stagger=s2, twotone=True, max_w=W * 0.92); els += b
    ve, vev = visual_els(sc.get("visual", {}), t + 0.1, 900); els += ve; events += vev
    v0 = 0.08; vd = len(narr) / R.SR if narr is not None else max(3.0, len(sc.get("say", "")) / 15)
    if narr is not None: events.append((v0, "voice", narr, 1.0))
    if sc.get("say"): els.append(Caption(sc["say"], v0, vd, 1490))
    dur = max(v0 + vd + 0.1, t + 1.2)
    if last:
        cta = R.pill_img(n.get("cta", "Follow buat berita viral berikutnya"), 34, R.rgb(R.THEME["pill"]), (255, 255, 255, 255), emoji="🔔")
        tc = v0 + vd + 0.2
        els.append(R.El(cta, W / 2, 1620, tc, kind="pop")); events.append((tc, "sfx", "pop", 0.5))
        els.append(R.Cursor(((W * 0.8, 1800), (W / 2 + cta.width * 0.2, 1600)), tc + 0.3, tc + 1.1, tc + 1.1))
        dur = tc + 1.2
    return R.Scene(dur, els, events)

def split_by_silence(audio, k, sr):
    """Potong satu rekaman narasi jadi k bagian di k-1 jeda diam terpanjang (urut waktu)."""
    if k <= 1: return [audio]
    win = int(sr * 0.02); n = len(audio) // win
    if n < 10: return np.array_split(audio, k)
    rms = np.sqrt(np.mean(audio[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    thr = max(rms.max() * 0.04, 1e-4); quiet = rms < thr
    runs, i = [], 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]: j += 1
            if i > 0 and j < n and (j - i) * 0.02 >= 0.18: runs.append((j - i, i, j))
            i = j
        else: i += 1
    if len(runs) < k - 1: return None
    cuts = sorted(sorted(runs, reverse=True)[: k - 1], key=lambda r: r[1])
    pts = [0] + [int((a + b) / 2 * win) for _, a, b in cuts] + [len(audio)]
    segs = []
    for x, y in zip(pts, pts[1:]):
        seg = audio[x:y]; nz = np.where(np.abs(seg) > thr)[0]
        segs.append(seg[max(0, nz[0] - int(sr * 0.05)): nz[-1] + int(sr * 0.12)] if len(nz) else seg)
    return segs

def tighten(seg, sr, max_gap=0.22, keep=0.10):
    """Buang jeda: potong hening di awal/akhir dan pendekkan hening di tengah jadi `keep` detik."""
    win = int(sr * 0.01); n = len(seg) // win
    if n < 5: return seg
    rms = np.sqrt(np.mean(seg[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    quiet = rms < max(rms.max() * 0.03, 1e-4); out, i = [], 0
    idx = np.where(~quiet)[0]
    if len(idx) == 0: return seg
    a, b = idx[0], idx[-1] + 1; i = a
    while i < b:
        if quiet[i]:
            j = i
            while j < b and quiet[j]: j += 1
            if (j - i) * 0.01 > max_gap:
                out.append(seg[i * win: (i + int(keep / 0.01)) * win]); i = j; continue
            out.append(seg[i * win: j * win]); i = j
        else:
            j = i
            while j < b and not quiet[j]: j += 1
            out.append(seg[i * win: j * win]); i = j
    return np.concatenate(out) if out else seg

def audio_ok(path, max_gap=4.0):
    """TTS kadang memotong atau melewatkan bagian teks, hasilnya jeda diam panjang di tengah rekaman.
    Kembalikan (ok, jeda_terpanjang_dtk)."""
    a = R.load_audio(path); win = int(R.SR * 0.1); k = len(a) // win
    if k < 10: return False, 0.0
    rms = np.sqrt(np.mean(a[: k * win].reshape(k, win) ** 2, axis=1) + 1e-12); q = rms < max(rms.max() * 0.03, 1e-4)
    idx = np.where(~q)[0]
    if len(idx) == 0: return False, 0.0
    q = q[idx[0]: idx[-1] + 1]; best = cur = 0
    for x in q: cur = cur + 1 if x else 0; best = max(best, cur)
    return best * 0.1 <= max_gap, best * 0.1

def build(n, voice=True):
    """Narasi seluruh video dibuat dalam SATU permintaan TTS (hemat kuota), lalu dipotong per adegan."""
    import tts
    tmp = os.path.join(os.path.expanduser("~/.claude/youtube/cache"), "tmp_berita.wav")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    k = len(n["scenes"]); narrs = [None] * k
    if voice:
        says = [sc.get("say", "").strip() for sc in n["scenes"]]
        style = n.get("voice_style", NEWS_STYLE) + " Speak continuously and fluidly with no long pauses, only a very short breath between paragraphs."
        for attempt in range(3):
            dur = tts.synth("\n\n".join(says), tmp, style=style, nocache=attempt > 0)
            ok, gap = audio_ok(tmp)
            words = sum(len(x.split()) for x in says); wajar = 0.30 * words <= dur <= 0.80 * words
            if ok and wajar: break
            why = f"durasi {dur:.0f} dtk tidak wajar untuk {words} kata" if not wajar else f"jeda diam {gap:.1f} dtk, kemungkinan teks terlewat"
            print(f"  [suara] rekaman janggal ({why}), minta ulang ({attempt + 1}/3)")
        else: raise SystemExit("[suara] 3 kali rekaman TTS tetap janggal. Jangan unggah video ini, laporkan.")
        if dur > MAX_VOICE:
            f = min(1.15, dur / MAX_VOICE); fast = tmp.replace(".wav", "_cepat.wav")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-filter:a", f"atempo={f:.3f}", fast], check=True)
            print(f"  [suara] narasi {dur:.1f} dtk terlalu panjang, dipercepat x{f:.2f}"); tmp = fast
            if dur / f > MAX_VOICE + 1: print("  PERINGATAN: naskah tetap terlalu panjang. Pangkas naskah ke 70 sampai 90 kata.")
        full = R.load_audio(tmp); segs = split_by_silence(full, k, R.SR)
        if segs is None:
            print("  [suara] jeda antar adegan tidak terdeteksi jelas, dipotong proporsional panjang teks")
            tot = sum(len(x) for x in says) or 1; segs, pos = [], 0
            for x in says:
                L = int(len(full) * len(x) / tot); segs.append(full[pos:pos + L]); pos += L
        narrs = [tighten(x, R.SR) for x in segs]
        print(f"  [suara] jeda dibuang: {sum(len(x) for x in segs) / R.SR:.1f} dtk jadi {sum(len(x) for x in narrs) / R.SR:.1f} dtk")
    return [scene(n, sc, i + 1, k, narrs[i], first=(i == 0), last=(i == k - 1)) for i, sc in enumerate(n["scenes"])]

def thumbnail(n, out):
    sc = n["scenes"][0]; im = R.Backdrop(W, H, deco=False).frame(0)
    v = sc.get("visual", {})
    if v.get("type") == "photo" and v.get("file") and os.path.exists(v["file"]):
        ph = rounded_photo(v["file"], 960, 760); im.alpha_composite(R.shadowed(ph), (60 - 60, 760 - 60))
    else:
        q = next((x["visual"].get("q") for x in n["scenes"] if x.get("visual", {}).get("type") == "emoji"), "📰 🔥")
        toks = q.split(); imgs = [R.emoji_img(x, 260) for x in toks if R.is_emoji(x)]
        tot = sum(i.width for i in imgs) + 50 * (len(imgs) - 1)
        card = R.card_img(int(tot + 140), 420); im.alpha_composite(card, (int(W / 2 - card.width / 2), 1150 - card.height // 2))
        x = W / 2 - tot / 2
        for i in imgs: im.alpha_composite(i, (int(x), int(1150 - i.height / 2))); x += i.width + 50
    toks = R.parse_twotone(sc.get("big", n.get("title", ""))); size = 120; y = 380
    ws = [R.word_img(w, "black", size, R.THEME["ink"], grad=b) for w, b in toks]
    line, lines = [], []; x = 0
    for w in ws:
        if x + w.width > W * 0.9 and line: lines.append(line); line, x = [], 0
        line.append(w); x += w.width + 24
    if line: lines.append(line)
    for ln in lines:
        tw = sum(w.width for w in ln) + 24 * (len(ln) - 1); x = W / 2 - tw / 2
        for w in ln: im.alpha_composite(w, (int(x), int(y))); x += w.width + 24
        y += int(size * 1.15)
    lab = R.pill_img(n.get("label", "TERKINI"), 34, R.rgb(R.THEME["warn"]), (255, 255, 255, 255), dot=(255, 255, 255, 255))
    im.alpha_composite(lab, (int(W / 2 - lab.width / 2), 220))
    im.convert("RGB").save(out, quality=92)

def metadata(n, out):
    src = "\n".join(f"- {s['media']}: {s.get('title', '')} {s.get('url', '')}".rstrip() for s in n.get("sources", []))
    cred = sorted({sc["visual"]["credit"] for sc in n["scenes"] if sc.get("visual", {}).get("credit")})
    ai_img = any(sc.get("visual", {}).get("label") == "Ilustrasi AI" for sc in n["scenes"])
    tags = n.get("tags", [])
    hashtags = n.get("hashtags") or ["#shorts", "#beritaterkini", "#beritaviral"]
    alts = "\n".join(f"{i}. {t}" for i, t in enumerate(n.get("alt_titles", []), 1)) or "-"
    tags_str = ", ".join(tags)
    if len(tags_str) > 480: print("  PERINGATAN: total tag melebihi batas 500 karakter YouTube.")
    if len(n.get("title", "")) > 100: print("  PERINGATAN: judul lebih dari 100 karakter.")
    disc = "Narasi memakai suara AI (Gemini TTS)." + (" Sebagian gambar adalah ilustrasi AI, diberi label di video." if ai_img else "")
    desc = f"""{n.get('description', '')}

Sumber berita:
{src}
""" + (("\nKredit visual:\n" + "\n".join(cred) + "\n") if cred else "") + f"""
{disc}

{' '.join(hashtags)}"""
    txt = f"""=== JUDUL (pilih satu, maks 100 karakter) ===
{n.get('title', '')}

Alternatif:
{alts}

=== DESKRIPSI (salin semua) ===
{desc}

=== TAG (salin ke kolom Tag) ===
{tags_str}

=== KOMENTAR SEMATAN ===
{n.get('pinned_comment', 'Menurut kamu gimana? Tulis pendapatmu di kolom komentar ya.')}

=== JADWAL TAYANG DISARANKAN ===
{n.get('publish_at', '-')}

=== CHECKLIST SAAT UPLOAD ===
[ ] Audiens: "Tidak, video ini tidak dibuat untuk anak-anak"
[ ] Konten yang diubah/sintetis: {'"Ya" bila ilustrasi AI tampak seperti kejadian nyata' if ai_img else 'biasanya "Tidak" (suara AI saja tidak wajib diungkap), tetap cek'}
[ ] Kategori: Berita & Politik
[ ] Thumbnail: pilih frame di aplikasi YouTube (Shorts) atau pakai -thumb.jpg
[ ] Cek ulang angka dan nama di video sebelum tayang
"""
    open(out, "w", encoding="utf-8").write(txt)

def shrink(out, dur):
    """Kompres ulang bila file lebih besar dari MAX_BYTES (batas upload Drive), kualitas tetap layak untuk Shorts."""
    for _ in range(2):
        size = os.path.getsize(out)
        if size <= MAX_BYTES: return
        kbps = int((MAX_BYTES * 8 / 1000) / max(dur, 1) * 0.92) - 128
        tmp = out + ".kecil.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k",
                        "-maxrate", f"{int(kbps * 1.3)}k", "-bufsize", f"{kbps * 2}k", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tmp], check=True)
        os.replace(tmp, out); print(f"  [ukuran] {size / 1e6:.1f} MB -> {os.path.getsize(out) / 1e6:.1f} MB (batas Drive 10 MB)")

def render_news(n, out, voice=True):
    import pickle
    from concurrent.futures import ProcessPoolExecutor
    scenes = build(n, voice)
    for s in scenes: s.dur = round(s.dur * R.FPS) / R.FPS
    work = out + ".work"; shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    jobs, t = [], 0.0
    for i, s in enumerate(scenes):
        jobs.append((W, H, dict(R.THEME), pickle.dumps(s), t, os.path.join(work, f"s{i:03d}.mp4"))); t += s.dur
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex: parts = list(ex.map(R._render_scene, jobs))
    lst = os.path.join(work, "list.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    wav = os.path.join(work, "a.wav"); R.mix_audio(scenes, wav)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(work, ignore_errors=True)
    shrink(out, t)
    print(f"  {out}  1080x1920  {t:.1f} dtk  {len(scenes)} adegan  {os.path.getsize(out) / 1e6:.1f} MB")
    if t > 60: print("  PERINGATAN: lebih dari 60 detik. Shorts sebaiknya 30 sampai 50 detik.")

def main():
    a = sys.argv[1:]
    if not a or not os.path.exists(a[0]): print(__doc__); sys.exit(1)
    src = a[0]; n = json.load(open(src, encoding="utf-8")); R.THEME.update(n.get("theme", {}))
    base = os.path.splitext(src)[0]; os.chdir(os.path.dirname(os.path.abspath(src)))
    base = os.path.basename(base)
    if "--preview" in a:
        k = len(n["scenes"])
        for i, sc in enumerate(n["scenes"]):
            s = scene(n, sc, i + 1, k, None, first=(i == 0), last=(i == k - 1))
            p = f"{base}-preview-{i + 1}.png"; R.still(s, W, H, min(s.dur - 0.4, 2.6)).save(p); print("  " + p)
        thumbnail(n, base + "-thumb.jpg"); print(f"  {base}-thumb.jpg"); return
    thumbnail(n, base + "-thumb.jpg"); metadata(n, base + "-metadata.txt")
    render_news(n, base + ".mp4", "--no-voice" not in a)
    print(f"  {base}-thumb.jpg\n  {base}-metadata.txt")

if __name__ == "__main__":
    main()
