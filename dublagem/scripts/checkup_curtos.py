"""Audita TODOS os clipes curtos (<= 4 palavras) com duracao suspeita (> 2.3s) em pacote_blackgate
para pegar alucinacoes/improvisos que o checkup anterior pulou (como 047b_0122_0.ogg 'Sou Daphne.').
"""
import json, os, re, sys
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg

def main():
    clips, _ = bg.load_all_conv_data()
    suspects = []
    for c in clips:
        fn = c["file"] + ".ogg"
        p = os.path.join(bg.PACK_DIR, fn)
        if not os.path.exists(p):
            continue
        sp = [pt for pt in c["parts"] if pt["kind"] == "speech"]
        ref = " ".join(pt["text"] for pt in sp)
        words = re.findall(r"\w+", ref)
        dur = sf.info(p).duration
        if len(words) <= 4 and dur > 2.2:
            suspects.append((dur, fn, ref, [pt["id"] for pt in sp], str(sp[0]["voice"])))

    suspects.sort(reverse=True)
    print(f"Total clipes curtos (<=4 palavras) com duracao > 2.2s: {len(suspects)}", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()

    bad = []
    for dur, fn, ref, pids, vid in suspects:
        p = os.path.join(bg.PACK_DIR, fn)
        w, sr = sf.read(p, dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        if sr != 16000:
            n = int(len(w) * 16000 / sr)
            w = np.interp(np.linspace(0, len(w) - 1, n), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=120, task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        n_ref = len(re.findall(r"\w+", ref))
        n_hyp = len(re.findall(r"\w+", hyp))
        if n_hyp >= n_ref + 3 or dur > 3.2:
            bad.append({"file": fn, "dur": round(dur, 2), "voice": vid, "pids": pids, "ref": ref, "hyp": hyp})
            print(f"  [{fn}] ({dur:.2f}s) REF: {ref}  ==>  HYP: {hyp}", flush=True)

    out_p = os.path.join(bg.GEM_DIR, "checkup_curtos.json")
    json.dump(bad, open(out_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"\nTotal suspeitos reais (alucinacao/improviso): {len(bad)} | Salvo em {out_p}", flush=True)

if __name__ == "__main__":
    main()
