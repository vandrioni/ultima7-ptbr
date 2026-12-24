"""Dubla todos os 27 clipes nativos de STATIC\SISPEECH.SPC para patch\sispeech.spc via Batch API,
mantendo a exata voz do Guardiao (Algenib + FX BG), Dupre (Alnilam + eco etereo),
Serpente da Terra/Equilibrio (voz cosmica ancestral) e Serpente da Ordem (retumbante)."""
import base64
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import melhorar_guardiao as mg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SI_GAME = r"C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND"
OUT_DIR = r"C:\Games\Ultima\voz_pt\work_si\sispeech_pt"
os.makedirs(OUT_DIR, exist_ok=True)

# (slot, role, voice, prompt_text)
# Slot 23 e risada pura original do Guardiao -> mantemos original remasterizada!
SLOTS = [
    (0,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Apressa-te. O desequilíbrio fica mais forte."),
    (1,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Sua missão aqui está terminada. Ele agora pode partir para o Vazio."),
    (2,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Olha para o olho da lua."),
    (3,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Esqueceste alguma coisa."),
    (4,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Coloca o cajado, a armadura e a coroa sobre os altares."),
    (5,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Retorna quando tiveres os três artefatos do grande Hierofante: o cajado, a armadura e a coroa."),
    (6,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] As Serpentes de Pedra Negra. Deves ter as três serpentes de Pedra Negra."),
    (7,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Estás em equilíbrio. Tendo dominado tanto o Caos quanto a Ordem, eu te declaro digno de portar os emblemas do grande Hierofante do Equilíbrio."),
    (8,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Agora coloca os olhos da serpente diante de minha estátua."),
    (9,  "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Mata-me. Mata-me com a espada da serpente, e envia minha alma de volta ao Vazio."),
    (10, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Busca o templo, e dentro dele, o olho da lua."),
    (11, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Liberta Gwenno. Liberta-a do gelo."),
    (12, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] O tempo é curto. Segue adiante."),
    (13, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] O mago. A chave é o mago morto. Deves derrotá-lo."),
    (14, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] As cinzas. Coloca as cinzas sobre o altar."),
    (15, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Perdição do Caos... Ruína do Caos... Alma retorcida."),
    (16, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Um novo herói entrou neste mundo. Estou sonhando, ou ele é real?"),
    (17, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Quem és tu, estrangeiro? Por que não consigo ver-te? Maldito seja este desequilíbrio que encobre minha mente."),
    (18, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Sei que já nos encontramos antes, estrangeiro. Não te recordas?"),
    (19, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Herói de outro mundo, sabe que sou eu, a Grande Serpente da Terra, a quem libertaste da prisão nos dias de Exodus, o Destruidor. Se ao menos pudesses ajudar-me agora, Avatar."),
    (20, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Busca a trompa, a trompa dos Gwani. Busca-a nas profundezas sob as Montanhas Quebra-Crânios."),
    (21, "guardian", "Algenib",    "[português do Brasil, voz muito grave, calma e ameaçadora de vilão] Bons sonhos, Avatar... [risada baixa, grave e sinistra] Heh, heh, heh..."),
    (22, "guardian", "Algenib",    "[português do Brasil, voz muito grave, cruel e ameaçadora de vilão] Vê como eu recompenso aqueles que falham comigo!"),
    (24, "earth",    "Orus",       "[português do Brasil, entidade ancestral solene, grave e cósmica] Paguei minha dívida contigo, e nosso pacto está encerrado. Não te ajudarei novamente. Cuidado com as Perdições do Caos, Avatar!"),
    (25, "dupre",    "Alnilam",    "[português do Brasil, cavaleiro firme e angustiado falando com esforço] Avatar, sou eu, Dupre! Minha alma está fundida com a Serpente do Caos. Estou impedindo que ela te ataque, mas não sei por quanto tempo mais conseguirei resistir. Depressa, deves ir para a Ilha do Nascer do Sol!"),
    (26, "order",    "Rasalgethi", "[português do Brasil, entidade colossal furiosa, severa e autoritária] Pensas que podes acorrentar a Serpente da Ordem dentro de uma prisão de equilíbrio? Nunca! Servos da Ordem! Ataquem!"),
]


def apply_role_fx(role, in_wav, out_wav):
    if role == "guardian":
        mg.apply_epic_guardian_fx(in_wav, out_wav, target_sr=22222, speed_mult=1.0)
        return
    if role == "earth":
        # Voz cosmica ancestral estilo Senhor do Tempo (0.85 main + 0.72 sub + eco etereo do Vazio)
        fc = (
            "[0:a]asplit=2[a1][a2];"
            "[a1]asetrate=24000*0.85,aresample=24000,atempo=1.18,highpass=f=60[main];"
            "[a2]asetrate=24000*0.72,aresample=24000,atempo=1.39,lowpass=f=380,volume=0.32[sub];"
            "[main][sub]amix=inputs=2:duration=first:normalize=0,"
            "aecho=0.86:0.84:55|125|210:0.28|0.16|0.08,apad=pad_dur=0.25,alimiter=limit=0.92[out]"
        )
    elif role == "order":
        # Voz severa retumbante da Serpente da Ordem
        fc = (
            "[0:a]asplit=2[a1][a2];"
            "[a1]asetrate=24000*0.82,aresample=24000,atempo=1.22,highpass=f=60,treble=g=2[main];"
            "[a2]asetrate=24000*0.68,aresample=24000,atempo=1.47,lowpass=f=350,volume=0.38[sub];"
            "[main][sub]amix=inputs=2:duration=first:normalize=0,"
            "aecho=0.86:0.84:50|115:0.26|0.14,apad=pad_dur=0.25,alimiter=limit=0.92[out]"
        )
    else:  # dupre (Alnilam + eco etereo cosmico)
        fc = (
            "[0:a]aecho=0.86:0.85:48|110|185:0.26|0.14|0.07,apad=pad_dur=0.25,alimiter=limit=0.92[out]"
        )
    subprocess.run(
        [FFMPEG, "-y", "-loglevel", "error", "-i", in_wav, "-filter_complex", fc, "-map", "[out]", "-ar", "22222", "-ac", "1", out_wav],
        check=True,
    )


def encode_voc_22k(wav_path):
    w, sr = sf.read(wav_path, dtype="float32")
    if w.ndim > 1:
        w = w.mean(axis=1)
    peak = float(np.max(np.abs(w))) if len(w) else 1.0
    if peak > 0.95:
        w = w * (0.95 / peak)
    pcm = np.clip(np.round(w * 127.0 + 128.0), 0, 255).astype(np.uint8).tobytes()
    hdr = b"Creative Voice File\x1a" + struct.pack("<HHH", 0x001A, 0x010A, 0x1129)
    sr_byte = 211  # 22222 Hz
    blen = len(pcm) + 2
    blk = bytes([1, blen & 0xFF, (blen >> 8) & 0xFF, (blen >> 16) & 0xFF, sr_byte, 0]) + pcm
    return hdr + blk + b"\x00"


def main():
    api_key = fix.get_api_key()
    reqs = []
    meta_by_key = {}
    for slot, role, voice, prompt in SLOTS:
        key = f"si_spc_{slot:02d}"
        meta_by_key[key] = (slot, role, voice)
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            },
        })

    jsonl_path = os.path.join(OUT_DIR, "sispeech_batch.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-si-sispeech-26", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    batch_name = r.json()["name"]
    print("SISPEECH Batch enviado:", batch_name, flush=True)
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
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    dl = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
        headers={"x-goog-api-key": api_key},
        timeout=120,
    )
    dl.raise_for_status()

    voc_by_slot = {}
    fx_wavs = {}
    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        key = item["key"]
        slot, role, voice = meta_by_key[key]
        part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw_b = base64.b64decode(part["data"])
        mime = part.get("mimeType", "").lower()
        if "wav" in mime:
            audio, sr = sf.read(io.BytesIO(raw_b), dtype="float32")
        else:
            audio = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
            sr = 24000
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        raw_p = os.path.join(OUT_DIR, f"{key}_raw.wav")
        fx_p = os.path.join(OUT_DIR, f"{key}_fx.wav")
        sf.write(raw_p, audio, sr)
        apply_role_fx(role, raw_p, fx_p)
        voc_by_slot[slot] = encode_voc_22k(fx_p)
        fx_wavs[slot] = fx_p

    # Rebuild patch\sispeech.spc keeping slot 23 (original Guardian laugh) intact!
    src = open(os.path.join(SI_GAME, "STATIC", "SISPEECH.SPC"), "rb").read()
    hdr = src[:0x80]
    cnt = struct.unpack_from("<I", src, 0x54)[0]
    entries = []
    for i in range(cnt):
        off, ln = struct.unpack_from("<II", src, 0x80 + 8 * i)
        if i in voc_by_slot:
            entries.append(voc_by_slot[i])
        else:
            entries.append(src[off:off + ln] if ln else b"")
    out = bytearray(hdr)
    cur = 0x80 + 8 * cnt
    for ch in entries:
        out += struct.pack("<II", cur if ch else 0, len(ch))
        cur += len(ch)
    for ch in entries:
        out += ch
    dst_spc = os.path.join(SI_GAME, "patch", "sispeech.spc")
    with open(dst_spc, "wb") as f:
        f.write(out)
    print(f"Gravado {dst_spc} ({len(out)} bytes, {len(voc_by_slot)} slots dublados + slot 23 risada original)!", flush=True)

    # Whisper check on all 26 dubbed slots
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for slot in sorted(fx_wavs):
        w, sr = sf.read(fx_wavs[slot], dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe")
        print(f"  [spc_{slot:02d}] ({len(w)/sr:5.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
