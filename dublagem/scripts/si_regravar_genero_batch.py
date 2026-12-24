r"""Atualiza si_cast_map.json com os 18 personagens de genero corrigido (elenco_genero_si.json),
regrava todos os 2.029 arquivos de regravar_genero_si.txt via 1 lote Batch API (Gemini 3.8 Flash TTS),
empacota por cima em C:\Games\Ultima\voz_pt\pacote_serpentisle (1.25x) e valida tudo com Whisper GPU.
"""
import base64
import concurrent.futures
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import unicodedata

import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import si_batch_dialogos as sib

ELENCO_JSON = r"C:\Games\Ultima\voz_pt\verificacao\elenco_genero_si.json"
REGRAVAR_TXT = r"C:\Games\Ultima\voz_pt\verificacao\regravar_genero_si.txt"
CAST_MAP_PATH = r"C:\Games\Ultima\voz_pt\work_si\si_cast_map.json"
CAST_MAP_BAK = r"C:\Games\Ultima\voz_pt\work_si\si_cast_map.json.bak_pre_genero"
PARTS_WAV_SI = r"C:\Games\Ultima\voz_pt\gemini_si\parts_wav"
PACK_SI = r"C:\Games\Ultima\voz_pt\pacote_serpentisle"
GEM_SI = r"C:\Games\Ultima\voz_pt\gemini_si"
STATE_PATH = os.path.join(GEM_SI, "regravar_genero_state.json")
JSONL_PATH = os.path.join(GEM_SI, "si_regravar_genero.jsonl")
QA_OUT_PATH = r"C:\Games\Ultima\voz_pt\work_si\checkup_si_genero.json"

os.makedirs(PARTS_WAV_SI, exist_ok=True)
os.makedirs(PACK_SI, exist_ok=True)


def clean_tts_text(text: str) -> str:
    t = fix.clean_text_for_fix(text)
    t = re.sub(r"\{[0-9]+\}", "", t)
    t = re.sub(r"\s*,\s*(?=[.!?])", "", t)
    t = re.sub(r"\s+([.!?,;:])", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = re.sub(r"^[,\s]+", "", t).strip()
    return t if t else text.strip()


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def update_cast_map():
    novo = json.load(open(ELENCO_JSON, encoding="utf-8"))
    atual = json.load(open(CAST_MAP_PATH, encoding="utf-8"))
    if not os.path.exists(CAST_MAP_BAK):
        shutil.copy2(CAST_MAP_PATH, CAST_MAP_BAK)
        print(f"Backup criado: {CAST_MAP_BAK}", flush=True)
    changed = 0
    for fid, entry in novo.items():
        if atual.get(fid) != entry:
            atual[fid] = entry
            changed += 1
    with open(CAST_MAP_PATH, "w", encoding="utf-8") as f:
        json.dump(atual, f, ensure_ascii=False, indent=2)
    print(f"si_cast_map.json atualizado: {changed}/{len(novo)} personagens alterados.", flush=True)
    return novo


def parse_list(elenco_novo):
    entries = []
    cur_face = None
    cur_voice = None
    cur_style = None
    cur_fx = "normal"
    cur_name = None

    hdr_re = re.compile(r'^==\s+(.+?)\s+\(rosto\s+(\d+)\),\s+voz nova\s+(\w+),\s+"([^"]+)"')
    line_re = re.compile(r"^(\S+\.ogg)\s+falar:\s*(.+)$")

    with open(REGRAVAR_TXT, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            mh = hdr_re.match(line)
            if mh:
                cur_name, cur_face, cur_voice, cur_style = mh.group(1), mh.group(2), mh.group(3), mh.group(4)
                if cur_face in elenco_novo:
                    cur_fx = elenco_novo[cur_face][2]
                else:
                    cur_fx = "normal"
                continue
            ml = line_re.match(line)
            if ml and cur_voice:
                fn = ml.group(1)
                raw_text = ml.group(2).strip()
                tts_text = clean_tts_text(raw_text)
                h = hashlib.sha1(f"{cur_voice}|{cur_style}|{cur_fx}|{tts_text}".encode("utf-8")).hexdigest()[:14]
                pid = f"gen_{h}"
                entries.append({
                    "file": fn,
                    "face": cur_face,
                    "name": cur_name,
                    "voice": cur_voice,
                    "style": cur_style,
                    "fx": cur_fx,
                    "raw_text": raw_text,
                    "tts_text": tts_text,
                    "pid": pid,
                })
    return entries


def wait_and_download(api_key, state):
    while True:
        sr_resp = requests.get(
            f"https://generativelanguage.googleapis.com/v1beta/{state['name']}",
            headers={"x-goog-api-key": api_key},
            timeout=60,
        )
        sr_resp.raise_for_status()
        body = sr_resp.json()
        meta = body.get("metadata", body)
        st = meta.get("state", "UNKNOWN")
        state["state"] = st
        if st == "BATCH_STATE_SUCCEEDED":
            out_file = meta.get("output", {}).get("responsesFile") or body.get("response", {}).get("responsesFile")
            print(f"[{time.strftime('%H:%M:%S')}] Lote CONCLUIDO! Baixando {out_file} (streaming)...", flush=True)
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
                    print(f"  Retry download {dl_try+1}/4: {e}", flush=True)
                    time.sleep(15)
            state["downloaded"] = True
            state["ok"] = ok_c
            state["err"] = err_c
            json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
            print(f"Lote salvo: {ok_c} OK, {err_c} erros.", flush=True)
            return
        if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            print(f"Lote FALHOU: {st}", flush=True)
            state["downloaded"] = True
            json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
            sys.exit(1)
        print(f"  [{time.strftime('%H:%M:%S')}] Estado: {st.replace('BATCH_STATE_', '')}", flush=True)
        time.sleep(25)


def run_whisper_qa(unique_parts):
    import torch
    from scipy.signal import resample_poly
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    print(f"\nIniciando verificacao Whisper GPU em {len(unique_parts)} audios unicos...", flush=True)
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    model_id = "openai/whisper-large-v3-turbo"
    model = AutoModelForSpeechSeq2Seq.from_pretrained(model_id, dtype=torch_dtype, low_cpu_mem_usage=True).to(device)
    processor = AutoProcessor.from_pretrained(model_id)

    items = []
    silences = []
    for p in unique_parts:
        wp = os.path.join(PARTS_WAV_SI, f"{p['pid']}.wav")
        if not os.path.exists(wp):
            silences.append({"pid": p["pid"], "reason": "missing_wav", **p})
            continue
        a, sr = sf.read(wp, dtype="float32")
        if a.ndim > 1:
            a = a.mean(axis=1)
        rms = float(np.sqrt(np.mean(a ** 2))) if len(a) else 0.0
        dur = len(a) / sr if sr else 0.0
        if dur < 0.15 or rms < 0.003:
            silences.append({"pid": p["pid"], "reason": f"silence(dur={dur:.2f},rms={rms:.4f})", **p})
            continue
        if sr == 24000:
            a16 = resample_poly(a, 2, 3).astype(np.float32)
        elif sr != 16000:
            from math import gcd
            g = gcd(16000, sr)
            a16 = resample_poly(a, 16000 // g, sr // g).astype(np.float32)
        else:
            a16 = a
        items.append((p, dur, a16))

    print(f"  Validos: {len(items)} | Silencios: {len(silences)}", flush=True)
    bs = 24
    forced_ids = processor.get_decoder_prompt_ids(language="portuguese", task="transcribe")
    hyps = []
    with torch.inference_mode():
        for i in range(0, len(items), bs):
            batch_audio = [x[2][:16000 * 30] for x in items[i:i + bs]]
            feats = processor(batch_audio, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
            input_features = feats.input_features.to(device=device, dtype=torch_dtype)
            pred_ids = model.generate(input_features, forced_decoder_ids=forced_ids, max_new_tokens=200)
            hyps.extend(processor.batch_decode(pred_ids, skip_special_tokens=True))
            if (i // bs) % 15 == 0:
                print(f"  Progresso Whisper: {min(i + bs, len(items))}/{len(items)}", flush=True)

    leak_words = ["portugues do brasil", "voz grave", "maga seria", "mulher sedutora", "maga ambiciosa",
                  "bardo jovem", "homem maduro", "homem jovem", "mulher calorosa", "homem calmo",
                  "homem reservado", "homem persuasivo", "mulher seria", "homem gwani", "mulher expressiva",
                  "monge calmo"]
    flagged = []
    for (p, dur, _), hyp in zip(items, hyps):
        hyp = hyp.strip()
        n_ref = norm(p["tts_text"])
        n_hyp = norm(hyp)
        ratio = difflib.SequenceMatcher(None, n_ref, n_hyp).ratio() if n_ref else 1.0
        leaked = any(lw in n_hyp and lw not in n_ref for lw in leak_words)
        if leaked or (len(n_ref) >= 12 and ratio < 0.55) or (dur > 35.0 and len(n_ref) < 120):
            flagged.append({
                "pid": p["pid"],
                "file": p["file"],
                "name": p["name"],
                "voice": p["voice"],
                "style": p["style"],
                "fx": p["fx"],
                "tts_text": p["tts_text"],
                "hyp": hyp,
                "ratio": round(ratio, 3),
                "dur": round(dur, 2),
                "leaked": leaked,
            })

    report = {
        "total_unique": len(unique_parts),
        "silences": silences,
        "flagged_count": len(flagged),
        "flagged": flagged,
    }
    json.dump(report, open(QA_OUT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Whisper QA concluido: {len(silences)} silencios, {len(flagged)} alertas ({len(unique_parts) - len(silences) - len(flagged)}/{len(unique_parts)} limpos).", flush=True)
    for fl in flagged[:25]:
        print(f"  [ALERTA r={fl['ratio']} leak={fl['leaked']}] {fl['file']} ({fl['name']}): REF='{fl['tts_text'][:60]}' | HYP='{fl['hyp'][:60]}'", flush=True)


def main():
    api_key = fix.get_api_key()
    elenco_novo = update_cast_map()
    entries = parse_list(elenco_novo)
    print(f"Total de arquivos na lista: {len(entries)}", flush=True)

    unique_map = {}
    for e in entries:
        if e["pid"] not in unique_map:
            unique_map[e["pid"]] = e
    unique_parts = list(unique_map.values())
    print(f"Partes unicas a sintetizar: {len(unique_parts)}", flush=True)

    state = {}
    if os.path.exists(STATE_PATH):
        state = json.load(open(STATE_PATH, encoding="utf-8"))

    if not state.get("downloaded"):
        if "name" not in state:
            todo = [p for p in unique_parts if not os.path.exists(os.path.join(PARTS_WAV_SI, f"{p['pid']}.wav"))]
            print(f"Faltam gerar: {len(todo)}/{len(unique_parts)}", flush=True)
            if todo:
                with open(JSONL_PATH, "w", encoding="utf-8", newline="\n") as f:
                    for p in todo:
                        prompt = f"[português do Brasil, {p['style']}] {p['tts_text']}"
                        req = {
                            "key": p["pid"],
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
                fname = bg.upload_jsonl(api_key, JSONL_PATH)
                while True:
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
                        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                        json={"batch": {"display_name": "u7-si-regravar-genero", "input_config": {"file_name": fname}}},
                        timeout=90,
                    )
                    if r.status_code == 429:
                        print(f"[{time.strftime('%H:%M:%S')}] 429 ao enviar lote, aguardando 45s...", flush=True)
                        time.sleep(45)
                        continue
                    r.raise_for_status()
                    break
                bname = r.json()["name"]
                state = {"name": bname, "state": "SUBMITTED", "count": len(todo), "downloaded": False}
                json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
                print(f"[{time.strftime('%H:%M:%S')}] Lote enviado ({len(todo)} partes): {bname}", flush=True)
            else:
                state = {"name": "skip", "state": "SKIP", "count": 0, "downloaded": True}
                json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), indent=2)
        if not state.get("downloaded"):
            wait_and_download(api_key, state)

    if "--qa-only" not in sys.argv:
        print(f"\nEmpacotando {len(entries)} arquivos por cima em {PACK_SI} (1.25x)...", flush=True)

        def pack_one(e):
            wp = os.path.join(PARTS_WAV_SI, f"{e['pid']}.wav")
            if not os.path.exists(wp):
                return 0
            out_ogg = os.path.join(PACK_SI, e["file"])
            sib.pack_clip_ogg(wp, out_ogg, fx=e["fx"], speed=1.25)
            return 1

        packed = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            for res in ex.map(pack_one, entries):
                packed += res
        print(f"Empacotamento concluido: {packed}/{len(entries)} arquivos atualizados em {PACK_SI}!", flush=True)

    run_whisper_qa(unique_parts)


if __name__ == "__main__":
    main()
