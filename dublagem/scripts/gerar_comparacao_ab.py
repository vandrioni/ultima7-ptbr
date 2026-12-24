r"""Gera comparacao direta (mesmas falas) entre Gemini 3.8 TTS e Qwen3-TTS local clonando o Gemini:
- Salva pares lado a lado em C:\Games\Ultima\voz_pt\comparar_gemini_vs_local\
- Coloca na abertura do jogo (pacote_blackgate): falas 1-3 = Gemini TTS, falas 4-6 = Clone local.
"""
import os, shutil
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

VOZ_PT = r"C:\Games\Ultima\voz_pt"
GEM_DIR = os.path.join(VOZ_PT, "gemini", "iolo_10")
PACK_DIR = os.path.join(VOZ_PT, "pacote_blackgate")
CMP_DIR = os.path.join(VOZ_PT, "comparar_gemini_vs_local")
os.makedirs(CMP_DIR, exist_ok=True)

REF_WAV = os.path.join(GEM_DIR, "0401_019a_1_ff8b597a.wav")
REF_TEXT = (
    "Se eu não confiasse na infalibilidade dos meus próprios olhos, não acreditaria! "
    "Eu justamente pensava comigo: 'Ah, se o Avatar estivesse aqui!' E então..."
)

ALVOS = [
    ("0401_019a_2", "02_magia", "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!", False),
    ("0401_019a_3_9db1505f", "03_200anos", "Percebes, Avatar, que se passaram duzentos anos britanianos desde nosso último encontro? Ora, tu não envelhecêste nada!", False),
    ("0401_019e_0", "04_sussurro", "Graças, sem dúvida, à diferença na estrutura do tempo entre nossa terra natal e Britânia?", True),
    ("0401_019e_1", "05_envelheci", "Eu envelheci um pouco, como podes ver. Mas é claro, fiquei aqui em Britânia todo esse tempo.", False),
    ("0401_019e_2", "06_trinsic", "Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic!", False),
]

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

torch.manual_seed(42)
tts = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
    device_map="cuda:0",
    dtype=torch.bfloat16,
    attn_implementation="sdpa",
)
prompt = tts.create_voice_clone_prompt(ref_audio=REF_WAV, ref_text=REF_TEXT, x_vector_only_mode=False)[0]

texts = [t for _, _, t, _ in ALVOS]
wavs, sr = tts.generate_voice_clone(
    text=texts,
    language=["Portuguese"] * len(texts),
    voice_clone_prompt=[prompt] * len(texts),
    max_new_tokens=260,
    temperature=0.88,
)

for (cid, label, _, is_whisper), w in zip(ALVOS, wavs):
    w_loc = level(gentle_trim(w, sr), target_rms=0.048 if is_whisper else 0.078)
    w_gem, sr_g = sf.read(os.path.join(GEM_DIR, f"{cid}.wav"), dtype="float32")
    w_gem = level(w_gem, target_rms=0.048 if is_whisper else 0.078)

    # Salva os dois lados na pasta de comparacao
    sf.write(os.path.join(CMP_DIR, f"{label}_A_gemini.wav"), w_gem, sr_g, subtype="PCM_16")
    sf.write(os.path.join(CMP_DIR, f"{label}_B_local_qwen.wav"), w_loc, sr, subtype="PCM_16")

    # No jogo: falas 1-3 ficam em Gemini TTS; falas 4, 5 e 6 ficam no Clone local!
    if cid in ("0401_019e_0", "0401_019e_1", "0401_019e_2"):
        sf.write(os.path.join(PACK_DIR, f"{cid}.ogg"), w_loc, sr, format="OGG", subtype="VORBIS")
        print(f"No jogo (pacote_blackgate): {cid}.ogg -> CLONE LOCAL ({len(w_loc)/sr:.2f}s)")
    else:
        sf.write(os.path.join(PACK_DIR, f"{cid}.ogg"), w_gem, sr_g, format="OGG", subtype="VORBIS")
        print(f"No jogo (pacote_blackgate): {cid}.ogg -> GEMINI TTS ({len(w_gem)/sr_g:.2f}s)")

print("CONCLUIDO! Pares salvos em:", CMP_DIR)
