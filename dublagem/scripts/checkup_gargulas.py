"""Identifica todas as falas de Gargulas em Ultima VII: The Black Gate e audita com Whisper GPU
para encontrar casos em que o Gemini TTS 'corrigiu' o portugues quebrado/infinitivo dos gargulas
(ex.: 'Ser maravilhoso' -> 'Isso é maravilhoso', 'Ser uma brincadeira' -> 'Tava sendo uma brincadeira').
"""
import json, os, re, sys, time
import numpy as np
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_blackgate as bg
import checkup_blackgate as cb

# Verbos no infinitivo tipicos de fala gargula no inicio de frase
GARG_INFINITIVE_RE = re.compile(
    r"(?:^|[.!?]\s+)(Ser|Estar|Ter|Fazer|Ver|Saber|Poder|Querer|Achar|Dizer|Falar|Pensar|Sentir|"
    r"Ir|Vir|Dar|Pegar|Buscar|Encontrar|Ajudar|Trabalhar|Viver|Morar|Chamar|Gostar|Acreditar|"
    r"Conhecer|Lembrar|Esquecer|Haver|Deixar|Permitir|Pedir|Esperar|Ouvir|Escutar|Olhar|"
    r"Não ser|Não estar|Não ter|Não saber|Não poder|Não querer|Não fazer|Não ver|Não gostar|"
    r"Não acreditar|Não conhecer|Não entender|Não falar|Não achar|Não lembrar|Não precisar)\b",
    re.I,
)

def main():
    t0 = time.time()
    cast = json.load(open(os.path.join(bg.WORK, "cast.json"), encoding="utf-8"))
    clips, _ = bg.load_all_conv_data()

    # 1. Identifica vozes de Gargulas via cast.json + heuristica de falas com infinitivo gargula
    garg_voices = set()
    for vid, spec in cast.items():
        txt = (spec.get("name", "") + " " + spec.get("instruct", "")).lower()
        if "gargoyle" in txt or "gárgula" in txt or "terfin" in txt:
            garg_voices.add(str(vid))

    # Tambem conta quantas falas com infinitivo gargula cada voz tem
    inf_count = {}
    tot_count = {}
    for c in clips:
        sp = [p for p in c["parts"] if p["kind"] == "speech"]
        if not sp:
            continue
        vid = str(sp[0]["voice"])
        ref = " ".join(p["text"] for p in sp)
        tot_count[vid] = tot_count.get(vid, 0) + 1
        if GARG_INFINITIVE_RE.search(ref):
            inf_count[vid] = inf_count.get(vid, 0) + 1

    for vid, cnt in inf_count.items():
        if cnt >= 3 and cnt / max(1, tot_count[vid]) >= 0.20:
            garg_voices.add(vid)

    garg_names = {v: cast.get(v, {}).get("name", f"voice_{v}") for v in sorted(garg_voices, key=lambda x: int(x) if x.isdigit() else 9999)}
    print(f"Vozes de Gargulas detectadas ({len(garg_voices)}):", garg_names, flush=True)

    garg_clips = []
    for c in clips:
        fn = c["file"] + ".ogg"
        p = os.path.join(bg.PACK_DIR, fn)
        if not os.path.exists(p):
            continue
        sp = [pt for pt in c["parts"] if pt["kind"] == "speech"]
        if not sp:
            continue
        vid = str(sp[0]["voice"])
        if vid not in garg_voices:
            continue
        ref = " ".join(pt["text"] for pt in sp)
        garg_clips.append((fn, vid, ref, [pt["id"] for pt in sp]))

    print(f"Total de clipes de Gargulas para auditar: {len(garg_clips)}", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()

    # Batch inference (batch=32)
    BATCH = 32
    all_res = []
    corrected = []
    for i in range(0, len(garg_clips), BATCH):
        batch = garg_clips[i:i + BATCH]
        wavs = []
        for fn, vid, ref, pids in batch:
            w, sr = sf.read(os.path.join(bg.PACK_DIR, fn), dtype="float32")
            if w.ndim > 1:
                w = w.mean(axis=1)
            if sr != 16000:
                n = int(len(w) * 16000 / sr)
                w = np.interp(np.linspace(0, len(w) - 1, n), np.arange(len(w)), w).astype(np.float32)
            wavs.append(w)
        inp = proc(wavs, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=220, task="transcribe")
        hyps = proc.batch_decode(ids, skip_special_tokens=True)

        for (fn, vid, ref, pids), hyp in zip(batch, hyps):
            hyp = hyp.strip()
            w_err = cb.wer(ref, hyp)
            # Checa se o ref tinha verbos no infinitivo gargula que sumiram/foram conjugados no hyp
            ref_infs = [m.group(1).lower() for m in GARG_INFINITIVE_RE.finditer(ref)]
            hyp_norm = cb.norm_str(hyp)
            missing_inf = []
            for inf in ref_infs:
                inf_n = cb.norm_str(inf)
                if not re.search(r"\b" + re.escape(inf_n) + r"\b", hyp_norm):
                    missing_inf.append(inf)

            item = {
                "file": fn, "voice": vid, "name": garg_names.get(vid, vid),
                "pids": pids, "wer": round(w_err, 3), "missing_inf": missing_inf,
                "ref": ref, "hyp": hyp,
            }
            all_res.append(item)
            if missing_inf or w_err >= 0.25:
                corrected.append(item)

    corrected.sort(key=lambda x: (-len(x["missing_inf"]), -x["wer"]))
    out_p = os.path.join(bg.GEM_DIR, "checkup_gargulas.json")
    json.dump({
        "total_garg_voices": len(garg_voices),
        "total_garg_clips": len(garg_clips),
        "flagged_count": len(corrected),
        "elapsed_s": round(time.time() - t0, 1),
        "voices": garg_names,
        "flagged": corrected,
    }, open(out_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

    print(f"\n=== CHECKUP GARGULAS ({len(garg_clips)} clipes em {time.time()-t0:.1f}s) ===", flush=True)
    print(f"Sinalizados (infinitivo alterado ou WER>=0.25): {len(corrected)} | Salvo em {out_p}", flush=True)
    for it in corrected[:40]:
        print(f"  [{it['file']}] {it['name']} (wer={it['wer']}, alt={it['missing_inf']})", flush=True)
        print(f"     REF: {it['ref']}", flush=True)
        print(f"     HYP: {it['hyp']}", flush=True)

if __name__ == "__main__":
    main()
