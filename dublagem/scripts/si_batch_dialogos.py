r"""Envia todas as partes unicas de job_si.json em 5 lotes sequenciais (respeitando limite de tokens
enfileirados do Tier 1) na Gemini 3.8 Flash TTS Batch API, baixa os WAVs 1.0x para
C:\Games\Ultima\voz_pt\gemini_si\parts_wav, aplica os FX especiais e empacota em 1.25x para
C:\Games\Ultima\voz_pt\pacote_serpentisle."""
import base64
import concurrent.futures
import io
import json
import os
import subprocess
import sys
import time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
WORK_SI = r"C:\Games\Ultima\voz_pt\work_si"
GEM_SI = r"C:\Games\Ultima\voz_pt\gemini_si"
PARTS_WAV_SI = os.path.join(GEM_SI, "parts_wav")
PACK_SI = r"C:\Games\Ultima\voz_pt\pacote_serpentisle"
STATE_PATH = os.path.join(GEM_SI, "si_batches_state.json")

os.makedirs(PARTS_WAV_SI, exist_ok=True)
os.makedirs(PACK_SI, exist_ok=True)

NUM_CHUNKS = 5


def pack_clip_ogg(wav_path, out_ogg, fx="normal", speed=1.25):
    sr_in = sf.info(wav_path).samplerate
    if fx == "arcadion":
        fc = (
            f"[0:a]asplit=3[a][b][c];"
            f"[a]asetrate={int(sr_in*0.76)},aresample={sr_in},atempo={speed/0.76:.4f},highpass=f=60,treble=g=2[main];"
            f"[b]asetrate={int(sr_in*0.60)},aresample={sr_in},atempo={speed/0.60:.4f},lowpass=f=320,volume=0.58[sub];"
            f"[c]asetrate={int(sr_in*0.86)},aresample={sr_in},atempo={speed/0.86:.4f},bandpass=f=1400:width_type=h:w=900,volume=0.22[rasp];"
            f"[main][sub][rasp]amix=inputs=3:normalize=0,aecho=0.85:0.82:35|85:0.26|0.14,apad=pad_dur=0.20,alimiter=limit=0.92"
        )
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "bane":
        fc = (
            f"[0:a]asplit=2[a][b];"
            f"[a]asetrate={int(sr_in*0.92)},aresample={sr_in},atempo={speed/0.92:.4f},highpass=f=70,treble=g=2[main];"
            f"[b]asetrate={int(sr_in*0.76)},aresample={sr_in},atempo={speed/0.76:.4f},lowpass=f=380,volume=0.38[sub];"
            f"[main][sub]amix=inputs=2:normalize=0,aecho=0.86:0.83:30|75:0.24|0.12,apad=pad_dur=0.18,alimiter=limit=0.92"
        )
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "automaton":
        # "Robo (2)", escolhido em 25/12: voz achatada (afftfilt sem fase) misturada com metade da original.
        fc = (f"[0:a]atempo={speed:.4f},asplit[a][b];"
              "[a]afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75,volume=0.9[r];"
              "[b]volume=0.55[o];[r][o]amix=inputs=2:normalize=0,highpass=f=180,lowpass=f=3800,"
              "aecho=0.8:0.85:5|11:0.4|0.3,alimiter=limit=0.92")
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "goblin":
        fc = (
            f"[0:a]asplit=2[a][b];"
            f"[a]asetrate={int(sr_in*1.06)},aresample={sr_in},atempo={speed/1.06:.4f},highpass=f=100,treble=g=2.5[main];"
            f"[b]asetrate={int(sr_in*0.86)},aresample={sr_in},atempo={speed/0.86:.4f},bandpass=f=900:width_type=h:w=700,volume=0.30[rasp];"
            f"[main][rasp]amix=inputs=2:normalize=0,alimiter=limit=0.92"
        )
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "ghost":
        af = f"atempo={speed:.4f},highpass=f=140,aecho=0.84:0.86:55|125|210:0.32|0.18|0.09,apad=pad_dur=0.25,alimiter=limit=0.92"
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-af", af, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "vampire":
        # Vasculio: voz mais grave, uma segunda bem funda por baixo e um sopro por cima.
        fc = (
            f"[0:a]atempo={speed:.4f},aresample=24000,asplit=3[a][b][c];"
            "[a]asetrate=22560,aresample=24000,atempo=1.0638,highpass=f=70[m];"
            "[b]asetrate=18720,aresample=24000,atempo=1.2821,lowpass=f=500,volume=0.35[s];"
            "[c]highpass=f=2500,volume=0.25[w];"
            "[m][s][w]amix=inputs=3:normalize=0,aecho=0.85:0.8:35|80:0.22|0.12,apad=pad_dur=0.2,alimiter=limit=0.92"
        )
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "phoenix":
        # A Fenix: um pouco mais aguda, cintilante (chorus, brilho) e com eco.
        fc = (f"[0:a]atempo={speed:.4f},aresample=24000,asetrate=24720,aresample=24000,atempo=0.9709,"
              "chorus=0.6:0.85:25|40:0.3|0.25:0.5|0.8:1.2|1.6,treble=g=3:f=5000,"
              "aecho=0.85:0.8:45|100:0.25|0.12,apad=pad_dur=0.25,alimiter=limit=0.92")
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-filter_complex", fc, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "scroll":
        # A voz que chega por um pergaminho magico: distante, com ecos (Rotoluncia).
        af = f"atempo={speed:.4f},highpass=f=260,lowpass=f=4200,aecho=0.8:0.85:70|140|230:0.38|0.24|0.12,apad=pad_dur=0.25,volume=0.95,alimiter=limit=0.92"
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-af", af, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    elif fx == "ethereal":
        af = f"atempo={speed:.4f},aecho=0.86:0.85:48|110|185:0.26|0.14|0.07,apad=pad_dur=0.22,alimiter=limit=0.92"
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-af", af, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    else:
        af = f"atempo={speed:.4f},alimiter=limit=0.92"
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", wav_path, "-af", af, "-c:a", "libvorbis", "-q:a", "5", out_ogg]
    subprocess.run(cmd, check=True)


def wait_and_download(api_key, k, info, state):
    while True:
        sr_resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{info['name']}",
            headers={"x-goog-api-key": api_key},
            timeout=60,
        )
        sr_resp.raise_for_status()
        body = sr_resp.json()
        meta = body.get("metadata", body)
        st = meta.get("state", "UNKNOWN")
        info["state"] = st
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            print(f"[{time.strftime('%H:%M:%S')}] Lote {k} CONCLUIDO! Baixando {out_file} (streaming)...", flush=True)
            ok_c, err_c = 0, 0
            for dl_try in range(4):
                try:
                    ok_c, err_c = 0, 0
                    with requests.get(
                        f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media",
                        headers={"x-goog-api-key": api_key},
                        timeout=(30, 600),
                        stream=True,
                    ) as dl:
                        dl.raise_for_status()
                        for raw_line in dl.iter_lines(chunk_size=1024 * 1024):
                            if not raw_line:
                                continue
                            item = json.loads(raw_line.decode("utf-8"))
                            pid = item["key"]
                            wp = os.path.join(PARTS_WAV_SI, f"{pid}.wav")
                            if os.path.exists(wp):
                                ok_c += 1
                                continue
                            try:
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
                                sf.write(wp, audio, sr)
                                ok_c += 1
                            except Exception:
                                err_c += 1
                    break
                except Exception as e:
                    print(f"  Retry download {dl_try+1}/4 lote {k}: {e}", flush=True)
                    time.sleep(15)
            info["downloaded"] = True
            info["ok"] = ok_c
            info["err"] = err_c
            json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
            print(f"  Lote {k} salvo: {ok_c} OK, {err_c} erros.", flush=True)
            return
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            print(f"  Lote {k} FALHOU: {st}", flush=True)
            info["downloaded"] = True
            json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
            return
        print(f"  [{time.strftime('%H:%M:%S')}] Lote {k}: {st.replace('BATCH_STATE_', '')}", flush=True)
        time.sleep(25)


def main():
    api_key = fix.get_api_key()
    job = json.load(open(os.path.join(WORK_SI, "job_si.json"), encoding="utf-8"))

    unique = {}
    for c in job["clips"]:
        for p in c["parts"]:
            if p["id"] not in unique:
                unique[p["id"]] = p

    all_parts = list(unique.values())
    chunk_size = (len(all_parts) + NUM_CHUNKS - 1) // NUM_CHUNKS
    print(f"Total partes unicas: {len(all_parts)} ({NUM_CHUNKS} lotes de ~{chunk_size})", flush=True)

    state = {}
    if os.path.exists(STATE_PATH):
        state = json.load(open(STATE_PATH, encoding="utf-8"))
    else:
        # Seed com Lote 1 ja enviado com sucesso
        state["1"] = {
            "name": "batches/i7k18mhhrf3h4k4i9lvmt5rvaheivgppjnxi",
            "state": "RUNNING",
            "count": chunk_size,
            "downloaded": False,
        }
        json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)

    for ci in range(NUM_CHUNKS):
        k = str(ci + 1)
        if k in state and state[k].get("downloaded"):
            print(f"Lote {k} ja baixado anteriormente ({state[k].get('ok', '?')} OK).", flush=True)
            continue
        if k not in state:
            sub = [p for p in all_parts[ci * chunk_size:(ci + 1) * chunk_size]
                   if not os.path.exists(os.path.join(PARTS_WAV_SI, f"{p['id']}.wav"))]
            if not sub:
                state[k] = {"name": "skip", "state": "SKIP", "count": 0, "downloaded": True}
                json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
                continue
            jsonl_path = os.path.join(GEM_SI, f"si_batch_{k}.jsonl")
            with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
                for p in sub:
                    txt = fix.clean_text_for_fix(p["text"])
                    prompt = f"[português do Brasil, {p['style']}] {txt}"
                    req = {
                        "key": p["id"],
                        "request": {
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {
                                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": p["voice"]}}
                                },
                            },
                        },
                    }
                    f.write(json.dumps(req, ensure_ascii=False) + "\n")
            fname = bg.upload_jsonl(api_key, jsonl_path)
            while True:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
                    headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                    json={"batch": {"display_name": f"u7-si-part-{k}", "input_config": {"file_name": fname}}},
                    timeout=90,
                )
                if r.status_code == 429:
                    print(f"  [{time.strftime('%H:%M:%S')}] 429 ao enviar Lote {k}, aguardando 45s...", flush=True)
                    time.sleep(45)
                    continue
                r.raise_for_status()
                break
            bname = r.json()["name"]
            state[k] = {"name": bname, "state": "SUBMITTED", "count": len(sub), "downloaded": False}
            json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
            print(f"[{time.strftime('%H:%M:%S')}] Lote {k}/{NUM_CHUNKS} enviado ({len(sub)} partes): {bname}", flush=True)

        wait_and_download(api_key, k, state[k], state)

    print("\nEmpacotando pacote_serpentisle (1.25x + FX)...", flush=True)

    def pack_one(c):
        out_ogg = os.path.join(PACK_SI, c["file"] + ".ogg")
        if os.path.exists(out_ogg):
            return 1
        wavs = [os.path.join(PARTS_WAV_SI, f"{p['id']}.wav") for p in c["parts"]]
        if not all(os.path.exists(w) for w in wavs):
            return 0
        if len(wavs) == 1:
            pack_clip_ogg(wavs[0], out_ogg, fx=c.get("fx", "normal"), speed=1.25)
        else:
            segs, sr_f = [], 24000
            for w in wavs:
                a, sr_f = sf.read(w, dtype="float32")
                if a.ndim > 1:
                    a = a.mean(axis=1)
                if segs:
                    segs.append(np.zeros(int(sr_f * 0.16), dtype=np.float32))
                segs.append(a)
            tmp = os.path.join(GEM_SI, f"_tmp_{c['file']}.wav")
            sf.write(tmp, np.concatenate(segs), sr_f)
            try:
                pack_clip_ogg(tmp, out_ogg, fx=c.get("fx", "normal"), speed=1.25)
            finally:
                if os.path.exists(tmp):
                    os.remove(tmp)
        return 1

    packed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for res in ex.map(pack_one, job["clips"]):
            packed += res
    print(f"Empacotamento concluido: {packed}/{len(job['clips'])} clipes em {PACK_SI}!", flush=True)


if __name__ == "__main__":
    main()
