"""Regenera os ~41 clipes com defeitos reais detectados no checkup_blackgate.json
usando Gemini 3.8 Flash TTS (synchronous com pacing de 6.2s para Tier 1 10 RPM),
empacota em 1.25x no pacote_blackgate e revalida todos com Whisper GPU.
"""
import base64, io, json, os, re, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
GEM_DIR = os.path.join(VOZ_PT, "gemini")
PARTS_WAV_DIR = os.path.join(GEM_DIR, "parts_wav")
CAST_MAP_PATH = os.path.join(GEM_DIR, "cast_gemini_map.json")
ENV_PATH = os.path.join(VOZ_PT, ".env")

MODEL = "gemini-3.8-flash-tts"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SPEED = 1.25

TARGET_FILES = [
    # 1. Vazamento de prompt (3)
    "0426_0180_0.ogg",
    "048a_0156_0.ogg",
    "08cf_0050_0.ogg",
    # 2. Alucinacoes / falas inventadas / sentido trocado (19)
    "08cd_01eb_0@179.ogg",
    "0899_0223_0@38.ogg",
    "08b4_0077_0_ece297f9@23.ogg",
    "0946_013b_0@52.ogg",
    "04a3_02f9_0.ogg",
    "040a_06d6_0.ogg",
    "04e6_0198_0.ogg",
    "042f_0106_0.ogg",
    "08df_0029_0.ogg",
    "040a_0865_0.ogg",
    "04ac_0553_0.ogg",
    "08a2_008b_0@159.ogg",
    "04ba_004f_0.ogg",
    "0897_016c_0@55.ogg",
    "0898_01f8_0@55.ogg",
    "04b4_017d_0.ogg",
    "04e7_00b2_0.ogg",
    "0899_0212_0@38.ogg",
    "08e3_0113_0@59.ogg",
    # 3. Loops / repeticoes (2)
    "0919_003d_0@16.ogg",
    "0919_004b_0@16.ogg",
    # 4. Cortes / chiado / gagueira travada (5)
    "04ef_0138_0.ogg",
    "04f3_0233_0.ogg",
    "0403_0158_0.ogg",
    "0404_03d6_0.ogg",
    "049e_00e2_0.ogg",
    # 5. Idioma errado / palavras comidas ou distorcidas (12)
    "040f_0068_0.ogg",
    "043b_00ae_0.ogg",
    "0497_0085_0.ogg",
    "04e2_00e5_0.ogg",
    "045d_00a5_0_2983bce5.ogg",
    "0490_011e_0.ogg",
    "0497_014b_1.ogg",
    "0401_01c7_0_b3b37eee.ogg",
    "04b0_0148_0.ogg",
    "0413_007f_0.ogg",
    "04e8_0052_0.ogg",
    "04f1_0078_0.ogg",
]

NUMS_PT = {
    "10": "dez", "12": "doze", "15": "quinze", "20": "vinte", "25": "vinte e cinco",
    "30": "trinta", "40": "quarenta", "50": "cinquenta", "60": "sessenta",
    "75": "setenta e cinco", "80": "oitenta", "100": "cem", "120": "cento e vinte",
    "150": "cento e cinquenta", "200": "duzentos", "300": "trezentos",
    "400": "quatrocentos", "500": "quinhentos",
}


def get_api_key():
    env = open(ENV_PATH, encoding="utf-8-sig").read()
    return re.search(r"^GEMINI_API_KEY=(.*)$", env, re.M).group(1).strip()


def clean_text_for_fix(text):
    t = re.sub(r"\bBritannia\b", "Britânia", text)
    t = re.sub(r"\b(\d+)\b", lambda m: NUMS_PT.get(m.group(1), m.group(1)), t)
    # Evita chiado infinito em "Shhhhhh!"
    t = re.sub(r"\bShh+[!.]*", "Psiu!", t, flags=re.I)
    # Limpa gagueira extrema que travou o modelo ("iririrmão", "TTTolemac", "ccconfio")
    t = re.sub(r"\biririrmão\b", "irmão", t, flags=re.I)
    t = re.sub(r"\b([A-Za-z])\1{2,}", r"\1", t)
    return t.strip()


def split_long(text, max_chars=130):
    if len(text) <= max_chars:
        return [text]
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks, cur = [], ""
    for s in sents:
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def synth_chunk(api_key, voice_name, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    prompt = f"[português do Brasil] {text}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
            },
        },
    }
    for attempt in range(4):
        r = requests.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=90,
        )
        if r.status_code == 200:
            data = r.json()
            part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw = base64.b64decode(part["data"])
            mime = part.get("mimeType", "").lower()
            if "wav" in mime:
                audio, sr = sf.read(io.BytesIO(raw), dtype="float32")
            else:
                audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                sr = 24000
            if audio.ndim > 1:
                audio = audio.mean(axis=1)
            return audio, sr
        if r.status_code in (429, 500, 503):
            wait = 15 * (attempt + 1)
            print(f"    HTTP {r.status_code} ({r.text[:160].replace(chr(10),' ')}), aguardando {wait}s...", flush=True)
            time.sleep(wait)
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    raise RuntimeError("Falha apos 4 tentativas")


def pack_ogg(wav_paths, out_ogg, speed=SPEED):
    arrays = []
    sr_out = 24000
    for idx, wp in enumerate(wav_paths):
        a, sr = sf.read(wp, dtype="float32")
        if a.ndim > 1:
            a = a.mean(axis=1)
        sr_out = sr
        if idx > 0:
            arrays.append(np.zeros(int(sr * 0.20), dtype=np.float32))
        arrays.append(a)
    full = np.concatenate(arrays)
    tmp_wav = out_ogg + ".tmp.wav"
    sf.write(tmp_wav, full, sr_out)
    os.makedirs(os.path.dirname(out_ogg), exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-loglevel", "error",
        "-i", tmp_wav,
        "-filter:a", f"atempo={speed}",
        "-c:a", "libvorbis", "-q:a", "5",
        out_ogg,
    ]
    subprocess.run(cmd, check=True)
    os.remove(tmp_wav)


def main():
    api_key = get_api_key()
    cast_map = json.load(open(CAST_MAP_PATH, encoding="utf-8"))
    job = json.load(open(os.path.join(WORK, "job.json"), encoding="utf-8"))

    target_set = set(TARGET_FILES)
    target_clips = [c for c in job["clips"] if f"{c['file']}.ogg" in target_set]
    print(f"Clipes alvo encontrados no job.json: {len(target_clips)}/{len(TARGET_FILES)}", flush=True)

    # Coleta PIDs unicos a regenerar
    pids_to_regen = {}  # pid -> (voice_id, text)
    for c in target_clips:
        for p in c["parts"]:
            if p["kind"] == "speech":
                pids_to_regen[p["id"]] = (str(p["voice"]), p["text"])

    print(f"PIDs unicos a regenerar: {len(pids_to_regen)}", flush=True)

    t0 = time.time()
    cutoff_ts = t0 - 1200  # pula os ja regerados nos ultimos 20 min
    done = 0
    for pid, (vid, raw_text) in pids_to_regen.items():
        done += 1
        out_wav = os.path.join(PARTS_WAV_DIR, f"{pid}.wav")
        if os.path.exists(out_wav) and os.path.getmtime(out_wav) > cutoff_ts:
            print(f"[{done}/{len(pids_to_regen)}] pid={pid} ja regerado recentemente, pulando.", flush=True)
            continue
        voice_name = cast_map.get(vid, ["Orus", "homem calmo"])[0]
        clean = clean_text_for_fix(raw_text)
        chunks = split_long(clean, max_chars=130)
        print(f"[{done}/{len(pids_to_regen)}] pid={pid} voice={voice_name} ({len(chunks)} bloco(s)): {clean[:75]}", flush=True)
        seg_audios = []
        sr_final = 24000
        for ci, ch in enumerate(chunks):
            audio, sr = synth_chunk(api_key, voice_name, ch)
            sr_final = sr
            if ci > 0:
                seg_audios.append(np.zeros(int(sr * 0.16), dtype=np.float32))
            seg_audios.append(audio)
            time.sleep(6.5)
        merged = np.concatenate(seg_audios)
        sf.write(out_wav, merged, sr_final)

    # Reempacota todos os clipes do jogo que usam qualquer um desses PIDs
    affected_clips = [
        c for c in job["clips"]
        if not c["file"].startswith("bark_")
        and any(p["kind"] == "speech" and p["id"] in pids_to_regen for p in c["parts"])
    ]
    print(f"\nReempacotando {len(affected_clips)} clipes .ogg a {SPEED}x...", flush=True)
    for c in affected_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        pack_ogg(wavs, out_ogg, speed=SPEED)

    print(f"Regeneracao e empacotamento concluidos em {time.time()-t0:.1f}s!", flush=True)

    # Revalidacao rapida com Whisper GPU nos clipes corrigidos
    print("\nRevalidando os clipes corrigidos com Whisper large-v3-turbo...", flush=True)
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    model_id = "openai/whisper-large-v3-turbo"
    proc = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        model_id, dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()

    results = []
    for c in target_clips:
        fn = f"{c['file']}.ogg"
        ogg_path = os.path.join(PACK_DIR, fn.replace("/", os.sep))
        wav, sr = sf.read(ogg_path, dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        if sr != 16000:
            # resample linear simples
            n_out = int(len(wav) * 16000 / sr)
            wav = np.interp(np.linspace(0, len(wav) - 1, n_out), np.arange(len(wav)), wav).astype(np.float32)
        inputs = proc(wav, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(
                inputs.input_features.to("cuda", dtype=torch.float16),
                max_new_tokens=220,
                task="transcribe",
            )
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        ref = " ".join(p["text"] for p in c["parts"] if p["kind"] == "speech")
        dur = round(len(wav) / 16000.0, 2)
        results.append({"file": fn, "dur": dur, "ref": ref, "hyp": hyp})
        print(f"  [{fn}] ({dur}s)", flush=True)
        print(f"     REF: {ref}", flush=True)
        print(f"     HYP: {hyp}", flush=True)

    out_json = os.path.join(GEM_DIR, "recheck_defeitos_blackgate.json")
    json.dump(results, open(out_json, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"\nRelatorio salvo em {out_json}", flush=True)


if __name__ == "__main__":
    main()
