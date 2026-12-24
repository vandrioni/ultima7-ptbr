"""Dubla TODAS as 19 falas do Guardiao em U7SPEECH.SPC + a fala completa da introducao
(INTROSND.DAT) usando Gemini 3.8 Flash TTS (voz Algenib, grave/sinistra) via Batch API,
aplica efeito cinematografico sutil (grave + eco de caverna) e grava em:
  - C:\\Games\\Ultima\\Ultima_7_-_Black_Gate_Plus_Addon-IND\\patch\\u7speech.spc
  - C:\\Games\\Ultima\\Ultima_7_-_Black_Gate_Plus_Addon-IND\\patch\\introsnd.dat
"""
import base64, io, json, os, re, struct, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg

GAME_DIR = r"C:\Games\Ultima\Ultima_7_-_Black_Gate_Plus_Addon-IND"
STATIC_DIR = os.path.join(GAME_DIR, "STATIC")
PATCH_DIR = os.path.join(GAME_DIR, "patch")
OUT_DIR = r"C:\Games\Ultima\voz_pt\guardian"
RAW_DIR = os.path.join(OUT_DIR, "gemini_raw")
FX_DIR = os.path.join(OUT_DIR, "gemini_fx")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
MODEL = "gemini-3.8-flash-tts"
VOICE = "Algenib"
TAG = "[português do Brasil, voz muito grave, imponente, sinistra e ameaçadora]"

# Mapeamento exato dos 19 slots falados de U7SPEECH.SPC -> legendas PT-BR oficiais da traducao (func 0614)
# (Slots 18, 19, 21, 30, 31, 32 sao risadas/efeitos sonoros — preservados do original!)
SPC_LINES = {
    1:  "Sim, descansa, meu amigo. Descansa e cura-te, para que fiques forte e capaz de enfrentar os perigos diante de ti. Bons sonhos!",
    2:  "Entra. Diz a eles que tu és o Avatar!",
    3:  "Obrigado pelas informações no caderno, Avatar! Foram muito úteis! Há há há há há!",
    4:  "Não entres! É uma armadilha! Não vês? É uma armadilha!",
    5:  "Não vais confiar no Senhor do Tempo, vais? Cuidado, meu amigo... não acredites nele!",
    6:  "Não entres! Certamente morrerás!",
    7:  "Avatar, não és bem-vindo aqui!",
    8:  "Tens certeza? Pensa de novo!",
    11: "Não, não, não! Pensa de novo!",
    13: "Parem o Avatar! Passarei pelo Portal Negro agora! Não o deixem chegar perto!",
    14: "Então, Avatar! O momento da verdade chegou! Podes destruir o Portal Negro, mas jamais retornarás à tua amada Terra. Ou podes atravessá-lo agora e ir para casa! A escolha é tua!",
    22: "Pobre Avatar... pobre, pobre Avatar...",
    23: "Muito bem, meu amigo! És verdadeiramente um Avatar!",
    24: "Estás viajando na direção errada, meu amigo!",
    25: "Vai embora!",
    26: "Isso é precisamente o que deves fazer, Avatar!",
    27: "É melhor não fazeres isso, Avatar!",
    28: "Sabes mesmo para onde estás indo, Avatar?",
    29: "Sim, essa é a direção apropriada para viajar, Avatar.",
}

# Janelas exatas da introducao (sincronizadas com legendas do Exult e lip-sync de MAINSHP[15])
INTRO_SEGMENTS = [
    ("00",  0.06,  1.65, "Avatar!"),
    ("01",  2.25,  4.60, "Sabe que Britânia adentrou"),
    ("02",  4.70,  6.95, "uma nova era de iluminação."),
    ("03",  7.52, 10.05, "Sabe que enfim chegou a hora"),
    ("04", 10.15, 12.80, "do verdadeiro Senhor de Britânia"),
    ("05", 12.90, 15.65, "assumir o lugar à frente de seu povo!"),
    ("06", 16.15, 19.35, "Sob minha tutela, Britânia florescerá,"),
    ("07", 19.60, 22.10, "e todo o povo se regozijará"),
    ("08a", 22.30, 24.80, "e renderá homenagem ao seu novo"),
    ("08b", 25.10, 26.55, "Guardião!"),
    ("09", 27.72, 31.95, "Sabe que também te ajoelharás ante mim, Avatar."),
    ("10", 32.25, 35.75, "Logo também reconhecerás minha autoridade"),
    ("11", 36.10, 38.50, "pois eu serei teu companheiro,"),
    ("12", 39.25, 41.35, "teu provedor,"),
    ("13a", 41.80, 43.35, "e teu"),
    ("13b", 43.67, 46.20, "mestre!"),
]


def trim_silence(w, sr, thresh=0.008, pad=0.04):
    loud = np.flatnonzero(np.abs(w) > thresh)
    if not len(loud):
        return w
    i0 = max(0, loud[0] - int(pad * sr))
    i1 = min(len(w), loud[-1] + int(pad * sr))
    return w[i0:i1]


def apply_guardian_fx(in_wav, out_wav, target_sr=22222, speed_mult=1.0):
    """Aplica timbre grave e imponente + eco sutil de caverna sem distorcer a fala."""
    # Pitch down ~10% (0.90x) mantendo naturalidade + bass boost + eco sutil + atempo
    pitch = 0.90
    atempo = (1.0 / pitch) * speed_mult
    # ffmpeg atempo aceita [0.5, 2.0]; encadeia se precisar
    atempo_filters = []
    rem = atempo
    while rem > 2.0:
        atempo_filters.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5:
        atempo_filters.append("atempo=0.5")
        rem /= 0.5
    atempo_filters.append(f"atempo={rem:.4f}")
    af = (
        f"asetrate=24000*{pitch},aresample=24000,"
        + ",".join(atempo_filters)
        + ",equalizer=f=110:t=q:w=1.2:g=4.5"
        + ",aecho=0.82:0.78:48|96:0.24|0.12"
        + ",alimiter=limit=0.92"
    )
    cmd = [
        FFMPEG, "-y", "-loglevel", "error",
        "-i", in_wav,
        "-af", af,
        "-ar", str(target_sr), "-ac", "1",
        out_wav,
    ]
    subprocess.run(cmd, check=True)


def wav_to_voc_bytes(wav_path, sr_byte=211):
    """Codifica WAV mono em Creative Voice File (.VOC) 8-bit unsigned PCM padrao Sound Blaster.
    sr_byte=211 => 1,000,000 / (256 - 211) = 22222.22 Hz (som bem limpo no Exult!).
    """
    w, sr = sf.read(wav_path, dtype="float32")
    if w.ndim > 1:
        w = w.mean(axis=1)
    # Normaliza pico em 0.92 para ficar com volume forte e claro no jogo
    pk = float(np.max(np.abs(w))) if len(w) else 0.0
    if pk > 1e-4:
        w = w * (0.92 / pk)
    u8 = np.clip(np.round(w * 127.0) + 128, 0, 255).astype(np.uint8).tobytes()

    # Header padrao VOC v1.10 (26 bytes)
    hdr = b"Creative Voice File\x1a" + struct.pack("<HHH", 0x001A, 0x010A, 0x1129)
    # Bloco tipo 1 (Sound Data): tamanho = len(u8) + 2
    blen = len(u8) + 2
    blk1 = bytes([1, blen & 0xFF, (blen >> 8) & 0xFF, (blen >> 16) & 0xFF, sr_byte, 0]) + u8
    return hdr + blk1 + b"\x00"


def build_flex(entries):
    """Grava arquivo Flex padrao Ultima VII (0xFFFF1A00)."""
    n = len(entries)
    header = bytearray(0x80)
    title = b"U7SPEECH PT-BR Gemini 3.8 TTS"
    header[:len(title)] = title
    struct.pack_into("<I", header, 0x50, 0xFFFF1A00)
    struct.pack_into("<I", header, 0x54, n)
    struct.pack_into("<I", header, 0x58, 0x000000CC)

    table = bytearray(n * 8)
    body = bytearray()
    cur_off = 0x80 + n * 8
    for i, blob in enumerate(entries):
        if blob:
            struct.pack_into("<II", table, i * 8, cur_off, len(blob))
            body.extend(blob)
            cur_off += len(blob)
        else:
            struct.pack_into("<II", table, i * 8, 0, 0)
    return bytes(header) + bytes(table) + bytes(body)


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(FX_DIR, exist_ok=True)
    os.makedirs(PATCH_DIR, exist_ok=True)
    api_key = bg.get_api_key()

    # 1. Monta requisicoes do mini-lote Batch API (19 falas SPC + 16 segmentos intro = 35 reqs)
    reqs = []
    for slot, text in SPC_LINES.items():
        reqs.append({
            "key": f"spc_{slot:02d}",
            "request": {
                "contents": [{"parts": [{"text": f"{TAG} {text}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
                    },
                },
            },
        })
    for sid, _st, _en, text in INTRO_SEGMENTS:
        reqs.append({
            "key": f"intro_{sid}",
            "request": {
                "contents": [{"parts": [{"text": f"{TAG} {text}"}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}
                    },
                },
            },
        })

    jsonl_path = os.path.join(OUT_DIR, "guardian_batch.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Subindo lote do Guardiao ({len(reqs)} falas, voz {VOICE})...", flush=True)
    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-guardian-ptbr", "input_config": {"file_name": fname}}},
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
            raise RuntimeError(f"Batch falhou: {st}")

    dl = requests.get(
        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
        headers={"x-goog-api-key": api_key},
        timeout=120,
    )
    dl.raise_for_status()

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
        audio = trim_silence(audio, sr)
        sf.write(os.path.join(RAW_DIR, f"{key}.wav"), audio, sr)

    print("Audios brutos salvos. Aplicando efeito do Guardiao e montando patch/u7speech.spc...", flush=True)

    # 2. Monta patch/u7speech.spc preservando risadas originais e substituindo os 19 slots falados
    orig_spc = open(os.path.join(STATIC_DIR, "U7SPEECH.SPC"), "rb").read()
    count = struct.unpack_from("<I", orig_spc, 0x54)[0]
    entries = []
    for i in range(count):
        off, sz = struct.unpack_from("<II", orig_spc, 0x80 + i * 8)
        orig_blob = orig_spc[off:off + sz] if sz > 0 else b""
        if i in SPC_LINES:
            raw_p = os.path.join(RAW_DIR, f"spc_{i:02d}.wav")
            fx_p = os.path.join(FX_DIR, f"spc_{i:02d}.wav")
            apply_guardian_fx(raw_p, fx_p, target_sr=22222, speed_mult=1.08)
            entries.append(wav_to_voc_bytes(fx_p, sr_byte=211))
        else:
            entries.append(orig_blob)

    out_spc = os.path.join(PATCH_DIR, "u7speech.spc")
    open(out_spc, "wb").write(build_flex(entries))
    print(f"Gravado {out_spc} ({os.path.getsize(out_spc)} bytes, 19 falas PT-BR + risadas originais).", flush=True)

    # 3. Monta patch/introsnd.dat sincronizado (528.000 amostras a 10.753 Hz, 8-bit unsigned PCM)
    TARGET_SR = 10753
    TOTAL_SAMPLES = 528000
    timeline = np.zeros(TOTAL_SAMPLES, dtype=np.float32)
    timeline_hq = np.zeros(int(TOTAL_SAMPLES * 24000 / TARGET_SR) + 24000, dtype=np.float32)

    for sid, start_s, end_s, _text in INTRO_SEGMENTS:
        raw_p = os.path.join(RAW_DIR, f"intro_{sid}.wav")
        w_raw, sr_raw = sf.read(raw_p, dtype="float32")
        dur_raw = len(w_raw) / sr_raw
        win_dur = max(0.5, end_s - start_s)
        # Se a fala ficar mais longa que a janela da legenda, acelera suavemente para caber sem cortar
        speed_mult = max(1.0, (dur_raw / win_dur) * 1.03)
        fx_p = os.path.join(FX_DIR, f"intro_{sid}_10k.wav")
        fx_hq = os.path.join(FX_DIR, f"intro_{sid}_24k.wav")
        apply_guardian_fx(raw_p, fx_p, target_sr=TARGET_SR, speed_mult=speed_mult)
        apply_guardian_fx(raw_p, fx_hq, target_sr=24000, speed_mult=speed_mult)

        w10, _ = sf.read(fx_p, dtype="float32")
        if w10.ndim > 1:
            w10 = w10.mean(axis=1)
        pos = int(round(start_s * TARGET_SR))
        end_pos = min(TOTAL_SAMPLES, pos + len(w10))
        timeline[pos:end_pos] += w10[:end_pos - pos]

        w24, _ = sf.read(fx_hq, dtype="float32")
        if w24.ndim > 1:
            w24 = w24.mean(axis=1)
        pos24 = int(round(start_s * 24000))
        end24 = min(len(timeline_hq), pos24 + len(w24))
        timeline_hq[pos24:end24] += w24[:end24 - pos24]

    # Normaliza timeline
    pk = float(np.max(np.abs(timeline)))
    if pk > 1e-4:
        timeline = timeline * (0.93 / pk)
    pk24 = float(np.max(np.abs(timeline_hq)))
    if pk24 > 1e-4:
        timeline_hq = timeline_hq * (0.93 / pk24)

    sf.write(os.path.join(OUT_DIR, "intro_guardiao_gemini_24k.wav"), timeline_hq, 24000)

    # Grava no mesmo container .VOC do INTROSND.DAT original
    orig_intro = bytearray(open(os.path.join(STATIC_DIR, "INTROSND.DAT"), "rb").read())
    block = struct.unpack_from("<H", orig_intro, 20)[0]
    payload = block + 6
    u8_intro = np.clip(np.round(timeline * 127.0) + 128, 0, 255).astype(np.uint8).tobytes()
    orig_intro[payload:payload + TOTAL_SAMPLES] = u8_intro
    out_intro = os.path.join(PATCH_DIR, "introsnd.dat")
    open(out_intro, "wb").write(orig_intro)
    print(f"Gravado {out_intro} ({len(orig_intro)} bytes).", flush=True)

    # 4. Revalidacao rapida com Whisper GPU nas 19 falas do Guardiao
    print("\nRevalidando as 19 falas do Guardiao com Whisper...", flush=True)
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    for slot, ref in SPC_LINES.items():
        w, sr = sf.read(os.path.join(FX_DIR, f"spc_{slot:02d}.wav"), dtype="float32")
        n16 = int(len(w) * 16000 / sr)
        w16 = np.interp(np.linspace(0, len(w) - 1, n16), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        print(f"  [slot {slot:2d}] ({len(w)/sr:4.2f}s) HYP: {hyp}", flush=True)

    print("\nCONCLUIDO COM SUCESSO!", flush=True)


if __name__ == "__main__":
    main()
