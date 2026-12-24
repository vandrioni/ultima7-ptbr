import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf
import torch
from scipy.signal import resample_poly
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import si_batch_dialogos as sib

PARTS_WAV_SI = r"C:\Games\Ultima\voz_pt\gemini_si\parts_wav"
PACK_SI = r"C:\Games\Ultima\voz_pt\pacote_serpentisle"
GEM_SI = r"C:\Games\Ultima\voz_pt\gemini_si"

PID = "gen_0e6bea26e4d6b4"
FN = "0499_010f_0.ogg"
VOICE = "Rasalgethi"
TEXT = "Fera cruel! Este Dragão de Gelo é mãe protegendo filhotes."

api_key = fix.get_api_key()
jsonl_path = os.path.join(GEM_SI, "si_fix_1_genero.jsonl")
req = {
    "key": PID,
    "request": {
        "contents": [{"parts": [{"text": f"[português do Brasil] {TEXT}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}},
        },
    },
}
with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(req, ensure_ascii=False) + "\n")

fname = bg.upload_jsonl(api_key, jsonl_path)
r = requests.post(
    f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
    headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
    json={"batch": {"display_name": "u7-si-fix-gilwoyai", "input_config": {"file_name": fname}}},
    timeout=90,
)
r.raise_for_status()
bname = r.json()["name"]
print(f"Lote 1-item enviado: {bname}", flush=True)

while True:
    sr_resp = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{bname}",
        headers={"x-goog-api-key": api_key},
        timeout=60,
    )
    sr_resp.raise_for_status()
    body = sr_resp.json()
    meta = body.get("metadata", body)
    st = meta.get("state", "UNKNOWN")
    if st == "BATCH_STATE_SUCCEEDED":
        out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
        dl = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
            headers={"x-goog-api-key": api_key},
            timeout=120,
        )
        dl.raise_for_status()
        item = json.loads(dl.text.strip().splitlines()[0])
        part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw_b = base64.b64decode(part["data"])
        mime = part.get("mimeType", "").lower()
        if "wav" in mime:
            audio, sr = sf.read(io.BytesIO(raw_b), dtype="float32")
        else:
            audio = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
            sr = 24000
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        wp = os.path.join(PARTS_WAV_SI, f"{PID}.wav")
        sf.write(wp, audio, sr)
        sib.pack_clip_ogg(wp, os.path.join(PACK_SI, FN), fx="normal", speed=1.25)
        print(f"Regerado e empacotado: {FN} ({len(audio)/sr:.2f}s)", flush=True)
        break
    if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
        raise RuntimeError(f"Batch falhou: {st}")
    print(f"  [{time.strftime('%H:%M:%S')}] {st}", flush=True)
    time.sleep(15)

# Whisper verify BOTH fixed clips
device = "cuda:0" if torch.cuda.is_available() else "cpu"
dtype = torch.float16 if torch.cuda.is_available() else torch.float32
model = AutoModelForSpeechSeq2Seq.from_pretrained("openai/whisper-large-v3-turbo", dtype=dtype, low_cpu_mem_usage=True).to(device)
proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
forced_ids = proc.get_decoder_prompt_ids(language="portuguese", task="transcribe")

CHECKS = [
    ("gen_35002f0479c65a", "040e_0349_0.ogg",
     "Foi Stefano quem roubou minhas meias da casa de Torrissio na tentativa de nos chantagear por causa do nosso caso."),
    (PID, FN, TEXT),
]
for pid, fn, text in CHECKS:
    wp = os.path.join(PARTS_WAV_SI, f"{pid}.wav")
    a, sr = sf.read(wp, dtype="float32")
    a16 = resample_poly(a, 2, 3).astype(np.float32) if sr == 24000 else a
    feats = proc(a16, sampling_rate=16000, return_tensors="pt").input_features.to(device=device, dtype=dtype)
    with torch.inference_mode():
        ids = model.generate(feats, forced_decoder_ids=forced_ids, max_new_tokens=160)
    hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
    print(f"[WHISPER OK] {fn}:\n  REF: {text}\n  HYP: {hyp}", flush=True)
