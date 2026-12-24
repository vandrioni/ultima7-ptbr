"""Regenera o final da introducao ('e teu... mestre!' numa unica fala singular e nitida +
gargalhada demoniaca bem mais diabolica) via Batch API, aplica FX demoniaco reforcado na risada
e atualiza patch/introsnd.dat + comparacao/3_intro_DEPOIS_ptbr_gemini.wav.
"""
import base64, io, json, os, shutil, struct, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import dublar_guardiao as dg
import melhorar_guardiao as mg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SR_HQ = 24000

REQS = {
    "intro_13_mestre": "[português do Brasil, voz muito grave, lenta, imponente e ameaçadora] E teu... mestre!",
    "intro_13_risada": "[gargalhada demoníaca profunda, cruel, lenta e aterrorizante de vilão] Mwa-há-há-há-há-há-há-há!",
}


def apply_demonic_laugh_fx(in_wav, out_wav):
    """FX extra-diabolico focado na gargalhada: mais grave, dupla camada gutural, leve saturacao e eco longo de abismo."""
    fc = (
        "[0:a]asplit=3[a1][a2][a3];"
        "[a1]asetrate=24000*0.82,aresample=24000,atempo=1.02[main];"
        "[a2]asetrate=24000*0.66,aresample=24000,atempo=1.26,lowpass=f=520,volume=0.36[sub];"
        "[a3]asetrate=24000*0.92,aresample=24000,atempo=0.91,highpass=f=700,lowpass=f=3200,volume=0.14[rasp];"
        "[main][sub][rasp]amix=inputs=3:duration=first:normalize=0,"
        "equalizer=f=85:t=q:w=1.0:g=6.0,"
        "aecho=0.88:0.86:75|160|280:0.36|0.22|0.12,"
        "apad=pad_dur=0.8,"
        "alimiter=limit=0.93[out]"
    )
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-i", in_wav, "-filter_complex", fc, "-map", "[out]",
        "-ar", str(SR_HQ), "-ac", "1", out_wav,
    ], check=True)


def main():
    api_key = bg.get_api_key()
    jsonl_path = os.path.join(dg.OUT_DIR, "guardian_final_intro.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for k, text in REQS.items():
            f.write(json.dumps({
                "key": k,
                "request": {
                    "contents": [{"parts": [{"text": text}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": dg.VOICE}}
                        },
                    },
                },
            }, ensure_ascii=False) + "\n")

    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{dg.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-intro-final", "input_config": {"file_name": fname}}},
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
        raw = base64.b64decode(part["data"])
        mime = part.get("mimeType", "").lower()
        if "wav" in mime:
            audio, sr = sf.read(io.BytesIO(raw), dtype="float32")
        else:
            audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            sr = 24000
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        audio = dg.trim_silence(audio, sr)
        sf.write(os.path.join(dg.RAW_DIR, f"{key}.wav"), audio, sr)
        print(f"  Salvo: {key}.wav ({len(audio)/sr:.2f}s)", flush=True)

    # Aplica FX epico em 'E teu... mestre!' e FX extra-diabolico na gargalhada
    mestre_fx = os.path.join(dg.FX_DIR, "intro_13_mestre_24k.wav")
    risada_fx = os.path.join(dg.FX_DIR, "intro_13_risada_24k.wav")
    mg.apply_epic_guardian_fx(os.path.join(dg.RAW_DIR, "intro_13_mestre.wav"), mestre_fx, target_sr=SR_HQ, speed_mult=1.0)
    apply_demonic_laugh_fx(os.path.join(dg.RAW_DIR, "intro_13_risada.wav"), risada_fx)

    wm, _ = sf.read(mestre_fx, dtype="float32")
    wr, _ = sf.read(risada_fx, dtype="float32")
    # Garante fade-out suave e limita a risada a uma unica onda continua (max 6.2s)
    loud = np.flatnonzero(np.abs(wr) > 0.004)
    if len(loud):
        wr = wr[:min(len(wr), loud[-1] + int(0.6 * SR_HQ))]
    wr = wr[:int(6.2 * SR_HQ)].copy()
    wr[:int(0.04 * SR_HQ)] *= np.linspace(0.0, 1.0, int(0.04 * SR_HQ), dtype=np.float32)
    nf = min(int(0.55 * SR_HQ), len(wr) // 3)
    wr[-nf:] *= np.linspace(1.0, 0.0, nf, dtype=np.float32)

    # Junta 'E teu... mestre!' + 0.18s pausa + gargalhada diabolica, comecando em 41.80s
    final_seg = np.concatenate([wm, np.zeros(int(0.18 * SR_HQ), dtype=np.float32), wr])
    end_total = 41.80 + len(final_seg) / SR_HQ
    print(f"Final da intro ('E teu... mestre!' + gargalhada): {len(final_seg)/SR_HQ:.2f}s (termina em {end_total:.2f}s)", flush=True)

    TOTAL_SEC = max(49.5, end_total + 0.35)
    timeline_hq = np.zeros(int(TOTAL_SEC * SR_HQ), dtype=np.float32)
    for sid, start_s, _end_s, _text in dg.INTRO_SEGMENTS:
        if sid in ("13a", "13b"):
            continue
        w24, _ = sf.read(os.path.join(dg.FX_DIR, f"intro_{sid}_24k.wav"), dtype="float32")
        if w24.ndim > 1: w24 = w24.mean(axis=1)
        p24 = int(round(start_s * SR_HQ))
        e24 = min(len(timeline_hq), p24 + len(w24))
        timeline_hq[p24:e24] += w24[:e24 - p24]

    p_fin = int(round(41.80 * SR_HQ))
    e_fin = min(len(timeline_hq), p_fin + len(final_seg))
    timeline_hq[p_fin:e_fin] += final_seg[:e_fin - p_fin]

    pk24 = float(np.max(np.abs(timeline_hq)))
    if pk24 > 1e-4: timeline_hq *= (0.93 / pk24)

    hq_path = os.path.join(dg.OUT_DIR, "intro_guardiao_gemini_24k.wav")
    sf.write(hq_path, timeline_hq, SR_HQ)
    shutil.copy2(hq_path, os.path.join(dg.OUT_DIR, "comparacao", "3_intro_DEPOIS_ptbr_gemini.wav"))

    # Grava patch/introsnd.dat a 22.2 kHz
    n22 = int(round(len(timeline_hq) * 22222.22 / SR_HQ))
    tl22 = np.interp(np.linspace(0, len(timeline_hq) - 1, n22), np.arange(len(timeline_hq)), timeline_hq).astype(np.float32)
    tmp22 = os.path.join(dg.OUT_DIR, "intro_22k_tmp.wav")
    sf.write(tmp22, tl22, 22222)
    voc_bytes = dg.wav_to_voc_bytes(tmp22, sr_byte=211)
    os.remove(tmp22)
    out_intro = os.path.join(dg.PATCH_DIR, "introsnd.dat")
    open(out_intro, "wb").write(voc_bytes)
    print(f"Gravado {out_intro} ({len(voc_bytes)} bytes, {TOTAL_SEC:.2f}s)!", flush=True)

    # Whisper check rapido em 'E teu... mestre!' para garantir singular perfeito
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    n16 = int(len(wm) * 16000 / SR_HQ)
    w16 = np.interp(np.linspace(0, len(wm) - 1, n16), np.arange(len(wm)), wm).astype(np.float32)
    inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
    with torch.no_grad():
        ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=60, task="transcribe")
    print("Whisper check [intro_13_mestre]:", proc.batch_decode(ids, skip_special_tokens=True)[0].strip(), flush=True)


if __name__ == "__main__":
    main()
