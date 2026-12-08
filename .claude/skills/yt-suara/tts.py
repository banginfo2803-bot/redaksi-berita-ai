#!/usr/bin/env python3
"""tts.py - pengisi suara lewat Gemini TTS (Google AI Studio).

    python3 tts.py "Halo teman-teman!" -o halo.wav
    python3 tts.py --audition -o audisi/          # contoh suara beberapa voice wanita
    python3 tts.py --file baris.txt -o out/       # satu baris = satu file wav

API key: set GEMINI_API_KEY (buat gratis di aistudio.google.com/apikey).
Profil suara dibaca dari ~/.claude/youtube/suara.json bila ada:
    {"voice": "Leda", "model": "gemini-2.5-flash-preview-tts", "style": "..."}
Keluaran: WAV PCM 16-bit mono 24 kHz. Hasil disimpan di cache, jadi baris yang sama
tidak meminta ulang ke API (hemat kuota).
"""
import re, base64, hashlib, json, os, ssl, sys, time, urllib.error, urllib.request, wave

PROFILE = os.path.expanduser("~/.claude/youtube/suara.json")
CACHE = os.path.expanduser("~/.claude/youtube/cache/tts")
DEFAULT = {
    "model": "gemini-2.5-flash-preview-tts",
    "voice": "Leda",
    "style": ("Read aloud in Indonesian as a warm, cheerful and friendly female quiz host "
              "for families and kids. Clear articulation, smiling tone, moderate pace, "
              "light excitement, never shouting:"),
}
# voice prebuilt Gemini yang terdengar wanita, dengan karakter menurut dokumentasi Google
FEMALE = {"Leda": "youthful", "Laomedeia": "upbeat", "Aoede": "breezy", "Zephyr": "bright",
          "Autonoe": "bright", "Callirrhoe": "easy-going", "Despina": "smooth",
          "Erinome": "clear", "Achernar": "soft", "Sulafat": "warm", "Vindemiatrix": "gentle",
          "Kore": "firm", "Pulcherrima": "forward", "Gacrux": "mature"}

def profile():
    p = dict(DEFAULT)
    if os.path.exists(PROFILE): p.update(json.load(open(PROFILE)))
    return p

def _post(model, body, key):
    """key 'via-proxy' berarti key disisipkan Network secret oleh proxy session cloud."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    with urllib.request.urlopen(req, timeout=180, context=ctx) as r:
        return json.load(r)

def synth(text, out, voice=None, style=None, model=None, retries=6, nocache=False):
    """Tulis text sebagai WAV ke out. Mengembalikan durasi (detik)."""
    p = profile(); voice = voice or p["voice"]; style = style if style is not None else p["style"]
    model = model or p["model"]
    h = hashlib.sha1(f"{model}|{voice}|{style}|{text}".encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True); cached = os.path.join(CACHE, h + ".wav")
    if nocache or not os.path.exists(cached):
        import keys as K
        body = {"contents": [{"parts": [{"text": f"{style} {text}".strip()}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
        data = None; tried = 0
        for key in K.usable("gemini"):
            for i in range(retries):
                try:
                    data = _post(model, body, key); break
                except urllib.error.HTTPError as e:
                    msg = e.read().decode(errors="replace")[:600]
                    low = msg.lower(); minute = e.code == 429 and ("per minute" in low or "perminute" in low)
                    daily = e.code == 429 and not minute and ("per day" in low or "perday" in low or "free_tier" in low)
                    if daily:
                        K.mark_exhausted("gemini", key); sys.stderr.write("  [tts] kuota harian key ini habis, coba key berikutnya\n"); break
                    if e.code in (429, 500, 503) and i < retries - 1:
                        m = re.search(r"retry in ([0-9.]+)s", low)
                        wait = (int(float(m.group(1))) + 3) if m else 20 * (i + 1)
                        sys.stderr.write(f"  [tts] {e.code}, tunggu {wait} dtk lalu coba lagi\n"); time.sleep(wait); continue
                    if e.code == 400 and ("api key not valid" in low or "api_key_invalid" in low):
                        K.mark_exhausted("gemini", key, 7 * 86400); sys.stderr.write("  [tts] key tidak valid, dilewati, coba key berikutnya\n"); break
                    if e.code in (401, 403):
                        K.mark_exhausted("gemini", key, 24 * 3600); sys.stderr.write(f"  [tts] key ditolak ({e.code}), coba key berikutnya\n"); break
                    raise SystemExit(f"[tts] gagal {e.code}: {msg}")
            if data is not None: break
        if data is None:
            raise SystemExit("[tts] semua API key Gemini habis kuota atau ditolak. Tambah key, aktifkan billing, atau render dengan --no-voice.")
        try:
            b64 = data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]
        except (KeyError, IndexError):
            raise SystemExit(f"[tts] respons tanpa audio: {json.dumps(data)[:600]}")
        pcm = base64.b64decode(b64)
        with wave.open(cached, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    if out and os.path.abspath(out) != cached:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(cached, "rb") as a, open(out, "wb") as b: b.write(a.read())
    with wave.open(cached) as w: return w.getnframes() / w.getframerate()

def main():
    a = sys.argv[1:]
    def opt(name, default=None):
        if name in a:
            i = a.index(name); v = a[i + 1]; del a[i:i + 2]; return v
        return default
    out = opt("-o", "suara.wav"); voice = opt("--voice"); f = opt("--file")
    if "--audition" in a:
        line = ("Halo teman-teman! Siap uji kepintaran hari ini? Soal nomor satu. "
                "Gabungan emoji apa ini? Tiga, dua, satu. Jawabannya, ikan bakar!")
        os.makedirs(out, exist_ok=True)
        for v in ["Leda", "Laomedeia", "Aoede", "Zephyr", "Sulafat", "Despina", "Callirrhoe", "Autonoe"]:
            d = synth(line, os.path.join(out, f"{v}.wav"), voice=v)
            print(f"  {v:12} {FEMALE[v]:10} {d:4.1f} dtk  {os.path.join(out, v + '.wav')}")
        return
    if f:
        os.makedirs(out, exist_ok=True)
        for i, line in enumerate(l.strip() for l in open(f, encoding="utf-8")):
            if line:
                d = synth(line, os.path.join(out, f"{i+1:03d}.wav"), voice=voice)
                print(f"  {i+1:03d} {d:4.1f} dtk  {line[:60]}")
        return
    if not a: print(__doc__); sys.exit(1)
    d = synth(" ".join(a), out, voice=voice); print(f"  {out}  {d:.1f} dtk")

if __name__ == "__main__":
    main()
