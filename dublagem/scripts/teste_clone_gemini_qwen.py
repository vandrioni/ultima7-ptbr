"""Teste hibrido: usa a voz do Iolo gerada pelo Gemini 3.8 Flash TTS (Enceladus)
como audicao-base (ref_audio) para o Qwen3-TTS-12Hz-1.7B-Base local na RTX 5080
gerar as 5 falas seguintes do Iolo em Trinsic (oficio, Avatar, dificuldade, assassinato),
permitindo comparar lado a lado no jogo (falas 1-10 = Gemini TTS, falas 11-15 = Qwen clonado do Gemini).
"""
import json, os, re
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel
from transformers import pipeline

VOZ_PT = r"C:\Games\Ultima\voz_pt"
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
REF_WAV = os.path.join(VOZ_PT, "gemini", "iolo_10", "0401_019a_1_ff8b597a.wav")
TAKES_DIR = os.path.join(VOZ_PT, "iolo_pt", "takes_clone_gemini")

REF_TEXT = (
    "Se eu não confiasse na infalibilidade dos meus próprios olhos, não acreditaria! "
    "Eu justamente pensava comigo: 'Ah, se o Avatar estivesse aqui!' E então..."
)

# 5 novas falas do Iolo no menu de dialogo em Trinsic (oficio, Avatar [2 paginas], dificuldade, assassinato):
FALAS_CLONE = [
    (
        "0401_039f_0",
        "Ora, no momento estou em aventuras com o mais corajoso de todos os heróis lendários, o Avatar!",
        "Ora, no momento estou em aventuras com o mais corajoso de todos os heróis lendários, o Avatar!",
    ),
    (
        "0401_03bf_0_58d23660",
        "Ora, não há dúvida de que tu és o Avatar! Porém, talvez tenhas dificuldade em convencer quem não conhece teu rosto.",
        "Ora, não há dúvida de que tu és o Avatar! Porém, talvez tenhas dificuldade em convencer quem não conhece teu rosto.",
    ),
    (
        "0401_03bf_1",
        "Claro que, entre teus amigos, deverás estar seguro!",
        "Claro que, entre teus amigos, deverás estar seguro!",
    ),
    (
        "0401_03df_0",
        "Bem, afinal, estiveste ausente por 200 anos! A maioria dos que te reconheceriam já se foi há muito! Perdoa a franqueza, meu amigo, mas é assim.",
        "Bem, afinal, estivêste ausente por duzentos anos! A maioria dos que te reconheceriam já se foi há muito! Perdoa a franqueza, meu amigo, mas é assim.",
    ),
    (
        "0401_03f9_0",
        "Horrível, não é? Pelo que ouvi, nem Christopher nem Inamo mereciam morte tão macabra. Deverias perguntar a todos na cidade sobre isso.",
        "Horrível, não é? Pelo que ouvi, nem Christopher nem Inamo mereciam morte tão macabra. Deverias perguntar a todos na cidade sobre isso.",
    ),
]

def words(s):
    s = s.lower().replace("200", "duzentos").replace("estivêste", "estiveste").replace("’", "'")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", s)

def wer(ref, hyp):
    r, h = words(ref), words(hyp)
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
    w = np.asarray(w, dtype=np.float32)
    n = int(len(w) * 16000 / sr)
    return np.interp(np.linspace(0, len(w) - 1, n), np.arange(len(w)), w).astype(np.float32)

def gentle_trim(w, sr, thresh=0.0022, pad_in=0.16, pad_out=0.14):
    loud = np.flatnonzero(np.abs(w) > thresh)
    if not len(loud):
        return w[:0]
    i0 = max(0, loud[0] - int(pad_in * sr))
    i1 = min(len(w), loud[-1] + int(pad_out * sr))
    seg = w[i0:i1].copy()
    fade = min(int(0.015 * sr), len(seg) // 4)
    if fade > 0:
        seg[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
        seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return seg

def level(w, target_rms=0.078, peak_cap=0.89):
    rms = np.sqrt(np.mean(w ** 2)) if len(w) else 0
    if rms > 0:
        w = w * (target_rms / rms)
    peak = np.max(np.abs(w)) if len(w) else 0
    if peak > peak_cap:
        w = w * (peak_cap / peak)
    return w

def main():
    os.makedirs(TAKES_DIR, exist_ok=True)
    torch.manual_seed(42)
    tts = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    prompt = tts.create_voice_clone_prompt(ref_audio=REF_WAV, ref_text=REF_TEXT, x_vector_only_mode=False)[0]

    takes_by_clip = {cid: [] for cid, _, _ in FALAS_CLONE}
    for take_idx, temp in enumerate([0.85, 0.90, 0.94]):
        texts = [t_tts for _, _, t_tts in FALAS_CLONE]
        longest = max(len(t.split()) for t in texts)
        cap = int(13 * (3.5 + 0.70 * longest))
        wavs, sr = tts.generate_voice_clone(
            text=texts,
            language=["Portuguese"] * len(texts),
            voice_clone_prompt=[prompt] * len(texts),
            max_new_tokens=cap,
            temperature=temp,
        )
        for (cid, _, _), w in zip(FALAS_CLONE, wavs):
            takes_by_clip[cid].append((take_idx, w, sr))

    del tts
    torch.cuda.empty_cache()

    asr = pipeline(
        "automatic-speech-recognition",
        model="openai/whisper-large-v3-turbo",
        dtype=torch.float16,
        device="cuda:0",
        model_kwargs={"attn_implementation": "sdpa"},
    )

    built_path = os.path.join(PACK_DIR, "built.json")
    built = json.load(open(built_path, encoding="utf-8")) if os.path.exists(built_path) else {"_kinds": ["speech"]}

    for cid, orig_text, tts_text in FALAS_CLONE:
        best = None
        for take_idx, w, sr in takes_by_clip[cid]:
            w_trim = gentle_trim(w, sr)
            dur = len(w_trim) / sr
            sf.write(os.path.join(TAKES_DIR, f"{cid}_take{take_idx+1}.wav"), w_trim, sr)
            hyp = asr(
                {"raw": resample_16k(w_trim, sr), "sampling_rate": 16000},
                generate_kwargs={"language": "pt", "task": "transcribe"},
            )["text"].strip()
            e = wer(orig_text, hyp)
            print(f"[{cid} take {take_idx+1}] WER={e:.3f} dur={dur:.2f}s heard={hyp}")
            ideal_dur = len(tts_text.split()) / 2.0 + 1.0
            score = (round(e, 3), abs(dur - ideal_dur))
            if best is None or score < best[0]:
                best = (score, take_idx + 1, w_trim, sr, e, dur)

        _, chosen_idx, w_best, sr, e_best, dur_best = best
        ogg_path = os.path.join(PACK_DIR, f"{cid}.ogg")
        sf.write(ogg_path, level(w_best, target_rms=0.078), sr, format="OGG", subtype="VORBIS")
        built[cid] = [f"qwen_from_gemini:{cid}_take{chosen_idx}.wav"]
        print(f"-> ESCOLHIDA {cid}.ogg = take {chosen_idx} (WER={e_best:.3f}, {dur_best:.2f}s)")

    with open(built_path, "w", encoding="utf-8") as f:
        json.dump(built, f, indent=1)
    print("CONCLUIDO: 5 falas clonadas localmente do Gemini gravadas em", PACK_DIR)

if __name__ == "__main__":
    main()
