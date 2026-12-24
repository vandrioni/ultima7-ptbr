"""Checkup automatico de qualidade em todas as falas geradas em pacote_blackgate usando
Whisper large-v3-turbo na GPU (sem forcar idioma, para detectar misturas de ingles/espanhol,
repeticoes, cortes, silencio ou palavras trocadas).
"""
import json, os, re, sys, time
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_trinsic as g

PACK_DIR = g.PACK_DIR
REPORT_PATH = os.path.join(g.GEM_DIR, "checkup_trinsic.json")

NUMS = {
    "0": "zero", "1": "um", "2": "dois", "3": "tres", "4": "quatro", "5": "cinco",
    "6": "seis", "7": "sete", "8": "oito", "9": "nove", "10": "dez", "12": "doze",
    "15": "quinze", "20": "vinte", "25": "vinte e cinco", "30": "trinta", "40": "quarenta",
    "50": "cinquenta", "60": "sessenta", "75": "setenta e cinco", "80": "oitenta",
    "100": "cem", "120": "cento e vinte", "150": "cento e cinquenta", "200": "duzentos",
    "300": "trezentos", "400": "quatrocentos", "500": "quinhentos",
}

def norm_words(s):
    s = s.lower().replace("’", "'").replace("britannia", "britânia").replace("lorde", "lord")
    s = re.sub(r"\b(\d+)\b", lambda m: NUMS.get(m.group(1), m.group(1)), s)
    # Remove acentos para comparacao fonetica justa
    for a, b in [("áàâã", "a"), ("éê", "e"), ("í", "i"), ("óôõ", "o"), ("ú", "u"), ("ç", "c")]:
        for ch in a:
            s = s.replace(ch, b)
    return re.findall(r"[a-z0-9]+", s)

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
    clips, parts = g.load_trinsic_data()
    job = json.load(open(os.path.join(g.WORK, "job.json"), encoding="utf-8"))
    guard_clips = [c for c in job["clips"] if not c["file"].startswith("bark_") and c["face"] == 259]
    all_clips = clips + guard_clips

    # Mapeia arquivo .ogg -> texto esperado + face + pids
    targets = {}
    for c in all_clips:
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

    # Extras manuais (040c_0153_0 e 0903 terremoto)
    if os.path.exists(os.path.join(PACK_DIR, "040c_0153_0.ogg")):
        targets["040c_0153_0.ogg"] = {"face": "12", "pids": ["040c_0153_0"], "text": "Iolo! Quem é este estranho?"}
    if os.path.exists(os.path.join(PACK_DIR, "0903_003c_0_f1f4508f@1.ogg")):
        targets["0903_003c_0_f1f4508f@1.ogg"] = {
            "face": "1",
            "pids": ["06fa_terremoto"],
            "text": "Nem tudo está bem em Britannia. Talvez Lord British saiba a razão por trás deste tremor.",
        }

    print(f"Carregando Whisper large-v3-turbo na GPU para auditar {len(targets)} clipes .ogg...", flush=True)
    model_id = "openai/whisper-large-v3-turbo"
    processor = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        model_id, torch_dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda:0")
    model.eval()

    # Token ID para <|pt|>
    pt_id = processor.tokenizer.convert_tokens_to_ids("<|pt|>")
    items = sorted(targets.items())

    results = []
    issues = []
    BATCH = 16
    for i in range(0, len(items), BATCH):
        batch = items[i:i + BATCH]
        audios, durs, peaks, rms_vals = [], [], [], []
        for fn, meta in batch:
            w, sr = sf.read(os.path.join(PACK_DIR, fn), dtype="float32")
            if w.ndim > 1:
                w = w.mean(axis=1)
            durs.append(len(w) / sr)
            peaks.append(float(np.max(np.abs(w))) if len(w) else 0.0)
            rms_vals.append(float(np.sqrt(np.mean(w ** 2))) if len(w) else 0.0)
            audios.append(resample_16k(w, sr))

        inputs = processor(audios, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        input_features = inputs.input_features.to("cuda:0", dtype=torch.float16)

        with torch.no_grad():
            # Sem forcar idioma: o primeiro token gerado apos <|startoftranscript|> indica o idioma detectado!
            gen_ids = model.generate(input_features, max_new_tokens=220, task="transcribe")

        # Extrai idioma detectado do token 1 (ex.: <|pt|>, <|en|>, <|es|>)
        langs = [processor.tokenizer.decode([int(seq[1])]) for seq in gen_ids]
        texts = processor.batch_decode(gen_ids, skip_special_tokens=True)

        for (fn, meta), dur, pk, rms, lang, hyp in zip(batch, durs, peaks, rms_vals, langs, texts):
            hyp = hyp.strip()
            e = wer(meta["text"], hyp)
            n_ref = len(norm_words(meta["text"]))
            n_hyp = len(norm_words(hyp))
            flags = []
            if dur < 0.25 or rms < 0.005:
                flags.append("SILENCIO/CURTO")
            if lang != "<|pt|>" and n_ref >= 4:
                flags.append(f"IDIOMA:{lang}")
            if n_ref >= 5 and n_hyp > n_ref * 1.38:
                flags.append(f"REPETICAO({n_hyp}/{n_ref}p)")
            if n_ref >= 5 and n_hyp < n_ref * 0.65:
                flags.append(f"CORTADO({n_hyp}/{n_ref}p)")
            if (n_ref >= 6 and e >= 0.22) or (n_ref < 6 and e >= 0.45):
                flags.append(f"WER={e:.2f}")
            rec = {
                "file": fn, "face": meta["face"], "pids": meta["pids"],
                "dur": round(dur, 2), "lang": lang, "wer": round(e, 3),
                "flags": flags, "ref": meta["text"], "hyp": hyp,
            }
            results.append(rec)
            if flags:
                issues.append(rec)

        if (i + BATCH) % 160 == 0 or i + BATCH >= len(items):
            print(f"  {min(i + BATCH, len(items))}/{len(items)} verificados ({time.time()-t0:.1f}s), alertas: {len(issues)}", flush=True)

    issues.sort(key=lambda x: (-len(x["flags"]), -x["wer"]))
    json.dump({"total": len(results), "issues_count": len(issues), "issues": issues, "all": results},
              open(REPORT_PATH, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    print(f"\n=== RESUMO DO CHECKUP ({len(results)} clipes em {time.time()-t0:.1f}s) ===")
    print(f"OK limpos: {len(results) - len(issues)} | Com alerta: {len(issues)}")
    for r in issues[:40]:
        print(f"  [{r['file']}] face={r['face']} {r['dur']}s {r['flags']}")
        print(f"     REF: {r['ref'][:110]}")
        print(f"     HYP: {r['hyp'][:110]}")

if __name__ == "__main__":
    main()
