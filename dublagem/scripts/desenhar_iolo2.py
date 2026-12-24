# Rodada 2: Iolo mais velho e com sotaque brasileiro mais marcado. 3 descricoes diferentes, 1 voz cada.
import os, soundfile as sf, torch
from qwen_tts import Qwen3TTSModel
OUT = r'C:\Games\Ultima\voz_pt\iolo_pt'
# Referencia em portugues bem brasileiro (voce, gerundio), para puxar o sotaque.
REF = "Olha só, meu velho amigo! Eu estava compondo uma balada em sua homenagem, mas a segunda estrofe ainda está precisando de um pouco de trabalho."
TESTE = "Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!"
INSTR = [
    "A very old Brazilian man, about eighty years old, born and raised in Rio de Janeiro, speaking Brazilian Portuguese with a strong carioca accent. "
    "His voice is aged, deep, a bit hoarse and breathy, slightly shaky with age, warm and kind, like a grandfather telling stories. Slow, unhurried pace.",
    "Voz de um senhor brasileiro de oitenta anos, de São Paulo, falando português do Brasil com sotaque paulistano bem natural. "
    "Voz envelhecida, grave, um pouco rouca e cansada, levemente trêmula, calorosa e bem-humorada, como um avô contador de histórias. Fala devagar.",
    "An elderly Brazilian bard in his late seventies with a typical accent from Minas Gerais, speaking Brazilian Portuguese. "
    "Old, weathered, gravelly and slightly raspy voice, with the tired warmth of age, gently theatrical and playful, like an old minstrel. Slow and expressive.",
]
d = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
wavs, sr = d.generate_voice_design(text=[REF] * 3, language=['Portuguese'] * 3, instruct=INSTR)
for i, w in enumerate(wavs):
    sf.write(os.path.join(OUT, 'candidata_%d_ref.wav' % (i + 4)), w, sr)
del d; torch.cuda.empty_cache()
b = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16, attn_implementation='sdpa')
for i in range(3):
    p = b.create_voice_clone_prompt(ref_audio=os.path.join(OUT, 'candidata_%d_ref.wav' % (i + 4)), ref_text=REF, x_vector_only_mode=False)[0]
    w, sr = b.generate_voice_clone(text=[TESTE], language=['Portuguese'], voice_clone_prompt=[p])
    sf.write(os.path.join(OUT, 'candidata_%d_fala.wav' % (i + 4)), w[0], sr)
print('ok')
