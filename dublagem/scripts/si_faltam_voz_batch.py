r"""Grava as 20 falas de C:\Games\Ultima\voz_pt\verificacao\faltam_voz_si.txt via Batch API,
aplica o FX correspondente do personagem, empacota em 1.25x no pacote_serpentisle e valida no Whisper."""
import base64
import io
import json
import os
import sys
import time
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import si_batch_dialogos as sb

# (file_stem, voice, style, fx, text)
ITEMS = [
    ("0363_0046_0", "Sulafat",     "monja sábia e serena",             "normal",    "Saudações, herói de outro mundo!"),
    ("0417_06c6_0", "Kore",        "mulher prática e enérgica",        "normal",    "As profundezas pertencem aos Homens-Rato, sem falar no calor escaldante. É por isso que o portão deve ficar sempre trancado."),
    ("0417_06ee_0", "Kore",        "mulher prática e enérgica",        "normal",    "mas eu poderia esquecer que vi alguém descendo lá, se o preço fosse bom o bastante..."),
    ("041c_0650_0", "Pulcherrima", "mulher firme e elegante",          "normal",    "ele é meramente o mais recente mestre dos feitiços antigos que encontrou em certas ruínas soterradas. Diz-se que autômatos serviam aqueles que habitavam esta terra antigamente."),
    ("041c_0658_0", "Pulcherrima", "mulher firme e elegante",          "normal",    "ele pode apenas reanimar os autômatos quebrados que são descobertos nas ruínas."),
    ("0427_05f8_1", "Sulafat",     "mulher calorosa e sábia",          "normal",    "Gostarias de ouvi-la de novo?"),
    ("0427_0640_1", "Sulafat",     "mulher calorosa e sábia",          "normal",    "Gostarias de ouvi-la de novo?"),
    ("043a_0e19_1", "Kore",        "mulher prática e enérgica",        "normal",    "É esperto e astuto. Quase me faz pensar que pode ser um Daemon de algum tipo, liderando-os para dominar o mundo. Cozinhar-nos-ão a todos se puderem, com certeza."),
    ("04ca_0108_1", "Sadaltager",  "voz calma e formal",               "automaton", "Ser sincero e justo em todos os teus tratos dar-te-á mais poder do que jamais tiveste."),
    ("04da_02bc_1", "Sulafat",     "mulher calorosa e sábia",          "normal",    "Já ouviste todas as minhas canções."),
    ("04da_0327_1", "Sulafat",     "mulher calorosa e sábia",          "normal",    "Gostarias de ouvi-la?"),
    ("061a_00a5_0", "Pulcherrima", "mulher irônica e provocadora",     "normal",    "Ah, deixa para lá! Tu não entenderias!"),
    ("06cf_0071_0", "Umbriel",     "homem reservado",                  "normal",    "Maligna ela era, matando homens antes que soubéssemos o que caía sobre nós. Nós a matamos, embora ela tenha levado muitos homens consigo mesmo ao cair. Só eu sobrevivi, embora tema que não por muito tempo."),
    ("0417_070d_0", "Kore",        "mulher prática e enérgica",        "normal",    "Eu poderia ficar tentada a te emprestar a chave por um preço..."),
    ("0417_0711_0", "Kore",        "mulher prática e enérgica",        "normal",    "mas não até que tenhas encontrado um meio de te proteger das temperaturas escaldantes. Te dar a chave agora significaria morte certa se fosses imprudente o bastante para te aventurar lá."),
    ("0417_0715_0", "Kore",        "mulher prática e enérgica",        "normal",    "Uma espada pode te proteger dos Homens-Rato, mas apenas magia pode te salvar do calor pavoroso."),
    ("0417_0719_0", "Kore",        "mulher prática e enérgica",        "normal",    "Volta a mim pela chave quando tiveres encontrado os meios de sobreviver ao calor."),
    ("0417_0725_0", "Kore",        "mulher prática e enérgica",        "normal",    "Ouvi dizer que tens magia para te proteger do calor nas catacumbas. Espero que tenhas pensado em levar reagentes suficientes, não que vás sobreviver aos Homens-Rato..."),
    ("0437_0731_0", "Pulcherrima", "mulher nobre e refinada",          "normal",    "Estou tão feliz que tenhas vindo... Mas onde está o Bom Bardo Iolo?"),
    ("04db_006b_0", "Schedar",     "homem rindo",                      "normal",    "Há, há, há, há, há!"),
]


def main():
    api_key = fix.get_api_key()
    reqs = []
    meta = {}
    for fn, voice, style, fx, text in ITEMS:
        meta[fn] = (voice, style, fx, text)
        reqs.append({
            "key": fn,
            "request": {
                "contents": [{"parts": [{"text": f"[português do Brasil, {style}] {text}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            },
        })

    jsonl = os.path.join(sb.GEM_SI, "si_faltam_20.jsonl")
    with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-si-faltam-20", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    bname = r.json()["name"]
    print("Batch enviado:", bname, flush=True)

    while True:
        time.sleep(15)
        sr = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{bname}", headers={"x-goog-api-key": api_key}, timeout=60).json()
        m = sr.get("metadata", sr)
        st = m.get("state")
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = m.get("output", {}).get("responsesFile") or sr.get("response", {}).get("responsesFile")
            dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=120)
            dl.raise_for_status()
            for line in dl.text.splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                fn = item["key"]
                voice, style, fx, text = meta[fn]
                part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                raw = base64.b64decode(part["data"])
                a, sr_f = sf.read(io.BytesIO(raw), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                if a.ndim > 1:
                    a = a.mean(axis=1)
                wp = os.path.join(sb.PARTS_WAV_SI, f"{fn}_faltam.wav")
                sf.write(wp, a, sr_f)
                sb.pack_clip_ogg(wp, os.path.join(sb.PACK_SI, f"{fn}.ogg"), fx=fx, speed=1.25)
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for fn, voice, style, fx, text in ITEMS:
        w, sr = sf.read(os.path.join(sb.PACK_SI, f"{fn}.ogg"), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe", language="pt")
        print(f"  [{fn}.ogg] ({len(w)/sr:4.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
