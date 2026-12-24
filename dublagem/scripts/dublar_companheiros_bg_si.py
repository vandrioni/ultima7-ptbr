r"""Grava todas as falas de companheiro sorteado de C:\Games\Ultima\voz_pt\verificacao\faltam_voz_companheiros.txt
para Black Gate (pacote_blackgate, 9 companheiros) e Serpent Isle (pacote_serpentisle, Dupre/Shamino/Iolo)
em 1 unico lote Batch API, empacota em 1.25x (sem apagar arquivos sem @) e valida no Whisper."""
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
TXT_PATH = r"C:\Games\Ultima\voz_pt\verificacao\faltam_voz_companheiros.txt"
PACK_BG = fix.PACK_DIR
PACK_SI = r"C:\Games\Ultima\voz_pt\pacote_serpentisle"
OUT_WAV = r"C:\Games\Ultima\voz_pt\gemini\companheiros_wav"
os.makedirs(OUT_WAV, exist_ok=True)


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def parse_file():
    lines = open(TXT_PATH, encoding="utf-8").read().splitlines()
    game = None
    cur = None
    entries = []
    for l in lines:
        if "BLACK GATE" in l:
            game = "bg"
            continue
        if "SERPENT ISLE" in l:
            game = "si"
            continue
        m = re.match(r"^([0-9a-f_]+@ROSTO\.ogg)\s+\(rostos\s+([0-9,\s]+)\)\s*$", l.strip())
        if m and game:
            faces = [int(x.strip()) for x in m.group(2).split(",") if x.strip()]
            cur = (game, m.group(1), faces)
            continue
        m2 = re.match(r"^\s*falar:\s*(.+)$", l)
        if m2 and cur:
            entries.append((cur[0], cur[1], cur[2], m2.group(1).strip()))
            cur = None
    return entries


def main():
    api_key = fix.get_api_key()
    bg_cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    si_cm = json.load(open(r"C:\Games\Ultima\voz_pt\work_si\si_cast_map.json", encoding="utf-8"))

    entries = parse_file()
    print(f"Parseadas {len(entries)} entradas (BG + SI)!", flush=True)

    # Deduplicar por (voice, style, text) para economizar API
    reqs = []
    req_by_key = {}
    targets = []  # (game, out_path, key, text)

    for game, pattern, faces, text in entries:
        cm = bg_cm if game == "bg" else si_cm
        pack_dir = PACK_BG if game == "bg" else PACK_SI
        for fc in faces:
            voice, style = cm[str(fc)][0], cm[str(fc)][1]
            key = hashlib.sha1(f"{voice}|{style}|{text}".encode("utf-8")).hexdigest()[:16]
            out_fn = pattern.replace("ROSTO", str(fc))
            out_path = os.path.join(pack_dir, out_fn)
            targets.append((game, out_fn, out_path, key, text))
            if key not in req_by_key:
                req_by_key[key] = (voice, style, text)
                wp = os.path.join(OUT_WAV, f"{key}.wav")
                if not os.path.exists(wp):
                    reqs.append({
                        "key": key,
                        "request": {
                            "contents": [{"parts": [{"text": f"[português do Brasil, {style}] {text}"}]}],
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {
                                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                                },
                            },
                        },
                    })

    print(f"Total arquivos destino: {len(targets)} | Partes unicas para Batch API: {len(reqs)}", flush=True)

    if reqs:
        jsonl = os.path.join(fix.GEM_DIR, "companheiros_bg_si.jsonl")
        with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-companheiros-bg-si", "input_config": {"file_name": fname}}},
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
                    k = item["key"]
                    part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                    raw = base64.b64decode(part["data"])
                    a, sr_f = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                    if a.ndim > 1:
                        a = a.mean(axis=1)
                    sf.write(os.path.join(OUT_WAV, f"{k}.wav"), a, sr_f)
                    ok += 1
                print(f"Baixados {ok}/{len(reqs)} WAVs.", flush=True)
                break
            if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
                raise RuntimeError(f"Batch falhou: {st}")

    # Empacotar em 1.25x (reaproveitando ogg ja gerado para a mesma chave)
    encoded_cache = {}
    bg_cnt, si_cnt = 0, 0
    for game, out_fn, out_path, key, text in targets:
        if key not in encoded_cache:
            wp = os.path.join(OUT_WAV, f"{key}.wav")
            subprocess.run(
                [FFMPEG, "-y", "-loglevel", "error", "-i", wp, "-af", "atempo=1.2500,alimiter=limit=0.92", "-c:a", "libvorbis", "-q:a", "5", out_path],
                check=True,
            )
            encoded_cache[key] = out_path
        elif encoded_cache[key] != out_path:
            shutil.copy2(encoded_cache[key], out_path)
        if game == "bg":
            bg_cnt += 1
        else:
            si_cnt += 1
    print(f"Empacotados: BG={bg_cnt} clipes, SI={si_cnt} clipes (total={bg_cnt+si_cnt})!", flush=True)

    # Whisper check nos clipes unicos
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for key, ogg_path in encoded_cache.items():
        text = req_by_key[key][2]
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
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {os.path.basename(ogg_path)} | REF={text[:50]!r} | HYP={hyp[:50]!r}", flush=True)
    print(f"Whisper concluido: {len(encoded_cache) - flagged}/{len(encoded_cache)} unicos limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
