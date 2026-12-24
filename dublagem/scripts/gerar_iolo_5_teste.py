"""Gera as 5 primeiras falas do Iolo clonando exatamente a voz escolhida pelo usuario
(candidata_1_ref.wav / anexo enviado), preservando as respiracoes, pausas humanas e
naturalidade organica, e conferindo cada tomada com Whisper em portugues.
"""
import hashlib, json, os, re, shutil
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel
from transformers import pipeline

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
REF_WAV_SRC = os.path.join(VOZ_PT, "iolo_pt", "candidata_1_ref.wav")

INSTRUCT = (
    "A native Brazilian Portuguese speaker from Brazil, an elderly bard in his seventies, with a deep, resonant, "
    "slightly gravelly voice and clear diction: warm, wise and gently theatrical, with a twinkle of mischief, like a "
    "kindly old storyteller by the fire. Natural Brazilian accent, no foreign accent. Unhurried, rich and expressive."
)
# Transcricao alinhada com as pausas/suspiro reais do audio de referencia candidata_1_ref.wav:
REF_TEXT = (
    "Ah... meu velho amigo... Compus uma balada em tua honra, "
    "embora eu tema que a segunda estrofe ainda precise de um pouco de trabalho."
)

# As 5 primeiras falas faladas do Iolo logo ao iniciar o jogo em Trinsic:
# (arquivo_ogg_sem_ext, texto_original_jogo, texto_tts, sussurro)
FALAS_5 = [
    (
        "0401_019a_1_ff8b597a",
        "Se eu não confiasse na infalibilidade dos meus próprios olhos, não acreditaria! Eu justamente pensava comigo: 'Ah, se o Avatar estivesse aqui!' E então...",
        "Se eu não confiasse na infalibilidade dos meus próprios olhos... não acreditaria! Eu justamente pensava comigo: 'Ah, se o Avatar estivesse aqui!' E então...",
        False,
    ),
    (
        "0401_019a_2",
        "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!",
        "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!",
        False,
    ),
    (
        "0401_019a_3_9db1505f",
        "Percebes, Avatar, que se passaram 200 anos britanianos desde nosso último encontro? Ora, tu não envelheceste nada!",
        "Percebes, Avatar, que se passaram duzentos anos britanianos desde nosso último encontro? Ora... tu não envelheceste nada!",
        False,
    ),
    (
        "0401_019e_0",
        "Graças, sem dúvida, à diferença na estrutura do tempo entre nossa terra natal e Britannia?",
        "Graças, sem dúvida... à diferença na estrutura do tempo entre nossa terra natal e Britânia?",
        True,  # "Iolo pisca com ar de cumplicidade. Ele sussurra:"
    ),
    (
        "0401_019e_1",
        "Eu envelheci um pouco, como podes ver. Mas é claro, fiquei aqui em Britannia todo esse tempo.",
        "Eu envelheci um pouco, como podes ver... Mas é claro, fiquei aqui em Britânia todo esse tempo.",
        False,  # "Ele volta a falar em voz alta."
    ),
]

def words(s):
    s = s.lower().replace("200", "duzentos").replace("britannia", "britânia").replace("’", "'")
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
    """Preserva suspiros e respiracoes suaves no inicio e fim da fala, com fade suave de 15ms."""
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

def level(w, target_rms=0.075, peak_cap=0.89):
    rms = np.sqrt(np.mean(w ** 2)) if len(w) else 0
    if rms > 0:
        w = w * (target_rms / rms)
    peak = np.max(np.abs(w)) if len(w) else 0
    if peak > peak_cap:
        w = w * (peak_cap / peak)
    return w

def main():
    os.makedirs(PACK_DIR, exist_ok=True)
    for fn in os.listdir(PACK_DIR):
        if fn.endswith(".ogg") or fn == "built.json":
            os.remove(os.path.join(PACK_DIR, fn))

    # Instala candidata_1_ref.wav como a voz oficial do Iolo no workspace
    key = hashlib.sha1((INSTRUCT + "|" + REF_TEXT).encode("utf-8")).hexdigest()[:10]
    os.makedirs(os.path.join(WORK, "voices"), exist_ok=True)
    os.makedirs(os.path.join(WORK, "parts"), exist_ok=True)
    ref_wav_dst = os.path.join(WORK, "voices", f"1_{key}.wav")
    shutil.copyfile(REF_WAV_SRC, ref_wav_dst)

    cast_path = os.path.join(WORK, "cast.json")
    if os.path.exists(cast_path):
        cast = json.load(open(cast_path, encoding="utf-8"))
        cast["1"] = {"name": "Iolo", "instruct": INSTRUCT, "ref_text": REF_TEXT}
        with open(cast_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cast, f, indent=1, ensure_ascii=False)

    # Gera 4 tomadas por fala clonando candidata_1_ref.wav
    torch.manual_seed(123)
    tts = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    prompt = tts.create_voice_clone_prompt(ref_audio=ref_wav_dst, ref_text=REF_TEXT, x_vector_only_mode=False)[0]

    takes_by_clip = {clip_id: [] for clip_id, _, _, _ in FALAS_5}
    for take_idx, temp in enumerate([0.85, 0.90, 0.92, 0.95]):
        texts = [t_tts for _, _, t_tts, _ in FALAS_5]
        longest = max(len(t.split()) for t in texts)
        cap = int(13 * (3.5 + 0.70 * longest))
        wavs, sr = tts.generate_voice_clone(
            text=texts,
            language=["Portuguese"] * len(texts),
            voice_clone_prompt=[prompt] * len(texts),
            max_new_tokens=cap,
            temperature=temp,
        )
        for (clip_id, _, _, _), w in zip(FALAS_5, wavs):
            takes_by_clip[clip_id].append((take_idx, w, sr))

    del tts
    torch.cuda.empty_cache()

    asr = pipeline(
        "automatic-speech-recognition",
        model="openai/whisper-large-v3-turbo",
        dtype=torch.float16,
        device="cuda:0",
        model_kwargs={"attn_implementation": "sdpa"},
    )

    takes_dump_dir = os.path.join(VOZ_PT, "iolo_pt", "takes_5")
    os.makedirs(takes_dump_dir, exist_ok=True)

    built = {"_kinds": ["speech"]}
    for clip_id, orig_text, tts_text, is_whisper in FALAS_5:
        best = None
        for take_idx, w, sr in takes_by_clip[clip_id]:
            w_trim = gentle_trim(w, sr)
            dur = len(w_trim) / sr
            sf.write(os.path.join(takes_dump_dir, f"{clip_id}_take{take_idx+1}.wav"), w_trim, sr)
            hyp = asr(
                {"raw": resample_16k(w_trim, sr), "sampling_rate": 16000},
                generate_kwargs={"language": "pt", "task": "transcribe"},
            )["text"].strip()
            e = wer(orig_text, hyp)
            # Penaliza se comer "está" -> "stá"
            penalty = 0.05 if ("stá" in hyp.lower() and "está" not in hyp.lower().split()[-1:]) else 0.0
            print(f"[{clip_id} take {take_idx+1}] WER={e:.3f} pen={penalty:.2f} dur={dur:.2f}s heard={hyp}")
            # Prefere menor erro e cadencia pausada/respirada (como candidata_1_ref ~ 2.2 palavras/s)
            ideal_dur = len(tts_text.split()) / 2.2 + 0.8
            score = (round(e + penalty, 3), abs(dur - ideal_dur))
            if best is None or score < best[0]:
                best = (score, take_idx + 1, w_trim, sr, e, dur, hyp)

        _, chosen_idx, w_best, sr, e_best, dur_best, hyp_best = best
        part_id = hashlib.sha1(f"1|{key}|{orig_text}".encode("utf-8")).hexdigest()[:16]
        part_wav = os.path.join(WORK, "parts", f"{part_id}.wav")
        sf.write(part_wav, w_best, sr)

        target_rms = 0.046 if is_whisper else 0.076
        w_out = level(w_best, target_rms=target_rms)
        ogg_path = os.path.join(PACK_DIR, f"{clip_id}.ogg")
        sf.write(ogg_path, w_out, sr, format="OGG", subtype="VORBIS")
        built[clip_id] = [f"{part_id}.wav"]
        print(f"-> ESCOLHIDA {clip_id}.ogg = take {chosen_idx} (WER={e_best:.3f}, {dur_best:.2f}s, rms={target_rms})")

    with open(os.path.join(PACK_DIR, "built.json"), "w", encoding="utf-8") as f:
        json.dump(built, f, indent=1)
    print("CONCLUIDO: 5 falas gravadas em", PACK_DIR)

if __name__ == "__main__":
    main()
