# Verificacao 2: le todos os .ogg do pacote; mede o audio, transcreve com o Whisper (idioma + texto)
# e tira a "impressao de voz" (embedding do locutor do Qwen3-TTS). Grava uma linha JSON por arquivo.
import json, os, sys, time
import numpy as np, soundfile as sf, librosa, torch
V = r'C:\Games\Ultima\voz_pt'
PAC = os.path.join(V, 'pacote_blackgate')
OUT = os.path.join(V, 'verificacao', 'audio.jsonl')
EMB = os.path.join(V, 'verificacao', 'embeddings.npy')
feitos = set()
if os.path.exists(OUT):
    for l in open(OUT, encoding='utf-8'):
        try: feitos.add(json.loads(l)['file'])
        except Exception: pass
arqs = sorted(f[:-4] for f in os.listdir(PAC) if f.endswith('.ogg') and f[:-4] not in feitos)
print('a fazer:', len(arqs), flush=True)
from transformers import WhisperProcessor, WhisperForConditionalGeneration
from qwen_tts import Qwen3TTSModel
proc = WhisperProcessor.from_pretrained('openai/whisper-large-v3-turbo')
wm = WhisperForConditionalGeneration.from_pretrained('openai/whisper-large-v3-turbo', torch_dtype=torch.float16).to('cuda').eval()
tts = Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base', device_map='cuda', dtype=torch.bfloat16)
enc = tts.model
embs = dict(np.load(EMB, allow_pickle=True).item()) if os.path.exists(EMB) else {}

def medidas(x, sr):
    d = len(x) / sr
    a = np.abs(x)
    fr = int(sr * 0.02)
    n = max(1, len(x) // fr)
    rms = np.sqrt(np.mean(x[: n * fr].reshape(n, fr) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    voz = db > -45
    ini = int(np.argmax(voz)) if voz.any() else n
    fim = int(np.argmax(voz[::-1])) if voz.any() else n
    # maior silencio no meio (entre o primeiro e o ultimo trecho com voz)
    maior, cur = 0, 0
    for v in voz[ini: n - fim]:
        cur = 0 if v else cur + 1
        maior = max(maior, cur)
    return dict(dur=round(d, 3), sr=sr, pico=round(float(a.max()), 4), rms_db=round(float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)), 1),
                clip=round(float(np.mean(a > 0.995)), 5), sil_ini=round(ini * 0.02, 2), sil_fim=round(fim * 0.02, 2),
                sil_meio=round(maior * 0.02, 2), voz_frac=round(float(voz.mean()), 3))

t0 = time.time()
with open(OUT, 'a', encoding='utf-8') as fo:
    B = 16
    for i in range(0, len(arqs), B):
        lote = arqs[i: i + B]
        regs, aud16 = [], []
        for f in lote:
            x, sr = sf.read(os.path.join(PAC, f + '.ogg'), dtype='float32', always_2d=True)
            x = x.mean(axis=1)
            r = dict(file=f, **medidas(x, sr))
            x24 = librosa.resample(x, orig_sr=sr, target_sr=24000) if sr != 24000 else x
            with torch.inference_mode():
                e = enc.extract_speaker_embedding(x24.astype(np.float32), 24000)
            embs[f] = e.float().cpu().numpy().ravel()
            aud16.append(librosa.resample(x, orig_sr=sr, target_sr=16000) if sr != 16000 else x)
            regs.append(r)
        feats = proc(aud16, sampling_rate=16000, return_tensors='pt').input_features.to('cuda', torch.float16)
        with torch.inference_mode():
            lid = wm.detect_language(input_features=feats)
            seq = wm.generate(feats, task='transcribe', max_new_tokens=200)
        for r, s, l in zip(regs, seq, lid.view(-1).tolist()):
            r['lang'] = proc.tokenizer.convert_ids_to_tokens(int(l)).strip('<|>')
            r['texto_ouvido'] = proc.tokenizer.decode(s, skip_special_tokens=True).strip()
            fo.write(json.dumps(r, ensure_ascii=False) + '\n')
        fo.flush()
        if (i // B) % 25 == 0:
            np.save(EMB, embs, allow_pickle=True)
            print(f'{i + len(lote)}/{len(arqs)}  {time.time() - t0:.0f}s', flush=True)
np.save(EMB, embs, allow_pickle=True)
print('fim', time.time() - t0, flush=True)
