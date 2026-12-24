r"""Extrai TODAS as 45 chamadas ao helper dinamico 0x094e (falas do rosto secundario/de baixo
em conversas do Serpent Isle), grava via Batch API com a voz exata de cada NPC (ou dos 3 companheiros
Dupre/Shamino/Iolo quando o rosto e sorteado), empacota em 1.25x nos 4 offsets SAY da 0x094e
(0024, 003a, 007b, 0091) com hashes @ e aspas, e valida tudo no Whisper."""
import base64
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import struct
import sys
import time
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
import gemini_batch_blackgate as bg
import corrigir_defeitos_blackgate as fix
import si_batch_dialogos as sb
from relit_voices import packplan, usecode as uc

SI_UC = r"C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND\patch\usecode"
OPCODES = r"C:\Games\Ultima\voice_studio_src\data\u7opcodes.data"
SAY_OFFS = ("094e_0024_0", "094e_003a_0", "094e_007b_0", "094e_0091_0")


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def main():
    api_key = fix.get_api_key()
    si_cm = json.load(open(os.path.join(sb.WORK_SI, "si_cast_map.json"), encoding="utf-8"))

    buf = open(SI_UC, "rb").read()
    funcs = dict(uc.functions(buf))
    sizes = uc.opcode_sizes(OPCODES)

    calls = []
    for fid, body in sorted(funcs.items()):
        d2, ex2, na2, ins2 = uc.decode(body, sizes)
        if 0x094e not in ex2:
            continue
        idx = ex2.index(0x094e)
        for k, (off, op, ab) in enumerate(ins2):
            if op == uc.CALL and struct.unpack("<H", ab)[0] == idx:
                npc, txt = None, None
                for j in range(max(0, k - 6), k):
                    _, op2, a2 = ins2[j]
                    if op2 == uc.PUSHS:
                        txt = uc.cstr(d2, struct.unpack("<H", a2)[0])
                    elif op2 == uc.PUSHI:
                        v = struct.unpack("<h", a2)[0]
                        if v < 0:
                            npc = abs(v)
                if txt and txt.strip():
                    calls.append((f"{fid:04x}_{off:04x}", npc, txt))

    print(f"Extraidas {len(calls)} chamadas a 0x094e no Serpent Isle!", flush=True)

    reqs = []
    req_meta = {}
    pack_jobs = []  # (key, fx, faces_list, h_at, h_q, clean_txt)

    for loc, npc, raw in calls:
        # Limpar ~ (paginas separadas) -> se tiver ~, pega cada pagina separada
        pages = [p.replace("*", " ").strip() for p in re.split(r"~~?", raw) if p.replace("*", " ").strip()]
        target_faces = [npc] if npc is not None else [1, 2, 3]
        for seg_idx, page in enumerate(pages):
            clean = page.strip("@").strip('"').strip()
            if not clean:
                continue
            h_at = f"{packplan.text_hash(page):08x}"
            h_q = f'{packplan.text_hash(chr(34) + clean + chr(34)):08x}'
            for fc in target_faces:
                cm_e = si_cm.get(str(fc), si_cm["default"])
                voice, style, fx = cm_e[0], cm_e[1], cm_e[2]
                key = hashlib.sha1(f"094e|{voice}|{style}|{fx}|{clean}".encode("utf-8")).hexdigest()[:16]
                pack_jobs.append((key, fc, fx, seg_idx, h_at, h_q, clean, len(target_faces) == 1))
                if key not in req_meta:
                    req_meta[key] = (voice, style, fx, clean)
                    wp = os.path.join(sb.PARTS_WAV_SI, f"094e_{key}.wav")
                    if not os.path.exists(wp):
                        reqs.append({
                            "key": key,
                            "request": {
                                "contents": [{"parts": [{"text": f"[português do Brasil, {style}] {clean}"}]}],
                                "generationConfig": {
                                    "responseModalities": ["AUDIO"],
                                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                                },
                            },
                        })

    print(f"Partes unicas 0x094e para Batch API: {len(reqs)}", flush=True)
    if reqs:
        jsonl = os.path.join(sb.GEM_SI, "si_094e.jsonl")
        with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-si-094e-45", "input_config": {"file_name": fname}}},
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
                dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=180)
                dl.raise_for_status()
                for line in dl.text.splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    k = item["key"]
                    part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                    raw_b = base64.b64decode(part["data"])
                    a, sr_f = sf.read(io.BytesIO(raw_b), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                    if a.ndim > 1:
                        a = a.mean(axis=1)
                    sf.write(os.path.join(sb.PARTS_WAV_SI, f"094e_{k}.wav"), a, sr_f)
                break
            if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
                raise RuntimeError(f"Batch falhou: {st}")

    # Empacotar em todos os 4 offsets SAY da 0x094e com ambos hashes (@ e ") + @face (e fallback sem @ se unico)
    encoded_cache = {}
    files_written = 0
    for key, fc, fx, seg_idx, h_at, h_q, clean, is_single in pack_jobs:
        if key not in encoded_cache:
            wp = os.path.join(sb.PARTS_WAV_SI, f"094e_{key}.wav")
            first_ogg = os.path.join(sb.PACK_SI, f"094e_0024_{seg_idx}_{h_at}@{fc}.ogg")
            sb.pack_clip_ogg(wp, first_ogg, fx=fx, speed=1.25)
            encoded_cache[key] = first_ogg
        src_ogg = encoded_cache[key]
        for base_off in ("094e_0024", "094e_003a", "094e_007b", "094e_0091"):
            for h in (h_at, h_q):
                dst_at = os.path.join(sb.PACK_SI, f"{base_off}_{seg_idx}_{h}@{fc}.ogg")
                if dst_at != src_ogg:
                    shutil.copy2(src_ogg, dst_at)
                files_written += 1
                if is_single:
                    dst_noat = os.path.join(sb.PACK_SI, f"{base_off}_{seg_idx}_{h}.ogg")
                    if dst_noat != src_ogg:
                        shutil.copy2(src_ogg, dst_noat)
                    files_written += 1
    print(f"Empacotados {len(encoded_cache)} clipes unicos ({files_written} arquivos 094e_*.ogg) em {sb.PACK_SI}!", flush=True)

    # Whisper check nos clipes unicos
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    for key, ogg_path in encoded_cache.items():
        clean = req_meta[key][3]
        w, sr = sf.read(ogg_path, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=180, task="transcribe", language="pt")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        sim = difflib.SequenceMatcher(None, norm(clean), norm(hyp)).ratio()
        if sim < 0.65 or "português do brasil" in hyp.lower():
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {os.path.basename(ogg_path)} | REF={clean[:50]!r} | HYP={hyp[:50]!r}", flush=True)
    print(f"Whisper concluido: {len(encoded_cache) - flagged}/{len(encoded_cache)} unicos limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
