#!/usr/bin/env python3
"""gen_assets.py - bikin sendiri efek suara dan musik latar kuis (bebas hak cipta, 100% sintetis).

    python3 gen_assets.py            # tulis ke ~/.claude/youtube/assets: tick ding pop whoosh yay drum hit bgm

Semua dihitung dari gelombang sinus dan derau (numpy), lalu dikodekan ke mp3 oleh ffmpeg.
Tidak ada sampel, loop, atau lagu orang lain. Komposisi musik latar dibuat di sini dan boleh dipakai bebas.
"""
import os, subprocess, sys, wave
import numpy as np

SR = 24000
OUT = os.path.expanduser("~/.claude/youtube/assets")
rng = np.random.default_rng(7)

def t_(sec): return np.arange(int(SR * sec)) / SR
def env(n, a=0.004, d=0.2):
    t = np.arange(n) / SR; e = np.exp(-t / d); e[: int(a * SR)] *= np.linspace(0, 1, int(a * SR)); return e
def sine(f, sec, ph=0.0): return np.sin(2 * np.pi * f * t_(sec) + ph)
def note(m): return 440.0 * 2 ** ((m - 69) / 12)

def one_pole_lp(x, alpha):
    y = np.zeros_like(x); s = 0.0
    a = np.broadcast_to(alpha, x.shape)
    for i in range(len(x)): s += a[i] * (x[i] - s); y[i] = s
    return y

def tick():
    n = int(SR * 0.07); x = (sine(1500, 0.07) + 0.5 * sine(3000, 0.07)) * env(n, 0.001, 0.014); return x * 0.8

def ding():
    n = int(SR * 1.1)
    x = sum(a * sine(f, 1.1) * env(n, 0.003, d) for f, a, d in [(1318.5, 1.0, 0.45), (1975.5, 0.5, 0.3), (2637, 0.3, 0.2), (3951, 0.12, 0.12)])
    return x * 0.5

def pop():
    n = int(SR * 0.14); t = np.arange(n) / SR; f = 800 * np.exp(-t * 18) + 160
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.045) * 0.9

def whoosh():
    n = int(SR * 0.5); noise = rng.standard_normal(n)
    sweep = 0.02 + 0.5 * np.sin(np.pi * np.arange(n) / n) ** 2
    x = one_pole_lp(noise, sweep); x -= one_pole_lp(x, 0.01)
    x *= np.sin(np.pi * np.arange(n) / n) ** 1.5; return x / (np.max(np.abs(x)) + 1e-9) * 0.55

def yay():
    n = int(SR * 1.5); x = np.zeros(n)
    for k, m in enumerate([72, 76, 79, 84, 88]):
        o = int(k * 0.07 * SR); seg = sine(note(m), 1.2) * env(int(SR * 1.2), 0.004, 0.35)
        x[o:o + len(seg)] += seg[: n - o] * 0.35
    sh = rng.standard_normal(n); sh = sh - one_pole_lp(sh, 0.35)
    x += sh * env(n, 0.01, 0.25) * 0.12
    return x / (np.max(np.abs(x)) + 1e-9) * 0.7

def drum(sec=3.0):
    n = int(SR * sec); x = np.zeros(n); tt = 0.0; step = 0.16
    while tt < sec - 0.2:
        i = int(tt * SR); L = int(SR * 0.09); b = rng.standard_normal(L) * env(L, 0.001, 0.02)
        b = b - one_pole_lp(b, 0.15); g = 0.15 + 0.85 * (tt / sec) ** 1.4
        x[i:i + L] += b[: n - i] * g; tt += step * (1 - 0.72 * tt / sec)
    return x / (np.max(np.abs(x)) + 1e-9) * 0.75

def hit():
    n = int(SR * 0.6); t = np.arange(n) / SR; f = 160 * np.exp(-t * 14) + 45
    k = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.18)
    s = rng.standard_normal(n); s = s - one_pole_lp(s, 0.05); s *= env(n, 0.001, 0.12)
    return np.clip(k * 1.0 + s * 0.35, -1, 1) * 0.9

def bgm(bpm=124, bars=8):
    beat = 60 / bpm; sec = bars * 4 * beat; n = int(SR * sec); x = np.zeros(n)
    prog = [(48, [60, 64, 67]), (55, [59, 62, 67]), (57, [60, 64, 69]), (53, [60, 65, 69])]
    def add(sig, t0):
        i = int(t0 * SR)
        if i < n: j = min(n, i + len(sig)); x[i:j] += sig[: j - i]
    for bar in range(bars):
        root, chord = prog[bar % 4]; t0 = bar * 4 * beat
        for b in range(4):  # kick tiap ketukan
            tk = t0 + b * beat; L = int(SR * 0.22); tt = np.arange(L) / SR; f = 120 * np.exp(-tt * 20) + 48
            add(np.sin(2 * np.pi * np.cumsum(f) / SR) * env(L, 0.001, 0.07) * 0.55, tk)
        for e in range(8):  # bass dan hi-hat tiap 8
            te = t0 + e * beat / 2
            m = root + (12 if e % 2 else 0)
            Lb = int(SR * 0.28); add(np.sin(2 * np.pi * note(m) * t_(0.28)) * env(Lb, 0.004, 0.09) * 0.32, te)
            h = rng.standard_normal(int(SR * 0.05)); h = h - one_pole_lp(h, 0.3); add(h * env(len(h), 0.001, 0.012) * (0.10 if e % 2 else 0.05), te)
        for e in (1, 3, 5, 7):  # stab akor di off-beat
            te = t0 + e * beat / 2; Lc = int(SR * 0.18)
            ch = sum(np.sign(np.sin(2 * np.pi * note(m) * t_(0.18))) * 0.5 + np.sin(2 * np.pi * note(m) * t_(0.18)) for m in chord)
            add(ch * env(Lc, 0.003, 0.07) * 0.06, te)
        for s16 in range(16):  # arpeggio 16
            ts = t0 + s16 * beat / 4; m = chord[[0, 1, 2, 1][s16 % 4]] + 12
            La = int(SR * 0.16); add(np.sin(2 * np.pi * note(m) * t_(0.16)) * env(La, 0.002, 0.05) * 0.10, ts)
    x /= np.max(np.abs(x)) + 1e-9
    return x * 0.8

def save(name, x, mp3=True):
    os.makedirs(OUT, exist_ok=True); wav = os.path.join(OUT, name + ".wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    if mp3:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "128k", os.path.join(OUT, name + ".mp3")], check=True)
        os.remove(wav)
    print(f"  {name}  {len(x) / SR:.2f} dtk")

if __name__ == "__main__":
    for name, fn in [("tick", tick), ("ding", ding), ("pop", pop), ("whoosh", whoosh), ("yay", yay), ("drum", drum), ("hit", hit), ("bgm", bgm)]:
        save(name, fn())
