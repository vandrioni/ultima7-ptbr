"""Gera todas as falas de conversa de Trinsic (14 NPCs, 590 falas unicas, 615 clipes .ogg)
usando a Batch API do Google AI Studio (gemini-3.8-flash-tts, 50% mais barata).

Uso:
  python gemini_batch_trinsic.py submit   # monta o JSONL, sobe na File API e inicia o lote
  python gemini_batch_trinsic.py status   # consulta o andamento do lote
  python gemini_batch_trinsic.py collect  # baixa os audios prontos e empacota pacote_blackgate
"""
import base64, io, json, os, re, sys, time
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
GEM_DIR = os.path.join(VOZ_PT, "gemini")
PARTS_WAV_DIR = os.path.join(GEM_DIR, "parts_wav")
JSONL_PATH = os.path.join(GEM_DIR, "trinsic_batch_input.jsonl")
STATE_PATH = os.path.join(GEM_DIR, "trinsic_batch_state.json")
ENV_PATH = os.path.join(VOZ_PT, ".env")

MODEL = "gemini-3.8-flash-tts"
TRINSIC_FACES = {1, 2, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 236}

# Mapeamento dos 14 NPCs de Trinsic para vozes distintas do Gemini 3.8 TTS + direcao em PT-BR:
TRINSIC_CAST = {
    "1": ("Enceladus", "warm, gravelly elderly Brazilian Portuguese bard in his seventies, gentle human breaths, expressive storyteller"),
    "2": ("Puck", "eager, bright twelve-year-old Brazilian boy, energetic, slightly cocky, natural Brazilian Portuguese"),
    "11": ("Fenrir", "nervous, distraught middle-aged Brazilian stable keeper, rough rural tone, slightly breathless and shaken"),
    "12": ("Orus", "composed, authoritative Brazilian mayor in his fifties, crisp, serious and businesslike, Brazilian Portuguese"),
    "13": ("Zubenelgenubi", "earnest young Brazilian town guard in his twenties, slightly dazed and sincere, natural Brazilian Portuguese"),
    "14": ("Algenib", "gruff, deep-voiced Brazilian gate guard in his forties, stern and no-nonsense, Brazilian Portuguese"),
    "16": ("Algieba", "kind, genial Brazilian preacher in his fifties, warm, soothing, slightly too-smooth persuasive voice"),
    "17": ("Charon", "solemn, calm Brazilian healer in his fifties, gentle, low, measured and compassionate voice"),
    "18": ("Iapetus", "stern, grumpy Brazilian shopkeeper in his fifties, former fighter, curt, gruff and impatient"),
    "19": ("Aoede", "cocky, sassy young Brazilian tavern keeper woman in her early twenties, bright, confident and teasing"),
    "20": ("Umbriel", "bored, gruff Brazilian combat trainer in his forties, flat, laconic and unimpressed"),
    "21": ("Rasalgethi", "crusty old Brazilian sailor in his seventies, gravelly, wheezy, raspy and cantankerous"),
    "22": ("Leda", "bright, bubbly young Brazilian woman around twenty, eager, cheerful and slightly naive"),
    "236": ("Kore", "spoiled, haughty, condescending Brazilian woman around fifty, sharp, snobbish and nasty"),
}

def get_api_key():
    env = open(ENV_PATH, encoding="utf-8-sig").read()
    return re.search(r"^GEMINI_API_KEY=(.*)$", env, re.M).group(1).strip()

def phonetic_ptbr(text):
    # Ajustes foneticos leves para pronuncia natural em pt-BR sem alterar palavras
    t = re.sub(r"\bBritannia\b", "Britânia", text)
    t = re.sub(r"\b200\b", "duzentos", t)
    return t

def load_trinsic_data():
    job = json.load(open(os.path.join(WORK, "job.json"), encoding="utf-8"))
    trinsic_clips = []
    unique_parts = {}  # part_id -> (voice_id, text, is_whisper)
    for c in job["clips"]:
        if c["file"].startswith("bark_"):
            continue
        speech_parts = [p for p in c["parts"] if p["kind"] == "speech"]
        if not speech_parts:
            continue
        if c["face"] in TRINSIC_FACES or any(p["voice"] in TRINSIC_CAST for p in speech_parts):
            trinsic_clips.append(c)
            # Detecta se ha narracao de sussurro imediatamente antes de uma fala
            for idx, p in enumerate(c["parts"]):
                if p["kind"] != "speech":
                    continue
                is_whisper = False
                if idx > 0 and c["parts"][idx - 1]["kind"] == "narr":
                    narr_low = c["parts"][idx - 1]["text"].lower()
                    if "sussurr" in narr_low or "cochich" in narr_low:
                        is_whisper = True
                if p["id"] not in unique_parts:
                    unique_parts[p["id"]] = (p["voice"], p["text"], is_whisper)
    return trinsic_clips, unique_parts

def upload_jsonl(api_key, path):
    data = open(path, "rb").read()
    start_url = "https://generativelanguage.googleapis.com/upload/v1beta/files"
    r1 = requests.post(
        start_url,
        headers={
            "x-goog-api-key": api_key,
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(data)),
            "X-Goog-Upload-Header-Content-Type": "application/jsonl",
            "Content-Type": "application/json",
        },
        json={"file": {"display_name": os.path.basename(path)}},
        timeout=60,
    )
    r1.raise_for_status()
    upload_url = r1.headers["X-Goog-Upload-URL"]
    r2 = requests.post(
        upload_url,
        headers={
            "Content-Length": str(len(data)),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
        data=data,
        timeout=120,
    )
    r2.raise_for_status()
    return r2.json()["file"]["name"]

def submit():
    os.makedirs(GEM_DIR, exist_ok=True)
    os.makedirs(PARTS_WAV_DIR, exist_ok=True)
    api_key = get_api_key()
    clips, parts = load_trinsic_data()

    todo = []
    for pid, (voice_id, text, is_whisper) in parts.items():
        if os.path.exists(os.path.join(PARTS_WAV_DIR, f"{pid}.wav")):
            continue
        gem_voice, base_dir = TRINSIC_CAST.get(voice_id, ("Charon", "natural Brazilian Portuguese speaker"))
        direction = f"[{base_dir}, whispering softly and conspiratorially]" if is_whisper else f"[{base_dir}]"
        prompt = f"{direction} {phonetic_ptbr(text)}"
        req = {
            "key": pid,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": gem_voice}}
                    },
                },
            },
        }
        todo.append(req)

    print(f"Trinsic: {len(clips)} clipes, {len(parts)} falas unicas, {len(todo)} a enviar no lote.")
    if not todo:
        print("Todas as falas ja estao em parts_wav! Rode 'collect' para empacotar.")
        return

    with open(JSONL_PATH, "w", encoding="utf-8", newline="\n") as f:
        for req in todo:
            f.write(json.dumps(req, ensure_ascii=False) + "\n")

    print(f"Subindo {JSONL_PATH} ({os.path.getsize(JSONL_PATH)} bytes) para a File API...")
    file_name = upload_jsonl(api_key, JSONL_PATH)
    print("Arquivo enviado:", file_name)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:batchGenerateContent"
    body = {
        "batch": {
            "display_name": "u7-blackgate-trinsic-ptbr",
            "input_config": {"file_name": file_name},
        }
    }
    r = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=body,
        timeout=60,
    )
    if not r.ok:
        print("ERRO ao criar batch:", r.status_code, r.text[:600])
        sys.exit(1)
    res = r.json()
    state = {
        "batch_name": res["name"],
        "file_name": file_name,
        "model": MODEL,
        "count": len(todo),
        "submitted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
    print("BATCH CRIADO COM SUCESSO:", res["name"])
    print("Estado inicial:", res.get("metadata", {}).get("state"))

def get_status():
    api_key = get_api_key()
    state = json.load(open(STATE_PATH, encoding="utf-8"))
    url = f"https://generativelanguage.googleapis.com/v1beta/{state['batch_name']}"
    r = requests.get(url, headers={"x-goog-api-key": api_key}, timeout=60)
    r.raise_for_status()
    d = r.json()
    meta = d.get("metadata", d)
    print("Batch:", state["batch_name"])
    print("State:", meta.get("state"))
    print("Stats:", json.dumps(meta.get("batchStats", {}), ensure_ascii=False))
    if meta.get("output"):
        print("Output:", json.dumps(meta.get("output"), ensure_ascii=False))
    return d

def gentle_trim(w, sr, thresh=0.002, pad_in=0.14, pad_out=0.14):
    if w.ndim > 1:
        w = w.mean(axis=1)
    w = w.astype(np.float32)
    loud = np.flatnonzero(np.abs(w) > thresh)
    if not len(loud):
        return w[:0]
    i0 = max(0, loud[0] - int(pad_in * sr))
    i1 = min(len(w), loud[-1] + int(pad_out * sr))
    seg = w[i0:i1].copy()
    fade = min(int(0.015 * sr), len(seg) // 4)
    if fade > 0:
        seg[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return seg

def level(w, target_rms=0.078, peak_cap=0.89):
    rms = np.sqrt(np.mean(w ** 2)) if len(w) else 0
    if rms > 0:
        w = w * (target_rms / rms)
    peak = np.max(np.abs(w)) if len(w) else 0
    if peak > peak_cap:
        w = w * (peak_cap / peak)
    return w

def collect():
    api_key = get_api_key()
    d = get_status()
    meta = d.get("metadata", d)
    if meta.get("state") != "BATCH_STATE_SUCCEEDED":
        print("Lote ainda nao concluiu.")
        return

    resp_file = meta.get("output", {}).get("responsesFile") or d.get("response", {}).get("responsesFile")
    if not resp_file:
        print("Nao encontrei responsesFile na resposta:", json.dumps(d)[:500])
        return

    dl_url = f"https://generativelanguage.googleapis.com/download/v1beta/{resp_file}:download?alt=media"
    print("Baixando resultados de:", resp_file)
    r = requests.get(dl_url, headers={"x-goog-api-key": api_key}, stream=True, timeout=300)
    r.raise_for_status()

    os.makedirs(PARTS_WAV_DIR, exist_ok=True)
    ok = err = 0
    for raw_line in r.iter_lines(decode_unicode=True):
        if not raw_line:
            continue
        row = json.loads(raw_line)
        pid = row.get("key")
        resp = row.get("response")
        if not resp or "candidates" not in resp:
            err += 1
            print("ERRO na linha", pid, str(row.get("error", ""))[:180])
            continue
        part = resp["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw = base64.b64decode(part["data"])
        if "wav" in part.get("mimeType", ""):
            w, sr = sf.read(io.BytesIO(raw), dtype="float32")
        else:
            w = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            sr = 24000
        w = gentle_trim(w, sr)
        sf.write(os.path.join(PARTS_WAV_DIR, f"{pid}.wav"), w, sr, subtype="PCM_16")
        ok += 1

    print(f"Decodificados: {ok} OK, {err} erros.")
    pack_trinsic()

def pack_trinsic():
    clips, parts = load_trinsic_data()
    os.makedirs(PACK_DIR, exist_ok=True)
    built_path = os.path.join(PACK_DIR, "built.json")
    built = {"_kinds": ["speech"], "_engine": f"{MODEL}:batch"}
    made = missing = 0
    for c in clips:
        speech_parts = [p for p in c["parts"] if p["kind"] == "speech"]
        srcs = [os.path.join(PARTS_WAV_DIR, f"{p['id']}.wav") for p in speech_parts]
        if not all(os.path.exists(s) for s in srcs):
            missing += 1
            continue
        pieces, sr = [], None
        for p, s in zip(speech_parts, srcs):
            w, sr = sf.read(s, dtype="float32")
            is_whisper = parts[p["id"]][2]
            w = level(w, target_rms=0.048 if is_whisper else 0.078)
            if not len(w):
                continue
            if pieces:
                pieces.append(np.zeros(int(0.30 * sr), dtype=np.float32))
            pieces.append(w)
        if not pieces:
            continue
        audio_out = np.ascontiguousarray(np.concatenate(pieces), dtype=np.float32)
        dst = os.path.join(PACK_DIR, f"{c['file']}.ogg")
        with sf.SoundFile(dst, "w", samplerate=sr, channels=1, format="OGG", subtype="VORBIS") as f_ogg:
            for pos in range(0, len(audio_out), 16384):
                f_ogg.write(audio_out[pos:pos + 16384])
        built[c["file"]] = [os.path.basename(s) for s in srcs]
        made += 1
    json.dump(built, open(built_path, "w", encoding="utf-8"), indent=1)
    print(f"Empacotados em {PACK_DIR}: {made} clipes .ogg prontos, {missing} pendentes.")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "submit":
        submit()
    elif cmd == "status":
        get_status()
    elif cmd == "collect":
        collect()
    elif cmd == "pack":
        pack_trinsic()
    else:
        print("Use: submit | status | collect | pack")
