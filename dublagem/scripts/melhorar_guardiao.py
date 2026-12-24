"""Melhora a voz do Guardiao:
1. Gera via Batch API (4 reqs, voz Algenib) risadas diabolicas NATIVAS na mesma voz do Guardiao
   para: Pobre Avatar (slot 22), Caderno (slot 3), Bons sonhos (slot 1) e final da Intro ('mestre!').
2. Aplica efeito cinematografico de vilao de cinema (pitch grave 0.86 + camada sub-grave sombria
   em -14dB estilo Diablo/Ultima VII + reverb de caverna) em TODAS as 19 falas e na introducao.
3. Reempacota patch/u7speech.spc, patch/introsnd.dat e atualiza a pasta comparacao/.
"""
import base64, io, json, os, shutil, struct, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import dublar_guardiao as dg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

NEW_LAUGH_PROMPTS = {
    "spc_22": "[português do Brasil, voz muito grave, sinistra e debochada de vilão] Pobre Avatar... pobre, pobre Avatar... [risada diabólica profunda e maligna] Há, há, há, há, há!",
    "spc_03": "[português do Brasil, voz muito grave, triunfante e maligna de vilão] Obrigado pelas informações no caderno, Avatar! Foram muito úteis! [risada diabólica grave e triunfante] Há, há, há, há, há!",
    "spc_01": "[português do Brasil, voz muito grave, calma e ameaçadora de vilão] Sim, descansa, meu amigo. Descansa e cura-te, para que fiques forte e capaz de enfrentar os perigos diante de ti. Bons sonhos! [risada baixa, grave e sinistra] Heh, heh, heh...",
    "intro_13b": "[português do Brasil, voz muito grave, triunfante e maligna de vilão] mestre! [risada diabólica grave e poderosa] Há, há, há, há, há!",
}


def apply_epic_guardian_fx(in_wav, out_wav, target_sr=22222, speed_mult=1.0):
    """Efeito cinematografico do Guardiao:
    - Voz principal em pitch 0.86 (grave natural e imponente)
    - Sombra sub-grave em pitch 0.74 (misturada a 22%, dando peso demoniaco sem embolar)
    - Reverb de caverna + reforco de graves + limiter
    """
    def atempo_chain(val):
        parts = []
        r = val
        while r > 2.0:
            parts.append("atempo=2.0")
            r /= 2.0
        while r < 0.5:
            parts.append("atempo=0.5")
            r /= 0.5
        parts.append(f"atempo={r:.4f}")
        return ",".join(parts)

    p_main = 0.87
    p_sub = 0.74
    at_main = atempo_chain((1.0 / p_main) * speed_mult)
    at_sub = atempo_chain((1.0 / p_sub) * speed_mult)

    fc = (
        f"[0:a]asplit=2[a1][a2];"
        f"[a1]asetrate=24000*{p_main},aresample=24000,{at_main}[main];"
        f"[a2]asetrate=24000*{p_sub},aresample=24000,{at_sub},lowpass=f=650,volume=0.22[sub];"
        f"[main][sub]amix=inputs=2:duration=first:normalize=0,"
        f"equalizer=f=95:t=q:w=1.1:g=5.0,"
        f"aecho=0.84:0.80:52|108|165:0.26|0.14|0.07,"
        f"alimiter=limit=0.92[out]"
    )
    cmd = [
        FFMPEG, "-y", "-loglevel", "error",
        "-i", in_wav,
        "-filter_complex", fc,
        "-map", "[out]",
        "-ar", str(target_sr), "-ac", "1",
        out_wav,
    ]
    subprocess.run(cmd, check=True)


def main():
    api_key = bg.get_api_key()
    reqs = []
    for key, prompt in NEW_LAUGH_PROMPTS.items():
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": dg.VOICE}}
                    },
                },
            },
        })

    jsonl_path = os.path.join(dg.OUT_DIR, "guardian_laughs_batch.jsonl")
    with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
        for r in reqs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    fname = bg.upload_jsonl(api_key, jsonl_path)
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{dg.MODEL}:batchGenerateContent",
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json={"batch": {"display_name": "u7-bg-guardian-laughs", "input_config": {"file_name": fname}}},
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
        audio = dg.trim_silence(audio, sr)
        sf.write(os.path.join(dg.RAW_DIR, f"{key}.wav"), audio, sr)
        print(f"  Salvo bruto com risada nativa: {key}.wav ({len(audio)/sr:.2f}s)", flush=True)

    # Reprocessa TODAS as 19 falas SPC com o novo FX epico unificado
    print("\nAplicando novo efeito epico em todas as 19 falas e montando patch/u7speech.spc...", flush=True)
    orig_spc = open(os.path.join(dg.STATIC_DIR, "U7SPEECH.SPC"), "rb").read()
    count = struct.unpack_from("<I", orig_spc, 0x54)[0]
    entries = []
    for i in range(count):
        off, sz = struct.unpack_from("<II", orig_spc, 0x80 + i * 8)
        orig_blob = orig_spc[off:off + sz] if sz > 0 else b""
        if i in dg.SPC_LINES:
            raw_p = os.path.join(dg.RAW_DIR, f"spc_{i:02d}.wav")
            fx_p = os.path.join(dg.FX_DIR, f"spc_{i:02d}.wav")
            apply_epic_guardian_fx(raw_p, fx_p, target_sr=22222, speed_mult=1.06)
            entries.append(dg.wav_to_voc_bytes(fx_p, sr_byte=211))
        else:
            entries.append(orig_blob)
    out_spc = os.path.join(dg.PATCH_DIR, "u7speech.spc")
    open(out_spc, "wb").write(dg.build_flex(entries))
    print(f"Gravado {out_spc} ({os.path.getsize(out_spc)} bytes).", flush=True)

    # Reprocessa a introducao inteira (com janela estendida no 13b ate 49.0s para a risada!)
    print("Montando nova introducao com risada nativa e FX epico...", flush=True)
    TARGET_SR = 10753
    TOTAL_SAMPLES = 528000
    timeline = np.zeros(TOTAL_SAMPLES, dtype=np.float32)
    timeline_hq = np.zeros(int(TOTAL_SAMPLES * 24000 / TARGET_SR) + 24000, dtype=np.float32)

    for sid, start_s, end_s, _text in dg.INTRO_SEGMENTS:
        if sid == "13b":
            end_s = 49.00  # janela estendida para 'mestre! + risada diabolica'
        raw_p = os.path.join(dg.RAW_DIR, f"intro_{sid}.wav")
        w_raw, sr_raw = sf.read(raw_p, dtype="float32")
        dur_raw = len(w_raw) / sr_raw
        win_dur = max(0.5, end_s - start_s)
        speed_mult = max(1.0, (dur_raw / win_dur) * 1.02)
        fx_10 = os.path.join(dg.FX_DIR, f"intro_{sid}_10k.wav")
        fx_24 = os.path.join(dg.FX_DIR, f"intro_{sid}_24k.wav")
        apply_epic_guardian_fx(raw_p, fx_10, target_sr=TARGET_SR, speed_mult=speed_mult)
        apply_epic_guardian_fx(raw_p, fx_24, target_sr=24000, speed_mult=speed_mult)

        w10, _ = sf.read(fx_10, dtype="float32")
        if w10.ndim > 1: w10 = w10.mean(axis=1)
        pos = int(round(start_s * TARGET_SR))
        ep = min(TOTAL_SAMPLES, pos + len(w10))
        timeline[pos:ep] += w10[:ep - pos]

        w24, _ = sf.read(fx_24, dtype="float32")
        if w24.ndim > 1: w24 = w24.mean(axis=1)
        p24 = int(round(start_s * 24000))
        e24 = min(len(timeline_hq), p24 + len(w24))
        timeline_hq[p24:e24] += w24[:e24 - p24]

    pk = float(np.max(np.abs(timeline)))
    if pk > 1e-4: timeline *= (0.93 / pk)
    pk24 = float(np.max(np.abs(timeline_hq)))
    if pk24 > 1e-4: timeline_hq *= (0.93 / pk24)

    hq_path = os.path.join(dg.OUT_DIR, "intro_guardiao_gemini_24k.wav")
    sf.write(hq_path, timeline_hq, 24000)

    orig_intro = bytearray(open(os.path.join(dg.STATIC_DIR, "INTROSND.DAT"), "rb").read())
    blk = struct.unpack_from("<H", orig_intro, 20)[0]
    payload = blk + 6
    u8 = np.clip(np.round(timeline * 127.0) + 128, 0, 255).astype(np.uint8).tobytes()
    orig_intro[payload:payload + TOTAL_SAMPLES] = u8
    out_intro = os.path.join(dg.PATCH_DIR, "introsnd.dat")
    open(out_intro, "wb").write(orig_intro)
    print(f"Gravado {out_intro} ({len(orig_intro)} bytes).", flush=True)

    # Atualiza pasta comparacao/
    comp = os.path.join(dg.OUT_DIR, "comparacao")
    shutil.copy2(hq_path, os.path.join(comp, "3_intro_DEPOIS_ptbr_gemini.wav"))
    for slot, name in [(29, "direcao_apropriada"), (4, "armadilha"), (22, "pobre_avatar")]:
        shutil.copy2(os.path.join(dg.FX_DIR, f"spc_{slot:02d}.wav"),
                     os.path.join(comp, f"fala_{name}_DEPOIS_ptbr.wav"))

    def load24(p):
        w, sr = sf.read(p, dtype="float32")
        if w.ndim > 1: w = w.mean(axis=1)
        if sr != 24000:
            n = int(len(w) * 24000 / sr)
            w = np.interp(np.linspace(0, len(w) - 1, n), np.arange(len(w)), w).astype(np.float32)
        pk_w = float(np.max(np.abs(w)))
        return w * (0.9 / pk_w) if pk_w > 1e-4 else w

    sil_s = np.zeros(int(24000 * 0.6), dtype=np.float32)
    sil_l = np.zeros(int(24000 * 1.2), dtype=np.float32)
    parts = []
    for slot in [29, 4, 22]:
        parts.extend([load24(fr"C:\Games\Ultima\voz_pt\guardian\orig_wav\spc_{slot:02d}.wav"), sil_s,
                      load24(os.path.join(dg.FX_DIR, f"spc_{slot:02d}.wav")), sil_l])
    sf.write(os.path.join(comp, "0_COMPARACAO_DIRETA_3_falas_antes_e_depois.wav"), np.concatenate(parts), 24000)
    print("CONCLUIDO! Comparacoes atualizadas.", flush=True)


if __name__ == "__main__":
    main()
