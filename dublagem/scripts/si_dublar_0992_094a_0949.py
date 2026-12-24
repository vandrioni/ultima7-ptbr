r"""Extrai TODAS as falas passadas aos helpers dinamicos 0x0992, 0x094a e 0x0949 no Serpent Isle
(que todos redirecionam para os SAY de 0x094e), grava via Batch API usando a voz exata de cada
NPC/companheiro em si_cast_map.json, empacota em 1.25x no pacote_serpentisle e valida no Whisper."""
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


def norm(t):
    return re.sub(r"[^a-zà-ÿ0-9 ]", " ", t.lower()).strip()


def main():
    api_key = fix.get_api_key()
    si_cm = json.load(open(os.path.join(sb.WORK_SI, "si_cast_map.json"), encoding="utf-8"))

    buf = open(SI_UC, "rb").read()
    funcs = dict(uc.functions(buf))
    sizes = uc.opcode_sizes(OPCODES)

    extracted = []  # (loc, target_faces, raw_text)
    for tgt in (0x0992, 0x094a, 0x0949):
        for fid, body in sorted(funcs.items()):
            d, ext, na, ins = uc.decode(body, sizes)
            if tgt not in ext:
                continue
            idx = ext.index(tgt)
            owner = (fid - 0x400) if 0x400 <= fid < 0x600 else None
            for k, (off, op, ab) in enumerate(ins):
                if op != uc.CALL or struct.unpack("<H", ab)[0] != idx:
                    continue
                # Olha instrucoes anteriores para pegar PUSHS e eventual PUSHI(-npc)
                strs = []
                npc = None
                for j in range(max(0, k - 7), k):
                    _, op2, a2 = ins[j]
                    if op2 == uc.PUSHS:
                        s = uc.cstr(d, struct.unpack("<H", a2)[0])
                        strs.append(s)
                    elif op2 == uc.PUSHI:
                        v = struct.unpack("<h", a2)[0]
                        if v < 0:
                            npc = abs(v)
                if not strs:
                    continue
                # Se a ultima string comeca e termina com @, usa ela; se houver 2 partes complementares, junta!
                cand = strs[-1]
                if not (cand.startswith("@") and cand.endswith("@")):
                    joined = "".join(strs)
                    if joined.startswith("@") and joined.endswith("@"):
                        cand = joined
                    elif len(cand) >= 8 and not cand.startswith(" ") and not cand.startswith(","):
                        pass
                    else:
                        continue
                # Pular fragmentos com variaveis dinamicas (<Avatar>, etc.) ou muito curtos
                if "<" in cand or ">" in cand or "^" in cand:
                    continue
                clean_check = cand.strip("@").strip('"').strip()
                if len(re.sub(r"[^a-zA-Zà-ÿ0-9]", "", clean_check)) < 3:
                    continue

                if npc is not None:
                    t_faces = [npc]
                else:
                    # Companheiros sorteados (1=Dupre, 2=Shamino, 3=Iolo) + owner se for NPC!
                    t_faces = [1, 2, 3]
                    if owner is not None and owner not in t_faces and str(owner) in si_cm:
                        t_faces.append(owner)
                extracted.append((f"{fid:04x}_{off:04x}", t_faces, cand))

    print(f"Extraidas {len(extracted)} chamadas validas (0x0992 + 0x094a + 0x0949)!", flush=True)

    reqs = []
    req_meta = {}
    pack_jobs = []
    seen_pack = set()

    for loc, t_faces, raw in extracted:
        pages = [p.replace("*", " ").strip() for p in re.split(r"~~?", raw) if p.replace("*", " ").strip()]
        for seg_idx, page in enumerate(pages):
            clean = page.strip("@").strip('"').strip()
            if len(re.sub(r"[^a-zA-Zà-ÿ0-9]", "", clean)) < 2:
                continue
            h_at = f"{packplan.text_hash(page):08x}"
            h_q = f'{packplan.text_hash(chr(34) + clean + chr(34)):08x}'
            for fc in t_faces:
                cm_e = si_cm.get(str(fc), si_cm["default"])
                voice, style, fx = cm_e[0], cm_e[1], cm_e[2]
                key = hashlib.sha1(f"094e|{voice}|{style}|{fx}|{clean}".encode("utf-8")).hexdigest()[:16]
                pk = (key, fc, seg_idx, h_at)
                if pk not in seen_pack:
                    seen_pack.add(pk)
                    pack_jobs.append((key, fc, fx, seg_idx, h_at, h_q, clean, len(t_faces) == 1))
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

    print(f"Partes unicas novas para Batch API: {len(reqs)} (total pack_jobs={len(pack_jobs)})", flush=True)
    if reqs:
        jsonl = os.path.join(sb.GEM_SI, "si_0992_094a_0949.jsonl")
        with open(jsonl, "w", encoding="utf-8", newline="\n") as f:
            for r in reqs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        fname = bg.upload_jsonl(api_key, jsonl)
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:batchGenerateContent",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={"batch": {"display_name": "u7-si-0992-094a-0949", "input_config": {"file_name": fname}}},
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
                dl = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{out_file}:download?alt=media", headers={"x-goog-api-key": api_key}, timeout=240)
                dl.raise_for_status()
                ok = 0
                for line in dl.text.splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    k = item["key"]
                    try:
                        part = item["response"]["candidates"][0]["content"]["parts"][0]["inlineData"]
                        raw_b = base64.b64decode(part["data"])
                        a, sr_f = sf.read(io.BytesIO(raw_b), dtype="float32") if "wav" in part.get("mimeType", "").lower() else (np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0, 24000)
                        if a.ndim > 1:
                            a = a.mean(axis=1)
                        sf.write(os.path.join(sb.PARTS_WAV_SI, f"094e_{k}.wav"), a, sr_f)
                        ok += 1
                    except Exception:
                        pass
                print(f"Baixados {ok}/{len(reqs)} WAVs.", flush=True)
                break
            if st in ("BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
                raise RuntimeError(f"Batch falhou: {st}")

    encoded_cache = {}
    files_written = 0
    for key, fc, fx, seg_idx, h_at, h_q, clean, is_single in pack_jobs:
        wp = os.path.join(sb.PARTS_WAV_SI, f"094e_{key}.wav")
        if not os.path.exists(wp):
            continue
        if key not in encoded_cache:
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

    # Whisper check nos novos clipes
    new_keys = {r["key"] for r in reqs}
    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    flagged = 0
    checked = 0
    for key in sorted(new_keys):
        ogg_path = encoded_cache.get(key)
        if not ogg_path or not os.path.exists(ogg_path):
            continue
        checked += 1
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
        if sim < 0.62 or "português do brasil" in hyp.lower():
            flagged += 1
            print(f"  [FLAG sim={sim:.2f} {len(w)/sr:.2f}s] {os.path.basename(ogg_path)} | REF={clean[:50]!r} | HYP={hyp[:50]!r}", flush=True)
    print(f"Whisper concluido: {checked - flagged}/{checked} novos limpos, {flagged} alertas.", flush=True)


if __name__ == "__main__":
    main()
