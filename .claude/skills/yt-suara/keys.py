"""keys.py - daftar API key dengan cadangan otomatis (failover) untuk Gemini, Pixabay, dan Pexels.

Sumber key, urut prioritas:
  1. variabel lingkungan GEMINI_API_KEYS / PIXABAY_API_KEYS / PEXELS_API_KEYS (dipisah koma)
  2. variabel GEMINI_API_KEY / PIXABAY_API_KEY / PEXELS_API_KEY (satu key)
  3. file ~/.claude/youtube/keys.json  {"gemini": ["key1", "key2"], "pixabay": ["key1"]}
     (khusus di komputer sendiri. JANGAN di-commit ke GitHub)
  4. tidak ada key: Gemini/Pexels kirim placeholder dan proxy cloud menyisipkan key dari Network secret.
     Pixabay memakai key di URL (?key=), jadi Network secret tidak bisa dipakai. Wajib env PIXABAY_API_KEY.
Key yang kena batas harian ditandai habis sampai besok, lalu key berikutnya dipakai.
"""
import json, os, time

STATE = os.path.expanduser("~/.claude/youtube/cache/keys_state.json")
FILE = os.path.expanduser("~/.claude/youtube/keys.json")

def keys(service):
    env = os.environ.get(f"{service.upper()}_API_KEYS") or os.environ.get(f"{service.upper()}_API_KEY") or ""
    ks = [k.strip().strip("\"'") for k in env.replace("\n", ",").split(",") if k.strip().strip("\"'")]
    if not ks and os.path.exists(FILE):
        try: ks = [k for k in json.load(open(FILE)).get(service, []) if k]
        except Exception: ks = []
    return ks or (["via-proxy"] if service in ("gemini", "pexels") else [])

def _state():
    try: return json.load(open(STATE))
    except Exception: return {}

def usable(service):
    st, now = _state(), time.time()
    ks = keys(service)
    ok = [k for k in ks if st.get(f"{service}:{k[-6:]}", 0) < now]
    return ok or ks[-1:]

def mark_exhausted(service, key, seconds=6 * 3600):
    st = _state(); st[f"{service}:{key[-6:]}"] = time.time() + seconds
    os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump(st, open(STATE, "w"))
