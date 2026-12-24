r"""Dubla todas as 14 falas da abertura e do final de Serpent Isle em patch\intro.dat
(guard1, guard2, lb1, lb2, gdian, lb3, win1..win8, mantendo thndr original),
casando 100% com as legendas PT-BR (mensagens_pt.mjs) e usando as exatas vozes do Black Gate
(Lord British=Orus, Guardiao=Algenib+FX, Serpente da Terra=Orus+FX cosmico)."""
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
import si_dublar_sispeech as sd

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SI_INTRO = r"C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND\patch\intro.dat"
OUT_DIR = r"C:\Games\Ultima\voz_pt\work_si\intro_end_pt"
os.makedirs(OUT_DIR, exist_ok=True)

# (name, role, voice, orig_dur, prompt)
CLIPS = [
    ("guard1", "guard",    "Achird",  0.89, "[português do Brasil] Meu senhor."),
    ("guard2", "guard",    "Achird",  7.14, "[português do Brasil] Entre os pertences de Batlin, só achamos este pergaminho mágico... e um mapa mostrando o caminho para um lugar chamado Serpent Isle."),
    ("lb1",    "lb",       "Orus",    2.41, "[português do Brasil] De fato. Põe sobre a mesa."),
    ("lb2",    "lb",       "Orus",    1.31, "[português do Brasil, gritando em alerta] Afastai-vos!"),
    ("gdian",  "guardian", "Algenib", 19.04, "[português do Brasil, voz muito grave e ameaçadora de vilão] Batlin! Caso o Avatar destrua o Portal Negro, seguirás a ingênua humana Gwenno até a Serpent Isle. Lá revelarei meu plano para destruir Britannia!"),
    ("lb3",    "lb",       "Orus",    5.66, "[português do Brasil, tom grave e preocupado] É o meu pior temor! Preciso mandar o Avatar pelos pilares até a Serpent Isle!"),
    ("win1",   "earth",    "Orus",    5.27, "[português do Brasil, voz calma e solene] Pronto, terminamos. O equilíbrio foi restaurado."),
    ("win2",   "earth",    "Orus",    16.83, "[português do Brasil, voz calma e solene] Serpent Isle, Britannia, tua Terra, o universo inteiro, tudo está salvo. Não te preocupes com Dupre. Ele é um conosco, e está contente."),
    ("win3",   "earth",    "Orus",    3.68, "[português do Brasil, voz calma e grata] Adeus, Avatar. Nós te agradecemos."),
    ("win4",   "guardian", "Algenib", 6.16, "[português do Brasil, voz muito grave e irônica de vilão] Ora, ora, ora, Avatar. Conseguiste me frustrar mais uma vez."),
    ("win5",   "guardian", "Algenib", 5.01, "[português do Brasil, voz muito grave e ameaçadora de vilão] Ao restaurar o equilíbrio onde antes reinava o caos, salvaste teu mundo maldito."),
    ("win6",   "guardian", "Algenib", 6.19, "[português do Brasil, voz muito grave e sinistra de vilão] Mas agora aqui estás, parado à beira da Eternidade. Para onde irias?"),
    ("win7",   "guardian", "Algenib", 3.00, "[português do Brasil, voz muito grave e debochada de vilão] De volta a Britannia? Para a Terra?"),
    ("win8",   "guardian", "Algenib", 6.39, "[português do Brasil, voz muito grave e ameaçadora de vilão] Talvez te juntes a mim em um mundo completamente diferente? Temos contas a acertar!"),
]


def process_clip(role, in_wav, out_wav, orig_dur):
    raw_dur = sf.info(in_wav).duration
    # So acelera suavemente se exceder a duracao original (para nunca embolar com a proxima fala)
    speed = 1.0
    if raw_dur > orig_dur * 0.96:
        speed = min(1.38, raw_dur / (orig_dur * 0.93))
    if role == "guardian":
        mg.apply_epic_guardian_fx(in_wav, out_wav, target_sr=22222, speed_mult=speed)
    elif role == "earth":
        fc = (
            f"[0:a]asplit=2[a1][a2];"
            f"[a1]asetrate=24000*0.85,aresample=24000,atempo={(1.0/0.85)*speed:.4f},highpass=f=60[main];"
            f"[a2]asetrate=24000*0.72,aresample=24000,atempo={(1.0/0.72)*speed:.4f},lowpass=f=380,volume=0.32[sub];"
            f"[main][sub]amix=inputs=2:duration=first:normalize=0,"
            f"aecho=0.86:0.84:55|125|210:0.28|0.16|0.08,apad=pad_dur=0.20,alimiter=limit=0.92[out]"
        )
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", in_wav, "-filter_complex", fc, "-map", "[out]", "-ar", "22222", "-ac", "1", out_wav], check=True)
    else:
        af = f"atempo={speed:.4f},alimiter=limit=0.92"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", in_wav, "-af", af, "-ar", "22222", "-ac", "1", out_wav], check=True)
    return speed


def main():
    api_key = fix.get_api_key()
    reqs = []
    meta_map = {}
    for name, role, voice, orig_dur, prompt in CLIPS:
        meta_map[name] = (role, voice, orig_dur)
        reqs.append({
            "key": name,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            },
        })

    jsonl = os.path.join(OUT_DIR, "si_intro_end.jsonl")
    with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    fname = bg.upload_jsonl(api_key, jsonl)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-si-intro-end-14", "input_config": {"file_name": fname}}},
        timeout=60,
    )
    r.raise_for_status()
    bname = r.json()["name"]
    print("Batch SI Intro+Final enviado:", bname, flush=True)
    out_file = None
    while True:
        time.sleep(15)
        sr_resp = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{bname}", headers={"x-goog-api-key": api_key}, timeout=60).json()
        meta = sr_resp.get("metadata", sr_resp)
        st = meta.get("state")
        print("  Status:", st, flush=True)
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or sr_resp.get("response", {}).get("responsesFile")
            break
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            raise RuntimeError(f"Batch falhou: {st}")

    dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=120)
    dl.raise_for_status()

    voc_bytes = {}
    fx_wavs = {}
    for line in dl.text.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        name = item["key"]
        role, voice, orig_dur = meta_map[name]
        part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw_b = base64.b64decode(part["data"])
        audio, sr = sf.read(io.BytesIO(raw_b), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        raw_p = os.path.join(OUT_DIR, f"{name}_raw.wav")
        fx_p = os.path.join(OUT_DIR, f"{name}_fx.wav")
        sf.write(raw_p, audio, sr)
        spd = process_clip(role, raw_p, fx_p, orig_dur)
        voc_bytes[name] = sd.encode_voc_22k(fx_p)
        fx_wavs[name] = fx_p
        print(f"  {name:8s}: fx={sf.info(fx_p).duration:5.2f}s (orig={orig_dur:5.2f}s, speed={spd:.2f}x)", flush=True)

    # Backup e rebuild de patch\intro.dat (IFF FORM INTR)
    bak = SI_INTRO + ".bak_orig_voc"
    if not os.path.exists(bak):
        shutil.copy2(SI_INTRO, bak)
    src = open(bak, "rb").read()
    assert src[:4] == b"FORM" and src[8:12] == b"INTR"
    out_chunks = bytearray()
    pos = 12
    while pos + 8 <= len(src):
        tag = src[pos:pos + 4]
        sz = struct.unpack_from(">I", src, pos + 4)[0]
        chunk = src[pos + 8:pos + 8 + sz]
        pos += 8 + sz + (sz & 1)
        if tag == b"VOCF":
            name = chunk[:8].split(b"\x00")[0].decode("ascii")
            if name in voc_bytes:
                chunk = chunk[:8] + voc_bytes[name]
                sz = len(chunk)
        out_chunks += tag + struct.pack(">I", sz) + chunk
        if sz & 1:
            out_chunks += b"\x00"
    final_dat = b"FORM" + struct.pack(">I", 4 + len(out_chunks)) + b"INTR" + bytes(out_chunks)
    with open(SI_INTRO, "wb") as f:
        f.write(final_dat)
    print(f"Atualizado {SI_INTRO} ({len(final_dat)} bytes, 14 falas dubladas + thndr original)!", flush=True)

    # Whisper check em todas as 14 falas
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for name, _, _, _, _ in CLIPS:
        w, sr = sf.read(fx_wavs[name], dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe", language="pt")
        print(f"  [{name:8s}] ({len(w)/sr:5.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
