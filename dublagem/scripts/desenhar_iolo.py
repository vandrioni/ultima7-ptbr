# Cria 3 vozes candidatas do Iolo falando como brasileiro nativo (VoiceDesign em portugues)
# e faz cada uma dizer uma fala do jogo clonando a propria voz (como o gerador faz).
import os, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
OUT = r'C:\Games\Ultima\voz_pt\iolo_pt'
INSTRUCT = ("A native Brazilian Portuguese speaker from Brazil, an elderly bard in his seventies, with a deep, resonant, "
            "slightly gravelly voice and clear diction: warm, wise and gently theatrical, with a twinkle of mischief, like a "
            "kindly old storyteller by the fire. Natural Brazilian accent, no foreign accent. Unhurried, rich and expressive.")
REF = "Ah, meu velho amigo! Compus uma balada em tua honra, embora eu tema que a segunda estrofe ainda precise de um pouco de trabalho."
TESTE = "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!"
d = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
wavs, sr = d.generate_voice_design(text=[REF] * 3, language=['Portuguese'] * 3, instruct=[INSTRUCT] * 3)
for i, w in enumerate(wavs):
    sf.write(os.path.join(OUT, 'candidata_%d_ref.wav' % (i + 1)), w, sr)
del d; torch.cuda.empty_cache()
b = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
for i in range(3):
    p = b.create_voice_clone_prompt(ref_audio=os.path.join(OUT, 'candidata_%d_ref.wav' % (i + 1)), ref_text=REF, x_vector_only_mode=False)[0]
    w, sr = b.generate_voice_clone(text=[TESTE], language=['Portuguese'], voice_clone_prompt=[p])
    sf.write(os.path.join(OUT, 'candidata_%d_fala.wav' % (i + 1)), w[0], sr)
print('ok')
