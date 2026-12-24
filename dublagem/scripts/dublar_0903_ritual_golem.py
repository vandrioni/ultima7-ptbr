"""Gera via Batch API as 2 falas do ritual dos Golens em Forge of Virtue (0x710 e 0x714,
passadas pela funcao 0903) para TODOS os 9 companheiros do grupo (faces 1,2,3,4,5,7,8,9,10),
com hashes exatos (0903_003c/0052_0_<hash>@<face>.ogg) a 1.25x, e valida no Whisper.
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

COMPANIONS = [
    (1, "Enceladus", "bardo idoso caloroso"),
    (2, "Puck", "garoto animado"),
    (3, "Charon", "patrulheiro calmo e irônico"),
    (4, "Alnilam", "cavaleiro jovial e firme"),
    (5, "Sulafat", "druidesa calorosa e sábia"),
    (7, "Achird", "espadachim confiante"),
    (8, "Kore", "mulher prática e enérgica"),
    (9, "Vindemiatrix", "pastora gentil e serena"),
    (10, "Schedar", "patrulheiro grave e cortês"),
]

LINES = [
    (
        "coracao_tomo",
        "De acordo com o tomo, um coração será necessário para realizar este ritual.",
        [
            "@De acordo com o tomo, um 'coração' será necessário para realizar este ritual.@",
            "\"De acordo com o tomo, um 'coração' será necessário para realizar este ritual.\"",
        ],
    ),
    (
        "coracao_adjhar",
        "Ele entregou o próprio coração... para que Adjhar pudesse viver! Bem, sem querer ser mórbido, mas suponho que o encantamento deva funcionar agora.",
        [
            "@Ele entregou o próprio coração... para que Adjhar pudesse viver!* Bem, sem querer ser mórbido, mas suponho que o encantamento deva funcionar agora.@",
            "\"Ele entregou o próprio coração... para que Adjhar pudesse viver! Bem, sem querer ser mórbido, mas suponho que o encantamento deva funcionar agora.\"",
            "\"Ele entregou o próprio coração... para que Adjhar pudesse viver!* Bem, sem querer ser mórbido, mas suponho que o encantamento deva funcionar agora.\"",
        ],
    ),
]


def main():
    api_key = fix.get_api_key()
    reqs = []
    meta_map = {}
    for lid, speak_txt, raw_forms in LINES:
        hashes = {f"{text_hash(r):08x}" for r in raw_forms}
        for face, voice, tag in COMPANIONS:
            key = f"{lid}_f{face}"
            meta_map[key] = (face, voice, hashes, speak_txt)
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"[português do Brasil, {tag}] {speak_txt}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                        },
                    },
                },
            })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_0903_ritual.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote ({len(reqs)} falas: 2 frases x 9 companheiros)...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-0903-ritual", "input_config": {"file_name": fname}}},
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

    samples = []
    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        key = item["key"]
        face, voice, hashes, ref = meta_map[key]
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
        wp = os.path.join(fix.PARTS_WAV_DIR, f"0903_{key}.wav")
        sf.write(wp, audio, sr)
        first_fn = None
        for off in ("003c", "0052"):
            for h in hashes:
                fn = f"0903_{off}_0_{h}@{face}.ogg"
                fix.pack_ogg([wp], os.path.join(fix.PACK_DIR, fn), speed=1.25)
                if first_fn is None:
                    first_fn = fn
        samples.append((key, voice, first_fn))

    # Whisper check rapido
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for key, voice, fn in sorted(samples):
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1: w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe")
        print(f"  [{key:18s} {voice:12s}] ({len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)
    print("CONCLUIDO!", flush=True)


if __name__ == "__main__":
    main()
