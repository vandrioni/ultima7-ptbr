r"""Parseia o Grupo C (88 falas novas) de C:\Games\Ultima\voz_pt\verificacao\faltam_voz.txt,
gera via Batch API usando a exata voz de cada personagem no cast_map.json do Black Gate,
empacota em 1.25x no pacote_blackgate e valida todas no Whisper."""
import base64
import difflib
import io
import json
import os
import re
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
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TXT_PATH = r"C:\Games\Ultima\voz_pt\verificacao\faltam_voz.txt"


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def parse_group_c():
    lines = open(TXT_PATH, encoding="utf-8").read().splitlines()
    items = []
    in_c = False
    cur = None
    for l in lines:
        if l.startswith("C)"):
            in_c = True
            continue
        if not in_c:
            continue
        m = re.match(r"^([0-9a-f_@]+\.ogg)\s+\([^)]*?(\d+)\)\s*$", l.strip())
        if m:
            cur = (m.group(1), m.group(2))
            continue
        m2 = re.match(r"^\s*falar:\s*(.+)$", l)
        if m2 and cur:
            items.append((cur[0], cur[1], m2.group(1).strip()))
            cur = None
    return items


def main():
    api_key = fix.get_api_key()
    cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    items = parse_group_c()
    print(f"Parseadas {len(items)} falas do Grupo C de faltam_voz.txt!", flush=True)

    reqs = []
    meta = {}
    for fn, face_str, text in items:
        voice, style = cm[face_str]
        # Prompt curto e limpo para evitar vazamento; nas cancoes/poemas mantem o estilo do personagem
        prompt = f"[português do Brasil, {style}] {text}"
        key = fn[:-4]
        meta[key] = (fn, face_str, voice, text)
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            },
        })

    jsonl = os.path.join(fix.GEM_DIR, "bg_faltam_88.jsonl")
    with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-faltam-88", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    bname = r.json()["name"]
    print("Batch enviado:", bname, flush=True)

    while True:
        time.sleep(15)
        sr = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{bname}", headers={"x-goog-api-key": api_key}, timeout=60).json()
        m = sr.get("metadata", sr)
        st = m.get("state")
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = m.get("output", {}).get("responsesFile") or sr.get("response", {}).get("responsesFile")
            dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=180)
            dl.raise_for_status()
            ok = 0
            for line in dl.text.splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                key = item["key"]
                fn, face_str, voice, text = meta[key]
                part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                raw = base64.b64decode(part["data"])
                a, sr_f = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                if a.ndim > 1:
                    a = a.mean(axis=1)
                wp = os.path.join(fix.PARTS_WAV_DIR, f"{key}_c88.wav")
                sf.write(wp, a, sr_f)
                out_ogg = os.path.join(fix.PACK_DIR, fn)
                subprocess.run(
                    [FFMPEG, "-y", "-loglevel", "error", "-i", wp, "-af", "atempo=1.2500,alimiter=limit=0.92", "-c:a", "libvorbis", "-q:a", "5", out_ogg],
                    check=True,
                )
                ok += 1
            print(f"Empacotados {ok}/{len(reqs)} clipes no pacote_blackgate!", flush=True)
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    # Whisper check em todos os 88 clipes
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for fn, face_str, text in items:
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe", language="pt")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        sim = difflib.SequenceMatcher(None, norm(text), norm(hyp)).ratio()
        if sim < 0.65 or "português do brasil" in hyp.lower():
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {fn} | REF={text[:55]!r} | HYP={hyp[:55]!r}", flush=True)
    print(f"Whisper concluido: {len(items) - flagged}/{len(items)} limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
