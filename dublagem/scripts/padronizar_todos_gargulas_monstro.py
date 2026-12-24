"""Padroniza TODOS os 25 Gargulas de Ultima VII: The Black Gate (526 clipes) com o timbre
monstruoso/gutural ('fala de monstro gárgula') mantendo os verbos no infinitivo,
em 1 unico lote da Batch API, reempacota em 1.25x e revalida com checkup_gargulas.py.
"""
import base64, io, json, os, sys, time
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

MONSTER_TAG = "[português do Brasil, fala de monstro gárgula, leia literalmente cada palavra sem corrigir verbos no infinitivo]"


def main():
    api_key = fix.get_api_key()
    cast_map = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
    job = json.load(open(os.path.join(fix.WORK, "job.json"), encoding="utf-8"))
    chk = json.load(open(os.path.join(fix.GEM_DIR, "checkup_gargulas.json"), encoding="utf-8"))

    garg_voices = set(chk["voices"].keys())
    print(f"Total de vozes de Gargulas: {len(garg_voices)}", flush=True)

    # Coleta todos os clipes e PIDs unicos dos 25 Gargulas
    garg_clips = [
        c for c in job["clips"]
        if not c["file"].startswith("bark_")
        and any(p["kind"] == "speech" and str(p.get("voice")) in garg_voices for p in c["parts"])
    ]
    pids_all = {}
    for c in garg_clips:
        for p in c["parts"]:
            if p["kind"] == "speech" and str(p.get("voice")) in garg_voices:
                pids_all[p["id"]] = (str(p["voice"]), p["text"])

    # Reaproveita os PIDs que JA foram gerados com MONSTER_TAG em bg_fix_gargulas.jsonl
    # (exceto Teregus 183 e Sarpling 188 que foram sobrescritos depois com tom calmo!)
    already_monster = set()
    garg_jsonl = os.path.join(fix.GEM_DIR, "bg_fix_gargulas.jsonl")
    if os.path.exists(garg_jsonl):
        for line in open(garg_jsonl, encoding="utf-8"):
            if not line.strip():
                continue
            k = json.loads(line)["key"].split("__")[0]
            vid = pids_all.get(k, (None, None))[0]
            if vid and vid not in ("183", "188"):
                already_monster.add(k)

    # Tambem exclui os 8 que foram sobrescritos no corrigir_gargulas_ultimos8 com outra tag
    ult8_files = {
        "04db_0106_0.ogg", "04b4_01f5_0.ogg", "04b7_01f9_2.ogg", "04d8_01e2_0.ogg",
        "084c_01e0_0@219.ogg", "04db_0133_0.ogg", "089c_0110_0@181.ogg", "0841_00d9_0@215.ogg",
    }
    for c in garg_clips:
        if f"{c['file']}.ogg" in ult8_files:
            for p in c["parts"]:
                if p["kind"] == "speech":
                    already_monster.discard(p["id"])

    pids_to_gen = {pid: v for pid, v in pids_all.items() if pid not in already_monster}
    print(f"Clipes de Gargulas: {len(garg_clips)} | PIDs totais: {len(pids_all)} | Ja monstruosos: {len(already_monster)} | A gerar: {len(pids_to_gen)}", flush=True)

    reqs = []
    manifest = {}
    for pid, (vid, raw_text) in pids_to_gen.items():
        voice_name = cast_map.get(vid, ["Orus", "homem calmo"])[0]
        clean = fix.clean_text_for_fix(raw_text)
        chunks = fix.split_long(clean, max_chars=130)
        manifest[pid] = len(chunks)
        for ci, ch in enumerate(chunks):
            key = f"{pid}__{ci}" if len(chunks) > 1 else pid
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"{MONSTER_TAG} {ch}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                        },
                    },
                },
            })

    jsonl_path = os.path.join(fix.GEM_DIR, "bg_todos_gargulas_monstro.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote unico ({len(reqs)} requisicoes)...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-todos-gargulas-monstro", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    batch_name = r.json()["name"]
    print(f"Batch enviado: {batch_name}", flush=True)

    out_file = None
    while True:
        time.sleep(20)
        sr_resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{batch_name}",
            headers={"x-goog-api-key": api_key},
            timeout=60,
        )
        sr_resp.raise_for_status()
        body = sr_resp.json()
        meta = body.get("metadata", body)
        st = meta.get("state")
        stats = meta.get("batchStats", {})
        print(f"  Status: {st} | {json.dumps(stats)}", flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st} {meta}")

    dl = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
        headers={"x-goog-api-key": api_key},
        timeout=300,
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

    print(f"Reempacotando todos os {len(garg_clips)} clipes de Gargulas a 1.25x...", flush=True)
    for c in garg_clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        wavs = [os.path.join(fix.PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        out_ogg = os.path.join(fix.PACK_DIR, f"{c['file']}.ogg".replace("/", os.sep))
        fix.pack_ogg(wavs, out_ogg, speed=1.25)

    print("Revalidando todos os 526 clipes de Gargulas com Whisper...", flush=True)
    import checkup_gargulas
    checkup_gargulas.main()


if __name__ == "__main__":
    main()
