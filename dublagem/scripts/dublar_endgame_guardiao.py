import base64
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import dublar_guardiao as dg
import melhorar_guardiao as mg

OUT_DIR = r"C:\Games\Ultima\voz_pt\guardian\endgame"
ENDGAME_PATH = r"C:\Games\Ultima\Ultima_7_-_Black_Gate_Plus_Addon-IND\patch\endgame.dat"
os.makedirs(OUT_DIR, exist_ok=True)

PROMPTS = {
    "voc1": (
        4.91,
        "[português do Brasil, voz muito grave, desesperada e furiosa de vilão] "
        "Não! Não podes fazer isso! Não deves!",
    ),
    "voc2": (
        10.27,
        "[português do Brasil, voz muito grave, gritando em agonia e fúria absoluta de vilão] "
        "Nãããão! Maldito sejas, Avatar! Maldito sejas!",
    ),
    "voc3": (
        29.33,
        "[português do Brasil, voz muito grave, triunfante, ameaçadora e sinistra de vilão] "
        "Avatar! Achas que venceste? Pensa de novo! Tu estás incapaz de deixar Britannia, "
        "enquanto eu sou livre para entrar em outros mundos! Talvez a tua insignificante Terra "
        "seja o meu próximo alvo! [longa risada diabólica profunda, maligna e triunfante] "
        "Há, há, há, há, há, há, há!",
    ),
}


def encode_voc_22k(wav_path):
    w, sr = sf.read(wav_path, dtype="float32")
    if w.ndim > 1:
        w = w.mean(axis=1)
    peak = float(np.max(np.abs(w))) if len(w) else 1.0
    if peak > 0.95:
        w = w * (0.95 / peak)
    pcm = np.clip(np.round(w * 127.0 + 128.0), 0, 255).astype(np.uint8).tobytes()
    # Creative Voice File header (26 bytes) + block type 1 (sound data) + terminator 0x00
    hdr = b"Creative Voice File\x1a" + struct.pack("<HHH", 0x001A, 0x010A, 0x1129)
    sr_byte = 211  # 1000000 / (256 - 211) = 22222 Hz
    blen = len(pcm) + 2
    blk = bytes([1, blen & 0xFF, (blen >> 8) & 0xFF, (blen >> 16) & 0xFF, sr_byte, 0]) + pcm
    return hdr + blk + b"\x00"


def main():
    api_key = fix.get_api_key()
    reqs = []
    for name, (_, prompt) in PROMPTS.items():
        reqs.append({
            "key": name,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": dg.VOICE}}
                    },
                },
            },
        })

    jsonl_path = os.path.join(OUT_DIR, "endgame_guardiao.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-endgame-guardiao", "input_config": {"file_name": fname}}},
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

    voc_bytes = {}
    final_wavs = {}
    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        name = item["key"]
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
        raw_wav = os.path.join(OUT_DIR, f"{name}_raw.wav")
        sf.write(raw_wav, audio, sr)

        orig_dur = PROMPTS[name][0]
        raw_dur = len(audio) / sr
        # Keep natural pacing: only speed up slightly if longer than original clip
        speed = 1.0
        if raw_dur > orig_dur * 0.96:
            speed = min(1.30, raw_dur / (orig_dur * 0.94))
        fx_wav = os.path.join(OUT_DIR, f"{name}_pt_fx.wav")
        mg.apply_epic_guardian_fx(raw_wav, fx_wav, target_sr=22222, speed_mult=speed)
        final_wavs[name] = fx_wav
        voc_bytes[name] = encode_voc_22k(fx_wav)
        fx_info = sf.info(fx_wav)
        print(f"Processado {name}: raw={raw_dur:.2f}s -> fx={fx_info.duration:.2f}s (orig={orig_dur:.2f}s, speed={speed:.2f}x)", flush=True)

    # Backup and rebuild patch\endgame.dat (IFF FORM ENDG)
    bak = ENDGAME_PATH + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(ENDGAME_PATH, bak)
    src = open(bak, "rb").read()
    assert src[:4] == b"FORM" and src[8:12] == b"ENDG"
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

    form_len = 4 + len(out_chunks)
    final_dat = b"FORM" + struct.pack(">I", form_len) + b"ENDG" + bytes(out_chunks)
    with open(ENDGAME_PATH, "wb") as f:
        f.write(final_dat)
    print(f"Atualizado {ENDGAME_PATH} ({len(final_dat)} bytes)!", flush=True)

    # Whisper check on all 3 final FX wavs
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for name in ("voc1", "voc2", "voc3"):
        w, sr = sf.read(final_wavs[name], dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(
            np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w
        ).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(
                inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=220, task="transcribe"
            )
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        print(f"  [{name}] ({len(w)/sr:.2f}s) HYP: {hyp}", flush=True)


if __name__ == "__main__":
    main()
