#!/usr/bin/env python3
"""carousel.py - ubah naskah.json berita jadi feed carousel Instagram (1080x1350) + caption.

    python3 carousel.py naskah.json           # -> <id>-carousel/01.png ... + caption.txt

Gaya sama dengan Shorts (motion graphic referensi user) tapi diam:
  slide 1  cover: label TERKINI, judul besar dua warna, visual adegan pertama
  slide 2+ satu adegan per slide: kalimat kecil, judul besar, visual/stat/poin, ringkasan narasi
  akhir    sumber berita + kredit visual + ajakan follow / simpan
Caption diambil dari naskah["ig_caption"] bila ada, kalau tidak disusun dari narasi.
"""
import json, os, sys, textwrap
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_berita as B  # noqa: E402
R = B.R
W, H = 1080, 1350

def slide(n, sc, idx, total, first=False):
    bd = R.Backdrop(W, H).frame(idx * 1.7); els = []
    els.append(R.El(B.header(n), W / 2, 70, -10, t_out=10 ** 9))
    lab = n.get("label", "TERKINI") if first else f"{idx}/{total}"
    els.append(R.El(R.pill_img(lab, 26, R.rgb(R.THEME["warn"] if first else R.THEME["pill"]), (255, 255, 255, 255),
                               dot=(255, 255, 255, 255) if first else None), W / 2, 150, -10))
    y = 240
    if sc.get("small"):
        a, _ = R.words_line(sc["small"], "medium", 44, R.THEME["soft"], y, W, -10, stagger=0); els += a; y += 90
    if sc.get("big"):
        b, _ = R.words_line(sc["big"], "black", 92 if len(sc["big"]) < 22 else 76, R.THEME["ink"], y, W, -10, stagger=0, twotone=True, max_w=W * 0.92); els += b
    B.W, B.H = W, H
    ve, _ = B.visual_els(sc.get("visual", {}), -10, 740); els += ve
    for e in els:
        if isinstance(e, B.VideoCard):
            e._next = (lambda e=e: e.last or _first_frame(e))
    for e in els: e.draw(bd, 5.0, 999)
    if sc.get("say"):
        txt = sc["say"] if len(sc["say"]) < 170 else sc["say"][:167].rsplit(" ", 1)[0] + "..."
        blk = B.text_block(txt, "medium", 36, R.THEME["ink"], W * 0.84, align="center")
        box = R.card_img(int(W * 0.9), blk.height + 60, r=30)
        bd.alpha_composite(box, (int(W / 2 - box.width / 2), H - 80 - box.height + 60))
        bd.alpha_composite(blk, (int(W / 2 - blk.width / 2), H - 80 - blk.height - 10))
    B.W, B.H = 1080, 1920
    return bd.convert("RGB")

def _first_frame(e):
    import subprocess
    vf = f"scale={e.w}:{e.h}:force_original_aspect_ratio=increase,crop={e.w}:{e.h}"
    b = subprocess.run(["ffmpeg", "-v", "quiet", "-ss", "1", "-i", e.path, "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True).stdout
    return Image.frombytes("RGB", (e.w, e.h), b) if len(b) == e.w * e.h * 3 else None

def closing(n):
    bd = R.Backdrop(W, H).frame(9.0); d = ImageDraw.Draw(bd)
    R.El(B.header(n), W / 2, 70, -10, t_out=10 ** 9).draw(bd, 5, 999)
    a, _ = R.words_line("Sumber [Berita]", "black", 84, R.THEME["ink"], 230, W, -10, stagger=0, twotone=True)
    for e in a: e.draw(bd, 5, 999)
    y = 340
    for s in n.get("sources", [])[:4]:
        blk = B.text_block(f"{s['media']}: {s.get('title', '')}", "bold", 34, R.THEME["ink"], W * 0.78)
        card = R.card_img(int(W * 0.88), blk.height + 50, r=28); bd.alpha_composite(card, (int(W * 0.06) - 60, y - 60))
        bd.alpha_composite(blk, (int(W * 0.11), y - 5)); y += blk.height + 80
    creds = sorted({sc.get("visual", {}).get("credit") for sc in n["scenes"] if sc.get("visual", {}).get("credit")})
    if creds:
        blk = B.text_block("Visual: " + "; ".join(creds), "medium", 26, R.THEME["soft"], W * 0.84)
        bd.alpha_composite(blk, (int(W * 0.08), y)); y += blk.height + 30
    cta = R.pill_img(n.get("ig_cta", "Follow & simpan biar nggak ketinggalan berita"), 32, R.rgb(R.THEME["pill"]), (255, 255, 255, 255), emoji="🔖")
    bd.alpha_composite(cta, (int(W / 2 - cta.width / 2), H - 230))
    return bd.convert("RGB")

def caption(n):
    if n.get("ig_caption"): body = n["ig_caption"]
    else:
        says = [sc.get("say", "") for sc in n["scenes"][:-1]]
        body = n.get("description", "") + "\n\n" + "\n".join("• " + s for s in says[1:4] if s)
    src = "\n".join(f"Sumber: {s['media']}" for s in n.get("sources", []))
    creds = "; ".join(sorted({sc.get("visual", {}).get("credit") for sc in n["scenes"] if sc.get("visual", {}).get("credit")}))
    tags = " ".join(n.get("hashtags", ["#beritaterkini", "#beritaviral", "#infoterkini"]))
    return f"{body.strip()}\n\n{src}" + (f"\nVisual: {creds}" if creds else "") + f"\n\n{tags}\n"

def main():
    if len(sys.argv) < 2: print(__doc__); sys.exit(1)
    src = sys.argv[1]; n = json.load(open(src, encoding="utf-8")); R.THEME.update(n.get("theme", {}))
    os.chdir(os.path.dirname(os.path.abspath(src)))
    out = os.path.splitext(os.path.basename(src))[0] + "-carousel"; os.makedirs(out, exist_ok=True)
    scenes = [sc for sc in n["scenes"][:-1]] or n["scenes"]
    k = 0
    for i, sc in enumerate(scenes):
        k += 1; slide(n, sc, i + 1, len(scenes), first=(i == 0)).save(os.path.join(out, f"{k:02d}.png")); print(f"  {out}/{k:02d}.png")
    k += 1; closing(n).save(os.path.join(out, f"{k:02d}.png")); print(f"  {out}/{k:02d}.png")
    open(os.path.join(out, "caption.txt"), "w", encoding="utf-8").write(caption(n)); print(f"  {out}/caption.txt")

if __name__ == "__main__":
    main()
