"""shorts_kuis.py - layout Shorts 9:16 khusus kuis FOTO A/B, dipanggil render.py bila quiz.json punya "shorts_items".

Meniru POLA (bukan isi) kuis referensi: dua foto bertumpuk (A atas, B bawah) berbingkai bulat dengan lencana huruf,
soal dibacakan, bar waktu mengisi, lalu foto yang salah memudar dan yang benar menyala hijau. Tidak ada emoji.
  - foto A muncul di 0.2 dtk, B di 0.55 dtk, jadi isi kuis sudah terlihat sebelum 1 dtk
  - label level warna, satu soal "taruhan" di akhir (drum + denyut merah)
  - suara pembawa acara punya arah ekspresi berbeda per baris

Format "shorts_items" di quiz.json:
  {"q": "Bakso", "img_a": "img/makanan-1/bakso.jpg", "img_b": "img/makanan-1/nasigoreng_merah.jpg", "answer": "a",
   "a": "Bakso", "level": "Mudah", "cd": 4, "say_q": "...", "say_a": "...", "taruhan": false}
Path gambar relatif terhadap folder quiz.json (data/kuis).
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

STYLE_Q = ("Say this as an excited, playful young female quiz show host. Fast and punchy, curious rising intonation, "
           "a big smile in the voice, lots of energy, never shouting:")
STYLE_A = ("Say this with an explosive happy celebration, like announcing a winner. Stretch the answer word with joy, "
           "bright and loud but never shouting:")
STYLE_TARUHAN = ("Say this in a dramatic, teasing game show voice. Start slow and suspenseful, then rise with excitement:")
STYLE_OUT = ("Say this warmly and energetically, like a friendly host inviting viewers to comment. Quick, cheerful, smiling:")
# Model TTS generasi 3.x membacakan kalimat petunjuk panjang dengan lantang. Untuk model itu pakai tag pendek.
TAGS = {STYLE_Q: "[excited, fast, playful]", STYLE_A: "[joyful, celebrating, energetic]",
        STYLE_TARUHAN: "[dramatic, suspenseful, then excited]", STYLE_OUT: "[warm, cheerful, quick]"}

LEVEL_COL = {"Mudah": "#F5A623", "Sedang": "#F2620C", "Sulit": "#D93A1F", "Taruhan": "#B3122E"}
ORANGE = (242, 98, 12, 255); GREEN = (34, 180, 90, 255); CREAM = (255, 249, 242, 255)


def _clamp(x): return 0.0 if x < 0 else 1.0 if x > 1 else x
def _back(x, k=1.7): x = _clamp(x) - 1; return 1 + (k + 1) * x ** 3 + k * x ** 2
def _font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build(R, q, W, H, voice, base_dir=None):
    import tts
    tmp = os.path.join(os.path.expanduser("~/.claude/youtube/cache"), "tmp_kuis.wav")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    base_dir = base_dir or q.get("_dir") or "."

    voice_dir = q.get("voice_dir")
    import numpy as _np, glob as _glob

    def mine(key):
        """Rekaman suara sendiri: <voice_dir>/<key>.(wav|mp3|m4a|ogg|aac|flac|opus). Dinormalkan volumenya."""
        for ext in ("wav", "mp3", "m4a", "ogg", "aac", "flac", "opus", "mp4"):
            p = os.path.join(voice_dir, f"{key}.{ext}")
            if os.path.exists(p):
                a = R._trim(R.load_audio(p)); rms = float(_np.sqrt(_np.mean(a ** 2)) + 1e-9)
                a = a * min(0.12 / rms, 0.95 / (float(_np.max(_np.abs(a))) + 1e-9)); return a
        print(f"  [suara] file {key} tidak ada di {voice_dir}, adegan dibuat tanpa suara baris ini"); return None

    def say(text, style, key=None):
        if voice_dir: return mine(key)
        if not voice or not text: return None
        if "gemini-3" in tts.profile().get("model", ""): style = TAGS.get(style, style)
        tts.synth(text, tmp, style=style)
        return R._trim(R.load_audio(tmp))

    items = q["shorts_items"]; total = len(items); scenes = []
    for n, it in enumerate(items, 1):
        taruhan = bool(it.get("taruhan"))
        sq = say(it["say_q"], STYLE_TARUHAN if taruhan else STYLE_Q, f"q{n}_soal")
        sa = say(it["say_a"], STYLE_A, f"q{n}_jawab")
        scenes.append(scene_q(R, W, H, q, it, n, total, sq, sa, base_dir))
    scenes.append(scene_out(R, W, H, q, say(q["shorts_outro"], STYLE_OUT, "penutup")))
    return scenes


# ---------------- elemen animasi (tanpa referensi modul, supaya bisa di-pickle) ----------------
def _frame_imgs(path, fw, fh, letter):
    """Kembalikan (normal, menang) sebagai RGBA: foto terpotong rapi, sudut bulat, bingkai oranye, lencana huruf."""
    ph = Image.open(path).convert("RGB"); ph = ImageOps.fit(ph, (fw, fh), Image.LANCZOS)
    pad = 14; S = 3
    def make(col, check):
        big = Image.new("RGBA", ((fw + pad * 2) * S, (fh + pad * 2) * S), (0, 0, 0, 0)); d = ImageDraw.Draw(big)
        d.rounded_rectangle([0, 0, big.width - 1, big.height - 1], radius=44 * S, fill=col)
        m = Image.new("L", ph.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, fw - 1, fh - 1], radius=32, fill=255)
        im = big.resize((fw + pad * 2, fh + pad * 2), Image.LANCZOS); im.paste(ph, (pad, pad), m)
        r = 46; bx, by = pad + 6, pad + 6; d2 = ImageDraw.Draw(im)
        d2.ellipse([bx - 6, by - 6, bx + 2 * r + 6, by + 2 * r + 6], fill=(255, 255, 255, 255))
        d2.ellipse([bx, by, bx + 2 * r, by + 2 * r], fill=(24, 190, 220, 255) if not check else GREEN)
        f = _font(62); tb = d2.textbbox((0, 0), letter, font=f)
        d2.text((bx + r - (tb[2] + tb[0]) / 2, by + r - (tb[3] + tb[1]) / 2), letter, font=f, fill=(255, 255, 255, 255))
        if check:  # tanda centang besar di pojok kanan atas
            cx, cy, rr = im.width - 90, 90, 62; d2.ellipse([cx - rr - 6, cy - rr - 6, cx + rr + 6, cy + rr + 6], fill=(255, 255, 255, 255))
            d2.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=GREEN)
            d2.line([(cx - 30, cy + 2), (cx - 8, cy + 26), (cx + 32, cy - 22)], fill=(255, 255, 255, 255), width=14, joint="curve")
        return im
    return make(ORANGE, False), make(GREEN, True)


class Photo:
    def __init__(s, norm, win, cx, cy, t_in, side, a0, correct):
        s.norm, s.win, s.cx, s.cy, s.t_in, s.side, s.a0, s.ok = norm, win, cx, cy, t_in, side, a0, correct
    def draw(s, im, t, end):
        if t < s.t_in: return
        pi = _clamp((t - s.t_in) / 0.38); e = _back(pi, 1.2)
        x = s.cx + s.side * (1 - e) * 900; img = s.norm; alpha = min(1.0, pi * 3); sc = 1.0
        if t >= s.a0:
            k = _clamp((t - s.a0) / 0.3)
            if s.ok:
                img = s.win; sc = 1 + 0.07 * math.sin(math.pi * _clamp((t - s.a0) / 0.5))
            else:
                alpha *= 1 - 0.72 * k; sc = 1 - 0.05 * k
        po = _clamp((t - (end - 0.2)) / 0.2); alpha *= 1 - po
        if alpha <= 0.01: return
        if sc != 1.0: img = img.resize((int(img.width * sc), int(img.height * sc)), Image.BILINEAR)
        if alpha < 0.999:
            a = np.asarray(img).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); img = Image.fromarray(a, "RGBA")
        px, py = int(x - img.width / 2), int(s.cy - img.height / 2)
        im.alpha_composite(img, (max(px, 0), max(py, 0)), (max(-px, 0), max(-py, 0)))


class Bar:
    """Bar waktu: isi dari kiri ke kanan antara c0 dan a0, berubah oranye ke merah, berdenyut di detik terakhir."""
    def __init__(s, W, cy, w, h, c0, a0): s.W, s.cy, s.w, s.h, s.c0, s.a0 = W, cy, w, h, c0, a0
    def draw(s, im, t, end):
        if t < 0.15: return
        d = ImageDraw.Draw(im); x0 = s.W / 2 - s.w / 2; y0 = s.cy - s.h / 2
        pop = _clamp(t / 0.3)
        d.rounded_rectangle([x0, y0, x0 + s.w, y0 + s.h], radius=s.h / 2, fill=(255, 255, 255, int(235 * pop)), outline=(242, 98, 12, 255), width=6)
        k = _clamp((t - s.c0) / max(0.01, s.a0 - s.c0))
        if t >= s.a0: k = 1.0
        if k > 0:
            col = (int(255 - 20 * k), int(170 - 120 * k), int(40 - 10 * k), 255)
            wv = max(s.h, s.w * k); d.rounded_rectangle([x0 + 5, y0 + 5, x0 + wv - 5, y0 + s.h - 5], radius=(s.h - 10) / 2, fill=col)
            kx = x0 + wv - s.h / 2; r = s.h * 0.78 + (5 * math.sin(t * 14) if 0 < k < 1 else 0)
            d.ellipse([kx - r, s.cy - r, kx + r, s.cy + r], fill=(255, 255, 255, 255), outline=(242, 98, 12, 255), width=6)
            d.ellipse([kx - r * 0.35, s.cy - r * 0.35, kx + r * 0.35, s.cy + r * 0.35], fill=col)


class Dots:
    """Titik progres soal. Titik taruhan lebih besar dan merah."""
    def __init__(s, W, y, n, cur, taruhan_idx, a0, col): s.W, s.y, s.n, s.cur, s.tar, s.a0, s.col = W, y, n, cur, taruhan_idx, a0, col
    def draw(s, im, t, end):
        d = ImageDraw.Draw(im); gap = 104; x0 = s.W / 2 - gap * (s.n - 1) / 2
        for i in range(s.n):
            cx = x0 + gap * i; done = i < s.cur or (i == s.cur and t >= s.a0); r = 26 if i == s.tar else 21
            col = (200, 20, 60, 255) if i == s.tar else s.col
            if i == s.cur and t < s.a0: r += 5 * (0.5 + 0.5 * math.sin(t * 6))
            if done: d.ellipse([cx - r, s.y - r, cx + r, s.y + r], fill=col)
            else: d.ellipse([cx - r, s.y - r, cx + r, s.y + r], outline=col, width=6, fill=(255, 255, 255, 140))


class Flash:
    def __init__(s, t0, dur=0.3, col=(255, 255, 255), peak=0.6): s.t0, s.dur, s.col, s.peak = t0, dur, col, peak
    def draw(s, im, t, end):
        if t < s.t0 or t > s.t0 + s.dur: return
        a = s.peak * (1 - (t - s.t0) / s.dur) ** 2
        im.alpha_composite(Image.new("RGBA", im.size, (*s.col, int(255 * a))))


class Pulse:
    """Denyut tepi merah (vignette) selama t0..t1, untuk soal taruhan."""
    def __init__(s, W, H, t0, t1, col=(225, 29, 72)):
        s.t0, s.t1 = t0, t1
        yy, xx = np.mgrid[0:H // 8, 0:W // 8]; cx, cy = W / 16, H / 16
        d = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2); s.mask = np.clip((d - 0.55) / 0.6, 0, 1)
        s.col, s.W, s.H = col, W, H
    def draw(s, im, t, end):
        if t < s.t0 or t > s.t1: return
        k = 0.5 + 0.5 * math.sin((t - s.t0) * 2 * math.pi * 2.2); a = (s.mask * (0.18 + 0.22 * k) * 255).astype(np.uint8)
        layer = np.zeros((s.H // 8, s.W // 8, 4), np.uint8); layer[..., 0], layer[..., 1], layer[..., 2], layer[..., 3] = *s.col, a
        im.alpha_composite(Image.fromarray(layer, "RGBA").resize((s.W, s.H), Image.BILINEAR))


class Confetti:
    def __init__(s, cx, cy, t0, n=70, life=1.5, seed=3, colors=None):
        r = random.Random(seed); s.t0, s.life = t0, life
        s.cols = colors or ["#F2620C", "#FFC83D", "#E11D48", "#2DBE6C", "#FFFFFF", "#8B5CF6"]
        s.p = [(cx, cy, r.uniform(-1, 1) * 760, -r.uniform(420, 1150), r.uniform(14, 30), r.uniform(0, 6.28), r.uniform(-9, 9), r.choice(s.cols)) for _ in range(n)]
    def draw(s, im, t, end):
        e = t - s.t0
        if e < 0 or e > s.life: return
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov); fade = 1 - max(0.0, (e - s.life * 0.6) / (s.life * 0.4))
        for x0, y0, vx, vy, sz, ph, om, col in s.p:
            x = x0 + vx * e; y = y0 + vy * e + 1500 * e * e; a = ph + om * e; w = sz * (0.4 + 0.6 * abs(math.cos(a * 1.3)))
            c = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) + (int(255 * fade),)
            d.polygon([(x + math.cos(a) * sz, y + math.sin(a) * sz), (x + math.cos(a + 1.6) * w, y + math.sin(a + 1.6) * w),
                       (x - math.cos(a) * sz, y - math.sin(a) * sz), (x - math.cos(a + 1.6) * w, y - math.sin(a + 1.6) * w)], fill=c)
        im.alpha_composite(ov)



# ---------------- adegan ----------------
def _head(R, W, H, q, sz):
    return R.El(R.pill_img(q.get("badge", "Kuis"), int(sz * 0.034), R.rgb("#FFFFFF"), R.rgb(R.THEME["ink"]), emoji=q.get("badge_emoji", "🧠")),
                W / 2, H * 0.052, -10.0, t_out=10 ** 9)


def scene_q(R, W, H, q, it, n, total, narr_q, narr_a, base_dir):
    sz = min(W, H); cd = int(it.get("cd", 3)); taruhan = bool(it.get("taruhan"))
    els = [_head(R, W, H, q, sz)]; events = [(0.0, "sfx", "whoosh", 0.5)]
    lvl = it.get("level", "Mudah"); lcol = LEVEL_COL.get(lvl, R.THEME["pill"])
    label = "SOAL TARUHAN" if taruhan else f"LEVEL {lvl.upper()}"
    els.append(R.El(R.pill_img(label, int(sz * 0.04), R.rgb(lcol), (255, 255, 255, 255)), W / 2, H * 0.098, 0.0, kind="pop", dur=0.25))
    v0 = 0.1; vq = (len(narr_q) / R.SR) if narr_q is not None else 1.5
    c0 = max(1.6, v0 + vq + 0.15); a0 = c0 + cd
    qa, t = R.words_line(it.get("title", q.get("prompt", "Mana yang [Bakso?]")), "black", int(sz * 0.105), R.THEME["ink"], H * 0.148, W, 0.0, stagger=0.06, twotone=True)
    for e in qa: e.t_out = a0
    els += qa
    c_, t2 = R.words_line("Jawabannya,", "medium", int(sz * 0.045), R.THEME["soft"], H * 0.138, W, a0 + 0.05, stagger=0.04)
    d_, t2 = R.words_line(R._twotone_answer(it["a"]) if " " in it["a"].strip() else f"[{it['a']}]", "black", int(sz * 0.095), R.THEME["ink"], H * 0.182, W, a0 + 0.1, stagger=0.08, twotone=True)
    els += c_ + d_
    fw, fh = int(W * 0.86), int(H * 0.26); ok = it.get("answer", "a").lower()
    an, aw = _frame_imgs(os.path.join(base_dir, it["img_a"]), fw, fh, "A")
    bn, bw = _frame_imgs(os.path.join(base_dir, it["img_b"]), fw, fh, "B")
    ya, yb = H * 0.362, H * 0.647
    els.append(Photo(an, aw, W / 2, ya, 0.2, -1, a0, ok == "a")); els.append(Photo(bn, bw, W / 2, yb, 0.55, 1, a0, ok == "b"))
    events += [(0.2, "sfx", "pop", 0.45), (0.55, "sfx", "pop", 0.45)]
    els.append(Bar(W, H * 0.822, int(W * 0.78), 34, c0, a0))
    for k in range(cd): events.append((c0 + k, "sfx", "tick", 0.55))
    if taruhan:
        els.append(Pulse(W, H, c0 - 0.2, a0)); events.append((max(0.0, a0 - 3.0), "sfx", "drum", 0.8))
    events.append((a0, "sfx", "hit" if taruhan else "ding", 0.7)); events.append((a0 + 0.05, "sfx", "yay", 0.55))
    els.append(Flash(a0, 0.32, peak=0.5))
    cyc = ya if ok == "a" else yb
    els.append(Confetti(W / 2, cyc, a0 + 0.02, n=80 if taruhan else 60, seed=n))
    chip = R.pill_img(it["a"].upper(), int(sz * 0.05), R.rgb(R.THEME["pill"]), (255, 255, 255, 255))
    els.append(R.El(chip, W / 2, H * 0.878, a0 + 0.08, kind="pop", dur=0.3))
    tar_idx = next((i for i, x in enumerate(q["shorts_items"]) if x.get("taruhan")), -1)
    els.append(Dots(W, H * 0.935, total, n - 1, tar_idx, a0, R.rgb(R.THEME["pill"])))
    va = a0 + 0.12
    if narr_q is not None: events.append((v0, "voice", narr_q, 1.0))
    if narr_a is not None: events.append((va, "voice", narr_a, 1.0))
    dur = max(va + (len(narr_a) / R.SR if narr_a is not None else 1.2) + 0.3, a0 + 1.9)
    return R.Scene(dur, els, events)


def scene_out(R, W, H, q, narr):
    sz = min(W, H); L = R.layout(W, H); els = [_head(R, W, H, q, sz)]
    a, t = R.words_line(q.get("outro_small", "Kamu bener berapa"), "medium", int(sz * 0.06), R.THEME["soft"], H * 0.27, W, 0.0, stagger=0.04)
    b, t = R.words_line(q.get("outro_big", "Soal [Nih?]"), "black", int(sz * 0.15), R.THEME["ink"], H * 0.335, W, 0.08, stagger=0.07, twotone=True)
    els += a + b
    events = [(0.0, "sfx", "whoosh", 0.5)]
    # chip skor 0..N yang memantul satu-satu
    n = len(q["shorts_items"]); chips = [R.pill_img(str(i), int(sz * 0.052), R.rgb(R.THEME["pill"] if i == n else "#FFFFFF"),
                                                  (255, 255, 255, 255) if i == n else R.rgb(R.THEME["ink"])) for i in range(n + 1)]
    tot = sum(c.width for c in chips) + 22 * n; x = W / 2 - tot / 2
    for i, c in enumerate(chips):
        ti = 0.35 + i * 0.13; els.append(R.El(c, x + c.width / 2, H * 0.5, ti, kind="pop")); events.append((ti, "sfx", "pop", 0.4)); x += c.width + 22
    c2, t = R.words_line(q.get("outro_sub", "Tulis skormu di komentar!"), "black", int(sz * 0.075), R.THEME["ink"], H * 0.61, W, 0.9, stagger=0.06, twotone=False)
    els += c2
    btn = R.pill_img(q.get("outro_cta", "Subscribe buat kuis berikutnya"), int(sz * 0.045), R.rgb(R.THEME["pill"]), (255, 255, 255, 255))
    by = H * 0.72; els.append(R.El(btn, W / 2, by, 1.3, kind="pop"))
    tc = 2.3; els.append(R.Cursor(((W * 0.8, by + sz * 0.3), (W / 2 + btn.width * 0.46, by + btn.height * 0.3)), 1.6, tc, tc))
    events += [(tc, "sfx", "pop", 0.5), (0.0, "sfx", "yay", 0.4)]
    if narr is not None: events.append((0.1, "voice", narr, 1.0))
    els.append(Confetti(W / 2, H * 0.45, 0.05, n=50, seed=11))
    dur = max(tc + 0.9, 0.1 + (len(narr) / R.SR if narr is not None else 0) + 0.4, 3.6)
    return R.Scene(dur, els, events)
