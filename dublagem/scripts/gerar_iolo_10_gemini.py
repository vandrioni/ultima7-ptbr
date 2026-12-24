"""Gera as 10 primeiras falas jogaveis do Iolo em portugues brasileiro usando
Google AI Studio (Gemini 3.8 Flash TTS, voz Enceladus) com direcao de atuacao
por fala (espanto, riso caloroso, sussurro, seriedade) e grava os .ogg em pacote_blackgate.
"""
import base64, io, json, os, re, time
import numpy as np
import requests
import soundfile as sf

VOZ_PT = r"C:\Games\Ultima\voz_pt"
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
RAW_DIR = os.path.join(VOZ_PT, "gemini", "iolo_10")
ENV_PATH = os.path.join(VOZ_PT, ".env")

MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
]
MODEL = MODELS[0]
VOICE = "Enceladus"

# (arquivo_ogg_sem_ext, direcao_atuacao, texto_fala, sussurro)
FALAS_10 = [
    (
        "0401_019a_1_ff8b597a",
        "[warm, gravelly elderly Brazilian Portuguese bard, astonished joy, soft human breath]",
        "Se eu não confiasse na infalibilidade dos meus próprios olhos, não acreditaria! Eu justamente pensava comigo: 'Ah, se o Avatar estivesse aqui!' E então...",
        False,
    ),
    (
        "0401_019a_2",
        "[warm, gravelly elderly Brazilian Portuguese bard, joyful chuckle, triumphant]",
        "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!",
        False,
    ),
    (
        "0401_019a_3_9db1505f",
        "[warm, gravelly elderly Brazilian Portuguese bard, amazed and fond, gentle sigh]",
        "Percebes, Avatar, que se passaram duzentos anos britanianos desde nosso último encontro? Ora, tu não envelheceste nada!",
        False,
    ),
    (
        "0401_019e_0",
        "[whispering softly and conspiratorially, warm elderly Brazilian Portuguese bard, quiet intimate tone]",
        "Graças, sem dúvida, à diferença na estrutura do tempo entre nossa terra natal e Britânia?",
        True,
    ),
    (
        "0401_019e_1",
        "[speaking aloud again, warm gravelly elderly Brazilian Portuguese bard, gentle good-humored chuckle]",
        "Eu envelheci um pouco, como podes ver. Mas é claro, fiquei aqui em Britânia todo esse tempo.",
        False,
    ),
    (
        "0401_019e_2",
        "[warm, gravelly elderly Brazilian Portuguese bard, excited and welcoming, joyful]",
        "Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic!",
        False,
    ),
    (
        "0401_01dc_1",
        "[warm, gravelly elderly Brazilian Portuguese bard, suddenly somber and serious, soft sigh]",
        "Ah, sim. Nosso amigo Petre descobriu algo realmente medonho esta manhã. Dá uma olhada dentro dos estábulos. Eu te acompanho.",
        False,
    ),
    (
        "0401_0364_0",
        "[warm, gravelly elderly Brazilian Portuguese bard, gentle friendly greeting]",
        "Sim, meu amigo?",
        False,
    ),
    (
        "0401_0379_0_8483b4cb",
        "[warm, gravelly elderly Brazilian Portuguese bard, playfully incredulous and amused, light chuckle]",
        "O quê, estás brincando, milorde? Não conheces teu velho amigo Iolo?",
        False,
    ),
    (
        "0401_0379_0_8041682b",
        "[warm, gravelly elderly Brazilian Portuguese bard, playfully incredulous and amused, light chuckle]",
        "O quê, estás brincando, milady? Não conheces teu velho amigo Iolo?",
        False,
    ),
    (
        "0401_0392_0_5f1b70c7",
        "[warm, gravelly elderly Brazilian Portuguese bard, solemn and grave, quiet concern]",
        "Precisas ver com teus próprios olhos, Avatar. Prepara-te, meu amigo. É uma visão realmente horrível.",
        False,
    ),
]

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

def synth(api_key, prompt_text):
    last_err = ""
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        # 2.5 preview usa "Say ...:" em vez de colchetes
        txt = prompt_text
        if model.startswith("gemini-2.5") and txt.startswith("["):
            end = txt.find("]")
            if end > 0:
                txt = f"Say in a {txt[1:end]}: {txt[end+1:].strip()}"
        body = {
            "contents": [{"parts": [{"text": txt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": VOICE}
                    }
                },
            },
        }
        for attempt in range(2):
            r = requests.post(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json=body,
                timeout=90,
            )
            if r.status_code == 429:
                last_err = f"{model}: 429"
                print(f"  {model}: cota 429, tentando proximo modelo...", flush=True)
                break
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3)
                continue
            r.raise_for_status()
            part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw = base64.b64decode(part["data"])
            if "wav" in part.get("mimeType", ""):
                w, sr = sf.read(io.BytesIO(raw), dtype="float32")
            else:
                w = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                sr = 24000
            return w, sr, model
    raise RuntimeError(f"Falha em todos os modelos: {last_err}")

def main():
    env = open(ENV_PATH, encoding="utf-8-sig").read()
    api_key = re.search(r"^GEMINI_API_KEY=(.*)$", env, re.M).group(1).strip()

    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PACK_DIR, exist_ok=True)

    built = {"_kinds": ["speech"], "_engine": f"{MODEL}:{VOICE}"}
    for idx, (clip_id, direction, text, is_whisper) in enumerate(FALAS_10, 1):
        ogg_path = os.path.join(PACK_DIR, f"{clip_id}.ogg")
        raw_path = os.path.join(RAW_DIR, f"{clip_id}.wav")
        if os.path.exists(ogg_path) and os.path.exists(raw_path):
            built[clip_id] = [f"gemini:{clip_id}.wav"]
            print(f"[{idx}/{len(FALAS_10)}] {clip_id}.ogg (ja pronto)", flush=True)
            continue
        prompt = f"{direction} {text}"
        w, sr, used_model = synth(api_key, prompt)
        w = gentle_trim(w, sr)
        sf.write(raw_path, w, sr, subtype="PCM_16")
        target_rms = 0.048 if is_whisper else 0.078
        w_out = level(w, target_rms=target_rms)
        sf.write(ogg_path, w_out, sr, format="OGG", subtype="VORBIS")
        built[clip_id] = [f"gemini:{clip_id}.wav"]
        print(f"[{idx}/{len(FALAS_10)}] {clip_id}.ogg ({len(w)/sr:.2f}s, {used_model}, rms={target_rms})", flush=True)
        time.sleep(3)

    with open(os.path.join(PACK_DIR, "built.json"), "w", encoding="utf-8") as f:
        json.dump(built, f, indent=1)
    print("CONCLUIDO: 10 falas Gemini 3.8 TTS gravadas em", PACK_DIR)

if __name__ == "__main__":
    main()
