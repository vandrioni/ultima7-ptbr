"""Corrige os ~10 clipes com vazamento de prompt, alucinacao ou 'Não' cortado
do lote dos Gargulas monstruosos, mantendo a voz monstruosa ('voz de monstro gárgula')
sem texto longo na tag (para zerar vazamento de prompt), reempacota em 1.25x e revalida.
"""
import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import corrigir_defeitos_blackgate as fix

KNOWN_BAD = {
    "04b4_01f5_0.ogg",
    "0853_0154_0@190.ogg",
    "04b9_0195_0.ogg",
    "04b7_0190_0.ogg",
    "04ba_0056_0.ogg",
    "0841_0197_0@215.ogg",
    "04b7_0142_6.ogg",
    "04fc_0122_0.ogg",
    "04bb_0046_0.ogg",
    "084c_00fa_0@219.ogg",
}

TAG = "[português do Brasil, voz de monstro gárgula]"


def main():
    chk = json.load(open(os.path.join(fix.GEM_DIR, "checkup_gargulas.json"), encoding="utf-8"))
    for it in chk["flagged"]:
        h = it["hyp"].lower()
        if any(k in h for k in ("português", "portugues", "monstro", "infinitivo", "literalmente", "corrigir")):
            KNOWN_BAD.add(it["file"])

    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))
    target_clips = [c for c in job["clips"] if f"{c['file']}.ogg" in KNOWN_BAD]
    print(f"Corrigindo {len(target_clips)} clipes finais de Gargulas monstruosos...", flush=True)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:generateContent"

    def synth(voice, text):
        for attempt in range(4):
            r = requests.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": f"{TAG} {text}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                    },
                },
                timeout=90,
            )
            if r.status_code == 200:
                part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                raw = base64.b64decode(part["data"])
                if "wav" in part.get("mimeType", "").lower():
                    a, sr = sf.read(io.BytesIO(raw), dtype="float32")
                else:
                    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                    sr = 24000
                return (a.mean(axis=1) if a.ndim > 1 else a), sr
            if r.status_code in (429, 500, 503):
                time.sleep(15 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
        raise RuntimeError("Falhou apos 4 tentativas")

    pids_done = set()
    for c in target_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        for p in sp:
            if p["id"] in pids_done:
                continue
            voice = cast_map.get(str(p["voice"]), ["Orus"])[0]
            chunks = fix.split_long(fix.clean_text_for_fix(p["text"]), max_chars=125)
            segs, sr_f = [], 24000
            for ci, ch in enumerate(chunks):
                a, sr_f = synth(voice, ch)
                if ci > 0:
                    segs.append(np.zeros(int(sr_f * 0.16), dtype=np.float32))
                segs.append(a)
                time.sleep(6.2)
            sf.write(os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav"), np.concatenate(segs), sr_f)
            pids_done.add(p["id"])
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        fix.pack_ogg(wavs, os.path.join(fix.PACK_DIR, f"{c['file']}.ogg"), speed=1.25)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for c in target_clips:
        fn = f"{c['file']}.ogg"
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=220, task="transcribe")
        print(f"  [{fn}] ({len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
