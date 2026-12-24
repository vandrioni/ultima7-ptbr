"""Gera TODAS as conversas restantes de Ultima VII: The Black Gate (7.950 falas unicas)
via Batch API do Google AI Studio (gemini-3.8-flash-tts, 50% de desconto).

Aprendizados de Trinsic ja incorporados:
- Tags curtas em portugues ("[portugues do Brasil, ...]") para zerar vazamento de prompt e deslizes de idioma.
- Quebra automatica de falas > 140 caracteres em sub-blocos (pid__0, pid__1...) para zerar repeticoes.
- Numeros comuns por extenso + "Britannia" -> "Britania" para pronuncia natural.
- Deteccao automatica de sussurro pela narracao anterior.
- Reaproveita todas as falas ja gravadas em gemini/parts_wav (Trinsic intacta!).
- Empacota tudo a 1.25x (ffmpeg atempo=1.25) mantendo os WAVs 1.0x em gemini/parts_wav.

Uso:
  python gemini_batch_blackgate.py submit
  python gemini_batch_blackgate.py status
  python gemini_batch_blackgate.py collect
  python gemini_batch_blackgate.py pack [velocidade]
"""
import base64, concurrent.futures, hashlib, io, json, os, re, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
GEM_DIR = os.path.join(VOZ_PT, "gemini")
PARTS_WAV_DIR = os.path.join(GEM_DIR, "parts_wav")
CHUNKS_WAV_DIR = os.path.join(GEM_DIR, "chunks_wav")
STATE_PATH = os.path.join(GEM_DIR, "bg_batches_state.json")
CAST_MAP_PATH = os.path.join(GEM_DIR, "cast_gemini_map.json")
ENV_PATH = os.path.join(VOZ_PT, ".env")

MODEL = "gemini-3.8-flash-tts"
BATCH_SIZE = 2600
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

# Elenco fixo dos personagens principais + Trinsic (mesmas vozes ja testadas e aprovadas!)
FIXED_CAST = {
    "1": ("Enceladus", "bardo idoso caloroso"),
    "2": ("Puck", "garoto animado"),
    "3": ("Charon", "patrulheiro calmo e irônico"),
    "4": ("Alnilam", "cavaleiro jovial e firme"),
    "5": ("Sulafat", "druidesa calorosa e sábia"),
    "6": ("Umbriel", "voz suave e pausada"),
    "7": ("Achird", "espadachim confiante"),
    "8": ("Kore", "mulher prática e enérgica"),
    "9": ("Vindemiatrix", "pastora gentil e serena"),
    "10": ("Schedar", "patrulheiro grave e cortês"),
    "11": ("Fenrir", "homem nervoso e ofegante"),
    "12": ("Orus", "prefeito sério e firme"),
    "13": ("Zubenelgenubi", "guarda jovem sincero"),
    "14": ("Algenib", "guarda grave e ríspido"),
    "16": ("Algieba", "pregador suave e persuasivo"),
    "17": ("Charon", "curandeiro calmo e grave"),
    "18": ("Iapetus", "comerciante rabugento"),
    "19": ("Aoede", "taverneira jovem provocadora"),
    "20": ("Umbriel", "treinador entediado e seco"),
    "21": ("Rasalgethi", "marinheiro idoso rouco"),
    "22": ("Leda", "jovem alegre e entusiasmada"),
    "23": ("Orus", "rei nobre e majestoso"),
    "26": ("Algieba", "líder carismático e suave"),
    "236": ("Kore", "senhora esnobe e ríspida"),
    "259": ("Algenib", "guarda firme e desconfiado"),
    "277": ("Algenib", "voz demoníaca grave e ameaçadora"),
}

MALE_ELDER = ["Enceladus", "Rasalgethi", "Charon", "Algenib", "Iapetus", "Umbriel"]
MALE_FIRM = ["Orus", "Alnilam", "Schedar", "Sadaltager", "Algieba", "Iapetus"]
MALE_YOUNG = ["Puck", "Achird", "Zubenelgenubi", "Sadachbia", "Pulcherrima", "Fenrir"]
FEMALE_YOUNG = ["Leda", "Aoede", "Zephyr", "Laomedeia", "Callirrhoe"]
FEMALE_WARM = ["Sulafat", "Vindemiatrix", "Despina", "Gacrux", "Autonoe"]
FEMALE_FIRM = ["Kore", "Erinome", "Achernar", "Gacrux"]

NUMS_PT = {
    "10": "dez", "12": "doze", "15": "quinze", "20": "vinte", "25": "vinte e cinco",
    "30": "trinta", "40": "quarenta", "50": "cinquenta", "60": "sessenta",
    "75": "setenta e cinco", "80": "oitenta", "100": "cem", "120": "cento e vinte",
    "150": "cento e cinquenta", "200": "duzentos", "300": "trezentos",
    "400": "quatrocentos", "500": "quinhentos",
}

def get_api_key():
    env = open(ENV_PATH, encoding="utf-8-sig").read()
    return re.search(r"^GEMINI_API_KEY=(.*)$", env, re.M).group(1).strip()

def build_cast_map():
    cast = json.load(open(os.path.join(WORK, "cast.json"), encoding="utf-8"))
    out = {}
    for vid, spec in cast.items():
        if vid in FIXED_CAST:
            out[vid] = list(FIXED_CAST[vid])
            continue
        desc = (spec.get("instruct", "") + " " + spec.get("name", "")).lower()
        h = int(hashlib.md5(vid.encode()).hexdigest()[:8], 16)
        is_female = bool(re.search(
            r"\b(female|woman|girl|lady|she|her|mother|daughter|sister|queen|witch|barmaid|shepherdess|waitress|princess|widow|hag|crone)\b",
            desc,
        )) and not desc.startswith("male speaker")
        is_old = bool(re.search(r"\b(elderly|old|seventies|eighties|sixties|aged|ancient|crone|hag|grandfather|grandmother|wise old)\b", desc))
        is_young = bool(re.search(r"\b(boy|girl|child|twelve|teen|twenties|young|youthful|lad)\b", desc))
        is_stern = bool(re.search(r"\b(gruff|stern|harsh|grumpy|fierce|rude|tough|guard|fighter|soldier|pirate|angry|cold|haughty|snobbish|villain|evil|sinister)\b", desc))

        if is_female:
            if is_stern:
                voice, tag = FEMALE_FIRM[h % len(FEMALE_FIRM)], "mulher firme e séria"
            elif is_young:
                voice, tag = FEMALE_YOUNG[h % len(FEMALE_YOUNG)], "mulher jovem expressiva"
            elif is_old:
                voice, tag = FEMALE_WARM[h % len(FEMALE_WARM)], "senhora idosa calma"
            else:
                voice, tag = FEMALE_WARM[h % len(FEMALE_WARM)], "mulher calorosa"
        else:
            if is_old:
                voice, tag = MALE_ELDER[h % len(MALE_ELDER)], "senhor idoso"
            elif is_young:
                voice, tag = MALE_YOUNG[h % len(MALE_YOUNG)], "homem jovem"
            elif is_stern:
                voice, tag = MALE_FIRM[h % len(MALE_FIRM)], "homem grave e firme"
            else:
                voice, tag = MALE_FIRM[h % len(MALE_FIRM)], "homem calmo"
        out[vid] = [voice, tag]
    json.dump(out, open(CAST_MAP_PATH, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return out

def phonetic_ptbr(text):
    t = re.sub(r"\bBritannia\b", "Britânia", text)
    t = re.sub(r"\b(\d+)\b", lambda m: NUMS_PT.get(m.group(1), m.group(1)), t)
    return t

def split_long(text, max_chars=140):
    if len(text) <= max_chars:
        return [text]
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks, cur = [], ""
    for s in sents:
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks

def load_all_conv_data():
    job = json.load(open(os.path.join(WORK, "job.json"), encoding="utf-8"))
    clips = []
    unique_parts = {}  # pid -> (voice_id, text, is_whisper)
    for c in job["clips"]:
        if c["file"].startswith("bark_"):
            continue
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if not sp:
            continue
        clips.append(c)
        for idx, p in enumerate(c["parts"]):
            if p["kind"] != "speech":
                continue
            is_w = False
            if idx > 0 and c["parts"][idx - 1]["kind"] == "narr":
                nl = c["parts"][idx - 1]["text"].lower()
                if "sussurr" in nl or "cochich" in nl:
                    is_w = True
            if p["id"] not in unique_parts:
                unique_parts[p["id"]] = (p["voice"], p["text"], is_w)
    return clips, unique_parts

def upload_jsonl(api_key, path):
    data = open(path, "rb").read()
    r1 = requests.post(
        "https://generativelanguage.googleapis.com/upload/v1beta/files",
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
    r2 = requests.post(
        r1.headers["X-Goog-Upload-URL"],
        headers={
            "Content-Length": str(len(data)),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
        data=data,
        timeout=180,
    )
    r2.raise_for_status()
    return r2.json()["file"]["name"]

def submit():
    os.makedirs(GEM_DIR, exist_ok=True)
    os.makedirs(PARTS_WAV_DIR, exist_ok=True)
    os.makedirs(CHUNKS_WAV_DIR, exist_ok=True)
    api_key = get_api_key()
    cast_map = build_cast_map()
    clips, parts = load_all_conv_data()

    requests_list = []
    manifest = {}  # pid -> n_chunks
    for pid, (vid, text, is_w) in parts.items():
        if os.path.exists(os.path.join(PARTS_WAV_DIR, f"{pid}.wav")):
            continue
        gem_voice, tag = cast_map.get(vid, ["Charon", "homem calmo"])
        direction = f"[português do Brasil, {tag}, sussurrando]" if is_w else f"[português do Brasil, {tag}]"
        chunks = split_long(phonetic_ptbr(text))
        manifest[pid] = len(chunks)
        for ci, ch in enumerate(chunks):
            key = f"{pid}__{ci}" if len(chunks) > 1 else pid
            requests_list.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": f"{direction} {ch}"}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": gem_voice}}
                        },
                    },
                },
            })

    print(f"Black Gate conversas: {len(clips)} clipes, {len(parts)} falas unicas.")
    print(f"Ja prontas em parts_wav: {len(parts) - len(manifest)} | Pendentes: {len(manifest)} falas ({len(requests_list)} requisicoes apos quebra de falas longas).", flush=True)
    if not requests_list:
        print("Nada pendente!")
        return

    state = json.load(open(STATE_PATH, encoding="utf-8")) if os.path.exists(STATE_PATH) else {
        "model": MODEL, "submitted_at": time.strftime("%Y-%m-%d %H:%M:%S"), "manifest": {}, "batches": []
    }
    state["manifest"].update(manifest)
    next_idx = len(state["batches"]) + 1
    # Envia 1 lote de ate BATCH_SIZE por vez (limite de fila simultanea do Tier 1)
    sub = requests_list[:BATCH_SIZE]
    jsonl_path = os.path.join(GEM_DIR, f"bg_batch_{next_idx}.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for req in sub:
            f.write(json.dumps(req, ensure_ascii=False) + "\n")
    print(f"[Lote {next_idx}] Subindo {len(sub)} reqs ({os.path.getsize(jsonl_path)} bytes)...", flush=True)
    fname = upload_jsonl(api_key, jsonl_path)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:batchGenerateContent"
    r = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": f"u7-bg-ptbr-lote-{next_idx}", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    if not r.ok:
        print(f"ERRO no lote {next_idx}:", r.status_code, r.text[:400])
        sys.exit(1)
    res = r.json()
    info = {
        "index": next_idx,
        "batch_name": res["name"],
        "file_name": fname,
        "count": len(sub),
        "state": res.get("metadata", {}).get("state", "BATCH_STATE_PENDING"),
        "collected": False,
    }
    state["batches"].append(info)
    json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
    print(f"SUCESSO [Lote {next_idx}]: {res['name']} ({info['state']}) | Restam {len(requests_list) - len(sub)} reqs para proximos lotes.")

def status():
    api_key = get_api_key()
    state = json.load(open(STATE_PATH, encoding="utf-8"))
    all_done = True
    for b in state["batches"]:
        r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{b['batch_name']}",
                         headers={"x-goog-api-key": api_key}, timeout=60)
        r.raise_for_status()
        meta = r.json().get("metadata", r.json())
        st = meta.get("state")
        stats = meta.get("batchStats", {})
        b["state"] = st
        if st != "BATCH_STATE_SUCCEEDED":
            all_done = False
        print(f"Lote {b['index']} ({b['batch_name']}): {st} | {json.dumps(stats)} | coletado={b.get('collected', False)}")
    json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
    return state, all_done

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

def encode_ogg_speed(args):
    dst, w, sr, speed = args
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
        "-filter:a", f"atempo={speed:.3f}",
        "-c:a", "libvorbis", "-q:a", "5", dst,
    ]
    proc = subprocess.run(cmd, input=np.ascontiguousarray(w, dtype=np.float32).tobytes(), capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg erro em {dst}: {proc.stderr.decode(errors='ignore')}")

def collect(speed=1.25):
    api_key = get_api_key()
    state, _ = status()
    os.makedirs(PARTS_WAV_DIR, exist_ok=True)
    os.makedirs(CHUNKS_WAV_DIR, exist_ok=True)

    for b in state["batches"]:
        if b.get("collected") or b["state"] != "BATCH_STATE_SUCCEEDED":
            continue
        r0 = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{b['batch_name']}",
                          headers={"x-goog-api-key": api_key}, timeout=60)
        r0.raise_for_status()
        d = r0.json()
        meta = d.get("metadata", d)
        resp_file = meta.get("output", {}).get("responsesFile") or d.get("response", {}).get("responsesFile")
        print(f"Baixando Lote {b['index']} de {resp_file}...", flush=True)
        dl = requests.get(f"https://generativelanguage.googleapis.com/download/v1beta/{resp_file}:download?alt=media",
                          headers={"x-goog-api-key": api_key}, stream=True, timeout=600)
        dl.raise_for_status()
        ok = err = 0
        for line in dl.iter_lines(decode_unicode=True):
            if not line:
                continue
            row = json.loads(line)
            key = row.get("key")
            resp = row.get("response")
            if not resp or "candidates" not in resp:
                err += 1
                continue
            part = resp["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw = base64.b64decode(part["data"])
            if "wav" in part.get("mimeType", ""):
                w, sr = sf.read(io.BytesIO(raw), dtype="float32")
            else:
                w = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                sr = 24000
            w = gentle_trim(w, sr)
            if "__" in key:
                sf.write(os.path.join(CHUNKS_WAV_DIR, f"{key}.wav"), w, sr, subtype="PCM_16")
            else:
                sf.write(os.path.join(PARTS_WAV_DIR, f"{key}.wav"), w, sr, subtype="PCM_16")
            ok += 1
        print(f"  Lote {b['index']}: {ok} OK, {err} erros.", flush=True)
        b["collected"] = True
        json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)

    # Junta sub-blocos (pid__0 + pid__1...) em parts_wav/{pid}.wav
    joined = 0
    for pid, n_chunks in state.get("manifest", {}).items():
        if n_chunks <= 1:
            continue
        dst = os.path.join(PARTS_WAV_DIR, f"{pid}.wav")
        if os.path.exists(dst):
            continue
        srcs = [os.path.join(CHUNKS_WAV_DIR, f"{pid}__{ci}.wav") for ci in range(n_chunks)]
        if all(os.path.exists(s) for s in srcs):
            pieces, sr = [], 24000
            for s in srcs:
                w, sr = sf.read(s, dtype="float32")
                if pieces:
                    pieces.append(np.zeros(int(0.20 * sr), dtype=np.float32))
                pieces.append(level(w))
            sf.write(dst, np.concatenate(pieces), sr, subtype="PCM_16")
            joined += 1
    if joined:
        print(f"Juntadas {joined} falas longas a partir de sub-blocos.", flush=True)
    pack_all(speed)

def pack_all(speed=1.25):
    clips, parts = load_all_conv_data()
    os.makedirs(PACK_DIR, exist_ok=True)
    tasks = []
    missing = 0
    for c in clips:
        dst = os.path.join(PACK_DIR, f"{c['file']}.ogg")
        if os.path.exists(dst):
            continue
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        srcs = [os.path.join(PARTS_WAV_DIR, f"{p['id']}.wav") for p in sp]
        if not all(os.path.exists(s) for s in srcs):
            missing += 1
            continue
        pieces, sr = [], 24000
        for p, s in zip(sp, srcs):
            w, sr = sf.read(s, dtype="float32")
            w = level(w, target_rms=0.048 if parts[p["id"]][2] else 0.078)
            if not len(w):
                continue
            if pieces:
                pieces.append(np.zeros(int(0.24 * sr), dtype=np.float32))
            pieces.append(w)
        if pieces:
            tasks.append((dst, np.concatenate(pieces), sr, speed))

    t0 = time.time()
    if tasks:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(encode_ogg_speed, tasks))
    total_ogg = sum(1 for f in os.listdir(PACK_DIR) if f.endswith(".ogg"))
    print(f"Empacotados {len(tasks)} novos .ogg a {speed}x em {time.time()-t0:.1f}s | Total em pacote_blackgate: {total_ogg} | Pendentes: {missing}", flush=True)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "submit":
        submit()
    elif cmd == "status":
        status()
    elif cmd == "collect":
        collect(float(sys.argv[2]) if len(sys.argv) > 2 else 1.25)
    elif cmd == "pack":
        pack_all(float(sys.argv[2]) if len(sys.argv) > 2 else 1.25)
    else:
        print("Use: submit | status | collect [vel] | pack [vel]")
