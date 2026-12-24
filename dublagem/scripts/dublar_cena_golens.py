"""Gera via Batch API os 13 clipes da cena dos Golens (0890_01cc_0 completo +
0891_0007_0/2/3 do Adjhar + 'Não quero ser irreverente...' para todos os 9 companheiros via 0903),
empacota em 1.25x no pacote_blackgate e valida no Whisper.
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

IRREV_SPEAK = "Não quero ser irreverente, mas se o assunto não envolvesse morte, seria uma cena engraçada: os dois golens subindo e descendo enquanto cada um passava o coração para o outro..."
IRREV_RAW_FORMS = [
    "@Não quero ser irreverente, mas se o assunto não envolvesse morte, seria uma cena engraçada: os dois golens subindo e descendo enquanto cada um passava o 'coração' para o outro...@",
    "\"Não quero ser irreverente, mas se o assunto não envolvesse morte, seria uma cena engraçada: os dois golens subindo e descendo enquanto cada um passava o 'coração' para o outro...\"",
    "Não quero ser irreverente, mas se o assunto não envolvesse morte, seria uma cena engraçada: os dois golens subindo e descendo enquanto cada um passava o 'coração' para o outro...@",
    "Não quero ser irreverente, mas se o assunto não envolvesse morte, seria uma cena engraçada: os dois golens subindo e descendo enquanto cada um passava o 'coração' para o outro...\"",
]


def main():
    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    adj_voice, adj_tag = cast_map.get("288", ["Orus", "homem grave e firme"])
    print(f"Adjhar (288): {adj_voice} / {adj_tag}", flush=True)

    adj_lines = [
        ("0890_01cc_0", "O pobre Bollux não sabia da Pedra de Castambre. Seu sacrifício foi, talvez, desnecessário. Por acaso te deparaste com a obra de MacCuth, A Pedra de Castambre?"),
        ("0891_0007_0", "É como eu suspeitava. Bollux achou que precisava sacrificar o próprio coração para me devolver a vida."),
        ("0891_0007_2", "O pobre tolo deu a vida dele pela minha. Só posso esperar que eu tivesse feito o mesmo."),
        ("0891_0007_3", "Fazer isso agora, contudo, não ajudaria em nada, pois assim que eu partisse Bollux simplesmente repetiria seu ato."),
    ]

    reqs = []
    meta_map = {}

    for fid, txt in adj_lines:
        meta_map[fid] = ("direct", fid, adj_voice, txt)
        reqs.append({
            "key": fid,
            "request": {
                "contents": [{"parts": [{"text": f"[português do Brasil, {adj_tag}] {txt}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": adj_voice}}},
                },
            },
        })

    irrev_hashes = {f"{text_hash(r):08x}" for r in IRREV_RAW_FORMS}
    for face, voice, tag in COMPANIONS:
        key = f"irrev_f{face}"
        meta_map[key] = ("0903", face, voice, IRREV_SPEAK)
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": f"[português do Brasil, {tag}] {IRREV_SPEAK}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            },
        })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_cena_golens.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote ({len(reqs)} falas)...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-cena-golens", "input_config": {"file_name": fname}}},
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
        kind, target, voice, ref = meta_map[key]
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
        wp = os.path.join(fix.PARTS_WAV_DIR, f"golens_{key}.wav")
        sf.write(wp, audio, sr)
        if kind == "direct":
            fn = f"{target}.ogg"
            fix.pack_ogg([wp], os.path.join(fix.PACK_DIR, fn), speed=1.25)
            samples.append((key, voice, fn))
        else:
            face = target
            first_fn = None
            for off in ("003c", "0052"):
                for h in irrev_hashes:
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
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe")
        print(f"  [{key:14s} {voice:12s}] ({len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)
    print("CONCLUIDO!", flush=True)


if __name__ == "__main__":
    main()
