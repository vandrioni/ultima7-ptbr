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

# Generate 2 takes of an ultra-evil maniacal deep villain laugh in Algenib and pick the longest/richest one
PROMPTS = {
    "evil_laugh_1": (
        "[português do Brasil, voz extremamente grave, sinistra, cruel e maléfica de demônio vilão final, "
        "dando uma longa gargalhada diabólica, lenta no começo e explodindo em pura maldade] "
        "Heh... heh... há, há, há... HÁ, HÁ, HÁ, HÁ, HÁ, HÁ, HÁ, HÁ!"
    ),
    "evil_laugh_2": (
        "[português do Brasil, gargalhada diabólica muito grave, gutural, sombria e assustadora de vilão maligno, "
        "longa e contínua sem dizer nenhuma palavra] "
        "Muá, há, há, há, há, há, há, há, há, há!"
    ),
}


def apply_ultra_evil_laugh_fx(in_wav, out_wav, target_sr=22222):
    # Extra-evil demonic laugh: deep 0.80 main + abyssal 0.65 sub-bass + sinister rasp + huge dark cavern echo
    fc = (
        "[0:a]asplit=3[a1][a2][a3];"
        "[a1]asetrate=24000*0.80,aresample=24000,atempo=1.12,highpass=f=55,equalizer=f=110:t=q:w=1.0:g=5.0[main];"
        "[a2]asetrate=24000*0.64,aresample=24000,atempo=1.40,lowpass=f=360,volume=0.42[sub];"
        "[a3]asetrate=24000*0.92,aresample=24000,atempo=0.98,bandpass=f=1600:width_type=h:w=900,volume=0.18[rasp];"
        "[main][sub][rasp]amix=inputs=3:duration=first:normalize=0,"
        "acompressor=threshold=-16dB:ratio=3.5:attack=6:release=90,"
        "volume=1.35,"
        "aecho=0.84:0.86:80|175|290:0.38|0.24|0.14,"
        "apad=pad_dur=0.9,alimiter=limit=0.95[out]"
    )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-i", in_wav, "-filter_complex", fc, "-map", "[out]", "-ar", str(target_sr), "-ac", "1", out_wav],
        check=True,
    )


def main():
    api_key = fix.get_api_key()
    reqs = []
    for key, prompt in PROMPTS.items():
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": dg.VOICE}}},
                },
            },
        })

    jsonl_path = os.path.join(OUT, "evil_laugh_batch.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-evil-laugh", "input_config": {"file_name": fname}}},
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

    candidates = []
    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        key = item["key"]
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
        raw_p = os.path.join(OUT, f"{key}_raw.wav")
        fx_p = os.path.join(OUT, f"{key}_fx.wav")
        sf.write(raw_p, audio, sr)
        apply_ultra_evil_laugh_fx(raw_p, fx_p, target_sr=22222)
        dur = sf.info(fx_p).duration
        print(f"Candidato {key}: raw={len(audio)/sr:.2f}s -> fx={dur:.2f}s", flush=True)
        candidates.append((key, fx_p, dur))

    # Pick the candidate closest to 6.5-8.5s (prefer evil_laugh_1 if >= 5.0s, else longest <= 9.5s)
    valid = [c for c in candidates if 3.5 <= c[2] <= 9.5]
    chosen = max(valid, key=lambda x: x[2]) if valid else candidates[0]
    print(f"Escolhido: {chosen[0]} ({chosen[2]:.2f}s)", flush=True)

    # Stitch onto voc3 clean speech (cut at 19.37s)
    w3, sr3 = sf.read(os.path.join(OUT, "voc3_pt_fx.wav"), dtype="float32")
    speech3 = w3[:int(19.37 * sr3)].copy()
    fade3 = int(0.08 * sr3)
    speech3[-fade3:] *= np.linspace(1.0, 0.0, fade3, dtype=np.float32)

    wl, _ = sf.read(chosen[1], dtype="float32")
    # Cap laugh to max 9.2s so total <= 28.9s
    if len(wl) > int(9.2 * sr3):
        wl = wl[:int(9.2 * sr3)]
    fi, fo = int(0.04 * sr3), int(0.40 * sr3)
    wl[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    wl[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    gap = np.zeros(int(0.25 * sr3), dtype=np.float32)
    w3_new = np.concatenate([speech3, gap, wl])
    voc3_final = os.path.join(OUT, "voc3_pt_fx_malefica.wav")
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
