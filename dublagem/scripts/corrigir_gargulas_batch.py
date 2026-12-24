"""Regenera via Batch API todas as falas de Gargulas em que o Gemini TTS 'corrigiu'
os verbos no infinitivo ('Ser...', 'Estar...', 'Ter...', 'Ver...', 'Querer...', etc.),
usando instrucao de leitura literal, reempacota em 1.25x e revalida com Whisper GPU.
"""
import base64, io, json, os, re, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

GARG_TAG = "[português do Brasil, fala de monstro gárgula, leia literalmente cada palavra sem corrigir verbos no infinitivo]"


def main():
    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))
    chk = json.load(open(os.path.join(fix.GEM_DIR, "checkup_gargulas.json"), encoding="utf-8"))

    # Filtra todos os clipes sinalizados com infinitivo alterado (exceto puro homofono 'haver'->'a ver' sem outra alteracao)
    target_files = set()
    for it in chk["flagged"]:
        mi = it.get("missing_inf", [])
        hyp_low = it.get("hyp", "").lower()
        if mi == ["haver"] and "a ver" in hyp_low and it.get("wer", 0) < 0.4:
            continue
        if mi or it.get("wer", 0) >= 0.45:
            target_files.add(it["file"])

    target_clips = [c for c in job["clips"] if f"{c['file']}.ogg" in target_files]
    pids_to_regen = {}
    for c in target_clips:
        for p in c["parts"]:
            if p["kind"] == "speech":
                pids_to_regen[p["id"]] = (str(p["voice"]), p["text"])

    print(f"Clipes de Gargulas selecionados: {len(target_clips)} | PIDs unicos: {len(pids_to_regen)}", flush=True)

    reqs = []
    manifest = {}
    for pid, (vid, raw_text) in pids_to_regen.items():
        voice_name = cast_map.get(vid, ["Orus", "homem calmo"])[0]
        clean = fix.clean_text_for_fix(raw_text)
        chunks = fix.split_long(clean, max_chars=130)
        manifest[pid] = len(chunks)
        for ci, ch in enumerate(chunks):
            key = f"{pid}__{ci}" if len(chunks) > 1 else pid
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"{GARG_TAG} {ch}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                        },
                    },
                },
            })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_fix_gargulas.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote ({len(reqs)} requisicoes)...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-fix-gargulas", "input_config": {"file_name": fname}}},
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
        merged = np.concatenate(segs)
        sf.write(os.path.join(fix.PARTS_WAV_DIR, f"{pid}.wav"), merged, sr_final)

    affected_clips = [
        c for c in job["clips"]
        if not c["file"].startswith("bark_")
        and any(p["kind"] == "speech" and p["id"] in pids_to_regen for p in c["parts"])
    ]
    print(f"Reempacotando {len(affected_clips)} clipes .ogg a {fix.SPEED}x...", flush=True)
    for c in affected_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(fix.PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        fix.pack_ogg(wavs, out_ogg, speed=fix.SPEED)

    print("Revalidando com checkup_gargulas.py...", flush=True)
    import checkup_gargulas
    checkup_gargulas.main()


if __name__ == "__main__":
    main()
