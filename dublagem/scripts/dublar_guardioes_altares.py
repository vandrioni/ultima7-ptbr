"""Redubla todos os 22 clipes dos Guardioes dos Altares da Verdade, Amor e Coragem (face 287)
de voz feminina (Sulafat) para voz MASCULINA nobre, solene e imponente (Orus) via Batch API,
aplica eco sagrado de templo a 1.25x e valida no Whisper.
"""
import base64, io, json, os, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "Orus"
TAG = "[português do Brasil, voz masculina nobre, solene, calma e imponente]"


def pack_shrine_ogg(wav_paths, out_ogg, speed=1.25):
    arrays, sr_out = [], 24000
    for idx, wp in enumerate(wav_paths):
        a, sr = sf.read(wp, dtype="float32")
        if a.ndim > 1:
            a = a.mean(axis=1)
        sr_out = sr
        if idx > 0:
            arrays.append(np.zeros(int(sr * 0.20), dtype="float32"))
        arrays.append(a)
    tmp_wav = out_ogg + ".tmp.wav"
    sf.write(tmp_wav, np.concatenate(arrays), sr_out)

    # Voz masculina solene + leve eco sagrado de templo/estatua (100% clara a 1.25x)
    p_main = 0.94
    fc = (
        f"[0:a]asetrate={sr_out}*{p_main},aresample={sr_out},atempo={(1.0/p_main)*speed:.4f},"
        f"equalizer=f=110:t=q:w=1.2:g=3.0,"
        f"aecho=0.86:0.84:45|100:0.24|0.12,"
        f"apad=pad_dur=0.20,"
        f"alimiter=limit=0.92[out]"
    )
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-i", tmp_wav, "-filter_complex", fc, "-map", "[out]",
        "-c:a", "libvorbis", "-q:a", "5", out_ogg,
    ], check=True)
    os.remove(tmp_wav)


def main():
    api_key = fix.get_api_key()
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))

    s_clips = [
        c for c in job["clips"]
        if not c["file"].startswith("bark_")
        and any(p["kind"] == "speech" and str(p.get("voice")) == "287" for p in c["parts"])
    ]
    pids = {}
    for c in s_clips:
        for p in c["parts"]:
            if p["kind"] == "speech" and str(p.get("voice")) == "287":
                pids[p["id"]] = p["text"]

    print(f"Guardioes dos Altares (face 287): {len(s_clips)} clipes, {len(pids)} PIDs unicos", flush=True)

    reqs = []
    manifest = {}
    for pid, raw_text in pids.items():
        clean = fix.clean_text_for_fix(raw_text)
        chunks = fix.split_long(clean, max_chars=130)
        manifest[pid] = len(chunks)
        for ci, ch in enumerate(chunks):
            key = f"{pid}__{ci}" if len(chunks) > 1 else pid
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"{TAG} {ch}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
                        },
                    },
                },
            })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_guardioes_altares.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote ({len(reqs)} requisicoes, voz {VOICE})...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-guardioes-altares", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    batch_name = r.json()["name"]
    print(f"Batch enviado: {batch_name}", flush=True)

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
        print(f"  Status: {st}", flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st} {meta}")

    dl = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
        headers={"x-goog-api-key": api_key},
        timeout=180,
    )
    dl.raise_for_status()

    chunk_audios = {}
    sr_final = 24000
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
        sr_final = sr
        chunk_audios[key] = audio

    for pid, n_chunks in manifest.items():
        segs = []
        for ci in range(n_chunks):
            key = f"{pid}__{ci}" if n_chunks > 1 else pid
            if ci > 0:
                segs.append(np.zeros(int(sr_final * 0.16), dtype=np.float32))
            segs.append(chunk_audios[key])
        sf.write(os.path.join(fix.PARTS_WAV_DIR, f"{pid}.wav"), np.concatenate(segs), sr_final)

    print(f"Empacotando {len(s_clips)} clipes dos Guardioes dos Altares (masculino solene) a 1.25x...", flush=True)
    for c in s_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(fix.PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        pack_shrine_ogg(wavs, out_ogg, speed=1.25)

    # Whisper check rapido
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    import checkup_blackgate as cb

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    alerts = 0
    for c in s_clips:
        fn = f"{c['file']}.ogg"
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1: w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=200, task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        ref = " ".join(p["text"] for p in c["parts"] if p["kind"] == "speech")
        we = cb.wer(ref, hyp)
        if we >= 0.35 or cb.PROMPT_LEAK_RE.search(cb.norm_str(hyp)):
            alerts += 1
            print(f"  ALERTA [{fn}] wer={we:.2f} | REF: {ref[:75]} | HYP: {hyp[:90]}", flush=True)
    print(f"CONCLUIDO! {len(s_clips)} clipes dos Guardioes dos Altares atualizados (alertas={alerts}).", flush=True)


if __name__ == "__main__":
    main()
