import base64
import io
import json
import os
import struct
import subprocess
import sys
import time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import dublar_guardiao as dg
import dublar_endgame_guardiao as eg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT = r"C:\Games\Ultima\voz_pt\guardian\endgame"

PROMPT = (
    "[português do Brasil, gargalhada diabólica extremamente grave, gutural, sombria e maléfica de demônio, "
    "crescendo em três níveis de intensidade: começa baixa e sinistra, sobe ficando mais forte e cruel, "
    "e explode no final em uma gargalhada abissal gigantesca e aterrorizante, sem dizer nenhuma palavra] "
    "Muá... há, há... HÁ, HÁ, HÁ... MUÁ, HÁ, HÁ, HÁ, HÁ, HÁ, HÁ!"
)


def apply_3stage_evil_fx(in_wav, out_wav, target_sr=22222):
    # Same dark guttural abyssal timbre as evil_laugh_2 (0.80 main + 0.64 sub + 0.92 rasp),
    # plus a smooth 3-level crescendo gain curve (0.72 -> 1.05 -> 1.48) so it genuinely escalates in 3 levels!
    tmp_fx = out_wav.replace(".wav", "_pre.wav")
    fc = (
        "[0:a]asplit=3[a1][a2][a3];"
        "[a1]asetrate=24000*0.80,aresample=24000,atempo=1.10,highpass=f=55,equalizer=f=110:t=q:w=1.0:g=5.0[main];"
        "[a2]asetrate=24000*0.64,aresample=24000,atempo=1.38,lowpass=f=360,volume=0.45[sub];"
        "[a3]asetrate=24000*0.92,aresample=24000,atempo=0.96,bandpass=f=1600:width_type=h:w=900,volume=0.20[rasp];"
        "[main][sub][rasp]amix=inputs=3:duration=first:normalize=0,"
        "acompressor=threshold=-16dB:ratio=3.0:attack=6:release=90[out]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-i", in_wav, "-filter_complex", fc, "-map", "[out]", "-ar", str(target_sr), "-ac", "1", tmp_fx],
        check=True,
    )
    w, sr = sf.read(tmp_fx, dtype="float32")
    if w.ndim > 1:
        w = w.mean(axis=1)
    # Apply 3-tier dynamic crescendo envelope across the laugh duration
    n = len(w)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    # Level 1 (0..30%): 0.72, Level 2 (30..62%): 1.08, Level 3 (62..100%): 1.50
    env = np.interp(t, [0.0, 0.25, 0.35, 0.58, 0.68, 0.92, 1.0], [0.70, 0.78, 1.05, 1.15, 1.48, 1.52, 1.25]).astype(np.float32)
    w_env = np.clip(w * env, -0.98, 0.98)
    tmp_env = out_wav.replace(".wav", "_env.wav")
    sf.write(tmp_env, w_env, sr)
    # Final cavernous abyss echo + limiter
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error", "-i", tmp_env,
            "-af", "aecho=0.84:0.86:85|180|300:0.40|0.25|0.15,apad=pad_dur=1.0,alimiter=limit=0.95",
            "-ar", str(target_sr), "-ac", "1", out_wav,
        ],
        check=True,
    )
    for p in (tmp_fx, tmp_env):
        if os.path.exists(p):
            os.remove(p)


def main():
    api_key = fix.get_api_key()
    req = {
        "key": "evil_laugh_3stage",
        "request": {
            "contents": [{"parts": [{"text": PROMPT}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": dg.VOICE}}},
            },
        },
    }
    jsonl_path = os.path.join(OUT, "evil_laugh_3stage.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(req, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-evil-laugh-3stage", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    batch_name = r.json()["name"]
    print("Batch enviado:", batch_name, flush=True)
    out_file = None
    while True:
        time.sleep(15)
        sr_resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{batch_name}",
            headers={"x-goog-api-key": api_key},
            timeout=60,
        )
        sr_resp.raise_for_status()
        body = sr_resp.json()
        meta = body.get("metadata", body)
        st = meta.get("state")
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    dl = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
        headers={"x-goog-api-key": api_key},
        timeout=120,
    )
    dl.raise_for_status()
    item = json.loads(dl.text.strip().splitlines()[0])
    part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
    raw_b = base64.b64decode(part["data"])
    mime = part.get("mimeType", "").lower()
    if "wav" in mime:
        audio, sr = sf.read(io.BytesIO(raw_b), dtype="float32")
    else:
        audio = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
        sr = 24000
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    raw_p = os.path.join(OUT, "evil_laugh_3stage_raw.wav")
    fx_p = os.path.join(OUT, "evil_laugh_3stage_fx.wav")
    sf.write(raw_p, audio, sr)
    apply_3stage_evil_fx(raw_p, fx_p, target_sr=22222)
    print(f"Risada 3 niveis: raw={len(audio)/sr:.2f}s -> fx={sf.info(fx_p).duration:.2f}s", flush=True)

    # Stitch onto voc3 clean speech (19.37s) and pack into patch\endgame.dat
    w3, sr3 = sf.read(os.path.join(OUT, "voc3_pt_fx.wav"), dtype="float32")
    speech3 = w3[:int(19.37 * sr3)].copy()
    fade3 = int(0.08 * sr3)
    speech3[-fade3:] *= np.linspace(1.0, 0.0, fade3, dtype=np.float32)

    wl, _ = sf.read(fx_p, dtype="float32")
    if len(wl) > int(9.5 * sr3):
        wl = wl[:int(9.5 * sr3)]
    fi, fo = int(0.04 * sr3), int(0.45 * sr3)
    wl[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    wl[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    gap = np.zeros(int(0.25 * sr3), dtype=np.float32)
    w3_new = np.concatenate([speech3, gap, wl])
    voc3_final = os.path.join(OUT, "voc3_pt_fx_3niveis.wav")
    sf.write(voc3_final, w3_new, sr3)
    print(f"voc3 final: fala={len(speech3)/sr3:.2f}s + risada={len(wl)/sr3:.2f}s -> total={len(w3_new)/sr3:.2f}s", flush=True)

    voc_bytes = {
        "voc1": eg.encode_voc_22k(os.path.join(OUT, "voc1_pt_fx.wav")),
        "voc2": eg.encode_voc_22k(os.path.join(OUT, "voc2_pt_fx.wav")),
        "voc3": eg.encode_voc_22k(voc3_final),
    }
    bak = eg.ENDGAME_PATH + ".bak"
    src = open(bak, "rb").read()
    out_chunks = bytearray()
    pos = 12
    while pos + 8 <= len(src):
        tag = src[pos:pos + 4]
        sz = struct.unpack_from(">I", src, pos + 4)[0]
        chunk = src[pos + 8:pos + 8 + sz]
        pos += 8 + sz + (sz & 1)
        if tag == b"VOCF":
            name = chunk[:8].split(b"\x00")[0].decode("ascii")
            if name in voc_bytes:
                chunk = chunk[:8] + voc_bytes[name]
                sz = len(chunk)
        out_chunks += tag + struct.pack(">I", sz) + chunk
        if sz & 1:
            out_chunks += b"\x00"
    final_dat = b"FORM" + struct.pack(">I", 4 + len(out_chunks)) + b"ENDG" + bytes(out_chunks)
    with open(eg.ENDGAME_PATH, "wb") as f:
        f.write(final_dat)
    print(f"Atualizado {eg.ENDGAME_PATH} ({len(final_dat)} bytes)!", flush=True)


if __name__ == "__main__":
    main()
