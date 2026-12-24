"""Completa Trinsic com:
- 040c_0153_0 (fala inicial do Finnigan: "Iolo! Quem é este estranho?" que veio com face=None no extrator)
- Todas as falas de conversa dos guardas dos portoes Norte e Sul de Trinsic (face 259, funcs 0x326 e 0x625)
"""
import base64, io, json, os, re, time
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
PARTS_WAV_DIR = os.path.join(VOZ_PT, "gemini", "parts_wav")
ENV_PATH = os.path.join(VOZ_PT, ".env")
MODEL = "gemini-3.8-flash-tts"

def get_api_key():
    env = open(ENV_PATH, encoding="utf-8-sig").read()
    return re.search(r"^GEMINI_API_KEY=(.*)$", env, re.M).group(1).strip()

def gentle_trim(w, sr, thresh=0.002, pad_in=0.14, pad_out=0.14):
    if w.ndim > 1:
        w = w.mean(axis=1)
    w = w.astype(np.float32)
    loud = np.flatnonzero(np.abs(w) > thresh)
    if not len(loud):
        return w[:0]
    i0 = max(0, loud[0] - int(pad_in * sr))
    i1 = min(len(w), loud[-1] + int(pad_out * sr))
    seg = w[i0:i1].copy()
    fade = min(int(0.015 * sr), len(seg) // 4)
    if fade > 0:
        seg[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return seg

def level(w, target_rms=0.078, peak_cap=0.89):
    rms = np.sqrt(np.mean(w ** 2)) if len(w) else 0
    if rms > 0:
        w = w * (target_rms / rms)
    peak = np.max(np.abs(w)) if len(w) else 0
    if peak > peak_cap:
        w = w * (peak_cap / peak)
    return w

def write_ogg_chunked(dst, w, sr):
    w = np.ascontiguousarray(w, dtype=np.float32)
    with sf.SoundFile(dst, "w", samplerate=sr, channels=1, format="OGG", subtype="VORBIS") as f:
        for pos in range(0, len(w), 16384):
            f.write(w[pos:pos + 16384])

def synth(api_key, voice, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    for attempt in range(4):
        r = requests.post(url, headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=body, timeout=60)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(3 * (attempt + 1))
            continue
        r.raise_for_status()
        part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw = base64.b64decode(part["data"])
        if "wav" in part.get("mimeType", ""):
            return sf.read(io.BytesIO(raw), dtype="float32")
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000
    raise RuntimeError(f"Erro TTS: {r.status_code} {r.text[:200]}")

def main():
    api_key = get_api_key()
    job = json.load(open(os.path.join(WORK, "job.json"), encoding="utf-8"))
    built_path = os.path.join(PACK_DIR, "built.json")
    built = json.load(open(built_path, encoding="utf-8")) if os.path.exists(built_path) else {"_kinds": ["speech"]}

    # 1. Finnigan 040c_0153_0
    finn_dir = "[composed, authoritative Brazilian mayor in his fifties, crisp, serious and slightly surprised, Brazilian Portuguese]"
    w, sr = synth(api_key, "Orus", f"{finn_dir} Iolo! Quem é este estranho?")
    w = level(gentle_trim(w, sr))
    write_ogg_chunked(os.path.join(PACK_DIR, "040c_0153_0.ogg"), w, sr)
    built["040c_0153_0"] = ["gemini:040c_0153_0.wav"]
    print(f"[Finnigan] 040c_0153_0.ogg ({len(w)/sr:.2f}s)", flush=True)

    # 2. Guardas dos portoes de Trinsic (face 259)
    guard_dir = "[stern, zealous Brazilian gate guard in his thirties, loud, firm, suspicious and authoritative, Brazilian Portuguese]"
    guard_clips = [c for c in job["clips"] if not c["file"].startswith("bark_") and c["face"] == 259]
    print(f"Guardas de Trinsic (face 259): {len(guard_clips)} clipes", flush=True)

    cache = {}
    for idx, c in enumerate(guard_clips, 1):
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if not sp:
            continue
        pieces = []
        sr_out = 24000
        for p in sp:
            pid = p["id"]
            if pid not in cache:
                txt = re.sub(r"\bBritannia\b", "Britânia", p["text"])
                w, sr_out = synth(api_key, "Algenib", f"{guard_dir} {txt}")
                w = gentle_trim(w, sr_out)
                sf.write(os.path.join(PARTS_WAV_DIR, f"{pid}.wav"), w, sr_out, subtype="PCM_16")
                cache[pid] = (w, sr_out)
            w_p, sr_out = cache[pid]
            if pieces:
                pieces.append(np.zeros(int(0.30 * sr_out), dtype=np.float32))
            pieces.append(level(w_p))
        write_ogg_chunked(os.path.join(PACK_DIR, f"{c['file']}.ogg"), np.concatenate(pieces), sr_out)
        built[c["file"]] = [f"{p['id']}.wav" for p in sp]
        print(f"  [{idx}/{len(guard_clips)}] {c['file']}.ogg -> {sp[0]['text'][:65]}", flush=True)

    json.dump(built, open(built_path, "w", encoding="utf-8"), indent=1)
    print("CONCLUIDO!")

if __name__ == "__main__":
    main()
