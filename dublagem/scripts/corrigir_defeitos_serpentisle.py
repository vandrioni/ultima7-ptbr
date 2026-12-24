r"""Regenera via Batch API todos os defeitos reais detectados pelo checkup_serpentisle.py,
reempacota em 1.25x com o FX de cada personagem e revalida no Whisper."""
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

WORK_SI = sb.WORK_SI
PACK_SI = sb.PACK_SI
PARTS_WAV_SI = sb.PARTS_WAV_SI


def norm(t):
    t = t.lower()
    t = re.sub(r"[^a-zà-ÿ0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def clean_si_text(t):
    t = fix.clean_text_for_fix(t)
    t = t.replace("@", "")
    t = re.sub(r"\{\d+\}", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def main():
    api_key = fix.get_api_key()
    rep = json.load(open(os.path.join(WORK_SI, "checkup_si_report.json"), encoding="utf-8"))
    job = json.load(open(os.path.join(WORK_SI, "job_si.json"), encoding="utf-8"))
    clip_by_file = {c["file"]: c for c in job["clips"]}

    to_fix_files = []
    removed_files = []

    for x in rep["leaks"] + rep["short_bloated"]:
        fn = x["file"]
        c = clip_by_file.get(fn)
        if not c:
            continue
        cleaned = " ".join(clean_si_text(p["text"]) for p in c["parts"]).strip()
        if len(re.sub(r"[^a-zA-Zà-ÿ0-9]", "", cleaned)) < 2:
            # Simbolo puro / variavel vazia: remover ogg alucinado
            ogg = os.path.join(PACK_SI, fn + ".ogg")
            if os.path.exists(ogg):
                os.remove(ogg)
            removed_files.append((fn, x["ref"]))
        else:
            to_fix_files.append(fn)

    for x in rep["defects"]:
        # Filtrar falsos positivos de clipes longos onde o inicio do HYP bate com o inicio do REF
        nref, nhyp = norm(x["ref"]), norm(x["hyp"])
        if len(nhyp) >= 60:
            prefix_sim = difflib.SequenceMatcher(None, nref[:len(nhyp)], nhyp).ratio()
            if prefix_sim >= 0.72:
                continue
        # Filtrar feiticos latinos puros ("In pri kli ort ailem")
        if any(w in nref for w in ("ailem", "juxark", "praetimde", "u m g a b a r", "umgabar")):
            continue
        to_fix_files.append(x["file"])

    to_fix_files = sorted(set(to_fix_files))
    print(f"Removidos simbolos puros: {len(removed_files)} -> {removed_files}", flush=True)
    print(f"Clipes reais para regenerar: {len(to_fix_files)}", flush=True)

    # Coletar partes unicas a regenerar (usando tag curta '[português do Brasil]' sem vazar prompt!)
    reqs = []
    part_meta = {}
    for fn in to_fix_files:
        c = clip_by_file[fn]
        for p in c["parts"]:
            pid = p["id"]
            if pid in part_meta:
                continue
            txt = clean_si_text(p["text"])
            if not txt:
                continue
            part_meta[pid] = p
            reqs.append({
                "key": pid,
                "request": {
                    "contents": [{"parts": [{"text": f"[português do Brasil] {txt}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": p["voice"]}}
                        },
                    },
                },
            })

    print(f"Enviando {len(reqs)} partes unicas via Batch API...", flush=True)
    jsonl = os.path.join(sb.GEM_SI, "si_fix_defects.jsonl")
    with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-si-fix-defects", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    bname = r.json()["name"]
    print("Batch enviado:", bname, flush=True)

    while True:
        time.sleep(15)
        sr = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{bname}", headers={"x-goog-api-key": api_key}, timeout=60).json()
        meta = sr.get("metadata", sr)
        st = meta.get("state")
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or sr.get("response", {}).get("responsesFile")
            dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=180)
            dl.raise_for_status()
            ok = 0
            for line in dl.text.splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                pid = item["key"]
                try:
                    part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                    raw_b = base64.b64decode(part["data"])
                    a, sr_f = sf.read(io.BytesIO(raw_b), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                    if a.ndim > 1:
                        a = a.mean(axis=1)
                    sf.write(os.path.join(PARTS_WAV_SI, pid + ".wav"), a, sr_f)
                    ok += 1
                except Exception as e:
                    print(f"  ERRO em {pid}: {e}", flush=True)
            print(f"Baixados {ok}/{len(reqs)} WAVs corrigidos.", flush=True)
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    # Reempacotar todos os clipes que usam qualquer parte corrigida
    fixed_pids = set(part_meta.keys())
    repacked = []
    for c in job["clips"]:
        if not any(p["id"] in fixed_pids for p in c["parts"]):
            continue
        out_ogg = os.path.join(PACK_SI, c["file"] + ".ogg")
        wavs = [os.path.join(PARTS_WAV_SI, p["id"] + ".wav") for p in c["parts"]]
        if not all(os.path.exists(w) for w in wavs):
            continue
        if len(wavs) == 1:
            sb.pack_clip_ogg(wavs[0], out_ogg, fx=c.get("fx", "normal"), speed=1.25)
        else:
            segs, sr_f = [], 24000
            for w in wavs:
                a, sr_f = sf.read(w, dtype="float32")
                if a.ndim > 1:
                    a = a.mean(axis=1)
                if segs:
                    segs.append(np.zeros(int(sr_f * 0.16), dtype=np.float32))
                segs.append(a)
            tmp = os.path.join(sb.GEM_SI, "_tmp_fix_" + c["file"] + ".wav")
            sf.write(tmp, np.concatenate(segs), sr_f)
            sb.pack_clip_ogg(tmp, out_ogg, fx=c.get("fx", "normal"), speed=1.25)
            os.remove(tmp)
        repacked.append(c)
    print(f"Reempacotados {len(repacked)} clipes em {PACK_SI}!", flush=True)

    # Revalidar no Whisper
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    still_bad = 0
    for c in repacked:
        ogg = os.path.join(PACK_SI, c["file"] + ".ogg")
        w, sr = sf.read(ogg, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        dur = len(w) / sr
        if dur > 29.5:
            w = w[:int(29.5 * sr)]
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=240, task="transcribe", language="pt")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        ref = " ".join(clean_si_text(p["text"]) for p in c["parts"]).strip()
        sim = difflib.SequenceMatcher(None, norm(ref), norm(hyp)).ratio()
        if sim < 0.65 or "português do brasil" in hyp.lower():
            still_bad += 1
            print(f"  [AINDA ALERTA sim={sim:.2f} {dur:.1f}s] {c['file']} | REF={ref[:55]!r} | HYP={hyp[:55]!r}", flush=True)
    print(f"Revalidacao Whisper concluida: {len(repacked) - still_bad}/{len(repacked)} limpos, {still_bad} alertas restantes.", flush=True)


if __name__ == "__main__":
    main()
