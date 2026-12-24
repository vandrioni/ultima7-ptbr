"""Dubla TODAS as falas de Dracothraxus (face 293, incluindo as 7 linhas que estavam mudas
em 01f8_* com face=None) com voz de dragao colossal ancestral (Gacrux + efeito de garganta
de dragao grave/cavernosa a 1.22x) e valida no Whisper.
"""
import base64, io, json, os, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "Gacrux"
TAG = "[português do Brasil, voz feminina muito grave, rouca, imponente e ancestral de dragão colossal]"


def pack_dragon_ogg(wav_path, out_ogg, speed=1.22):
    a, sr_out = sf.read(wav_path, dtype="float32")
    if a.ndim > 1:
        a = a.mean(axis=1)
    # Efeito de Dragao Colossal:
    # - Voz feminina contralto bem grave e imponente (0.80)
    # - Ronco sub-grave de garganta de dragao gigante (0.62, lowpass 450Hz, vol 0.36)
    # - Eco imenso de caverna vulcanica (65/140/240ms) + reforco de graves
    p_main, p_sub = 0.80, 0.62
    fc = (
        f"[0:a]asplit=2[a1][a2];"
        f"[a1]asetrate={sr_out}*{p_main},aresample={sr_out},atempo={(1.0/p_main)*speed:.4f}[main];"
        f"[a2]asetrate={sr_out}*{p_sub},aresample={sr_out},atempo={(1.0/p_sub)*speed:.4f},lowpass=f=450,volume=0.36[sub];"
        f"[main][sub]amix=inputs=2:duration=first:normalize=0,"
        f"equalizer=f=85:t=q:w=1.1:g=6.0,"
        f"aecho=0.86:0.86:65|140|240:0.34|0.20|0.10,"
        f"apad=pad_dur=0.30,"
        f"alimiter=limit=0.92[out]"
    )
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-i", wav_path, "-filter_complex", fc, "-map", "[out]",
        "-c:a", "libvorbis", "-q:a", "5", out_ogg,
    ], check=True)


def synth(api_key, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:generateContent"
    for attempt in range(4):
        r = requests.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": f"{TAG} {text}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}},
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


def main():
    api_key = fix.get_api_key()
    d = json.load(open(os.path.join(fix.WORK, "lines.json"), encoding="utf-8"))

    targets = []
    for x in d["lines"]:
        if x.get("face") == 293 or x["id"].startswith("01f8_"):
            sp = [p["text"] for p in x.get("parts", []) if p["kind"] == "speech"]
            if sp:
                targets.append((x["id"], " ".join(sp)))

    print(f"Total de falas de Dracothraxus: {len(targets)}", flush=True)
    # Deduplica texto identico (01f8_00c0_0 e 01f8_00e8_0 sao iguais!)
    cache_wav = {}
    for lid, raw_text in targets:
        clean = fix.clean_text_for_fix(raw_text)
        if clean not in cache_wav:
            chunks = fix.split_long(clean, max_chars=130)
            segs, sr_f = [], 24000
            for ci, ch in enumerate(chunks):
                if ci > 0:
                    segs.append(np.zeros(int(sr_f * 0.18), dtype=np.float32))
                a, sr_f = synth(api_key, ch)
                segs.append(a)
                time.sleep(6.2)
            wp = os.path.join(fix.PARTS_WAV_DIR, f"dragon_{lid}.wav")
            sf.write(wp, np.concatenate(segs), sr_f)
            cache_wav[clean] = wp
        fn = f"{lid}.ogg"
        pack_dragon_ogg(cache_wav[clean], os.path.join(fix.PACK_DIR, fn), speed=1.22)
        print(f"Gravado {fn}", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for lid, _ in targets:
        fn = f"{lid}.ogg"
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=200, task="transcribe")
        print(f"  [{fn}] ({len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
