#!/usr/bin/env python3
"""render.py - render video kuis tebak emoji dengan motion graphic (gaya kartu kaca terang).

    python3 render.py quiz.json --preview        # PNG tiap jenis adegan + thumbnail (tanpa API)
    python3 render.py quiz.json --clip           # klip pendek: intro + soal pertama, dengan suara
    python3 render.py quiz.json                  # video 16:9 lengkap dengan narasi
    python3 render.py quiz.json --shorts 3       # Shorts 9:16 dari soal bertanda "shorts": true
    tambahkan --no-voice untuk render tanpa narasi

Gaya gerak: latar terang dengan grid halus dan bola kaca biru yang melayang, header pill,
teks kinetik kata per kata yang muncul dari blur, kartu kaca yang naik dari blur, emoji yang
"pop" bergantian, timer cincin yang berputar halus, chip jawaban biru, transisi blur antar adegan.

Aset suara opsional di ~/.claude/youtube/assets/: bgm, tick, ding, whoosh, pop (mp3/wav/m4a/ogg).
Butuh: Python 3, Pillow, numpy, ffmpeg. Narasi memakai ../yt-suara/tts.py.
"""
import json, math, os, re, shutil, subprocess, sys, wave
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-suara"))
ASSETS = os.path.expanduser("~/.claude/youtube/assets")
FONTS = os.path.join(HERE, "fonts")
SR, FPS = 24000, 30

THEME = {"bg_top": "#F7F8FF", "bg_bottom": "#E8EDFF", "grid": "#DFE5F7", "ink": "#0B1020",
         "soft": "#5B6075", "blue1": "#1F5BFF", "blue2": "#8AAEFF", "card": "#FFFFFF",
         "pill": "#2457F5", "warn": "#FF4D6D", "yellow": "#FFC83D", "chip_dot": "#2457F5"}

def rgb(h, a=255):
    h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)

# ---------------- font ----------------
_fc = {}
def font(weight, size):
    k = (weight, size)
    if k not in _fc:
        cand = {"medium": ["Poppins-Medium.ttf"], "bold": ["Poppins-Bold.ttf"],
                "black": ["Poppins-ExtraBold.ttf", "Poppins-Bold.ttf"]}[weight]
        user = os.path.join(ASSETS, f"font-{weight}.ttf")
        paths = [user] + [os.path.join(FONTS, c) for c in cand] + [os.path.join(FONTS, "DejaVuSans-Bold.ttf")]
        _fc[k] = ImageFont.truetype(next(p for p in paths if os.path.exists(p)), size)
    return _fc[k]

def efont():
    if "e" not in _fc: _fc["e"] = ImageFont.truetype(os.path.join(FONTS, "NotoColorEmoji.ttf"), 109)
    return _fc["e"]

EMO = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿️‍⃣]")
def is_emoji(s): return bool(EMO.search(s))

# ---------------- gambar dasar ----------------
def emoji_img(tok, h):
    f = efont(); bb = f.getbbox(tok, mode="RGBA")
    im = Image.new("RGBA", (bb[2] - bb[0] + 4, bb[3] - bb[1] + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((-bb[0] + 2, -bb[1] + 2), tok, font=f, embedded_color=True)
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)

def gradient_fill(mask, c1, c2):
    w, h = mask.size
    t = np.linspace(0, 1, h)[:, None, None]
    a, b = np.array(rgb(c1)[:3], float), np.array(rgb(c2)[:3], float)
    col = np.broadcast_to(a * (1 - t) + b * t, (h, w, 3)).astype(np.uint8)
    out = Image.fromarray(col, "RGB").convert("RGBA"); out.putalpha(mask); return out

def word_img(word, weight, size, color, grad=False):
    """Satu kata. Emoji di dalam kata dirender dengan font emoji."""
    if is_emoji(word): return emoji_img(word, int(size * 1.05))
    f = font(weight, size); bb = f.getbbox(word)
    w, h = bb[2] - bb[0] + 4, int(size * 1.32)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((2 - bb[0], int(size * 0.12)), word, font=f, fill=255)
    if grad: return gradient_fill(mask, THEME["blue1"], THEME["blue2"])
    im = Image.new("RGBA", (w, h), rgb(color)); im.putalpha(mask); return im

def parse_twotone(text):
    """'Tebak [Gabungan Emoji]' -> [(kata, biru?)]. Tanpa kurung: kata terakhir biru."""
    out, blue = [], False
    for tok in re.findall(r"\[|\]|[^\s\[\]]+", text):
        if tok == "[": blue = True
        elif tok == "]": blue = False
        else: out.append((tok, blue))
    if "[" not in text and len(out) > 1: out[-1] = (out[-1][0], True)
    return out

def shadowed(img, radius=26, off=16, alpha=46, pad=60):
    W, H = img.width + pad * 2, img.height + pad * 2
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = img.getchannel("A").point(lambda v: v * alpha // 255)
    blk = Image.new("RGBA", img.size, (40, 60, 140, 255)); blk.putalpha(a)
    sh.alpha_composite(blk, (pad, pad + off)); sh = sh.filter(ImageFilter.GaussianBlur(radius))
    sh.alpha_composite(img, (pad, pad)); return sh

def card_img(w, h, r=36):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], r, fill=rgb(THEME["card"]), outline=(228, 233, 248, 255), width=2)
    return shadowed(im)

def pill_img(text, size, bg, fg, weight="bold", pad_x=None, dot=None, emoji=None):
    f = font(weight, size); tw = int(f.getlength(text)); h = int(size * 2.1)
    pad_x = pad_x or int(size * 1.0)
    ew = 0; em = None
    if emoji: em = emoji_img(emoji, int(size * 1.2)); ew = em.width + int(size * 0.45)
    dw = int(size * 0.8) if dot else 0
    w = tw + pad_x * 2 + ew + dw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=bg)
    x = pad_x
    if dot: r = size * 0.2; d.ellipse([x, h / 2 - r, x + 2 * r, h / 2 + r], fill=dot); x += dw
    if em: im.alpha_composite(em, (x, (h - em.height) // 2)); x += ew
    d.text((x, h / 2), text, font=f, fill=fg, anchor="lm")
    return shadowed(im, radius=14, off=6, alpha=30, pad=30)

def sphere(d, c1="#9DB8FF", c2="#2F62F0"):
    n = d * 2
    yy, xx = np.mgrid[0:n, 0:n] / n
    r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
    lt = np.clip(np.sqrt((xx - 0.36) ** 2 + (yy - 0.32) ** 2) / 0.62, 0, 1)[..., None]
    a, b = np.array(rgb(c1)[:3], float), np.array(rgb(c2)[:3], float)
    col = a * (1 - lt) + b * lt
    rim = np.clip((r - 0.43) / 0.07, 0, 1)[..., None]
    col = col * (1 - rim * 0.35) + 255 * rim * 0.35
    hl = np.exp(-(((xx - 0.34) ** 2 + (yy - 0.28) ** 2) / 0.006))[..., None]
    col = col * (1 - hl * 0.8) + 255 * hl * 0.8
    ring = (np.abs(r - 0.33) < 0.012).astype(float)[..., None] * 0.25
    col = col * (1 - ring) + 255 * ring
    alpha = (np.clip((0.5 - r) * n / 2, 0, 1) * 255).astype(np.uint8)
    im = Image.fromarray(np.dstack([col.clip(0, 255).astype(np.uint8), alpha]), "RGBA")
    return im.resize((d, d), Image.LANCZOS)

def capsule(len_, thick, color, angle):
    im = Image.new("RGBA", (len_ + 20, thick + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([10, 10, len_ + 10, thick + 10], thick // 2, fill=rgb(color))
    return im.rotate(angle, expand=True, resample=Image.BICUBIC)

def cursor_img(s=46):
    im = Image.new("RGBA", (s + 8, int(s * 1.4) + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    p = [(4, 4), (4, s * 1.15), (s * 0.32, s * 0.86), (s * 0.55, s * 1.35), (s * 0.72, s * 1.27), (s * 0.5, s * 0.8), (s * 0.9, s * 0.8)]
    d.polygon(p, fill=(11, 16, 32, 255)); d.line(p + [p[0]], fill="white", width=3)
    return im

# ---------------- latar ----------------
class Backdrop:
    def __init__(s, W, H, deco=True):
        s.W, s.H = W, H
        t = np.linspace(0, 1, H)[:, None, None]
        a, b = np.array(rgb(THEME["bg_top"])[:3], float), np.array(rgb(THEME["bg_bottom"])[:3], float)
        base = Image.fromarray(np.broadcast_to(a * (1 - t) + b * t, (H, W, 3)).astype(np.uint8), "RGB").convert("RGBA")
        d = ImageDraw.Draw(base); g = rgb(THEME["grid"]); step = 56
        for x in range(0, W, step): d.line([(x, 0), (x, H)], fill=g, width=1)
        for y in range(0, H, step): d.line([(0, y), (W, y)], fill=g, width=1)
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow); m = min(W, H)
        gl = THEME.get("glow", (120, 150, 255))
        for cx, cy, r, c in [(0.12, 0.05, 0.42, (*gl, 90)), (0.95, 0.55, 0.3, (*gl, 60)), (0.5, 1.02, 0.35, (*gl, 50))]:
            gd.ellipse([cx * W - r * m, cy * H - r * m, cx * W + r * m, cy * H + r * m], fill=c)
        base.alpha_composite(glow.filter(ImageFilter.GaussianBlur(m * 0.12)))
        s.base = base
        v = H > W; m = min(W, H)
        s.deco = deco
        # (sprite, x, y, amplitudo, kecepatan, fase)
        s.items = [
            (sphere(int(m * 0.30), THEME.get("sph1", "#9DB8FF"), THEME.get("sph2", "#2F62F0")), W * (0.86 if v else 0.9), H * (0.93 if v else 0.9), 14, 0.35, 0.0),
            (sphere(int(m * 0.19), THEME.get("sph1", "#9DB8FF"), THEME.get("sph2", "#2F62F0")), W * (1.0 if v else 0.985), H * (0.84 if v else 0.74), 18, 0.45, 1.3),
            (sphere(int(m * 0.12), THEME.get("sph1", "#9DB8FF"), THEME.get("sph2", "#2F62F0")), W * 0.97, H * (0.08 if v else 0.12), 10, 0.6, 2.1),
            (sphere(int(m * 0.09), THEME.get("sph1", "#9DB8FF"), THEME.get("sph2", "#2F62F0")), W * 0.0, H * (0.3 if v else 0.45), 12, 0.5, 0.7),
            (sphere(int(m * 0.05), "#FFE38A", "#F5B400"), W * (0.06 if v else 0.05), H * (0.9 if v else 0.86), 8, 0.7, 1.0),
            (capsule(int(m * 0.16), int(m * 0.045), THEME["blue1"], 35), W * 0.02, H * (0.42 if v else 0.6), 10, 0.4, 2.5),
            (capsule(int(m * 0.11), int(m * 0.045), THEME["warn"], -35), W * 0.03, H * (0.38 if v else 0.53), 10, 0.4, 2.5),
            (capsule(int(m * 0.10), int(m * 0.04), "#2DBE6C", -40), W * 0.99, H * (0.4 if v else 0.3), 8, 0.5, 0.2),
        ]
    def frame(s, t):
        im = s.base.copy()
        for spr, x, y, amp, sp, ph in (s.items if s.deco else []):
            dy = amp * math.sin(t * sp * 2 * math.pi / 3 + ph); dx = amp * 0.4 * math.cos(t * sp * 2 * math.pi / 4 + ph)
            im.alpha_composite(spr, (int(x - spr.width / 2 + dx), int(y - spr.height / 2 + dy)))
        return im

# ---------------- elemen animasi ----------------
def ease_out(p): return 1 - (1 - p) ** 3
def back_out(p, s=1.9): p -= 1; return 1 + (s + 1) * p ** 3 + s * p ** 2
def clamp(x): return 0.0 if x < 0 else 1.0 if x > 1 else x

class El:
    """Gambar statis dengan animasi masuk/keluar. kind: blur | pop | rise."""
    def __init__(s, img, cx, cy, t_in, t_out=None, kind="blur", dur=0.42, out_dur=0.32):
        s.img, s.cx, s.cy, s.t_in, s.t_out, s.kind, s.dur, s.out_dur = img, cx, cy, t_in, t_out, kind, dur, out_dur
    def draw(s, im, t, scene_end):
        t_out = s.t_out if s.t_out is not None else scene_end - s.out_dur
        if t < s.t_in or t > t_out + s.out_dur: return
        pi, po = clamp((t - s.t_in) / s.dur), clamp((t - t_out) / s.out_dur)
        ei, eo = ease_out(pi), ease_out(po)
        alpha = min(1.0, pi * 2.2 if s.kind == "pop" else ei) * (1 - eo)
        if s.kind == "pop": scale = (0.2 + 0.8 * back_out(pi)) * (1 - 0.1 * eo)
        else: scale = (0.93 + 0.07 * ei) * (1 - 0.05 * eo)
        blur = (1 - ei) * 16 + eo * 16 if s.kind != "pop" else eo * 14
        dy = (1 - ei) * 26 if s.kind != "pop" else 0
        if alpha <= 0.01: return
        img = s.img
        if abs(scale - 1) > 0.004:
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
        if blur > 0.6:
            pad = int(blur * 2); big = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
            big.alpha_composite(img, (pad, pad)); img = big.filter(ImageFilter.GaussianBlur(blur))
        if alpha < 0.999:
            a = np.asarray(img).copy(); a[..., 3] = (a[..., 3] * alpha).astype(np.uint8); img = Image.fromarray(a, "RGBA")
        x, y = int(s.cx - img.width / 2), int(s.cy - img.height / 2 + dy)
        im.alpha_composite(img, (max(x, 0), max(y, 0)), (max(-x, 0), max(-y, 0)))

class Timer:
    def __init__(s, cx, cy, r, t0, secs, t_hide):
        s.cx, s.cy, s.r, s.t0, s.secs, s.t_hide = cx, cy, r, t0, secs, t_hide
        s.disc = shadowed(_disc(r))
    def draw(s, im, t, scene_end):
        if t < s.t0 - 0.35 or t > s.t_hide + 0.3: return
        e = t - s.t0; left = max(0.0, s.secs - e)
        num = math.ceil(left) if e >= 0 else s.secs
        d = s.disc.copy(); dd = ImageDraw.Draw(d); c = d.width / 2; r = s.r * 0.82; w = max(8, int(s.r * 0.13))
        dd.ellipse([c - r, c - r, c + r, c + r], outline=(232, 237, 252, 255), width=w)
        frac = left / s.secs if e >= 0 else 1.0
        col = rgb(THEME["blue1"]) if frac > 0.4 else rgb(THEME["yellow"]) if frac > 0.2 else rgb(THEME["warn"])
        if frac > 0: dd.arc([c - r, c - r, c + r, c + r], -90, -90 + 360 * frac, fill=col, width=w)
        dd.text((c, c + s.r * 0.02), str(num), font=font("black", int(s.r * 0.78)), fill=rgb(THEME["ink"]), anchor="mm")
        sub = e - math.floor(e) if e >= 0 else 1
        k = 1 + 0.1 * (1 - clamp(sub / 0.22))
        p_in, p_out = clamp((t - (s.t0 - 0.35)) / 0.35), clamp((t - s.t_hide) / 0.3)
        k *= (0.2 + 0.8 * back_out(p_in)) * (1 - 0.2 * p_out)
        if abs(k - 1) > 0.004: d = d.resize((int(d.width * k), int(d.height * k)), Image.BILINEAR)
        if p_out > 0:
            d = d.filter(ImageFilter.GaussianBlur(p_out * 12)); a = np.asarray(d).copy()
            a[..., 3] = (a[..., 3] * (1 - p_out)).astype(np.uint8); d = Image.fromarray(a, "RGBA")
        im.alpha_composite(d, (int(s.cx - d.width / 2), int(s.cy - d.height / 2)))

def _disc(r):
    im = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, r * 2 - 1, r * 2 - 1], fill=rgb(THEME["card"]), outline=(228, 233, 248, 255), width=2)
    return im

class Cursor:
    def __init__(s, path, t0, t1, t_click):
        s.img, s.path, s.t0, s.t1, s.tc = cursor_img(), path, t0, t1, t_click
    def draw(s, im, t, scene_end):
        if t < s.t0 or t > scene_end - 0.2: return
        p = ease_out(clamp((t - s.t0) / (s.t1 - s.t0))); (x0, y0), (x1, y1) = s.path
        x, y = x0 + (x1 - x0) * p, y0 + (y1 - y0) * p
        k = 0.85 if s.tc <= t < s.tc + 0.15 else 1.0
        img = s.img if k == 1 else s.img.resize((int(s.img.width * k), int(s.img.height * k)))
        im.alpha_composite(img, (int(x), int(y)))

# ---------------- penyusun teks ----------------
def words_line(text, weight, size, color, cy, W, t0, stagger=0.12, max_w=None, twotone=False, kind="blur"):
    max_w = max_w or W * 0.9
    toks = parse_twotone(text) if twotone else [(w, False) for w in text.split()]
    while True:
        imgs = [word_img(w, weight, size, color, grad=blue) for w, blue in toks]
        gap = int(size * (0.2 if weight == "black" else 0.14)); total = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
        if total <= max_w or size < 24: break
        size = int(size * 0.92)
    x = (W - total) / 2; els = []
    for i, im in enumerate(imgs):
        els.append(El(im, x + im.width / 2, cy, t0 + i * stagger, kind=kind)); x += im.width + gap
    return els, t0 + len(imgs) * stagger

# ---------------- adegan ----------------
class Scene:
    def __init__(s, dur, els, events):
        s.dur, s.els, s.events = dur, els, events  # events: [(t, 'sfx'|'voice', data, gain)]

def layout(W, H):
    v = H > W
    return dict(v=v, head=H * (0.055 if v else 0.075), pill=H * (0.1 if v else 0.15),
                small=H * (0.155 if v else 0.235), big=H * (0.205 if v else 0.33),
                big2=H * (0.25 if v else 0.42), card=H * (0.47 if v else 0.66),
                cw=W * (0.86 if v else 0.5), ch=H * (0.27 if v else 0.38),
                timer=(W * 0.5, H * 0.7) if v else (W * 0.5 + W * 0.25 + min(W, H) * 0.16, H * 0.66),
                chip=H * (0.64 if v else 0.9), sz=min(W, H))

def header(W, L, q, first=False):
    """Header tetap diam di semua adegan, hanya muncul (blur-in) di adegan pertama."""
    return El(pill_img(q.get("badge", "Kuis Asah Otak"), int(L["sz"] * 0.026), rgb("#FFFFFF"), rgb(THEME["ink"]),
                       emoji=q.get("badge_emoji", "🧠")), W / 2, L["head"], 0.0 if first else -10.0, t_out=10 ** 9, kind="blur")

def scene_intro(W, H, q, narr, short=False):
    L = layout(W, H); sz = L["sz"]; els = [header(W, L, q, first=True)]
    hello = q.get("hello", "Halo, teman-teman!")
    a, t = words_line(hello, "medium", int(sz * 0.05), THEME["soft"], L["small"], W, 0.25)
    els += a
    b, t = words_line(q.get("title", "Tebak [Gabungan Emoji]"), "black", int(sz * 0.11), THEME["ink"], L["big"] + sz * 0.02, W, t + 0.1, stagger=0.16, twotone=True)
    els += b
    if q.get("subtitle"):
        c, t = words_line(q["subtitle"], "medium", int(sz * 0.042), THEME["soft"], L["big2"] + sz * 0.05, W, t + 0.1, stagger=0.06)
        els += c
    cover = q.get("cover") or q["levels"][0]["questions"][0]["q"] + " = ❓"
    cw, ch = int(L["cw"]), int(L["ch"] * 0.8)
    ccy = L["card"] + L["sz"] * (0.06 if not L["v"] else 0.02)
    els.append(El(card_img(cw, ch), W / 2, ccy, t + 0.1, kind="rise"))
    toks = cover.split(); eh = int(ch * 0.42)
    imgs = [emoji_img(x, eh) if is_emoji(x) else word_img(x, "black", int(eh * 0.8), THEME["ink"]) for x in toks]
    gap = int(eh * 0.3); tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1); x = W / 2 - tot / 2
    events = []
    for i, im in enumerate(imgs):
        ti = t + 0.45 + i * 0.16; els.append(El(im, x + im.width / 2, ccy, ti, kind="pop")); x += im.width + gap
        if is_emoji(toks[i]): events.append((ti, "sfx", "pop", 0.35))
    v0 = 0.4
    dur = max(t + 0.45 + len(imgs) * 0.16 + 1.2, v0 + (len(narr) / SR if narr is not None else 0) + 0.8, 4.0)
    if narr is not None: events.append((v0, "voice", narr, 1.0))
    events.append((0.0, "sfx", "whoosh", 0.5))
    return Scene(dur, els, events)

def scene_level(W, H, q, idx, lv, narr):
    L = layout(W, H); sz = L["sz"]; els = [header(W, L, q)]
    els.append(El(pill_img(f"LEVEL {idx:02d}", int(sz * 0.026), rgb(THEME["pill"]), (255, 255, 255, 255)), W / 2, L["pill"], 0.15, kind="pop"))
    a, t = words_line(lv.get("kicker", "Sekarang masuk"), "medium", int(sz * 0.05), THEME["soft"], L["small"] + sz * 0.03, W, 0.3)
    b, t = words_line(f"Level [{lv['name']}]", "black", int(sz * 0.12), THEME["ink"], L["big"] + sz * 0.07, W, t + 0.05, stagger=0.16, twotone=True)
    els += a + b
    cats = []
    for it in lv["questions"]:
        h = it.get("hint")
        if h and h not in cats: cats.append(h)
    events = [(0.0, "sfx", "whoosh", 0.5)]
    dots = ["#2457F5", "#2DBE6C", "#FFB020", "#FF4D6D", "#8B5CF6", "#06B6D4"]
    chips = [pill_img(c, int(sz * 0.028), rgb("#FFFFFF"), rgb(THEME["ink"]), dot=rgb(dots[i % 6])) for i, c in enumerate(cats[:6])]
    if chips:
        per = 3 if L["v"] else 6; rows = [chips[i:i + per] for i in range(0, len(chips), per)]
        y = L["card"] - (len(rows) - 1) * sz * 0.06
        k = 0
        for row in rows:
            gap = sz * 0.02; tot = sum(c.width for c in row) + gap * (len(row) - 1); x = W / 2 - tot / 2
            for c in row:
                ti = t + 0.25 + k * 0.12; els.append(El(c, x + c.width / 2, y, ti, kind="pop")); events.append((ti, "sfx", "pop", 0.3))
                x += c.width + gap; k += 1
            y += sz * 0.12
    if narr is not None: events.append((0.35, "voice", narr, 1.0))
    dur = max(t + 0.25 + len(chips) * 0.12 + 1.0, 0.35 + (len(narr) / SR if narr is not None else 0) + 0.7, 3.0)
    return Scene(dur, els, events)

def scene_question(W, H, q, it, n, total, lvname, cd, narr_q, narr_a):
    L = layout(W, H); sz = L["sz"]; els = [header(W, L, q)]; events = [(0.0, "sfx", "whoosh", 0.4)]
    els.append(El(pill_img(f"SOAL {n:02d}/{total:02d}", int(sz * 0.026), rgb(THEME["pill"]), (255, 255, 255, 255)), W / 2, L["pill"], 0.1, kind="pop"))
    vq = 0.25; c0 = max(1.6, vq + (len(narr_q) / SR if narr_q is not None else 0.8) + 0.25)
    a0 = c0 + cd
    a, t = words_line(it.get("prompt_small", q.get("prompt_small", "Gabungan emoji ini jadi")), "medium", int(sz * 0.05), THEME["soft"], L["small"], W, 0.2)
    b, t = words_line(it.get("prompt_big", q.get("prompt_big", "Kata [Apa?]")), "black", int(sz * 0.11), THEME["ink"], L["big"] + sz * 0.02, W, t, stagger=0.14, twotone=True)
    for e in a + b: e.t_out = a0
    els += a + b
    cw, ch = int(L["cw"]), int(L["ch"])
    els.append(El(card_img(cw, ch), W / 2, L["card"], 0.3, kind="rise"))
    toks = it["q"].split(); eh = int(ch * 0.46)
    imgs = [emoji_img(x, eh) if is_emoji(x) else word_img(x, "black", int(eh * 0.75), THEME["ink"]) for x in toks]
    gap = int(eh * 0.28); tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
    if tot > cw * 0.9:
        k = cw * 0.9 / tot; imgs = [i.resize((int(i.width * k), int(i.height * k)), Image.LANCZOS) for i in imgs]
        gap = int(gap * k); tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
    x = W / 2 - tot / 2; cy = L["card"] - ch * 0.06
    for i, im in enumerate(imgs):
        ti = 0.55 + i * 0.17; els.append(El(im, x + im.width / 2, cy, ti, kind="pop")); x += im.width + gap
        if is_emoji(toks[i]): events.append((ti, "sfx", "pop", 0.35))
    if it.get("hint"):
        hint = El(pill_img(it["hint"], int(sz * 0.024), rgb("#EEF2FF"), rgb(THEME["blue1"]), dot=rgb(THEME["blue1"])),
                  W / 2, L["card"] + ch * 0.36, 0.95, kind="pop")
        hint.t_out = a0; els.append(hint)
    tx, ty = L["timer"]
    els.append(Timer(tx, ty, int(sz * 0.085), c0, cd, a0))
    for k in range(cd): events.append((c0 + k, "sfx", "tick", 0.45))
    # jawaban
    events.append((a0, "sfx", "ding", 0.6))
    c, t2 = words_line(q.get("answer_small", "Jawabannya,"), "medium", int(sz * 0.05), THEME["soft"], L["small"], W, a0 + 0.15)
    d, t2 = words_line(f"[{it['a']}]" if " " not in it["a"].strip() else _twotone_answer(it["a"]), "black", int(sz * 0.11),
                       THEME["ink"], L["big"] + sz * 0.02, W, t2, stagger=0.14, twotone=True)
    els += c + d
    chip = pill_img(it["a"].upper(), int(sz * 0.034), rgb(THEME["pill"]), (255, 255, 255, 255), emoji="✅")
    els.append(El(chip, W / 2, L["card"] + ch * 0.36, a0 + 0.1, kind="pop"))
    va = a0 + 0.3
    if narr_q is not None: events.append((vq, "voice", narr_q, 1.0))
    if narr_a is not None: events.append((va, "voice", narr_a, 1.0))
    dur = max(va + (len(narr_a) / SR if narr_a is not None else 1.2) + 0.9, a0 + 2.6)
    return Scene(dur, els, events)

def _twotone_answer(a):
    w = a.split(); return " ".join(w[:-1]) + " [" + w[-1] + "]" if len(w) > 1 else f"[{a}]"

def scene_outro(W, H, q, narr):
    L = layout(W, H); sz = L["sz"]; els = [header(W, L, q)]
    a, t = words_line(q.get("outro_small", "Kamu dapat skor"), "medium", int(sz * 0.05), THEME["soft"], L["small"] + sz * 0.04, W, 0.2)
    b, t = words_line(q.get("outro_big", "Berapa [Hayo?]"), "black", int(sz * 0.12), THEME["ink"], L["big"] + sz * 0.08, W, t, stagger=0.16, twotone=True)
    els += a + b
    c, t = words_line(q.get("outro_sub", "Tulis di kolom komentar ya"), "medium", int(sz * 0.042), THEME["soft"], L["big2"] + sz * 0.12, W, t + 0.1, stagger=0.06)
    els += c
    btn = pill_img(q.get("outro_cta", "Subscribe untuk kuis berikutnya"), int(sz * 0.036), rgb(THEME["pill"]), (255, 255, 255, 255), emoji=q.get("outro_emoji", "🔔"))
    by = L["card"] + sz * 0.02
    els.append(El(btn, W / 2, by, t + 0.2, kind="pop"))
    tc = t + 1.3
    els.append(Cursor(((W * 0.75, by + sz * 0.3), (W / 2 + btn.width * 0.25, by - sz * 0.01)), t + 0.6, tc, tc))
    events = [(0.0, "sfx", "whoosh", 0.5), (tc, "sfx", "pop", 0.5)]
    if narr is not None: events.append((0.35, "voice", narr, 1.0))
    dur = max(tc + 1.4, 0.35 + (len(narr) / SR if narr is not None else 0) + 1.0, 5.0)
    return Scene(dur, els, events)

# ---------------- audio ----------------
def load_audio(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768

def asset(name):
    for ext in ("mp3", "wav", "m4a", "ogg"):
        p = os.path.join(ASSETS, f"{name}.{ext}")
        if os.path.exists(p): return load_audio(p)
    return None

def mix_audio(scenes, out):
    total = sum(s.dur for s in scenes)
    mix = np.zeros(int(total * SR) + SR, np.float32); vmask = np.zeros_like(mix)
    sfx = {k: asset(k) for k in ("tick", "ding", "whoosh", "pop", "yay", "drum", "hit")}
    t = 0.0
    for s in scenes:
        for (tt, kind, data, gain) in s.events:
            arr = data if kind == "voice" else sfx.get(data)
            if arr is None: continue
            i = int((t + tt) * SR); j = min(len(mix), i + len(arr))
            if j > i:
                mix[i:j] += arr[: j - i] * gain
                if kind == "voice": vmask[i:j] = 1
        t += s.dur
    bgm = asset("bgm")
    if bgm is not None and len(bgm):
        bg = np.tile(bgm, int(np.ceil(len(mix) / len(bgm))))[: len(mix)]
        duck = np.convolve(vmask, np.ones(4800) / 4800, "same")
        mix += bg * (0.16 - 0.1 * duck)
    pk = float(np.max(np.abs(mix))) or 1.0
    if pk > 0.98: mix *= 0.98 / pk
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix[: int(total * SR)] * 32767).astype(np.int16).tobytes())

# ---------------- render ----------------
def _render_scene(args):
    W, H, theme, scene_pickle, t_global, path = args
    THEME.update(theme)
    import pickle
    sc = pickle.loads(scene_pickle)
    bd = Backdrop(W, H)
    nf = round(sc.dur * FPS)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for f in range(nf):
        t = f / FPS
        im = bd.frame(t_global + t)
        for e in sc.els: e.draw(im, t, sc.dur)
        p.stdin.write(im.convert("RGB").tobytes())
    p.stdin.close(); p.wait()
    return path

def _trim(a, lead=0.06, tail=0.12):
    """Buang hening di awal dan akhir klip suara supaya kuis tidak terasa berjeda."""
    win = int(SR * 0.01); n = len(a) // win
    if n < 5: return a
    rms = np.sqrt(np.mean(a[: n * win].reshape(n, win) ** 2, axis=1) + 1e-12)
    idx = np.where(rms > max(rms.max() * 0.04, 1e-4))[0]
    if len(idx) == 0: return a
    return a[max(0, int((idx[0] * 0.01 - lead) * SR)): int((idx[-1] * 0.01 + 0.01 + tail) * SR)]

def build_scenes(q, W, H, voice, only=None, clip=False):
    if only and q.get("shorts_items"):
        import shorts_kuis
        return shorts_kuis.build(sys.modules[__name__], q, W, H, voice)
    import tts
    work_tmp = os.path.join(os.path.expanduser("~/.claude/youtube/cache"), "tmp.wav")
    lines = q.get("lines", {})
    def say(text):
        if not voice or not text: return None
        tts.synth(text, work_tmp); return _trim(load_audio(work_tmp))
    cd = int(q.get("countdown", 5))
    items = [(lv, it) for lv in q["levels"] for it in lv["questions"]]
    if only: items = [x for x in items if x[1].get("shorts")][:only] or items[:only]
    if clip: items = items[:1]
    total = len(items) if not clip else sum(len(lv["questions"]) for lv in q["levels"])
    scenes = [scene_intro(W, H, q, say(q.get("shorts_intro") if only else q.get("intro")), short=bool(only))]
    cur = None; n = 0
    for lv, it in items:
        if not only and lv is not cur:
            cur = lv; idx = q["levels"].index(lv) + 1
            scenes.append(scene_level(W, H, q, idx, lv, say(lv.get("say", f"Level {lv['name']}! Siap ya?"))))
        n += 1
        sq = say(it.get("say_q", lines.get("question", "Soal nomor {n}.").format(n=n)))
        sa = say(it.get("say_a", lines.get("answer", "Jawabannya, {a}!").format(a=it["a"])))
        scenes.append(scene_question(W, H, q, it, n, total if not only else len(items), lv["name"], cd, sq, sa))
    if not clip:
        scenes.append(scene_outro(W, H, q, say(q.get("shorts_outro") if only else q.get("outro"))))
    return scenes

def render(q, out, W, H, voice, only=None, clip=False):
    import pickle
    scenes = build_scenes(q, W, H, voice, only, clip)
    for s in scenes: s.dur = round(s.dur * FPS) / FPS
    work = out + ".work"; shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    jobs, t = [], 0.0
    for i, s in enumerate(scenes):
        jobs.append((W, H, dict(THEME), pickle.dumps(s), t, os.path.join(work, f"s{i:03d}.mp4"))); t += s.dur
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2))) as ex:
        parts = list(ex.map(_render_scene, jobs))
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p in parts: f.write(f"file '{os.path.abspath(p)}'\n")
    wav = os.path.join(work, "audio.wav"); mix_audio(scenes, wav)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(work, ignore_errors=True)
    m, s = divmod(int(t), 60); print(f"  {out}  {W}x{H}  {m}:{s:02d}  {len(scenes)} adegan")

def still(scene, W, H, t):
    bd = Backdrop(W, H); im = bd.frame(t)
    for e in scene.els: e.draw(im, t, scene.dur)
    return im.convert("RGB")

def thumbnail(q, out):
    W, H = 1280, 720; im = Backdrop(W, H, deco=False).frame(0.0); sz = H
    th = q.get("thumb", {})
    big = th.get("emoji") or (q["levels"][0]["questions"][0]["q"] + " = ❓")
    toks = big.split(); eh = 190
    imgs = [emoji_img(x, eh) if is_emoji(x) else word_img(x, "black", int(eh * 0.8), THEME["ink"]) for x in toks]
    gap = 34; tot = sum(i.width for i in imgs) + gap * (len(imgs) - 1)
    card = card_img(int(tot + 120), eh + 90); im.alpha_composite(card, (int(W / 2 - card.width / 2), 300 - card.height // 2 + 20))
    x = W / 2 - tot / 2
    for i in imgs: im.alpha_composite(i, (int(x), int(320 - i.height / 2))); x += i.width + gap
    toks = parse_twotone(th.get("text", "Tanpa [Salah?]")); size = 120
    while True:
        ws = [word_img(w, "black", size, THEME["ink"], grad=b) for w, b in toks]
        tw = sum(w.width for w in ws) + 26 * (len(ws) - 1)
        if tw < W * 0.92: break
        size -= 6
    x = W / 2 - tw / 2
    for w in ws: im.alpha_composite(w, (int(x), int(590 - w.height / 2))); x += w.width + 26
    pill = pill_img(q.get("badge", "Kuis Asah Otak"), 26, rgb("#FFFFFF"), rgb(THEME["ink"]), emoji=q.get("badge_emoji", "🧠"))
    im.alpha_composite(pill, (int(W / 2 - pill.width / 2), 20))
    im.convert("RGB").save(out, quality=92)

def main():
    a = sys.argv[1:]
    if not a or not os.path.exists(a[0]): print(__doc__); sys.exit(1)
    src = a[0]; q = json.load(open(src, encoding="utf-8")); q["_dir"] = os.path.dirname(os.path.abspath(src)); q["voice_dir"] = os.path.abspath(a[a.index("--voice-dir") + 1]) if "--voice-dir" in a else None; THEME.update(q.get("theme", {}))
    base = os.path.splitext(src)[0]; voice = "--no-voice" not in a
    if "--preview" in a:
        cd = int(q.get("countdown", 5)); lv = q["levels"][0]; it = lv["questions"][0]
        for (W, H, tag) in [(1920, 1080, ""), (1080, 1920, "-shorts")]:
            sq = scene_question(W, H, q, it, 1, 10, lv["name"], cd, None, None)
            shots = [("intro", scene_intro(W, H, q, None), 3.6), ("level", scene_level(W, H, q, 1, lv, None), 2.4),
                     ("soal", sq, 3.1), ("transisi", sq, 0.62), ("jawab", sq, 1.6 + cd + 1.4), ("outro", scene_outro(W, H, q, None), 4.6)]
            for name, sc, t in shots:
                if tag and name not in ("soal", "jawab"): continue
                p = f"{base}-preview{tag}-{name}.png"; still(sc, W, H, t).save(p); print("  " + p)
        thumbnail(q, base + "-thumb.jpg"); print(f"  {base}-thumb.jpg"); return
    if "--shorts" in a:
        n = int(a[a.index("--shorts") + 1]); render(q, base + "-shorts.mp4", 1080, 1920, voice, only=n); return
    if "--clip" in a:
        render(q, base + "-klip.mp4", 1920, 1080, voice, clip=True); return
    thumbnail(q, base + "-thumb.jpg"); print(f"  {base}-thumb.jpg")
    render(q, base + ".mp4", 1920, 1080, voice)

if __name__ == "__main__":
    main()
