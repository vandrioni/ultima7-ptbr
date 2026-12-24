r"""Checkup automatico completo (Whisper GPU em lote na RTX 5080) para todos os 13.948 clipes
de C:\Games\Ultima\voz_pt\pacote_serpentisle. Detecta silencios, vazamentos de prompt,
idioma errado, alucinacoes e clipes curtos inchados."""
import difflib
import json
import os
import re
import time
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

WORK_SI = r"C:\Games\Ultima\voz_pt\work_si"
PACK_SI = r"C:\Games\Ultima\voz_pt\pacote_serpentisle"
REPORT_PATH = os.path.join(WORK_SI, "checkup_si_report.json")

LEAK_PAT = re.compile(
    r"(portugu[eê]s do brasil|homem calmo|homem firme|homem grave|homem maduro|homem jovem|"
    r"mulher jovem|mulher pr[aá]tica|mulher calorosa|mulher gentil|mulher expressiva|mulher madura|"
    r"mulher firme|mulher s[eé]ria|bardo idoso|cavaleiro jovial|patrulheiro calmo|"
    r"aut[oô]mato mec[aâ]nico|leia literalmente|entidade ancestral)",
    re.I,
)


def norm(t):
    t = t.lower()
    t = re.sub(r"[^a-zà-ÿ0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def main():
    t0 = time.time()
    job = json.load(open(os.path.join(WORK_SI, "job_si.json"), encoding="utf-8"))
    clips = job["clips"]
    print(f"Iniciando checkup Whisper GPU em {len(clips)} clipes de Serpent Isle...", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()

    silences = []
    leaks = []
    defects = []
    short_bloated = []
    total_ok = 0

    BATCH = 24
    items = []
    for c in clips:
        ogg = os.path.join(PACK_SI, c["file"] + ".ogg")
        if not os.path.exists(ogg):
            silences.append({"file": c["file"], "reason": "missing_file"})
            continue
        ref = " ".join(p["text"] for p in c["parts"]).strip()
        items.append((c, ogg, ref))

    for bi in range(0, len(items), BATCH):
        batch = items[bi:bi + BATCH]
        wavs16 = []
        valid_meta = []
        for c, ogg, ref in batch:
            try:
                w, sr = sf.read(ogg, dtype="float32")
                if w.ndim > 1:
                    w = w.mean(axis=1)
                dur = len(w) / sr
                peak = float(np.max(np.abs(w))) if len(w) else 0.0
                if dur < 0.15 or peak < 0.005:
                    silences.append({"file": c["file"], "dur": round(dur, 2), "peak": round(peak, 4), "ref": ref})
                    continue
                # Limite 29.5s para caber na janela de 30s do Whisper
                if dur > 29.5:
                    w = w[:int(29.5 * sr)]
                w16 = np.interp(
                    np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w
                ).astype(np.float32)
                wavs16.append(w16)
                valid_meta.append((c, ref, dur))
            except Exception as e:
                silences.append({"file": c["file"], "reason": str(e), "ref": ref})

        if not wavs16:
            continue

        inp = proc(wavs16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(
                inp.input_features.to("cuda", dtype=torch.float16),
                max_new_tokens=160,
                task="transcribe",
                language="pt",
            )
        hyps = proc.batch_decode(ids, skip_special_tokens=True)

        for (c, ref, dur), hyp in zip(valid_meta, hyps):
            hyp = hyp.strip()
            nref = norm(ref)
            nhyp = norm(hyp)
            sim = difflib.SequenceMatcher(None, nref, nhyp).ratio()
            words = nref.split()
            rec = {
                "file": c["file"],
                "face": c.get("face"),
                "speaker": c.get("speaker"),
                "fx": c.get("fx", "normal"),
                "dur": round(dur, 2),
                "sim": round(sim, 3),
                "ref": ref,
                "hyp": hyp,
                "part_ids": [p["id"] for p in c["parts"]],
            }
            if LEAK_PAT.search(hyp) and not LEAK_PAT.search(ref):
                rec["reason"] = "prompt_leak"
                leaks.append(rec)
            elif len(words) <= 4 and dur > 2.8 and sim < 0.72:
                rec["reason"] = "short_bloated"
                short_bloated.append(rec)
            elif sim < 0.52 and len(nref) >= 12:
                rec["reason"] = "low_sim"
                defects.append(rec)
            else:
                total_ok += 1

        done = min(bi + BATCH, len(items))
        if done % 1200 == 0 or done == len(items):
            el = time.time() - t0
            rate = done / max(el, 1)
            eta = (len(items) - done) / max(rate, 0.1)
            print(
                f"  [{done:5d}/{len(items)}] ({100*done/len(items):5.1f}%) "
                f"OK={total_ok} leaks={len(leaks)} low_sim={len(defects)} short={len(short_bloated)} sil={len(silences)} "
                f"| {rate:.1f}/s ETA {eta/60:.1f}m",
                flush=True,
            )

    report = {
        "total_clips": len(clips),
        "total_ok": total_ok,
        "silences": silences,
        "leaks": leaks,
        "short_bloated": short_bloated,
        "defects": defects,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    json.dump(report, open(REPORT_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(
        f"\n=== CHECKUP SERPENT ISLE CONCLUIDO em {(time.time()-t0)/60:.1f} min ===\n"
        f"Limpos: {total_ok}/{len(clips)} ({100*total_ok/len(clips):.2f}%)\n"
        f"Vazamentos de prompt: {len(leaks)}\n"
        f"Curtos inchados: {len(short_bloated)}\n"
        f"Baixa similaridade (<0.52): {len(defects)}\n"
        f"Silencios/erros: {len(silences)}\n"
        f"Relatorio salvo em: {REPORT_PATH}",
        flush=True,
    )


if __name__ == "__main__":
    main()
