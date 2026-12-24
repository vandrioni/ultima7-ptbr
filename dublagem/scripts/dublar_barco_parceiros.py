import base64
import io
import json
import os
import shutil
import subprocess
import sys
import time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
from relit_voices import packplan

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FACES = [1, 2, 3, 4, 5, 7, 8, 9, 10]
LINES = [
    ("barco_escr1", "@A escritura desta embarcação deve ser comprada primeiro.@"),
    ("barco_escr2", "@Devemos comprar a escritura desta embarcação antes de navegarmos nela.@"),
    ("barco_velas1", "@As velas devem ser recolhidas antes de erguer as pranchas.@"),
    ("barco_velas2", "@As velas devem ser recolhidas antes que as pranchas possam ser baixadas.@"),
    ("barco_prancha", "@Acho que a prancha de embarque está bloqueada.@"),
]


def pack_ogg(wav_path, out_ogg, speed=1.25):
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error", "-i", wav_path,
            "-af", f"atempo={speed:.4f},alimiter=limit=0.92",
            "-c:a", "libvorbis", "-q:a", "5", out_ogg,
        ],
        check=True,
    )


def main():
    api_key = fix.get_api_key()
    cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))

    reqs = []
    meta_map = {}
    for tag, raw in LINES:
        clean = raw.strip("@")
        h_at = f"{packplan.text_hash(raw):08x}"
        h_q = f'{packplan.text_hash(chr(34) + clean + chr(34)):08x}'
        for face in FACES:
            key = f"barco_{tag}@{face}"
            wp = os.path.join(fix.PARTS_WAV_DIR, f"{key}.wav")
            voice, style = cm[str(face)]
            meta_map[key] = (tag, face, voice, wp, h_at, h_q)
            if os.path.exists(wp):
                continue
            prompt = f"[português do Brasil, {style}] {clean}"
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                        },
                    },
                },
            })

    print(f"Enviando {len(reqs)} clipes de barco via Batch API...", flush=True)
    if reqs:
        jsonl_path = os.path.join(fix.GEM_DIR, "bg_barco_parceiros.jsonl")
        with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl_path)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-bg-barco-parceiros", "input_config": {"file_name": fname}}},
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
            sf.write(meta_map[key][3], audio, sr)

    recorded = []
    for key, (tag, face, voice, wp, h_at, h_q) in meta_map.items():
        first_ogg = os.path.join(fix.PACK_DIR, f"0903_003c_0_{h_at}@{face}.ogg")
        pack_ogg(wp, first_ogg, speed=1.25)
        for prefix in ("0903_003c_0", "0903_0052_0"):
            for h in (h_at, h_q):
                dst = os.path.join(fix.PACK_DIR, f"{prefix}_{h}@{face}.ogg")
                if dst != first_ogg:
                    shutil.copy2(first_ogg, dst)
        recorded.append((f"{tag}@{face}", voice, first_ogg))
    print(f"Empacotados {len(recorded)} clipes no pacote_blackgate!", flush=True)

    print("\n--- Whisper check ---", flush=True)
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for label, voice, ogg_path in recorded:
        w, sr = sf.read(ogg_path, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(
            np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w
        ).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(
                inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe"
            )
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        print(f"  [{label}] ({len(w)/sr:.2f}s) HYP: {hyp}", flush=True)


if __name__ == "__main__":
    main()
