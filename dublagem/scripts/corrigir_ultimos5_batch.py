"""Submete os ultimos 5 PIDs pendentes via Batch API (cota separada da API sincrona),
aguarda conclusao, reempacota todos os 41 clipes corrigidos a 1.25x e revalida com Whisper GPU.
"""
import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

def main():
    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))

    target_set = set(fix.TARGET_FILES)
    target_clips = [c for c in job["clips"] if f"{c['file']}.ogg" in target_set]

    pids_to_regen = {}
    for c in target_clips:
        for p in c["parts"]:
            if p["kind"] == "speech":
                pids_to_regen[p["id"]] = (str(p["voice"]), p["text"])

    cutoff_ts = time.time() - 2400  # ultimos 40 min
    pending = {}
    for pid, (vid, raw_text) in pids_to_regen.items():
        out_wav = os.path.join(fix.PARTS_WAV_DIR, f"{pid}.wav")
        if not (os.path.exists(out_wav) and os.path.getmtime(out_wav) > cutoff_ts):
            pending[pid] = (vid, raw_text)

    print(f"Total PIDs alvo: {len(pids_to_regen)} | Pendentes para Batch: {len(pending)}", flush=True)

    if pending:
        reqs = []
        manifest = {}
        for pid, (vid, raw_text) in pending.items():
            voice_name = cast_map.get(vid, ["Orus", "homem calmo"])[0]
            clean = fix.clean_text_for_fix(raw_text)
            chunks = fix.split_long(clean, max_chars=130)
            manifest[pid] = len(chunks)
            for ci, ch in enumerate(chunks):
                key = f"{pid}__{ci}" if len(chunks) > 1 else pid
                print(f"  Batch req [{key}] voice={voice_name}: {ch}", flush=True)
                reqs.append({
                    "key": key,
                    "request": {
                        "contents": [{"parts": [{"text": f"[português do Brasil] {ch}"}]}],
                        "generationConfig": {
                            "responseModalities": ["AUDIO"],
                            "speechConfig": {
                                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                            },
                        },
                    },
                })

        jsonl_path = os.path.join(fix.GEM_DIR, "bg_fix_last5.jsonl")
        with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

        fname = bg.upload_jsonl(api_key, jsonl_path)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent"
        r = requests.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-bg-fix-last5", "input_config": {"file_name": fname}}},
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
            timeout=120,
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
            merged = np.concatenate(segs)
            sf.write(os.path.join(fix.PARTS_WAV_DIR, f"{pid}.wav"), merged, sr_final)
            print(f"  Salvo WAV: {pid}.wav ({len(merged)/sr_final:.2f}s)", flush=True)

    # Reempacota todos os clipes afetados a 1.25x
    affected_clips = [
        c for c in job["clips"]
        if not c["file"].startswith("bark_")
        and any(p["kind"] == "speech" and p["id"] in pids_to_regen for p in c["parts"])
    ]
    print(f"\nReempacotando {len(affected_clips)} clipes .ogg a {fix.SPEED}x...", flush=True)
    for c in affected_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(fix.PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        fix.pack_ogg(wavs, out_ogg, speed=fix.SPEED)

    # Revalidacao Whisper GPU
    print("\nRevalidando os 41 clipes corrigidos com Whisper large-v3-turbo...", flush=True)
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
        ogg_path = os.path.join(fix.PACK_DIR, fn.replace("/", os.sep))
        wav, sr = sf.read(ogg_path, dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        if sr != 16000:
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

    out_json = os.path.join(fix.GEM_DIR, "recheck_defeitos_blackgate.json")
    json.dump(results, open(out_json, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"\nCONCLUIDO! Relatorio salvo em {out_json}", flush=True)


if __name__ == "__main__":
    main()
