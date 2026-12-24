r"""Grava todos os 91 arquivos de C:\Games\Ultima\voz_pt\verificacao\faltam_voz_auxiliares_bg.txt
para o Black Gate (pacote_blackgate, 1.25x) usando a exata voz de cada personagem no cast_map.json
e valida tudo no Whisper."""
import base64
import difflib
import hashlib
import io
import json
import os
import re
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
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
TXT_PATH = r"C:\Games\Ultima\voz_pt\verificacao\faltam_voz_auxiliares_bg.txt"
OUT_WAV = r"C:\Games\Ultima\voz_pt\gemini\bg_aux_wav"
os.makedirs(OUT_WAV, exist_ok=True)

NAME_TO_FACE = {
    "batlin": 26,
    "finnigan": 12,
    "tseramed": 10,
    "iolo": 1,
}


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def parse_file():
    lines = open(TXT_PATH, encoding="utf-8").read().splitlines()
    entries = []
    cur = None
    for l in lines:
        s = l.strip()
        m1 = re.match(r"^([0-9a-f_]+@ROSTO\.ogg)\s+\(rostos\s+([^)]+)\)", s)
        if m1:
            faces = [int(x) for x in re.findall(r"\b(\d+)\b", m1.group(2))]
            cur = (m1.group(1), faces)
            continue
        m2 = re.match(r"^([0-9a-f_]+\.ogg)\s+\(voz de ([^)]+)\)", s)
        if m2:
            fc = NAME_TO_FACE[m2.group(2).strip().lower()]
            cur = (m2.group(1), [fc])
            continue
        m3 = re.match(r"^\s*falar:\s*(.+)$", l)
        if m3 and cur:
            entries.append((cur[0], cur[1], m3.group(1).strip()))
            cur = None
    return entries


def main():
    api_key = fix.get_api_key()
    cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    entries = parse_file()

    reqs = []
    req_meta = {}
    targets = []
    for pat, faces, text in entries:
        for fc in faces:
            voice, style = cm[str(fc)]
            key = hashlib.sha1(f"bgaux|{voice}|{style}|{text}".encode("utf-8")).hexdigest()[:16]
            out_fn = pat.replace("ROSTO", str(fc)) if "@ROSTO" in pat else pat
            out_path = os.path.join(fix.PACK_DIR, out_fn)
            targets.append((out_fn, out_path, key, text))
            if key not in req_meta:
                req_meta[key] = (voice, style, text)
                wp = os.path.join(OUT_WAV, f"{key}.wav")
                if not os.path.exists(wp):
                    reqs.append({
                        "key": key,
                        "request": {
                            "contents": [{"parts": [{"text": f"[português do Brasil, {style}] {text}"}]}],
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                            },
                        },
                    })

    print(f"Parseadas {len(entries)} entradas -> {len(targets)} arquivos destino ({len(reqs)} unicos para Batch API)!", flush=True)
    if reqs:
        jsonl = os.path.join(fix.GEM_DIR, "bg_aux_91.jsonl")
        with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-bg-aux-91", "input_config": {"file_name": fname}}},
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
                for line in dl.text.splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    k = item["key"]
                    part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                    raw = base64.b64decode(part["data"])
                    a, sr_f = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                    if a.ndim > 1:
                        a = a.mean(axis=1)
                    sf.write(os.path.join(OUT_WAV, f"{k}.wav"), a, sr_f)
                break
            if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
                raise RuntimeError(f"Batch falhou: {st}")

    encoded = {}
    for out_fn, out_path, key, text in targets:
        if key not in encoded:
            wp = os.path.join(OUT_WAV, f"{key}.wav")
            subprocess.run(
                [FFMPEG, "-y", "-loglevel", "error", "-i", wp, "-af", "atempo=1.2500,alimiter=limit=0.92", "-c:a", "libvorbis", "-q:a", "5", out_path],
                check=True,
            )
            encoded[key] = out_path
        elif encoded[key] != out_path:
            shutil.copy2(encoded[key], out_path)
    print(f"Empacotados {len(targets)} arquivos ({len(encoded)} unicos) em {fix.PACK_DIR}!", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for key, ogg_path in encoded.items():
        text = req_meta[key][2]
        w, sr = sf.read(ogg_path, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe", language="pt")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        sim = difflib.SequenceMatcher(None, norm(text), norm(hyp)).ratio()
        if sim < 0.65 or "português do brasil" in hyp.lower():
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {os.path.basename(ogg_path)} | REF={text[:55]!r} | HYP={hyp[:55]!r}", flush=True)
    print(f"Whisper concluido: {len(encoded) - flagged}/{len(encoded)} unicos limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
