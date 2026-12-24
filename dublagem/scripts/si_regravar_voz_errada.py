r"""Parseia C:\Games\Ultima\voz_pt\verificacao\regravar_voz_errada_si.txt, pula as 17 falas da
Lucilla (0446_*) que ja foram regravadas e validadas, regrava todas as demais via Batch API
com a voz e estilo exatos de cada personagem, empacota em 1.25x no pacote_serpentisle e valida no Whisper."""
import base64
import difflib
import io
import json
import os
import re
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
import si_batch_dialogos as sb

TXT_PATH = r"C:\Games\Ultima\voz_pt\verificacao\regravar_voz_errada_si.txt"
PACK_SI = sb.PACK_SI


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def parse_file():
    lines = open(TXT_PATH, encoding="utf-8").read().splitlines()
    items = []  # (fn, voice, style, text)
    cur_voice, cur_style = None, None
    cur_fn = None
    for l in lines:
        s = l.strip()
        mh = re.match(r'^==\s+.*?\(voz\s+(\w+),\s*"([^"]+)"\)', s)
        if mh:
            cur_voice, cur_style = mh.group(1), mh.group(2)
            continue
        mf = re.match(r"^([0-9a-f_@]+\.ogg)\b", s)
        if mf and cur_voice:
            cur_fn = mf.group(1)
            continue
        mt = re.match(r"^\s*falar:\s*(.+)$", l)
        if mt and cur_fn and cur_voice:
            items.append((cur_fn, cur_voice, cur_style, mt.group(1).strip()))
            cur_fn = None
    return items


def main():
    api_key = fix.get_api_key()
    all_items = parse_file()
    # Pular os 17 clipes da Lucilla (0446_*) ja regravados e validados
    items = [x for x in all_items if not x[0].startswith("0446_")]
    print(f"Total na lista: {len(all_items)} | Pulando Lucilla (ja feita): {len(all_items)-len(items)} | Para regravar agora: {len(items)}", flush=True)

    reqs = []
    meta = {}
    for fn, voice, style, text in items:
        key = fn[:-4]
        meta[key] = (fn, voice, style, text)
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

    jsonl = os.path.join(sb.GEM_SI, "si_regravar_voz_errada.jsonl")
    with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-si-regravar-voz-errada", "input_config": {"file_name": fname}}},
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
                fn, voice, style, text = meta[key]
                part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                raw = base64.b64decode(part["data"])
                a, sr_f = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                if a.ndim > 1:
                    a = a.mean(axis=1)
                wp = os.path.join(sb.PARTS_WAV_SI, f"{key}_vozfix.wav")
                sf.write(wp, a, sr_f)
                sb.pack_clip_ogg(wp, os.path.join(PACK_SI, fn), fx="normal", speed=1.25)
                ok += 1
            print(f"Regravados e empacotados {ok}/{len(reqs)} clipes em {PACK_SI}!", flush=True)
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for fn, voice, style, text in items:
        w, sr = sf.read(os.path.join(PACK_SI, fn), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=200, task="transcribe", language="pt")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        sim = difflib.SequenceMatcher(None, norm(text), norm(hyp)).ratio()
        if sim < 0.65 or "português do brasil" in hyp.lower():
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {fn} | REF={text[:55]!r} | HYP={hyp[:55]!r}", flush=True)
    print(f"Whisper concluido: {len(items) - flagged}/{len(items)} limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
