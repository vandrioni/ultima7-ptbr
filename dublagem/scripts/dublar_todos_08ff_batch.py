import base64
import io
import json
import os
import shutil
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
sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
from relit_voices import packplan

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FACES = [1, 2, 3, 4, 5, 7, 8, 9, 10]
LINES = [
    ("0105_tear", "@Creio que se deve passar o fio no tear antes de usá-lo.@"),
    ("0154_oque", "@O que é isto!@"),
    ("0247_saco", "@Não há espaço para o teu saco de dormir aí.@"),
    ("0270_mao", "@Deves segurar isso em tua mão.@"),
    ("0273_estranho", "@Estranho isso não ter funcionado.@"),
    ("0273_trancados", "@Tenta usar isso num baú ou porta trancados.@"),
    ("02ba_ataduras", "@Isso não seria útil para cortar tecido em ataduras?@"),
    ("02da_apertado", "@Perdoa-me, meu amigo, não achas que ficaria um pouco apertado?@"),
    ("030e_atacar", "@Talvez devesses atacar com isso.@"),
    ("0334_yancey", "@Yancey-Hausman vai pagar!@"),
    ("0334_morto", "@Ele está morto, Avatar!@"),
    ("033b_nao_nec", "@Não parece que uma atadura seja necessária.@"),
    ("033b_muito_melhor", "@Muito melhor.@"),
    ("033b_ah_melhor", "@Ah, muito melhor!@"),
    ("033b_agradeco", "@Agradeço-te!@"),
    ("033b_parece_melhor", "@Isso parece melhor.@"),
    ("033b_nao_sujes", "@Não sujes as ataduras.@"),
    ("0348_pousar", "@Não acredito que possamos pousar aqui com segurança.@"),
    ("035f_farinha", "@Por que não colocas a farinha sobre a mesa primeiro?@"),
    ("035f_doeu", "@Ei! Isso doeu de verdade!@"),
    ("062d_fias", "@Por que não fias essa lã em linha?@"),
    ("062e_teces", "@Por que não teces pano com essa linha no tear?@"),
    ("0638_pagina", "@Ora, uma página caiu do livro!@"),
    ("06fa_estavel", "@Parece que a ilha próxima não está nada estável.@"),
    ("06fa_tremor", "@Nem tudo está bem em Britannia. Talvez Lord British saiba a razão por trás deste tremor.@"),
    ("0710_vivos", "@Todos os golens estão vivos agora.@"),
    ("0710_sangue", "@O sangue deve cobrir as pedras.@"),
    ("0714_coracao", "@O coração deve ser colocado no corpo.@"),
    ("0809_carroca1", "@O título desta carroça deve ser comprado primeiro.@"),
    ("0809_carroca2", "@Devemos primeiro comprar o título desta carroça.@"),
    ("0818_porta", "@A porta parece bloqueada.@"),
    ("0831_prancha", "@Uma das pranchas de embarque parece bloqueada. Ela precisa ser arriada para navegar.@"),
    ("0894_criatura", "@Ora, pelas estrelas, creio que é uma criatura!@"),
]

# Also fix the 1 Tseramed boat deed slip from the previous batch
EXTRA_SINGLE = [
    ("barco_escr1", 10, "@A escritura desta embarcação deve ser comprada primeiro.@"),
]


def pack_ogg(wav_path, out_ogg, speed=1.25):
    subprocess.run(
        [
            FFMPEG, "-y", "-loglevel", "error", "-i", wav_path,
            "-af", f"atempo={speed:.4f},alimiter=limit=0.92",
            "-c:a", "libvorbis", "-q:a", "5", out_ogg,
        ],
        check=True,
    )


def main():
    api_key = fix.get_api_key()
    cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))

    reqs = []
    meta_map = {}

    for tag, raw in LINES:
        clean = raw.strip("@")
        h_at = f"{packplan.text_hash(raw):08x}"
        h_q = f'{packplan.text_hash(chr(34) + clean + chr(34)):08x}'
        for face in FACES:
            key = f"08ff_{tag}@{face}"
            wp = os.path.join(fix.PARTS_WAV_DIR, f"{key}.wav")
            voice, style = cm[str(face)]
            meta_map[key] = (tag, face, voice, wp, h_at, h_q, clean)
            if os.path.exists(wp):
                continue
            prompt = f"[português do Brasil, {style}] {clean}"
            reqs.append({
                "key": key,
                "request": {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                        },
                    },
                },
            })

    for tag, face, raw in EXTRA_SINGLE:
        clean = raw.strip("@")
        h_at = f"{packplan.text_hash(raw):08x}"
        h_q = f'{packplan.text_hash(chr(34) + clean + chr(34)):08x}'
        key = f"fix_{tag}@{face}"
        wp = os.path.join(fix.PARTS_WAV_DIR, f"{key}.wav")
        voice, style = cm[str(face)]
        meta_map[key] = (tag, face, voice, wp, h_at, h_q, clean)
        prompt = f"[português do Brasil, {style}, leia literalmente] {clean}"
        reqs.append({
            "key": key,
            "request": {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}
                    },
                },
            },
        })

    print(f"Enviando {len(reqs)} clipes dinamicos via Batch API...", flush=True)
    if reqs:
        jsonl_path = os.path.join(fix.GEM_DIR, "bg_todos_08ff.jsonl")
        with open(jsonl_path, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl_path)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-bg-todos-08ff", "input_config": {"file_name": fname}}},
            timeout=60,
        )
        r.raise_for_status()
        batch_name = r.json()["name"]
        print("Batch enviado:", batch_name, flush=True)
        out_file = None
        while True:
            time.sleep(20)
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
            timeout=180,
        )
        dl.raise_for_status()
        ok_cnt = 0
        for line in dl.text.splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            key = item["key"]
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
                sf.write(meta_map[key][3], audio, sr)
                ok_cnt += 1
            except Exception as e:
                print(f"  ERRO em {key}: {e}", flush=True)
        print(f"Baixados {ok_cnt}/{len(reqs)} WAVs.", flush=True)

    recorded = []
    for key, (tag, face, voice, wp, h_at, h_q, clean) in meta_map.items():
        if not os.path.exists(wp):
            continue
        first_ogg = os.path.join(fix.PACK_DIR, f"0903_003c_0_{h_at}@{face}.ogg")
        pack_ogg(wp, first_ogg, speed=1.25)
        for prefix in ("0903_003c_0", "0903_0052_0"):
            for h in (h_at, h_q):
                dst = os.path.join(fix.PACK_DIR, f"{prefix}_{h}@{face}.ogg")
                if dst != first_ogg:
                    shutil.copy2(first_ogg, dst)
        recorded.append((key, clean, first_ogg))
    print(f"Empacotados {len(recorded)} clipes no pacote_blackgate!", flush=True)

    print("\n--- Whisper check (reportando desvios) ---", flush=True)
    import difflib, re
    def norm(t):
        return re.sub(r"[^a-zà-ÿ0-9 ]", "", t.lower()).strip()

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for key, ref, ogg_path in recorded:
        w, sr = sf.read(ogg_path, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(
            np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w
        ).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(
                inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe"
            )
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        sim = difflib.SequenceMatcher(None, norm(ref), norm(hyp)).ratio()
        if sim < 0.72 or len(w) / sr > max(4.5, len(ref) * 0.14):
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {key} | REF={ref!r} | HYP={hyp!r}", flush=True)
    print(f"Whisper concluido: {len(recorded) - flagged}/{len(recorded)} limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
