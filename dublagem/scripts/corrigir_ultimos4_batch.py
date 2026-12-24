"""Corrige os 4 ultimos clipes teimosos via mini-lote Batch API, reempacota a 1.25x e revalida com Whisper."""
import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

OVERRIDES = {
    "c70f5d20d14feec4": ("Schedar", "[português do Brasil, voz calma de personagem] Queres que eu espere aqui, ou devo ir para casa?"),
    "77051b028f185a1a": ("Pulcherrima", "[português do Brasil] O meu nome é Chón."),
    "84cb821967091d7d": ("Charon", "[português do Brasil] Ah. Ser uma pena. Dizer-te que Terégus queria saber como ele estava."),
    "162102dff8d2cdcc": ("Sadachbia", "[português do Brasil] Tu não tens espaço para o jarro."),
}
FILES = [
    "040a_0865_0.ogg",
    "043b_00ae_0.ogg",
    "04b4_017d_0.ogg",
    "04b0_0148_0.ogg",
]

def main():
    api_key = fix.get_api_key()
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))
    reqs = []
    for pid, (voice, text) in OVERRIDES.items():
        reqs.append({
            "key": pid,
            "request": {
                "contents": [{"parts": [{"text": text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                    },
                },
            },
        })
    jsonl_path = os.path.join(fix.GEM_DIR, "bg_fix_last4.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-fix-last4", "input_config": {"file_name": fname}}},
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
        pid = item["key"]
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
        sf.write(os.path.join(fix.PARTS_WAV_DIR, f"{pid}.wav"), audio, sr)

    target_clips = [c for c in job["clips"] if f"{c['file']}.ogg" in set(FILES)]
    for c in target_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(fix.PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        fix.pack_ogg(wavs, out_ogg, speed=fix.SPEED)

    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for c in target_clips:
        fn = f"{c['file']}.ogg"
        wav, sr = sf.read(os.path.join(fix.PACK_DIR, fn.replace("/", os.sep)), dtype="float32")
        if wav.ndim > 1:
            wav = wav.mean(axis=1)
        if sr != 16000:
            n_out = int(len(wav) * 16000 / sr)
            wav = np.interp(np.linspace(0, len(wav) - 1, n_out), np.arange(len(wav)), wav).astype(np.float32)
        inputs = proc(wav, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inputs.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        ref = " ".join(p["text"] for p in c["parts"] if p["kind"] == "speech")
        print(f"  [{fn}] ({len(wav)/16000:.2f}s) REF: {ref} | HYP: {hyp}", flush=True)

if __name__ == "__main__":
    main()
