"""Gera via Batch API os 16 clipes faltantes / com voz trocada da cena 'apresentar' do Tseramed (func 08f5):
- Iolo: 'Silêncio, Dupre/Shamino/Spark.' (08f5_010b_0_<hash>.ogg)
- Tseramed: 'Saudações, Dupre/Jaana/Sentri/Julia/Katrina.' (08f5_01ab_0_<hash>.ogg)
- Tseramed: 'Que a boa sorte seja tua.', 'Boa saúde para ti.', 'Estás com ótima aparência hoje.' (08f5_01d4_0_<hash>.ogg)
- Dupre, Jaana, Sentri, Julia, Katrina: 'Feliz em fazer tua amizade.' nas vozes corretas (08f5_01e2_0@<face>.ogg)
Empacota tudo em 1.25x no pacote_blackgate e valida no Whisper.
"""
import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
from relit_voices.packplan import text_hash
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

ITEMS = []

# 1. Iolo (face 1, Enceladus) - 08f5_010b_0_<hash>.ogg
for name in ("Dupre", "Shamino", "Spark"):
    raw = f'"Silêncio, {name}."'
    fn = f"08f5_010b_0_{text_hash(raw):08x}.ogg"
    ITEMS.append((fn, "Enceladus", "bardo idoso caloroso", f"Silêncio, {name}."))

# 2. Tseramed (face 10, Schedar) - 08f5_01ab_0_<hash>.ogg
for name in ("Dupre", "Jaana", "Sentri", "Julia", "Katrina"):
    raw = f'"Saudações, {name}."'
    fn = f"08f5_01ab_0_{text_hash(raw):08x}.ogg"
    ITEMS.append((fn, "Schedar", "patrulheiro grave e cortês", f"Saudações, {name}."))

# 3. Tseramed (face 10, Schedar) - 08f5_01d4_0_<hash>.ogg
for greet in ("Que a boa sorte seja tua.", "Boa saúde para ti.", "Estás com ótima aparência hoje."):
    raw = f'"{greet}"'
    fn = f"08f5_01d4_0_{text_hash(raw):08x}.ogg"
    ITEMS.append((fn, "Schedar", "patrulheiro grave e cortês", greet))

# 4. Companheiros respondendo "Feliz em fazer tua amizade." em suas proprias vozes (08f5_01e2_0@<face>.ogg)
COMPANIONS = [
    (4, "Alnilam", "cavaleiro jovial e firme"),          # Dupre
    (5, "Sulafat", "druidesa calorosa e sábia"),         # Jaana
    (7, "Achird", "espadachim confiante"),               # Sentri
    (8, "Kore", "mulher prática e enérgica"),            # Julia
    (9, "Vindemiatrix", "pastora gentil e serena"),      # Katrina
]
for face, voice, tag in COMPANIONS:
    fn = f"08f5_01e2_0@{face}.ogg"
    ITEMS.append((fn, voice, tag, "Feliz em fazer tua amizade."))


def main():
    api_key = fix.get_api_key()
    reqs = []
    for fn, voice, tag, text in ITEMS:
        print(f"  {fn:30s} | {voice:12s} | {text}", flush=True)
        reqs.append({
            "key": fn,
            "request": {
                "contents": [{"parts": [{"text": f"[português do Brasil, {tag}] {text}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                    },
                },
            },
        })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_08f5_apresentar.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-08f5-apresentar", "input_config": {"file_name": fname}}},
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

    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        fn = item["key"]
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
        wp = os.path.join(fix.PARTS_WAV_DIR, fn.replace(".ogg", ".wav"))
        sf.write(wp, audio, sr)
        fix.pack_ogg([wp], os.path.join(fix.PACK_DIR, fn), speed=1.25)

    # Whisper check rapido
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for fn, voice, _tag, ref in ITEMS:
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1: w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=80, task="transcribe")
        print(f"  [{fn}] ({voice}, {len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)
    print("CONCLUIDO!", flush=True)


if __name__ == "__main__":
    main()
