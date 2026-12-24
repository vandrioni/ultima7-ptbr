"""Corrige todos os 21 clipes defeituosos encontrados pelo checkup automatico de Trinsic
(vazamento de prompt, repeticoes de frase e deslizes de idioma), usando tags curtas
em pt-BR, dividindo falas longas em 2 blocos, empacotando a 1.25x e revalidando com Whisper!
"""
import base64, io, json, os, re, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_trinsic as g
import checkup_trinsic as ck

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SPEED = 1.25

# Tags curtas (evitam vazamento de prompt no Gemini 3.8 TTS!)
SHORT_CAST = {
    "1": ("Enceladus", "Brazilian Portuguese, warm elderly bard"),
    "2": ("Puck", "Brazilian Portuguese, eager young boy"),
    "11": ("Fenrir", "Brazilian Portuguese, nervous middle-aged man"),
    "12": ("Orus", "Brazilian Portuguese, authoritative mayor"),
    "13": ("Zubenelgenubi", "Brazilian Portuguese, young guard"),
    "14": ("Algenib", "Brazilian Portuguese, gruff deep guard"),
    "16": ("Algieba", "Brazilian Portuguese, warm gentle preacher"),
    "17": ("Charon", "Brazilian Portuguese, calm deep healer"),
    "18": ("Iapetus", "Brazilian Portuguese, grumpy shopkeeper"),
    "19": ("Aoede", "Brazilian Portuguese, sassy young woman"),
    "20": ("Umbriel", "Brazilian Portuguese, bored gruff trainer"),
    "21": ("Rasalgethi", "Brazilian Portuguese, gravelly old sailor"),
    "22": ("Leda", "Brazilian Portuguese, cheerful young woman"),
    "236": ("Kore", "Brazilian Portuguese, haughty older woman"),
}

# Todos os 21 arquivos com defeito real detectados no checkup_trinsic.json:
DEFECT_FILES = [
    # 1. Vazamento de prompt
    "040e_010f_0.ogg",
    "0415_0273_0.ogg",
    "08c7_00fb_0.ogg",
    "0410_0172_0.ogg",
    "0860_016a_0@17.ogg",
    "0884_01ea_1@12.ogg",
    "091a_0025_0@236.ogg",
    "0919_003d_0@22.ogg",
    # 2. Alucinacao / repeticoes de frases
    "0402_044e_0.ogg",
    "0471_007a_0.ogg",
    "040c_037a_0.ogg",
    "0401_0435_0.ogg",
    "040c_046a_0.ogg",
    # 3. Deslizes de idioma (polones, italiano, espanhol, ingles)
    "0401_0695_0.ogg",
    "040b_0067_0.ogg",
    "0413_00aa_0_1cc44068.ogg",
    "0413_00aa_0_893006a9.ogg",
    "0415_00e8_0.ogg",
    "0415_0247_0.ogg",
    "040b_026b_0.ogg",
    "0415_0189_0.ogg",
    "0415_007b_0.ogg",
]

def split_long(text, max_chars=135):
    if len(text) <= max_chars:
        return [text]
    sents = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks, cur = [], ""
    for s in sents:
        if cur and len(cur) + 1 + len(s) > max_chars:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks

def synth(api_key, voice, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{g.MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    for attempt in range(6):
        r = requests.post(url, headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=body, timeout=60)
        if r.status_code == 429:
            time.sleep(15)
            continue
        if r.status_code in (500, 502, 503, 504):
            time.sleep(4 * (attempt + 1))
            continue
        r.raise_for_status()
        part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw = base64.b64decode(part["data"])
        if "wav" in part.get("mimeType", ""):
            return sf.read(io.BytesIO(raw), dtype="float32")
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000
    raise RuntimeError(f"Erro TTS: {r.status_code} {r.text[:200]}")

def write_ogg_speed(dst, w, sr, speed=SPEED):
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
        "-filter:a", f"atempo={speed:.3f}",
        "-c:a", "libvorbis", "-q:a", "5", dst,
    ]
    subprocess.run(cmd, input=np.ascontiguousarray(w, dtype=np.float32).tobytes(), check=True)

def main():
    api_key = g.get_api_key()
    clips, parts = g.load_trinsic_data()
    by_file = {f"{c['file']}.ogg": c for c in clips}

    # Identifica pids unicos a regravar (evita gerar 2x o mesmo pid como Apollonia 0413_00aa_0)
    pids_todo = []
    seen = set()
    for fn in DEFECT_FILES:
        c = by_file.get(fn)
        if not c:
            print("NAO ENCONTRADO:", fn)
            continue
        for p in c["parts"]:
            if p["kind"] == "speech" and p["id"] not in seen:
                seen.add(p["id"])
                pids_todo.append(p["id"])

    done_marker = os.path.join(g.GEM_DIR, "corrigidos_trinsic_ok.json")
    done_set = set(json.load(open(done_marker, encoding="utf-8"))) if os.path.exists(done_marker) else {
        # 10 ja regravados na rodada anterior:
        "69daeeba110f94db", "b166c2ba46c0aaed", "188775846ee9807b", "285e50283033fb44",
        "486caebc2cd7febe", "b60f6ec6c6f97137", "44dc988709b21bdf", "f37f859ae8c95718",
        "42194623c4e5f00d", "4fc51ec34faa8bce",
    }

    print(f"Regravando {len(pids_todo)} falas unicas para corrigir {len(DEFECT_FILES)} clipes...", flush=True)
    for idx, pid in enumerate(pids_todo, 1):
        if pid in done_set:
            print(f"  [{idx}/{len(pids_todo)}] {pid} (ja corrigido)", flush=True)
            continue
        vid, text, is_w = parts[pid]
        gem_voice, short_dir = SHORT_CAST[vid]
        direction = f"[{short_dir}, whispering]" if is_w else f"[{short_dir}]"
        chunks = split_long(g.phonetic_ptbr(text))
        ws = []
        sr_out = 24000
        for ch in chunks:
            w, sr_out = synth(api_key, gem_voice, f"{direction} {ch}")
            ws.append(g.level(g.gentle_trim(w, sr_out), target_rms=0.048 if is_w else 0.078))
            time.sleep(6.2)
        full = ws[0] if len(ws) == 1 else np.concatenate(
            [x for i, w in enumerate(ws) for x in ([np.zeros(int(0.20 * sr_out), dtype=np.float32), w] if i else [w])]
        )
        sf.write(os.path.join(g.PARTS_WAV_DIR, f"{pid}.wav"), full, sr_out, subtype="PCM_16")
        done_set.add(pid)
        json.dump(sorted(done_set), open(done_marker, "w", encoding="utf-8"))
        print(f"  [{idx}/{len(pids_todo)}] face={vid} {pid} ({len(chunks)}p, {len(full)/sr_out/SPEED:.2f}s a {SPEED}x) | {text[:55]}", flush=True)

    # Reempacota todos os clipes afetados
    repacked = []
    for c in clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if any(p["id"] in seen for p in sp):
            pieces, srp = [], 24000
            for p in sp:
                wp, srp = sf.read(os.path.join(g.PARTS_WAV_DIR, f"{p['id']}.wav"), dtype="float32")
                wp = g.level(wp, target_rms=0.048 if parts[p["id"]][2] else 0.078)
                if pieces:
                    pieces.append(np.zeros(int(0.24 * srp), dtype=np.float32))
                pieces.append(wp)
            fn = f"{c['file']}.ogg"
            write_ogg_speed(os.path.join(g.PACK_DIR, fn), np.concatenate(pieces), srp)
            repacked.append((fn, " ".join(p["text"] for p in sp)))

    # Revalida com Whisper na GPU para confirmar que os 22 clipes ficaram limpos!
    print(f"\nRevalidando {len(repacked)} clipes corrigidos com Whisper...", flush=True)
    processor = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda:0")
    model.eval()
    audios = [ck.resample_16k(*sf.read(os.path.join(g.PACK_DIR, fn), dtype="float32")) for fn, _ in repacked]
    inputs = processor(audios, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
    with torch.no_grad():
        gen_ids = model.generate(inputs.input_features.to("cuda:0", dtype=torch.float16), max_new_tokens=220, task="transcribe")
    hyps = processor.batch_decode(gen_ids, skip_special_tokens=True)
    for (fn, ref), hyp in zip(repacked, hyps):
        e = ck.wer(ref, hyp.strip())
        print(f"  [{fn}] WER={e:.2f} | HYP: {hyp.strip()[:95]}", flush=True)
    print("REVALIDACAO CONCLUIDA!")

if __name__ == "__main__":
    main()
