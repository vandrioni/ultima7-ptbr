# Troca a voz de personagens do Serpent Isle que repetiam a voz de outro na mesma cidade/conversa
# (ou de um companheiro) por vozes brasileiras nativas da biblioteca do Gemini TTS.
# Etapas: gravar (Batch API, partes novas em gemini_si/parts_wav), montar (em verificacao/trocar_vozes/novos,
# como o pacote: partes + 0,16 s, pack_clip_ogg com o efeito do personagem), qa (Whisper), instalar (com backup).
# Uso: python si_trocar_vozes_repetidas.py gravar|montar|qa|refazer|instalar
import hashlib, json, os, re, shutil, sys, time, difflib, unicodedata
import numpy as np, requests, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini_batch_blackgate as bg, corrigir_defeitos_blackgate as fix, si_batch_dialogos as sib
VP = r"C:\Games\Ultima\voz_pt"; PACK = os.path.join(VP, "pacote_serpentisle"); PW = os.path.join(VP, "gemini_si", "parts_wav")
W = os.path.join(VP, "verificacao", "trocar_vozes"); NOVOS = os.path.join(W, "novos"); BK = os.path.join(W, "backup")
for d in (W, NOVOS, BK): os.makedirs(d, exist_ok=True)
STATE = os.path.join(W, "estado.json"); sib.STATE_PATH = STATE
# rosto -> (voz nova, estilo, efeito); estilo e efeito do elenco atual salvo onde indicado
NOVAS = {
    282: "pt-br-concierge-10", 305: "pt-br-assistant-8", 309: "pt-br-concierge-3", 29: "pt-br-podcaster-3",
    61: "pt-br-concierge-7", 33: "pt-br-podcaster-9", 40: "pt-br-podcaster-5", 79: "pt-br-advisor-9",
    275: "pt-br-storyteller-8", 66: "pt-br-podcaster-10", 269: "pt-br-training-1", 160: "pt-br-advisor-6",
    161: "pt-br-podcaster-1", 30: "pt-br-storyteller-2", 306: "pt-br-advisor-4", 62: "pt-br-assistant-2",
    356: "pt-br-concierge-9", 69: "pt-br-csagent-6", 63: "pt-br-storyteller-11", 56: "pt-br-commercial-5",
    4: "pt-br-training-9", 276: "pt-br-tutor-7", 288: "pt-br-concierge-2", 290: "pt-br-techagent-4",
    25: "pt-br-advisor-2", 145: "pt-br-techagent-1", 308: "pt-br-tutor-3",
    72: "pt-br-advisor-8"}
ESTILO = {308: "homem humilde e gentil"}
cast = json.load(open(os.path.join(VP, "work_si", "si_cast_map.json"), encoding="utf-8"))
job = json.load(open(os.path.join(VP, "work_si", "job_si.json"), encoding="utf-8"))

def limpa(text):
    t = fix.clean_text_for_fix(text)
    t = re.sub(r"\{[0-9]+\}", "", t); t = re.sub(r"\s*,\s*(?=[.!?])", "", t); t = re.sub(r"\s+([.!?,;:])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip(); t = re.sub(r"^[,\s]+", "", t).strip()
    return t[:1].upper() + t[1:] if t else text.strip()

def plano(extra=""):
    clips = []
    for c in job["clips"]:
        f = c.get("face")
        if f not in NOVAS: continue
        cf = cast[str(f)]; voz = NOVAS[f]; est = ESTILO.get(f, cf[1]); fx = cf[2] or "normal"
        partes = []
        for p in c["parts"]:
            t = limpa(p["text"])
            ex = extra if c["file"] in REFAZER else ""
            pid = hashlib.sha1(f"{voz}|{est}|{fx}|{t}{ex}".encode("utf-8")).hexdigest()[:16]
            partes.append({"id": pid, "voice": voz, "style": est, "fx": fx, "text": t})
        clips.append({"file": c["file"], "face": f, "fx": fx, "parts": partes})
    return clips

REFAZER = set(json.load(open(os.path.join(W, "refazer.json")))) if os.path.exists(os.path.join(W, "refazer.json")) else set()

def gravar(clips, rotulo):
    key = fix.get_api_key(); state = json.load(open(STATE)) if os.path.exists(STATE) else {}
    todas = {p["id"]: p for c in clips for p in c["parts"] if not os.path.exists(os.path.join(PW, p["id"] + ".wav"))}
    lista = list(todas.values()); print("partes a gravar:", len(lista), flush=True)
    for i in range(0, len(lista), 900):
        k = f"{rotulo}_{i // 900}"
        if state.get(k, {}).get("downloaded"): continue
        if k not in state:
            jl = os.path.join(W, k + ".jsonl")
            with open(jl, "w", encoding="utf-8", newline="\n") as fh:
                for p in lista[i:i + 900]:
                    fh.write(json.dumps({"key": p["id"], "request": {"contents": [{"parts": [{"text": f"[português do Brasil, {p['style']}] {p['text']}"}]}],
                        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": p["voice"]}}}}}}, ensure_ascii=False) + "\n")
            fname = bg.upload_jsonl(key, jl)
            while True:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent", headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                                  json={"batch": {"display_name": "u7-si-vozes-" + k, "input_config": {"file_name": fname}}}, timeout=90)
                if r.status_code == 429: time.sleep(45); continue
                r.raise_for_status(); break
            state[k] = {"name": r.json()["name"], "state": "SUBMITTED", "count": len(lista[i:i + 900]), "downloaded": False}
            json.dump(state, open(STATE, "w"), indent=2); print("lote", k, state[k]["name"], flush=True)
        sib.wait_and_download(key, k, state[k], state)

def montar(clips, so=None):
    n = 0
    for c in clips:
        if so is not None and c["file"] not in so: continue
        wavs = [os.path.join(PW, p["id"] + ".wav") for p in c["parts"]]
        if not all(os.path.exists(w) for w in wavs): print("faltam partes", c["file"]); continue
        out = os.path.join(NOVOS, c["file"] + ".ogg")
        if len(wavs) == 1: sib.pack_clip_ogg(wavs[0], out, fx=c["fx"], speed=1.25)
        else:
            segs, sr = [], 24000
            for w in wavs:
                a, sr = sf.read(w, dtype="float32"); a = a.mean(1) if a.ndim > 1 else a
                if segs: segs.append(np.zeros(int(sr * 0.16), np.float32))
                segs.append(a)
            tmp = os.path.join(W, "_tmp.wav"); sf.write(tmp, np.concatenate(segs), sr); sib.pack_clip_ogg(tmp, out, fx=c["fx"], speed=1.25); os.remove(tmp)
        n += 1
    print("montados", n, flush=True)

def qa(clips, so=None):
    import torch, librosa
    from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo"); wm = AutoModelForSpeechSeq2Seq.from_pretrained("openai/whisper-large-v3-turbo", dtype=torch.float16).to("cuda")
    norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()).split()
    NEG = {"nao", "nem", "nunca", "jamais", "ninguem", "nada", "nenhum", "nenhuma"}
    res = json.load(open(os.path.join(W, "qa.json"), encoding="utf-8")) if os.path.exists(os.path.join(W, "qa.json")) else {}
    for c in clips:
        if so is not None and c["file"] not in so: continue
        p = os.path.join(NOVOS, c["file"] + ".ogg")
        if not os.path.exists(p): continue
        y = librosa.load(p, sr=16000)[0]; outs = []
        for i in range(0, len(y), 16000 * 28):
            a = np.concatenate([np.zeros(9600, np.float32), y[i:i + 16000 * 28]]); inp = proc(a, sampling_rate=16000, return_tensors="pt")
            with torch.no_grad(): ids = wm.generate(inp.input_features.to("cuda", torch.float16), language="pt", task="transcribe", max_new_tokens=220, num_beams=3)
            outs.append(proc.batch_decode(ids, skip_special_tokens=True)[0].strip())
        h = " ".join(outs); ref = " ".join(pp["text"] for pp in c["parts"])
        r_, h_ = norm(ref), norm(h); s = difflib.SequenceMatcher(None, r_, h_).ratio()
        neg = sum(w in NEG for w in r_) > sum(w in NEG for w in h_)
        res[c["file"]] = {"sim": round(s, 3), "neg": neg, "ouvido": h, "texto": ref}
    json.dump(res, open(os.path.join(W, "qa.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ruins = [f for f, r in res.items() if r["sim"] < 0.78 or r["neg"]]
    print("conferidos", len(res), "ruins", len(ruins), flush=True)
    json.dump(ruins, open(os.path.join(W, "ruins.json"), "w"), indent=1)

def instalar(clips):
    n = 0
    for c in clips:
        nv = os.path.join(NOVOS, c["file"] + ".ogg"); dst = os.path.join(PACK, c["file"] + ".ogg")
        if not os.path.exists(nv): continue
        if os.path.exists(dst) and not os.path.exists(os.path.join(BK, c["file"] + ".ogg")): shutil.copy2(dst, BK)
        shutil.copy2(nv, dst); n += 1
    cm = os.path.join(VP, "work_si", "si_cast_map.json"); shutil.copy2(cm, cm + ".antes_trocar_vozes")
    for f, voz in NOVAS.items():
        v = cast[str(f)]; cast[str(f)] = [voz, ESTILO.get(f, v[1]), v[2], v[3] if len(v) > 3 else ""]
    json.dump(cast, open(cm, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("instalados", n, "| elenco atualizado", flush=True)

if __name__ == "__main__":
    etapa = sys.argv[1]
    if etapa == "refazer":
        ruins = json.load(open(os.path.join(W, "ruins.json"))); json.dump(ruins, open(os.path.join(W, "refazer.json"), "w"))
        REFAZER.update(ruins); clips = plano("|v2"); gravar([c for c in clips if c["file"] in REFAZER], "refazer"); montar(clips, set(ruins)); qa(clips, set(ruins))
    else:
        clips = plano("|v2")
        print("personagens", len({c['face'] for c in clips}), "clipes", len(clips), "partes", sum(len(c['parts']) for c in clips), flush=True)
        if etapa in ("gravar", "tudo"): gravar(clips, "vozes")
        if etapa in ("montar", "tudo"): montar(clips)
        if etapa in ("qa", "tudo"): qa(clips)
        if etapa == "instalar": instalar(clips)
