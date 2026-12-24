"""1. Regrava 040c_01bc_0 (Finnigan sem repeticao) e checa se ha algum outro WAV suspeito em Trinsic.
2. Reempacota todos os .ogg de Trinsic em pacote_blackgate com velocidade 1.25x (atempo do ffmpeg,
   mantendo o tom/pitch original intacto e preservando os WAVs 1.0x em gemini/parts_wav).
"""
import base64, concurrent.futures, io, json, os, re, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
PARTS_WAV_DIR = os.path.join(VOZ_PT, "gemini", "parts_wav")
ENV_PATH = os.path.join(VOZ_PT, ".env")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SPEED = float(sys.argv[1]) if len(sys.argv) > 1 else 1.25

sys.path.insert(0, os.path.join(VOZ_PT, "scripts"))
import gemini_batch_trinsic as g

def regen_040c_01bc_0():
    api_key = g.get_api_key()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{g.MODEL}:generateContent"
    prompt = (
        "[composed, authoritative Brazilian mayor in his fifties, crisp, serious, brisk natural pace, Brazilian Portuguese] "
        "Ocorreu um assassinato horrível. Se és mesmo o Avatar, talvez possas nos ajudar a solucioná-lo. "
        "Eu me sentiria melhor se assumisses este caso. Serás bem recompensado se descobrires o nome do assassino. Aceitas?"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Orus"}}},
        },
    }
    r = requests.post(url, headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=body, timeout=60)
    r.raise_for_status()
    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    raw = base64.b64decode(part["data"])
    w, sr = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "") else (
        np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000
    )
    w = g.gentle_trim(w, sr)
    sf.write(os.path.join(PARTS_WAV_DIR, "0dce90bed0442315.wav"), w, sr, subtype="PCM_16")
    print(f"Regravado Finnigan 040c_01bc_0 (0dce90bed0442315.wav): {len(w)/sr:.2f}s", flush=True)

def check_outliers():
    clips, parts = g.load_trinsic_data()
    outliers = []
    for pid, (vid, text, _) in parts.items():
        p = os.path.join(PARTS_WAV_DIR, f"{pid}.wav")
        if not os.path.exists(p):
            continue
        info = sf.info(p)
        dur = info.duration
        expected = max(2.5, len(text) * 0.095 + 2.5)
        if len(text) >= 40 and dur > expected * 1.65:
            outliers.append((dur, expected, vid, pid, text[:70]))
    outliers.sort(reverse=True)
    print(f"Possiveis repeticoes em Trinsic (dur > 1.65x esperado): {len(outliers)}")
    for dur, exp, vid, pid, txt in outliers[:10]:
        print(f"  face={vid} {pid}: {dur:.1f}s (esp {exp:.1f}s) | {txt}")

def encode_ogg_speed(args):
    dst, w, sr, speed = args
    # Passa PCM float32 para ffmpeg aplicar atempo=speed e codificar Ogg Vorbis (q=5)
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
        "-filter:a", f"atempo={speed:.3f}",
        "-c:a", "libvorbis", "-q:a", "5", dst,
    ]
    proc = subprocess.run(cmd, input=np.ascontiguousarray(w, dtype=np.float32).tobytes(), capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg erro em {dst}: {proc.stderr.decode(errors='ignore')}")

def repack_all(speed):
    clips, parts = g.load_trinsic_data()
    # Inclui tambem os guardas (face 259) e 040c_0153_0!
    job = json.load(open(os.path.join(g.WORK, "job.json"), encoding="utf-8"))
    guard_clips = [c for c in job["clips"] if not c["file"].startswith("bark_") and c["face"] == 259]
    all_clips = clips + guard_clips

    tasks = []
    built = {"_kinds": ["speech"], "_engine": f"{g.MODEL}:batch", "_speed": speed}
    for c in all_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if not sp:
            continue
        srcs = [os.path.join(PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        if not all(os.path.exists(s) for s in srcs):
            continue
        pieces, sr = [], None
        for p, s in zip(sp, srcs):
            w, sr = sf.read(s, dtype="float32")
            is_w = parts[p["id"]][2] if p["id"] in parts else False
            w = g.level(w, target_rms=0.048 if is_w else 0.078)
            if not len(w):
                continue
            if pieces:
                pieces.append(np.zeros(int(0.24 * sr), dtype=np.float32))
            pieces.append(w)
        if not pieces:
            continue
        dst = os.path.join(PACK_DIR, f"{c['file']}.ogg")
        tasks.append((dst, np.concatenate(pieces), sr, speed))
        built[c["file"]] = [os.path.basename(s) for s in srcs]

    # Tambem acelera 040c_0153_0.ogg se existir (gerado fora do parts_wav)
    finn0 = os.path.join(PACK_DIR, "040c_0153_0.ogg")
    finn0_bak = os.path.join(PARTS_WAV_DIR, "040c_0153_0_orig.wav")
    if not os.path.exists(finn0_bak) and os.path.exists(finn0):
        w0, sr0 = sf.read(finn0, dtype="float32")
        sf.write(finn0_bak, w0, sr0, subtype="PCM_16")
    if os.path.exists(finn0_bak):
        w0, sr0 = sf.read(finn0_bak, dtype="float32")
        tasks.append((finn0, w0, sr0, speed))
        built["040c_0153_0"] = ["040c_0153_0_orig.wav"]

    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(encode_ogg_speed, tasks))
    json.dump(built, open(os.path.join(PACK_DIR, "built.json"), "w", encoding="utf-8"), indent=1)
    print(f"Reempacotados {len(tasks)} clipes .ogg a {speed}x em {time.time()-t0:.1f}s!", flush=True)

if __name__ == "__main__":
    if "--skip-regen" not in sys.argv:
        regen_040c_01bc_0()
    check_outliers()
    repack_all(SPEED)
