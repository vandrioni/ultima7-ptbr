"""Gera via Batch API todas as ~57 paginas de dialogo silenciosas que faltavam por causa de
quebra de pagina (~~) no meio das aspas (sem aspa de abertura na 2a pagina), incluindo
Brion (04f8_0352_0.ogg), Tseramed, Lord British, Batlin, Erethian/Wilbur, Mordra, Balayna,
Tobias, Wench, Wislem, cantores da Irmandade, etc. Empacota tudo a 1.25x e valida no Whisper.
"""
import base64, io, json, os, re, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

# Narracoes puras com aspa solta no final (NAO devem ser dubladas)
SKIP_IDS = {
    "03f7_006b_0",
    "0436_0068_1",
    "049a_0284_1",
    "06f5_0040_0",
    "087c_0072_0",
    "0890_01a0_0",
    "0890_01fb_0",
    "04ca_01ac_0",  # tem variavel {0} dinamica
    "04e2_0160_0",  # tem variavel {0} dinamica
}


def main():
    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    d = json.load(open(os.path.join(fix.WORK, "lines.json"), encoding="utf-8"))
    chk_g = json.load(open(os.path.join(fix.GEM_DIR, "checkup_gargulas.json"), encoding="utf-8"))
    garg_voices = set(chk_g["voices"].keys())

    Q = chr(34)
    targets = []
    for x in d["lines"]:
        mid = x["id"]
        if mid in SKIP_IDS:
            continue
        t = x.get("text", "").strip()
        parts = x.get("parts", [])
        has_speech = any(p["kind"] == "speech" for p in parts)
        fn = mid + ".ogg"
        if not has_speech and not os.path.exists(os.path.join(fix.PACK_DIR, fn)) and t.endswith(Q) and x.get("face") is not None:
            clean_txt = t.rstrip(Q).strip()
            # Remove hifens de enfase tipo -poderia-
            clean_txt = re.sub(r"-([^\W_][^\W_']*)-", r"\1", clean_txt)
            # Remove crase/aspas simples soltas
            clean_txt = clean_txt.replace("`", "'")
            if "{" in clean_txt:
                continue
            targets.append((mid, str(x["face"]), x.get("speaker"), clean_txt))

    print(f"Total de paginas silenciosas de dialogo a gerar: {len(targets)}", flush=True)

    reqs = []
    manifest = {}
    for mid, vid, spk, raw_text in targets:
        voice_name, tag = cast_map.get(vid, ["Orus", "homem calmo"])
        direction = "[português do Brasil, voz de monstro gárgula]" if vid in garg_voices else f"[português do Brasil, {tag}]"
        clean = fix.clean_text_for_fix(raw_text)
        chunks = fix.split_long(clean, max_chars=130)
        manifest[mid] = len(chunks)
        for ci, ch in enumerate(chunks):
            key = f"{mid}__{ci}" if len(chunks) > 1 else mid
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"{direction} {ch}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                        },
                    },
                },
            })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_sem_aspas.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote ({len(reqs)} requisicoes)...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-sem-aspas", "input_config": {"file_name": fname}}},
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

    for mid, n_chunks in manifest.items():
        segs = []
        for ci in range(n_chunks):
            key = f"{mid}__{ci}" if n_chunks > 1 else mid
            if ci > 0:
                segs.append(np.zeros(int(sr_final * 0.16), dtype=np.float32))
            segs.append(chunk_audios[key])
        wp = os.path.join(fix.PARTS_WAV_DIR, f"{mid}_noquote.wav")
        sf.write(wp, np.concatenate(segs), sr_final)
        fix.pack_ogg([wp], os.path.join(fix.PACK_DIR, f"{mid}.ogg"), speed=1.25)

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
    for mid, vid, spk, ref in targets:
        fn = f"{mid}.ogg"
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1: w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=220, task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        we = cb.wer(ref, hyp)
        if mid == "04f8_0352_0" or we >= 0.35 or cb.PROMPT_LEAK_RE.search(cb.norm_str(hyp)):
            if we >= 0.35 or cb.PROMPT_LEAK_RE.search(cb.norm_str(hyp)):
                alerts += 1
            print(f"  [{fn}] ({spk}, wer={we:.2f}) HYP: {hyp}", flush=True)
    print(f"CONCLUIDO! {len(targets)} clipes gerados e empacotados a 1.25x (alertas={alerts}).", flush=True)


if __name__ == "__main__":
    main()
