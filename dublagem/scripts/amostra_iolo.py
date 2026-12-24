# Amostra longa do Iolo do Relit (para clonar na ElevenLabs): a audicao original + falas novas em ingles,
# ditas pela mesma voz (clonada da audicao com o modelo Base do Voice Studio). Texto escrito aqui, nao do jogo.
import numpy as np, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
AUD = r'C:\Games\Ultima\voice_studio_src\data\auditions\1_b017818922.flac'
REF = "Ah, my old friend! I have composed a ballad in thine honour, though I fear the second verse still needs a little work."
TEXTOS = [
    "Gather round, good people, and I shall tell you of a journey long ago, when the roads were dark and the stars were our only lanterns.",
    "Mind your step on these old stones, my friend. My knees are not what they once were, but my aim with a crossbow is as true as ever!",
    "I have played this lute in every tavern from Britain to Minoc, and I dare say not one innkeeper ever asked me to stop. Well, perhaps one.",
    "Rest a while by the fire. There is bread, a little cheese, and a song or two left in this tired old voice of mine.",
    "Do not lose heart. We have faced worse than this together, and we shall laugh about it someday over a good mug of ale.",
    "Listen! Did you hear that? Perhaps it was only the wind. Still, keep your hand near your sword, just in case.",
    "Ah, the sea air! It reminds me of the summer I tried to become a sailor. I lasted three days, and the fish were very grateful.",
]
w0, sr = sf.read(AUD, dtype='float32')
b = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
p = b.create_voice_clone_prompt(ref_audio=AUD, ref_text=REF, x_vector_only_mode=False)[0]
wavs, sr2 = b.generate_voice_clone(text=TEXTOS, language=['English'] * len(TEXTOS), voice_clone_prompt=[p] * len(TEXTOS))
assert sr2 == sr, (sr, sr2)
pausa = np.zeros(int(0.6 * sr), dtype=np.float32)
partes = [w0]
for w in wavs:
    partes += [pausa, np.asarray(w, dtype=np.float32)]
tudo = np.concatenate(partes)
tudo = tudo * (0.89 / max(1e-6, np.abs(tudo).max()))
sf.write(r'C:\Games\Ultima\voz_pt\eleven\iolo_relit_amostra_longa.wav', tudo, sr, subtype='PCM_16')
print('segundos: %.1f' % (len(tudo) / sr))
