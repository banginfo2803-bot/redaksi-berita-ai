#!/usr/bin/env python3
"""render.py - render video kuis tebak emoji / tebak gambar dari quiz.json.

    python3 render.py quiz.json                       # video 16:9 + thumbnail, dengan suara
    python3 render.py quiz.json --no-voice            # tanpa narasi (tes cepat, tanpa API)
    python3 render.py quiz.json --shorts 3            # Shorts 9:16 dari 3 soal terbaik
    python3 render.py quiz.json --preview             # hanya PNG contoh tiap jenis layar

Aset opsional (taruh sendiri, harus bebas hak cipta) di ~/.claude/youtube/assets/:
    bgm.mp3  musik latar (diulang, volume pelan)
    tick.mp3 detak hitung mundur        ding.mp3 bunyi jawaban
    whoosh.mp3 transisi level           (wav/m4a/ogg juga boleh)
Kalau aset tidak ada, bagian itu dilewati.

Butuh: Python 3, Pillow, numpy, ffmpeg. Narasi memakai ../yt-suara/tts.py.
"""
import json, os, re, subprocess, sys, shutil, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-suara"))
ASSETS = os.path.expanduser("~/.claude/youtube/assets")
SR = 24000
FPS = 30

# ---------- font ----------
def _find(cands):
    for c in cands:
        if c and os.path.exists(c): return c
    return None
TEXT_FONT = _find([os.path.join(ASSETS, "font.ttf"), os.path.join(HERE, "fonts", "DejaVuSans-Bold.ttf"),
                   "C:/Windows/Fonts/arialbd.ttf", "/Library/Fonts/Arial Bold.ttf"])
EMOJI_FONT = _find([os.path.join(HERE, "fonts", "NotoColorEmoji.ttf"),
                    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"])
_fc = {}
def tfont(size):
    k = ("t", size)
    if k not in _fc: _fc[k] = ImageFont.truetype(TEXT_FONT, size)
    return _fc[k]
def efont():
    if "e" not in _fc: _fc["e"] = ImageFont.truetype(EMOJI_FONT, 109)  # CBDT hanya ukuran 109
    return _fc["e"]

EMO = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u2300-\u23FF\uFE0F\u200D\u20E3\U0001F1E6-\U0001F1FF]")
def is_emoji(tok): return bool(EMO.search(tok))

# ---------- tema warna (bisa ditimpa "theme" di quiz.json) ----------
THEME = {"bg1": "#5B2EFF", "bg2": "#FF5FA2", "card": "#FFFFFF", "ink": "#1E1B4B",
         "accent": "#FFC531", "ok": "#22C55E", "muted": "#6B7280"}
def rgb(h): h = h.lstrip("#"); return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def background(W, H):
    a, b = np.array(rgb(THEME["bg1"]), float), np.array(rgb(THEME["bg2"]), float)
    yy, xx = np.mgrid[0:H, 0:W]
    t = ((xx / W) * 0.45 + (yy / H) * 0.55)[..., None]
    img = (a * (1 - t) + b * t).astype(np.uint8)
    im = Image.fromarray(img, "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    s = min(W, H)
    for (cx, cy, r) in [(0.08, 0.15, 0.10), (0.92, 0.2, 0.07), (0.85, 0.85, 0.13), (0.1, 0.9, 0.06)]:
        X, Y, R = cx * W, cy * H, r * s
        d.ellipse([X - R, Y - R, X + R, Y + R], fill=(255, 255, 255, 28))
    return im

def rounded(d, box, r, fill, shadow_on=None):
    if shadow_on is not None:
        x0, y0, x1, y1 = box
        sh = Image.new("RGBA", shadow_on.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 14, x1, y1 + 14], r, fill=(0, 0, 0, 70))
        shadow_on.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(shadow_on)
    d.rounded_rectangle(box, r, fill=fill)

def render_tokens(text, height, color):
    """Gambar satu baris campuran emoji + teks setinggi `height` px, kembalikan RGBA."""
    parts = []
    for tok in text.split():
        if is_emoji(tok):
            f = efont(); bb = f.getbbox(tok, mode="RGBA")
            im = Image.new("RGBA", (bb[2] - bb[0] + 4, bb[3] - bb[1] + 4), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((-bb[0] + 2, -bb[1] + 2), tok, font=f, embedded_color=True)
            sc = height / im.height
            im = im.resize((max(1, int(im.width * sc)), height), Image.LANCZOS)
        else:
            f = tfont(int(height * 0.8)); bb = f.getbbox(tok)
            im = Image.new("RGBA", (bb[2] - bb[0] + 8, height), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((4 - bb[0], (height - (bb[3] - bb[1])) // 2 - bb[1]), tok, font=f, fill=color)
        parts.append(im)
    gap = int(height * 0.22)
    W = sum(p.width for p in parts) + gap * (len(parts) - 1)
    out = Image.new("RGBA", (max(W, 1), height), (0, 0, 0, 0)); x = 0
    for p in parts: out.alpha_composite(p, (x, 0)); x += p.width + gap
    return out

def fit_tokens(text, max_w, height, color):
    im = render_tokens(text, height, color)
    if im.width > max_w:
        im = render_tokens(text, max(20, int(height * max_w / im.width)), color)
    return im

def text_center(d, xy, s, size, fill, max_w=None, stroke=0, stroke_fill=None):
    f = tfont(size)
    while max_w and d.textlength(s, font=f) > max_w and size > 18:
        size -= 2; f = tfont(size)
    d.text(xy, s, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=stroke_fill)

def pill(d, cx, cy, s, size, fill, ink):
    f = tfont(size); w = d.textlength(s, font=f); pad = size * 0.7
    d.rounded_rectangle([cx - w / 2 - pad, cy - size * 0.85, cx + w / 2 + pad, cy + size * 0.85], int(size * 0.85), fill=fill)
    d.text((cx, cy), s, font=f, fill=ink, anchor="mm")

def timer(d, cx, cy, r, left, total):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb(THEME["ink"]))
    frac = left / total if total else 0
    col = rgb(THEME["ok"]) if frac > 0.5 else rgb(THEME["accent"]) if frac > 0.25 else (239, 68, 68)
    w = max(6, r // 6)
    d.arc([cx - r + w // 2, cy - r + w // 2, cx + r - w // 2, cy + r - w // 2], -90, -90 + 360 * frac, fill=col, width=w)
    d.text((cx, cy), str(left), font=tfont(int(r * 0.95)), fill="white", anchor="mm")

# ---------- layar ----------
def scr_title(W, H, q):
    im = background(W, H).convert("RGBA"); d = ImageDraw.Draw(im)
    v = H > W
    pill(d, W / 2, H * (0.2 if v else 0.17), q.get("badge", "KUIS ASAH OTAK"), int(min(W, H) * 0.045), rgb(THEME["accent"]), rgb(THEME["ink"]))
    text_center(d, (W / 2, H * (0.33 if v else 0.36)), q["title"], int(min(W, H) * (0.085 if v else 0.1)), "white",
                max_w=W * 0.9, stroke=int(min(W, H) * 0.008), stroke_fill=rgb(THEME["ink"]))
    if q.get("subtitle"):
        text_center(d, (W / 2, H * (0.42 if v else 0.5)), q["subtitle"], int(min(W, H) * 0.045), "white", max_w=W * 0.9)
    sample = q.get("cover") or q["levels"][0]["questions"][0]["q"]
    e = fit_tokens(sample, W * 0.8, int(min(W, H) * 0.2), rgb(THEME["ink"]))
    cw, ch = e.width + 120, e.height + 100
    box = [W / 2 - cw / 2, H * (0.6 if v else 0.62), W / 2 + cw / 2, H * (0.6 if v else 0.62) + ch]
    rounded(d, box, 40, THEME["card"], shadow_on=im); im.alpha_composite(e, (int(W / 2 - e.width / 2), int(box[1] + 50)))
    return im.convert("RGB")

def scr_level(W, H, name, n, total_q):
    im = background(W, H).convert("RGBA"); d = ImageDraw.Draw(im)
    s = min(W, H)
    text_center(d, (W / 2, H * 0.4), "LEVEL", int(s * 0.08), "white")
    text_center(d, (W / 2, H * 0.53), name.upper(), int(s * 0.16), rgb(THEME["accent"]), max_w=W * 0.9,
                stroke=int(s * 0.01), stroke_fill=rgb(THEME["ink"]))
    text_center(d, (W / 2, H * 0.66), f"{total_q} soal", int(s * 0.05), "white")
    return im.convert("RGB")

def scr_question(W, H, item, num, total, level, left, total_s, answer=False):
    im = background(W, H).convert("RGBA"); d = ImageDraw.Draw(im)
    s = min(W, H); v = H > W
    pill(d, W * (0.5 if v else 0.15), H * (0.08 if v else 0.1), f"SOAL {num}/{total}", int(s * 0.04), "white", rgb(THEME["ink"]))
    if not v: pill(d, W * 0.85, H * 0.1, level.upper(), int(s * 0.04), rgb(THEME["accent"]), rgb(THEME["ink"]))
    prompt = item.get("prompt", "Gabungan emoji ini jadi kata apa?")
    text_center(d, (W / 2, H * (0.17 if v else 0.21)), prompt, int(s * 0.05), "white", max_w=W * 0.9,
                stroke=int(s * 0.005), stroke_fill=rgb(THEME["ink"]))
    cw, chh = W * (0.88 if v else 0.7), H * (0.3 if v else 0.42)
    top = H * (0.25 if v else 0.3)
    box = [W / 2 - cw / 2, top, W / 2 + cw / 2, top + chh]
    rounded(d, box, 48, THEME["card"], shadow_on=im); d = ImageDraw.Draw(im)
    e = fit_tokens(item["q"], cw * 0.88, int(chh * 0.5), rgb(THEME["ink"]))
    im.alpha_composite(e, (int(W / 2 - e.width / 2), int(top + chh / 2 - e.height / 2)))
    if item.get("hint"):
        text_center(d, (W / 2, top + chh - s * 0.05), "Petunjuk: " + item["hint"], int(s * 0.035), rgb(THEME["muted"]), max_w=cw * 0.9)
    ybot = top + chh + (H * 0.14 if v else H * 0.15)
    if answer:
        aw = W * (0.88 if v else 0.6); ah = s * 0.13
        d.rounded_rectangle([W / 2 - aw / 2, ybot - ah / 2, W / 2 + aw / 2, ybot + ah / 2], int(ah / 2), fill=rgb(THEME["ok"]))
        text_center(d, (W / 2, ybot), item["a"].upper(), int(ah * 0.55), "white", max_w=aw * 0.9)
    else:
        timer(d, int(W / 2), int(ybot), int(s * 0.085), left, total_s)
    return im.convert("RGB")

def scr_outro(W, H, q):
    im = background(W, H).convert("RGBA"); d = ImageDraw.Draw(im); s = min(W, H)
    text_center(d, (W / 2, H * 0.36), q.get("outro_title", "BERAPA SKOR KAMU?"), int(s * 0.1), "white", max_w=W * 0.9,
                stroke=int(s * 0.008), stroke_fill=rgb(THEME["ink"]))
    text_center(d, (W / 2, H * 0.5), q.get("outro_sub", "Tulis skormu di kolom komentar"), int(s * 0.05), "white", max_w=W * 0.9)
    pill(d, W / 2, H * 0.66, q.get("outro_cta", "SUBSCRIBE untuk kuis berikutnya"), int(s * 0.045), rgb(THEME["accent"]), rgb(THEME["ink"]))
    return im.convert("RGB")

def thumbnail(q, out):
    W, H = 1280, 720
    im = background(W, H).convert("RGBA"); d = ImageDraw.Draw(im)
    th = q.get("thumb", {})
    item = q["levels"][0]["questions"][0]
    big = th.get("emoji") or (item["q"] + " = ❓")
    e = fit_tokens(big, W * 0.88, 230, rgb(THEME["ink"]))
    box = [W / 2 - e.width / 2 - 50, 110, W / 2 + e.width / 2 + 50, 110 + e.height + 80]
    rounded(d, box, 40, THEME["card"], shadow_on=im); im.alpha_composite(e, (int(W / 2 - e.width / 2), 150))
    d = ImageDraw.Draw(im)
    text_center(d, (W / 2, 560), th.get("text", "TANPA SALAH?"), 120, rgb(THEME["accent"]), max_w=W * 0.92,
                stroke=10, stroke_fill=rgb(THEME["ink"]))
    im.convert("RGB").save(out, quality=92)

# ---------- audio ----------
def load_audio(path):
    """Decode file audio apa pun ke numpy float32 mono 24 kHz lewat ffmpeg."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768

def asset(name):
    for ext in ("mp3", "wav", "m4a", "ogg"):
        p = os.path.join(ASSETS, f"{name}.{ext}")
        if os.path.exists(p): return load_audio(p)
    return None

# ---------- susun timeline ----------
def build(q, W, H, workdir, voice=True, only=None):
    """Kembalikan list adegan: (png, durasi, [(offset, audio_array, gain)])."""
    import tts
    lines = q.get("lines", {})
    def say(text):
        if not voice or not text: return None
        p = os.path.join(workdir, "tmp.wav"); tts.synth(text, p)
        return load_audio(p)
    tick, ding, whoosh = asset("tick"), asset("ding"), asset("whoosh")
    cd = int(q.get("countdown", 5))
    scenes = []; k = 0
    def add(img, dur, sounds):
        nonlocal k
        p = os.path.join(workdir, f"f{k:04d}.png"); img.save(p); k += 1
        scenes.append((p, dur, sounds))
    def narr_len(a, pad, minimum): return max(minimum, (len(a) / SR + pad) if a is not None else minimum)

    a = say(q.get("intro") if only is None else q.get("shorts_intro", "Coba tebak, kamu pasti bisa!"))
    add(scr_title(W, H, q), narr_len(a, 0.7, 3.5), [(0.3, a, 1.0)] if a is not None else [])

    items = []
    for lv in q["levels"]:
        for it in lv["questions"]: items.append((lv, it))
    if only: items = [x for x in items if x[1].get("shorts")][:only] or items[:only]
    total = len(items); n = 0; cur = None
    for lv, it in items:
        if only is None and lv is not cur:
            cur = lv
            a = say(lv.get("say", f"Level {lv['name']}! Siap ya?"))
            add(scr_level(W, H, lv["name"], len(lv["questions"]), total), narr_len(a, 0.6, 2.5),
                ([(0, whoosh, 0.6)] if whoosh is not None else []) + ([(0.3, a, 1.0)] if a is not None else []))
        n += 1
        a = say(it.get("say_q", lines.get("question", "Soal nomor {n}.").format(n=n)))
        first = narr_len(a, 0.3, 1.0)
        add(scr_question(W, H, it, n, total, lv["name"], cd, cd), first, [(0.1, a, 1.0)] if a is not None else [])
        for left in range(cd, 0, -1):
            add(scr_question(W, H, it, n, total, lv["name"], left, cd), 1.0, [(0, tick, 0.5)] if tick is not None else [])
        a = say(it.get("say_a", lines.get("answer", "Jawabannya, {a}!").format(a=it["a"])))
        add(scr_question(W, H, it, n, total, lv["name"], 0, cd, answer=True), narr_len(a, 0.8, 2.5),
            ([(0, ding, 0.7)] if ding is not None else []) + ([(0.25, a, 1.0)] if a is not None else []))
    a = say(q.get("outro") if only is None else q.get("shorts_outro", "Kamu dapat berapa? Tulis di komentar ya!"))
    add(scr_outro(W, H, q), narr_len(a, 1.0, 4.0), [(0.3, a, 1.0)] if a is not None else [])
    return scenes

def render(q, out, W, H, voice, only=None):
    work = out + ".work"; shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    scenes = build(q, W, H, work, voice, only)
    # durasi dibulatkan ke frame supaya gambar dan suara tidak bergeser
    scenes = [(p, round(dur * FPS) / FPS, s) for p, dur, s in scenes]
    total = sum(d for _, d, _ in scenes)
    mix = np.zeros(int(total * SR) + SR, np.float32)
    bgm = asset("bgm"); t = 0.0; voice_mask = np.zeros_like(mix)
    for p, dur, sounds in scenes:
        for off, arr, gain in sounds:
            if arr is None: continue
            i = int((t + off) * SR); j = min(len(mix), i + len(arr))
            mix[i:j] += arr[: j - i] * gain
            if gain == 1.0: voice_mask[i:j] = 1
        t += dur
    if bgm is not None and len(bgm):
        reps = int(np.ceil(len(mix) / len(bgm))); bg = np.tile(bgm, reps)[: len(mix)]
        duck = np.convolve(voice_mask, np.ones(4800) / 4800, "same")  # musik mengecil saat narasi
        mix += bg * (0.18 - 0.11 * duck)
    peak = np.max(np.abs(mix)) or 1
    if peak > 0.98: mix *= 0.98 / peak
    wav = os.path.join(work, "audio.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix[: int(total * SR)] * 32767).astype(np.int16).tobytes())
    lst = os.path.join(work, "list.txt")
    with open(lst, "w") as f:
        for p, dur, _ in scenes: f.write(f"file '{os.path.abspath(p)}'\nduration {dur:.4f}\n")
        f.write(f"file '{os.path.abspath(scenes[-1][0])}'\n")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav,
                    "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage",
                    "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out],
                   check=True)
    shutil.rmtree(work, ignore_errors=True)
    m, s = divmod(int(total), 60)
    print(f"  {out}  {W}x{H}  {m}:{s:02d}  {len(scenes)} layar")

def main():
    a = sys.argv[1:]
    if not a or not os.path.exists(a[0]): print(__doc__); sys.exit(1)
    src = a[0]; q = json.load(open(src, encoding="utf-8"))
    THEME.update(q.get("theme", {}))
    base = os.path.splitext(src)[0]
    voice = "--no-voice" not in a
    if "--preview" in a:
        it = q["levels"][0]["questions"][0]
        for name, img in [("title", scr_title(1920, 1080, q)), ("level", scr_level(1920, 1080, q["levels"][0]["name"], 10, 30)),
                          ("soal", scr_question(1920, 1080, it, 1, 30, q["levels"][0]["name"], 3, 5)),
                          ("jawab", scr_question(1920, 1080, it, 1, 30, q["levels"][0]["name"], 0, 5, True)),
                          ("outro", scr_outro(1920, 1080, q)), ("shorts", scr_question(1080, 1920, it, 1, 3, "", 3, 5))]:
            img.save(f"{base}-preview-{name}.png"); print(f"  {base}-preview-{name}.png")
        thumbnail(q, base + "-thumb.jpg"); print(f"  {base}-thumb.jpg"); return
    if "--shorts" in a:
        n = int(a[a.index("--shorts") + 1])
        render(q, base + "-shorts.mp4", 1080, 1920, voice, only=n); return
    thumbnail(q, base + "-thumb.jpg"); print(f"  {base}-thumb.jpg")
    render(q, base + ".mp4", 1920, 1080, voice)

if __name__ == "__main__":
    main()
