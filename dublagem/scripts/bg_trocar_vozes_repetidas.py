# Black Gate, troca essencial: personagens com a voz do Iolo/Shamino/Dupre/Spark ou repetindo voz na mesma
# conversa ganham vozes brasileiras nativas da biblioteca do Gemini TTS (cada uma usada uma vez).
# Mesmo empacotamento do pacote (gemini_batch_blackgate): falas longas em pedacos de 140 (0,20 s), gentle_trim,
# level 0,078 (0,048 sussurro), 0,24 s entre falas, 1,25x. Arcadion da gema: efeito 'arcadion' do SI.
# Uso: python bg_trocar_vozes_repetidas.py tudo|qa|refazer|instalar
import hashlib, io, json, os, re, shutil, sys, time, difflib, unicodedata, base64
import numpy as np, requests, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini_batch_blackgate as bg, corrigir_defeitos_blackgate as fix, si_batch_dialogos as sib
VP = r"C:\Games\Ultima\voz_pt"; PACK = os.path.join(VP, "pacote_blackgate"); PW = os.path.join(VP, "gemini", "parts_wav")
W = os.path.join(VP, "verificacao", "trocar_vozes_bg"); NOVOS = os.path.join(W, "novos"); BK = os.path.join(W, "backup")
for d in (W, NOVOS, BK): os.makedirs(d, exist_ok=True)
ESTILOS = {17: "curandeiro solene e calmo", 35: "curandeiro sábio e caloroso", 39: "músico jovem e extravagante", 45: "velho rabugento e azedo",
  60: "fazendeiro alegre e trabalhador", 61: "granjeiro excêntrico e agitado", 64: "capitão da guarda veterano e firme", 65: "gárgula idoso, voz grave e rouca",
  74: "mago muito velho e confuso", 80: "bardo teatral e festivo", 87: "ferreiro duro, voz grave e esfumaçada", 90: "construtor de navios jovem e vaidoso",
  100: "criatura tímida e cautelosa, voz suave", 110: "mago agitado e atordoado", 113: "cavalo falante sarcástico e seco", 119: "mestre espadachim implacável e frio",
  124: "estalajadeiro magro e medroso", 134: "jogador malandro e charmoso", 147: "prefeito fantasma covarde e afetado", 155: "fazendeiro cansado e protetor",
  157: "jovem fazendeiro simpático", 163: "taverneiro simpático e fofoqueiro", 180: "líder gárgula ancião e régio, voz grave", 202: "jovem animado e confiante",
  208: "homem amargo e hostil, voz rouca", 209: "prefeito cansado e gentil", 218: "gárgula bruto e bêbado, furioso", 219: "gárgula lojista ressentido, voz seca",
  227: "pirata aposentado, voz rouca", 230: "ex-pirata rico e bajulador", 235: "ator baixinho e exagerado", 243: "mineiro gorducho e pomposo",
  250: "líder agradável e caloroso", 283: "criatura tímida da floresta, voz suave", 291: "demônio antigo preso numa gema, sibilante e sinistro",
  43: "prefeito nobre nervoso e bajulador", 58: "vendedor de rua simpático", 82: "velho dominador e duro", 97: "capataz desconfiado e ríspido",
  188: "joalheiro gárgula nervoso", 93: "serrador nervoso e agitado", 171: "garoto adolescente mimado", 84: "garoto tímido e triste", 170: "homem nervoso e fungador"}
IDADE = {17: 55, 35: 55, 39: 24, 45: 64, 60: 55, 61: 55, 64: 55, 65: 70, 74: 85, 80: 45, 87: 55, 90: 25, 100: 33, 110: 55, 113: 45, 119: 55, 124: 45, 134: 34,
  147: 55, 155: 38, 157: 25, 163: 45, 180: 75, 202: 28, 208: 45, 209: 48, 218: 25, 219: 46, 227: 56, 230: 56, 235: 48, 243: 45, 250: 35, 283: 30, 291: 62,
  43: 45, 58: 34, 82: 68, 97: 45, 188: 46, 93: 45, 171: 15, 84: 14, 170: 44}
FX = {}
# Vozes com efeito (como o Arcadion) ficam como estao, a pedido do usuario.
EXCLUIR = {291}
def vozes_br():
    v = json.load(open(os.path.join(W, "vozes_gemini.json"), encoding="utf-8")); vis = set(); out = []
    for x in v:
        if x["id"] in vis or x.get("language_code") != "pt-BR" or x["gender"] != "male": continue
        vis.add(x["id"]); g = re.search(r"(\d+)-year-old", x.get("description", "")); out.append((x["id"], int(g.group(1)) if g else 40))
    return out
def escolher():
    p = os.path.join(W, "escolha.json")
    if os.path.exists(p): return {int(k): v for k, v in json.load(open(p)).items() if int(k) not in EXCLUIR}
    livres = vozes_br(); esc = {}
    for s in sorted([s for s in IDADE if s not in EXCLUIR], key=lambda s: -abs(IDADE[s] - 42)):   # idades extremas primeiro
        best = min(livres, key=lambda v: abs(v[1] - IDADE[s])); esc[s] = best[0]; livres.remove(best)
    json.dump(esc, open(p, "w"), indent=1); return esc
job = json.load(open(os.path.join(VP, "work", "job.json"), encoding="utf-8"))
REFAZER = set(json.load(open(os.path.join(W, "refazer.json")))) if os.path.exists(os.path.join(W, "refazer.json")) else set()
def plano():
    esc = escolher(); alvo = {str(s) for s in esc}; clips = []
    for c in job["clips"]:
        if c["file"].startswith("bark_"): continue
        if not any(p["kind"] == "speech" and p["voice"] in alvo for p in c["parts"]): continue
        partes = []
        for i, p in enumerate(c["parts"]):
            if p["kind"] != "speech": continue
            w = i > 0 and c["parts"][i - 1]["kind"] == "narr" and any(k in c["parts"][i - 1]["text"].lower() for k in ("sussurr", "cochich"))
            if p["voice"] in alvo:
                s = int(p["voice"]); voz = esc[s]; est = ESTILOS[s] + (", sussurrando" if w else "")
                ex = "|v2" if c["file"] in REFAZER else ""
                pid = "bgt" + hashlib.sha1(f"{voz}|{est}|{p['text']}{ex}".encode("utf-8")).hexdigest()[:13]
                partes.append({"id": pid, "novo": True, "voice": voz, "style": est, "text": p["text"], "w": w, "slot": s})
            else:
                partes.append({"id": p["id"], "novo": False, "text": p["text"], "w": w})
        fxs = {FX.get(pp.get("slot")) for pp in partes if pp["novo"]} - {None}
        clips.append({"file": c["file"], "parts": partes, "fx": fxs.pop() if fxs else None})
    return clips
def gravar(clips, rotulo):
    key = fix.get_api_key(); st_p = os.path.join(W, "estado.json"); state = json.load(open(st_p)) if os.path.exists(st_p) else {}
    pend = {p["id"]: p for c in clips for p in c["parts"] if p["novo"] and not os.path.exists(os.path.join(PW, p["id"] + ".wav"))}
    reqs = []
    for pid, p in pend.items():
        ch = bg.split_long(bg.phonetic_ptbr(p["text"]))
        for ci, t in enumerate(ch):
            reqs.append((f"{pid}__{ci}__{len(ch)}", p["voice"], f"[português do Brasil, {p['style']}] {t}"))
    print("partes", len(pend), "pedidos", len(reqs), flush=True)
    for i in range(0, len(reqs), 900):
        k = f"{rotulo}_{i // 900}"
        if state.get(k, {}).get("feito"): continue
        if k not in state:
            jl = os.path.join(W, k + ".jsonl")
            with open(jl, "w", encoding="utf-8", newline="\n") as fh:
                for kk, voz, txt in reqs[i:i + 900]:
                    fh.write(json.dumps({"key": kk, "request": {"contents": [{"parts": [{"text": txt}]}], "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}}}, ensure_ascii=False) + "\n")
            fname = bg.upload_jsonl(key, jl)
            while True:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent", headers={"x-goog-api-key": key, "Content-Type": "application/json"}, json={"batch": {"display_name": "u7-bg-vozes-" + k, "input_config": {"file_name": fname}}}, timeout=90)
                if r.status_code == 429: time.sleep(45); continue
                r.raise_for_status(); break
            state[k] = {"name": r.json()["name"]}; json.dump(state, open(st_p, "w"), indent=1); print("lote", k, state[k]["name"], flush=True)
        while True:
            body = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{state[k]['name']}", headers={"x-goog-api-key": key}, timeout=60).json(); m = body.get("metadata", body); stt = m.get("state")
            if stt == "BATCH_STATE_SUCCEEDED": break
            if stt in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"): raise SystemExit("lote " + stt)
            print(time.strftime("%H:%M:%S"), k, stt, flush=True); time.sleep(30)
        out = m.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
        pedacos = {}
        with requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out}:download?alt=media", headers={"x-goog-api-key": key}, timeout=(30, 600), stream=True) as dl:
            dl.raise_for_status()
            for raw in dl.iter_lines(chunk_size=1 << 20):
                if not raw: continue
                it = json.loads(raw.decode("utf-8"))
                try:
                    part = it["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]; b = base64.b64decode(part["data"])
                    a, sr = sf.read(io.BytesIO(b), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(b, dtype=np.int16).astype(np.float32) / 32768, 24000)
                    pedacos[it["key"]] = (a.mean(1) if a.ndim > 1 else a, sr)
                except Exception: print("sem audio", it.get("key"))
        por = {}
        for kk, v in pedacos.items():
            pid, ci, n = kk.split("__"); por.setdefault(pid, [None] * int(n))[int(ci)] = v
        for pid, l in por.items():
            if any(x is None for x in l): continue
            sr = l[0][1]; peças = []
            for a, _ in l:
                a = bg.gentle_trim(a, sr)
                if peças: peças.append(np.zeros(int(0.20 * sr), np.float32))
                peças.append(bg.level(a))
            sf.write(os.path.join(PW, pid + ".wav"), np.concatenate(peças), sr, subtype="PCM_16")
        state[k]["feito"] = True; json.dump(state, open(st_p, "w"), indent=1); print("lote", k, "salvo", len(por), flush=True)
def montar(clips, so=None):
    n = 0
    for c in clips:
        if so is not None and c["file"] not in so: continue
        src = [os.path.join(PW, p["id"] + ".wav") for p in c["parts"]]
        if not all(os.path.exists(s) for s in src): print("faltam partes", c["file"]); continue
        peças, sr = [], 24000
        for p, s in zip(c["parts"], src):
            w, sr = sf.read(s, dtype="float32"); w = w.mean(1) if w.ndim > 1 else w
            w = bg.level(w, target_rms=0.048 if p["w"] else 0.078)
            if not len(w): continue
            if peças: peças.append(np.zeros(int(0.24 * sr), np.float32))
            peças.append(w)
        out = os.path.join(NOVOS, c["file"] + ".ogg")
        if c["fx"]:
            tmp = os.path.join(W, "_tmp.wav"); sf.write(tmp, np.concatenate(peças), sr); sib.pack_clip_ogg(tmp, out, fx=c["fx"], speed=1.25); os.remove(tmp)
        else:
            bg.encode_ogg_speed((out, np.concatenate(peças), sr, 1.25))
        n += 1
    print("montados", n, flush=True)
def qa(clips, so=None):
    import torch, librosa
    from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo"); wm = AutoModelForSpeechSeq2Seq.from_pretrained("openai/whisper-large-v3-turbo", dtype=torch.float16).to("cuda")
    norm = lambda s: re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()).split()
    NEG = {"nao", "nem", "nunca", "jamais", "ninguem", "nada", "nenhum", "nenhuma"}
    qp = os.path.join(W, "qa.json"); res = json.load(open(qp, encoding="utf-8")) if os.path.exists(qp) else {}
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
        res[c["file"]] = {"sim": round(s, 3), "neg": sum(w in NEG for w in r_) > sum(w in NEG for w in h_), "ouvido": h, "texto": ref}
    json.dump(res, open(qp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ruins = [f for f, r in res.items() if r["sim"] < 0.78 or r["neg"]]; json.dump(ruins, open(os.path.join(W, "ruins.json"), "w"), indent=1)
    print("conferidos", len(res), "ruins", len(ruins), flush=True)
def instalar(clips):
    n = 0
    for c in clips:
        nv = os.path.join(NOVOS, c["file"] + ".ogg"); dst = os.path.join(PACK, c["file"] + ".ogg")
        if not os.path.exists(nv): continue
        if os.path.exists(dst) and not os.path.exists(os.path.join(BK, c["file"] + ".ogg")): shutil.copy2(dst, BK)
        shutil.copy2(nv, dst); n += 1
    cm = os.path.join(VP, "gemini", "cast_gemini_map.json"); m = json.load(open(cm, encoding="utf-8")); shutil.copy2(cm, cm + ".antes_trocar_vozes")
    for s, voz in escolher().items(): m[str(s)] = [voz, ESTILOS[s]]
    json.dump(m, open(cm, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("instalados", n, "| elenco atualizado", flush=True)
if __name__ == "__main__":
    etapa = sys.argv[1]
    if etapa == "refazer":
        ruins = json.load(open(os.path.join(W, "ruins.json"))); json.dump(ruins, open(os.path.join(W, "refazer.json"), "w")); REFAZER.update(ruins)
        cl = plano(); sub = [c for c in cl if c["file"] in REFAZER]; gravar(sub, "refazer"); montar(cl, set(ruins)); qa(cl, set(ruins))
    else:
        cl = plano(); print("clipes", len(cl), "partes novas", len({p['id'] for c in cl for p in c['parts'] if p['novo']}), flush=True)
        if etapa == "tudo": gravar(cl, "vozes"); montar(cl); qa(cl)
        elif etapa == "qa": qa(cl)
        elif etapa == "instalar": instalar(cl)
