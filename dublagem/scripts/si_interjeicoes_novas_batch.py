r"""Parseia C:\Games\Ultima\voz_pt\verificacao\faltam_voz_interjeicoes_si.txt, identifica apenas
os arquivos ainda faltantes em pacote_serpentisle (os ~153 novos com Avatar / meu senhor / minha senhora),
grava via Batch API com a voz exata de cada personagem em si_cast_map.json, empacota em 1.25x
e valida no Whisper."""
import base64
import difflib
import hashlib
import io
import json
import os
import re
import shutil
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

TXT_PATH = r"C:\Games\Ultima\voz_pt\verificacao\faltam_voz_interjeicoes_si.txt"
PACK_SI = sb.PACK_SI


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def parse_interj():
    txt = open(TXT_PATH, encoding="utf-8").read()
    targets = []  # (out_fn, face, text)
    cur = None
    for l in txt.splitlines():
        s = l.strip()
        m = re.match(r"^([0-9a-f_]+@ROSTO\.ogg)\s+\(rostos\s+([^)]+)\)", s)
        if m:
            pat = m.group(1)
            faces = [int(x) for x in re.findall(r"\b(\d+)\b", m.group(2))]
            reserva = "reserva" in s.lower()
            cur = (pat, faces, reserva)
            continue
        m_single = re.match(r"^([0-9a-f_]+\.ogg)\s+\(rosto\s+(\d+)[^)]*\)", s)
        if m_single:
            cur = (m_single.group(1), [int(m_single.group(2))], False)
            continue
        m2 = re.match(r"^\s*falar:\s*(.+)$", l)
        if m2 and cur:
            pat, faces, reserva = cur
            text = m2.group(1).strip()
            for fc in faces:
                out_fn = pat.replace("ROSTO", str(fc)) if "@ROSTO" in pat else pat
                targets.append((out_fn, fc, text))
            if reserva and "@ROSTO" in pat:
                targets.append((pat.replace("@ROSTO", ""), faces[0], text))
            cur = None
    return targets


def main():
    api_key = fix.get_api_key()
    si_cm = json.load(open(os.path.join(sb.WORK_SI, "si_cast_map.json"), encoding="utf-8"))
    all_targets = parse_interj()
    missing = [
        t for t in all_targets
        if not (os.path.exists(os.path.join(PACK_SI, t[0])) and os.path.getsize(os.path.join(PACK_SI, t[0])) > 500)
    ]
    print(f"Total na lista: {len(all_targets)} | Ja existem: {len(all_targets)-len(missing)} | Faltam gravar: {len(missing)}", flush=True)
    if not missing:
        return

    reqs = []
    req_meta = {}
    miss_jobs = []
    for out_fn, fc, text in missing:
        cm_e = si_cm.get(str(fc), si_cm["default"])
        voice, style, fx = cm_e[0], cm_e[1], cm_e[2]
        key = hashlib.sha1(f"si_interj2|{voice}|{style}|{fx}|{text}".encode("utf-8")).hexdigest()[:16]
        miss_jobs.append((out_fn, fc, fx, key, text))
        if key not in req_meta:
            req_meta[key] = (voice, style, fx, text)
            wp = os.path.join(sb.PARTS_WAV_SI, f"interj2_{key}.wav")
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

    print(f"Partes unicas para Batch API: {len(reqs)}", flush=True)
    if reqs:
        jsonl = os.path.join(sb.GEM_SI, "si_interj_novas.jsonl")
        with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-si-interj-novas", "input_config": {"file_name": fname}}},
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
                    sf.write(os.path.join(sb.PARTS_WAV_SI, f"interj2_{k}.wav"), a, sr_f)
                break
            if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
                raise RuntimeError(f"Batch falhou: {st}")

    encoded = {}
    for out_fn, fc, fx, key, text in miss_jobs:
        dst = os.path.join(PACK_SI, out_fn)
        if key not in encoded:
            wp = os.path.join(sb.PARTS_WAV_SI, f"interj2_{key}.wav")
            sb.pack_clip_ogg(wp, dst, fx=fx, speed=1.25)
            encoded[key] = dst
        elif encoded[key] != dst:
            shutil.copy2(encoded[key], dst)
    print(f"Empacotados {len(miss_jobs)} arquivos ({len(encoded)} unicos) em {PACK_SI}!", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for key, ogg_path in encoded.items():
        text = req_meta[key][3]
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
