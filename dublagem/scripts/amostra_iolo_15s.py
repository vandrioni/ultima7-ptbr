# Amostra de ~15 s: a audicao do Iolo do Relit + uma frase curta nova na mesma voz.
import numpy as np, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
AUD = r'C:\Games\Ultima\voice_studio_src\data\auditions\1_b017818922.flac'
REF = "Ah, my old friend! I have composed a ballad in thine honour, though I fear the second verse still needs a little work."
w0, sr = sf.read(AUD, dtype='float32')
b = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
p = b.create_voice_clone_prompt(ref_audio=AUD, ref_text=REF, x_vector_only_mode=False)[0]
melhor = None
for _ in range(4):
    w, _sr = b.generate_voice_clone(text=["Rest a while by the fire, my friend. There is still a song or two left in this tired old voice."],
                                    language=['English'], voice_clone_prompt=[p])
    w = np.asarray(w[0], dtype=np.float32)
    tot = len(w0) / sr + 0.5 + len(w) / sr
    if melhor is None or abs(tot - 15) < abs(melhor[0] - 15):
        melhor = (tot, w)
tudo = np.concatenate([w0, np.zeros(int(0.5 * sr), dtype=np.float32), melhor[1]])
tudo = tudo * (0.89 / np.abs(tudo).max())
sf.write(r'C:\Games\Ultima\voz_pt\eleven\iolo_relit_amostra_15s.wav', tudo, sr, subtype='PCM_16')
print('segundos: %.1f' % (len(tudo) / sr))
