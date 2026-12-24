"""Checkup automatico com Whisper large-v3-turbo na RTX 5080 em todos os clipes .ogg
de conversa de Ultima VII: The Black Gate (pacote_blackgate).

Detecta:
- Vazamento de prompt ("portugues do brasil", "sussurrando", "brazilian", etc.)
- Repeticoes de frase (n_hyp > 1.38 * n_ref)
- Cortes (n_hyp < 0.62 * n_ref em clipes <= 28s)
- Silencio / arquivo corrompido
- Alto WER (deslizes para espanhol/ingles/polones ou palavras trocadas)
"""
import json, os, re, sys, time
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg

PACK_DIR = bg.PACK_DIR
REPORT_PATH = os.path.join(bg.GEM_DIR, "checkup_blackgate.json")

NUMS = {
    "0": "zero", "1": "um", "2": "dois", "3": "tres", "4": "quatro", "5": "cinco",
    "6": "seis", "7": "sete", "8": "oito", "9": "nove", "10": "dez", "12": "doze",
    "15": "quinze", "20": "vinte", "25": "vinte e cinco", "30": "trinta", "40": "quarenta",
    "50": "cinquenta", "60": "sessenta", "75": "setenta e cinco", "80": "oitenta",
    "100": "cem", "120": "cento e vinte", "150": "cento e cinquenta", "200": "duzentos",
    "300": "trezentos", "400": "quatrocentos", "500": "quinhentos",
}

PROMPT_LEAK_RE = re.compile(
    r"(portugues do brasil|brazilian|sussurrando|bardo idoso|garoto animado|marinheiro idoso|"
    r"mulher calorosa|mulher jovem|senhor idoso|homem calmo|homem grave|homem jovem|"
    r"mulher firme|senhora idosa|patrulheiro|comerciante rabugento)",
    re.I,
)

def norm_str(s):
    s = s.lower().replace("’", "'").replace("britannia", "britânia").replace("lorde", "lord")
    s = re.sub(r"\b(\d+)\b", lambda m: NUMS.get(m.group(1), m.group(1)), s)
    for a, b in [("áàâã", "a"), ("éê", "e"), ("í", "i"), ("óôõ", "o"), ("ú", "u"), ("ç", "c")]:
        for ch in a:
            s = s.replace(ch, b)
    return s

def norm_words(s):
    return re.findall(r"[a-z0-9]+", norm_str(s))

def wer(ref, hyp):
    r, h = norm_words(ref), norm_words(hyp)
    if not r:
        return 0.0
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / len(r)

def resample_16k(w, sr):
    if w.ndim > 1:
        w = w.mean(axis=1)
    w = np.asarray(w, dtype=np.float32)
    n = int(len(w) * 16000 / sr)
    return np.interp(np.linspace(0, len(w) - 1, n), np.arange(len(w)), w).astype(np.float32)

def main():
    t0 = time.time()
    clips, _ = bg.load_all_conv_data()
    targets = {}
    for c in clips:
        fn = f"{c['file']}.ogg"
        if not os.path.exists(os.path.join(PACK_DIR, fn)):
            continue
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if not sp:
            continue
        targets[fn] = {
            "face": str(c["face"]),
            "pids": [p["id"] for p in sp],
            "text": " ".join(p["text"] for p in sp),
        }

    items = sorted(targets.items())
    print(f"Auditando {len(items)} clipes .ogg com Whisper large-v3-turbo (batch 32)...", flush=True)

    model_id = "openai/whisper-large-v3-turbo"
    processor = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        model_id, dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda:0")
    model.eval()

    issues = []
    leaks = reps = cuts = bad_wer = silences = 0
    BATCH = 32
    for i in range(0, len(items), BATCH):
        batch = items[i:i + BATCH]
        audios, durs, rms_vals = [], [], []
        for fn, _ in batch:
            w, sr = sf.read(os.path.join(PACK_DIR, fn), dtype="float32")
            if w.ndim > 1:
                w = w.mean(axis=1)
            durs.append(len(w) / sr)
            rms_vals.append(float(np.sqrt(np.mean(w ** 2))) if len(w) else 0.0)
            audios.append(resample_16k(w, sr))

        inputs = processor(audios, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        feats = inputs.input_features.to("cuda:0", dtype=torch.float16)
        with torch.no_grad():
            gen_ids = model.generate(feats, max_new_tokens=200, task="transcribe")
        hyps = processor.batch_decode(gen_ids, skip_special_tokens=True)

        for (fn, meta), dur, rms, hyp in zip(batch, durs, rms_vals, hyps):
            hyp = hyp.strip()
            e = wer(meta["text"], hyp)
            n_ref = len(norm_words(meta["text"]))
            n_hyp = len(norm_words(hyp))
            flags = []
            if dur < 0.20 or rms < 0.004:
                flags.append("SILENCIO")
                silences += 1
            if PROMPT_LEAK_RE.search(norm_str(hyp)) and not PROMPT_LEAK_RE.search(norm_str(meta["text"])):
                flags.append("VAZAMENTO_PROMPT")
                leaks += 1
            if dur <= 28.0:
                if n_ref >= 5 and n_hyp > n_ref * 1.40:
                    flags.append(f"REPETICAO({n_hyp}/{n_ref}p)")
                    reps += 1
                if n_ref >= 6 and n_hyp < n_ref * 0.60:
                    flags.append(f"CORTADO({n_hyp}/{n_ref}p)")
                    cuts += 1
                if (n_ref >= 6 and e >= 0.30) or (3 <= n_ref < 6 and e >= 0.65):
                    flags.append(f"WER={e:.2f}")
                    bad_wer += 1
            if flags:
                issues.append({
                    "file": fn, "face": meta["face"], "pids": meta["pids"],
                    "dur": round(dur, 2), "wer": round(e, 3), "flags": flags,
                    "ref": meta["text"], "hyp": hyp,
                })

        done = min(i + BATCH, len(items))
        if done % 640 == 0 or done >= len(items):
            print(f"  {done}/{len(items)} ({time.time()-t0:.0f}s) | alertas={len(issues)} (prompt={leaks}, rep={reps}, corte={cuts}, wer={bad_wer}, sil={silences})", flush=True)

    issues.sort(key=lambda x: (-len(x["flags"]), -x["wer"]))
    json.dump({
        "total": len(items),
        "elapsed_s": round(time.time() - t0, 1),
        "issues_count": len(issues),
        "summary": {"prompt_leaks": leaks, "repetitions": reps, "cutoffs": cuts, "high_wer": bad_wer, "silences": silences},
        "issues": issues,
    }, open(REPORT_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    print(f"\n=== CHECKUP COMPLETO ({len(items)} clipes em {time.time()-t0:.1f}s) ===")
    print(f"Limpos: {len(items) - len(issues)} ({(len(items)-len(issues))/len(items)*100:.2f}%) | Alertas: {len(issues)}")
    print(f"  Vazamento prompt: {leaks} | Repeticoes: {reps} | Cortes: {cuts} | WER alto: {bad_wer} | Silencio: {silences}")
    for r in issues[:25]:
        print(f"  [{r['file']}] face={r['face']} {r['dur']}s {r['flags']}")
        print(f"     REF: {r['ref'][:100]}")
        print(f"     HYP: {r['hyp'][:100]}")

if __name__ == "__main__":
    main()
