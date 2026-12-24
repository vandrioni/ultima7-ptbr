"""Gera as 10 primeiras falas jogaveis do Iolo em Trinsic com sotaque 100% brasileiro
e naturalidade humana (respiracoes, suspiros e pausas naturais), combinando:
  - Prosodia, respiracoes e fonetica brasileira de estudio ("dji"/"tchi", vogais brasileiras)
    de Moutella_2.mp3 + Moutella_3.mp3
  - Timbre envelhecido e levemente rouco de bardo idoso (55% Raul_3 + 45% Moutella)
Tudo rodado localmente na GPU com Qwen3-TTS-12Hz-1.7B-Base + Whisper large-v3-turbo.
"""
import hashlib, json, os, re
import librosa
import numpy as np
import soundfile as sf
import torch
import torch.nn.functional as F
from qwen_tts import Qwen3TTSModel
from qwen_tts.inference.qwen3_tts_model import VoiceClonePromptItem
from transformers import pipeline

VOZ_PT = r"C:\Games\Ultima\voz_pt"
WORK = os.path.join(VOZ_PT, "work")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
COMP_DIR = os.path.join(VOZ_PT, "eleven", "comparar")
TAKES_BR_DIR = os.path.join(VOZ_PT, "iolo_pt", "takes_10_br")

INSTRUCT = (
    "Idoso brasileiro de setenta anos, bardo caloroso e contador de historias, sotaque brasileiro "
    "natural (Moutella + Raul elder blend), com respiracoes humanas suaves e diccao clara."
)
REF_M_TEXT = (
    "Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic! "
    "Horrível, não é? Pelo que ouvi, nem Christopher nem Inamo mereciam morte tão macabra. "
    "Deverias perguntar a todos na cidade sobre isso."
)
REF_R_TEXT = (
    "Horrível, não é? Pelo que ouvi, nem Christopher nem Inamo mereciam morte tão macabra. "
    "Deverias perguntar a todos na cidade sobre isso."
)

# As 10 primeiras falas jogaveis do Iolo em Trinsic (a 9a tem variante milorde e milady):
FALAS_10 = [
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
        "Percebes, Avatar, que se passaram duzentos anos britanianos desde nosso último encontro? Ora... tu não envelhecêste nada!",
        False,
    ),
    (
        "0401_019e_0",
        "Graças, sem dúvida, à diferença na estrutura do tempo entre nossa terra natal e Britannia?",
        "Graças, sem dúvida... à diferença na estrutura do tempo entre nossa terra natal e Britânia?",
        True,
    ),
    (
        "0401_019e_1",
        "Eu envelheci um pouco, como podes ver. Mas é claro, fiquei aqui em Britannia todo esse tempo.",
        "Eu envelheci um pouco, como podes ver... Mas é claro, fiquei aqui em Britânia todo esse tempo.",
        False,
    ),
    (
        "0401_019e_2",
        "Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic!",
        "Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic!",
        False,
    ),
    (
        "0401_01dc_1",
        "Ah, sim. Nosso amigo Petre descobriu algo realmente medonho esta manhã. Dá uma olhada dentro dos estábulos. Eu te acompanho.",
        "Ah, sim... Nosso amigo Petre descobriu algo realmente medonho esta manhã. Dá uma olhada dentro dos estábulos. Eu te acompanho.",
        False,
    ),
    (
        "0401_0364_0",
        "Sim, meu amigo?",
        "Sim, meu amigo?",
        False,
    ),
    (
        "0401_0379_0_8483b4cb",
        "O quê, estás brincando, milorde? Não conheces teu velho amigo Iolo?",
        "O quê, estás brincando, milorde? Não conheces teu velho amigo Iolo?",
        False,
    ),
    (
        "0401_0379_0_8041682b",
        "O quê, estás brincando, milady? Não conheces teu velho amigo Iolo?",
        "O quê, estás brincando, milêidi? Não conheces teu velho amigo Iolo?",
        False,
    ),
    (
        "0401_0392_0_5f1b70c7",
        "Precisas ver com teus próprios olhos, Avatar. Prepara-te, meu amigo. É uma visão realmente horrível.",
        "Precisas ver com teus próprios olhos, Avatar... Prepara-te, meu amigo. É uma visão realmente horrível.",
        False,
    ),
]

def words(s):
    s = (
        s.lower()
        .replace("200", "duzentos")
        .replace("britannia", "britânia")
        .replace("envelhecêste", "envelheceste")
        .replace("milady", "milêidi")
        .replace("mileidi", "milêidi")
        .replace("’", "'")
    )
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

def level(w, target_rms=0.076, peak_cap=0.89):
    rms = np.sqrt(np.mean(w ** 2)) if len(w) else 0
    if rms > 0:
        w = w * (target_rms / rms)
    peak = np.max(np.abs(w)) if len(w) else 0
    if peak > peak_cap:
        w = w * (peak_cap / peak)
    return w

def main():
    os.makedirs(PACK_DIR, exist_ok=True)
    os.makedirs(TAKES_BR_DIR, exist_ok=True)
    os.makedirs(os.path.join(WORK, "voices"), exist_ok=True)
    os.makedirs(os.path.join(WORK, "parts"), exist_ok=True)

    for fn in os.listdir(PACK_DIR):
        if fn.endswith(".ogg") or fn == "built.json":
            os.remove(os.path.join(PACK_DIR, fn))

    # Monta referencia brasileira real (Moutella_2 + Moutella_3) e timbre idoso (Raul_3)
    y_m2, _ = librosa.load(os.path.join(COMP_DIR, "Moutella_2.mp3"), sr=24000, mono=True)
    y_m3, _ = librosa.load(os.path.join(COMP_DIR, "Moutella_3.mp3"), sr=24000, mono=True)
    m_full = np.concatenate([y_m2, np.zeros(int(0.35 * 24000), dtype=np.float32), y_m3])
    y_r3, _ = librosa.load(os.path.join(COMP_DIR, "Raul_3.mp3"), sr=24000, mono=True)

    key = hashlib.sha1((INSTRUCT + "|" + REF_M_TEXT).encode("utf-8")).hexdigest()[:10]
    ref_wav_dst = os.path.join(WORK, "voices", f"1_{key}.wav")
    sf.write(ref_wav_dst, m_full, 24000, subtype="PCM_16")

    cast_path = os.path.join(WORK, "cast.json")
    if os.path.exists(cast_path):
        cast = json.load(open(cast_path, encoding="utf-8"))
        cast["1"] = {"name": "Iolo", "instruct": INSTRUCT, "ref_text": REF_M_TEXT}
        with open(cast_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cast, f, indent=1, ensure_ascii=False)

    torch.manual_seed(77)
    tts = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    p_mout = tts.create_voice_clone_prompt(ref_audio=(m_full, 24000), ref_text=REF_M_TEXT, x_vector_only_mode=False)[0]
    p_raul = tts.create_voice_clone_prompt(ref_audio=(y_r3, 24000), ref_text=REF_R_TEXT, x_vector_only_mode=True)[0]

    emb_m = p_mout.ref_spk_embedding.float()
    emb_r = p_raul.ref_spk_embedding.float()
    blend = 0.45 * F.normalize(emb_m, dim=-1) + 0.55 * F.normalize(emb_r, dim=-1)
    blend = F.normalize(blend, dim=-1) * emb_m.norm(dim=-1, keepdim=True)
    prompt = VoiceClonePromptItem(
        ref_code=p_mout.ref_code,
        ref_spk_embedding=blend.to(p_mout.ref_spk_embedding.dtype),
        x_vector_only_mode=False,
        icl_mode=True,
        ref_text=REF_M_TEXT,
    )

    takes_by_clip = {clip_id: [] for clip_id, _, _, _ in FALAS_10}
    for take_idx, temp in enumerate([0.84, 0.88, 0.92]):
        # Roda em 2 mini-lotes (6 + 5) para caber folgado na VRAM e rodar rapido
        for start in (0, 6):
            sub = FALAS_10[start:start + 6]
            texts = [t_tts for _, _, t_tts, _ in sub]
            longest = max(len(t.split()) for t in texts)
            cap = int(13 * (3.2 + 0.65 * longest))
            wavs, sr = tts.generate_voice_clone(
                text=texts,
                language=["Portuguese"] * len(texts),
                voice_clone_prompt=[prompt] * len(texts),
                max_new_tokens=cap,
                temperature=temp,
            )
            for (clip_id, _, _, _), w in zip(sub, wavs):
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

    built = {"_kinds": ["speech"]}
    for clip_id, orig_text, tts_text, is_whisper in FALAS_10:
        best = None
        for take_idx, w, sr in takes_by_clip[clip_id]:
            w_trim = gentle_trim(w, sr)
            dur = len(w_trim) / sr
            out_take = os.path.join(TAKES_BR_DIR, f"{clip_id}_take{take_idx+1}.wav")
            sf.write(out_take, w_trim, sr)
            hyp = asr(
                {"raw": resample_16k(w_trim, sr), "sampling_rate": 16000},
                generate_kwargs={"language": "pt", "task": "transcribe"},
            )["text"].strip()
            e = wer(orig_text, hyp)
            print(f"[{clip_id} take {take_idx+1}] WER={e:.3f} dur={dur:.2f}s heard={hyp}")
            ideal_dur = len(tts_text.split()) / 2.3 + 0.7
            score = (round(e, 3), abs(dur - ideal_dur))
            if best is None or score < best[0]:
                best = (score, take_idx + 1, w_trim, sr, e, dur)

        _, chosen_idx, w_best, sr, e_best, dur_best = best
        part_id = hashlib.sha1(f"1|{key}|{orig_text}".encode("utf-8")).hexdigest()[:16]
        sf.write(os.path.join(WORK, "parts", f"{part_id}.wav"), w_best, sr)
        target_rms = 0.046 if is_whisper else 0.076
        sf.write(os.path.join(PACK_DIR, f"{clip_id}.ogg"), level(w_best, target_rms=target_rms), sr, format="OGG", subtype="VORBIS")
        built[clip_id] = [f"{part_id}.wav"]
        print(f"-> ESCOLHIDA {clip_id}.ogg = take {chosen_idx} (WER={e_best:.3f}, {dur_best:.2f}s)")

    with open(os.path.join(PACK_DIR, "built.json"), "w", encoding="utf-8") as f:
        json.dump(built, f, indent=1)
    print("CONCLUIDO: 10 falas 100% PT-BR gravadas em", PACK_DIR)

if __name__ == "__main__":
    main()
