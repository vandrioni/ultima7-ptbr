import collections
import json
import os
import struct
import sys
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import corrigir_defeitos_blackgate as fix

WORK_SI = r"C:\Games\Ultima\voz_pt\work_si"
SI_GAME = r"C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND"

si = json.load(open(os.path.join(WORK_SI, "lines_si.json"), encoding="utf-8"))
bg_cm = json.load(open(fix.CAST_MAP_PATH, encoding="utf-8"))
bg_lines = json.load(open(os.path.join(fix.WORK, "lines.json"), encoding="utf-8"))

bg_names = {int(k): v.replace("_", " ").strip() for k, v in bg_lines.get("npc_names", {}).items()}
bg_by_name = {}
for bfc, bname in bg_names.items():
    if bname and str(bfc) in bg_cm:
        bg_by_name[bname.lower()] = (bfc, bg_cm[str(bfc)][0], bg_cm[str(bfc)][1])

si_names = {int(k): v.replace("_", " ").strip() for k, v in si.get("npc_names", {}).items()}
sp_lines = [ln for ln in si["lines"] if any(p["kind"] == "speech" for p in ln["parts"])]
by_face = collections.Counter(ln["face"] for ln in sp_lines)

print("=== PERSONAGENS QUE RETORNAM DO BLACK GATE (mesma voz + timbre!) ===", flush=True)
returning = []
for fc, cnt in sorted(by_face.items(), key=lambda x: -x[1]):
    if fc is None:
        continue
    nm = si_names.get(fc, "")
    key = nm.lower().replace("clone ", "").replace("bane ", "").strip()
    if key in bg_by_name:
        bfc, v, st = bg_by_name[key]
        returning.append((fc, nm, cnt, bfc, v, st))
        print(f"  SI face={fc:3d} ({nm:18s}, {cnt:3d} falas) == BG face={bfc:3d} -> {v} ({st})", flush=True)

none_funcs = collections.Counter(f"{ln['func']:04x}" for ln in sp_lines if ln["face"] is None)
print(f"\nFuncoes com face=None ({len(none_funcs)} funcoes, {sum(none_funcs.values())} falas): top 10 = {none_funcs.most_common(10)}", flush=True)

# Save full face catalog for SI cast building
catalog = []
for fc, cnt in sorted(by_face.items(), key=lambda x: (-x[1], str(x[0]))):
    if fc is None:
        continue
    nm = si_names.get(fc, "")
    sample = ""
    for ln in sp_lines:
        if ln["face"] == fc:
            sample = ln["text"][:100]
            break
    catalog.append({"face": fc, "name": nm, "count": cnt, "sample": sample})
json.dump(catalog, open(os.path.join(WORK_SI, "si_faces_catalog.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"Catalogo salvo: {len(catalog)} faces em si_faces_catalog.json", flush=True)

# Extract & Whisper-transcribe all 27 clips in STATIC\SISPEECH.SPC
spc_path = os.path.join(SI_GAME, "STATIC", "SISPEECH.SPC")
out_spc = os.path.join(WORK_SI, "sispeech_orig")
os.makedirs(out_spc, exist_ok=True)
b = open(spc_path, "rb").read()
cnt = struct.unpack_from("<I", b, 0x54)[0]


def parse_voc(vb):
    pos = 0x1a
    samples, sr = [], 11111
    while pos < len(vb):
        bt = vb[pos]
        if bt == 0:
            break
        blen = vb[pos + 1] | (vb[pos + 2] << 8) | (vb[pos + 3] << 16)
        payload = vb[pos + 4:pos + 4 + blen]
        pos += 4 + blen
        if bt == 1:
            sr_byte = payload[0]
            sr = round(1000000 / (256 - sr_byte))
            samples.append((np.frombuffer(payload[2:], dtype=np.uint8).astype(np.float32) - 128.0) / 128.0)
        elif bt == 2:
            samples.append((np.frombuffer(payload, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0)
        elif bt == 3:
            samples.append(np.zeros(struct.unpack_from("<H", payload, 0)[0] + 1, dtype=np.float32))
    return (np.concatenate(samples) if samples else np.zeros(1, dtype=np.float32)), sr


proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
model = AutoModelForSpeechSeq2Seq.from_pretrained(
    "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
).to("cuda")
model.eval()

print(f"\n=== SISPEECH.SPC ({cnt} slots) ===", flush=True)
spc_info = []
for i in range(cnt):
    off, ln = struct.unpack_from("<II", b, 0x80 + 8 * i)
    if ln == 0:
        continue
    w, sr = parse_voc(b[off:off + ln])
    sf.write(os.path.join(out_spc, f"si_spc_{i:02d}.wav"), w, sr)
    w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
    inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
    with torch.no_grad():
        ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=160, task="transcribe")
    hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
    spc_info.append({"slot": i, "dur": round(len(w) / sr, 2), "sr": sr, "orig_hyp": hyp})
    print(f"  [{i:02d}] ({len(w)/sr:5.2f}s, {sr}Hz): {hyp}", flush=True)

json.dump(spc_info, open(os.path.join(WORK_SI, "sispeech_orig.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
