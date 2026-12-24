# Verificacao 3: cruza mapa_pacote.json (personagem, texto, voz) com audio.jsonl e embeddings.npy.
import json, os, re, unicodedata, collections, statistics
import numpy as np
V = r'C:\Games\Ultima\voz_pt'
D = os.path.join(V, 'verificacao')
mapa = {r['file']: r for r in json.load(open(os.path.join(D, 'mapa_pacote.json'), encoding='utf-8'))}
aud = {}
for l in open(os.path.join(D, 'audio.jsonl'), encoding='utf-8'):
    r = json.loads(l); aud[r['file']] = r
emb = np.load(os.path.join(D, 'embeddings.npy'), allow_pickle=True).item()
cast = json.load(open(os.path.join(V, 'work', 'cast.json'), encoding='utf-8'))
gmap = json.load(open(os.path.join(V, 'gemini', 'cast_gemini_map.json'), encoding='utf-8'))
NUM = {'0': 'zero', '1': 'um', '2': 'dois', '3': 'tres', '4': 'quatro', '5': 'cinco', '6': 'seis', '7': 'sete', '8': 'oito', '9': 'nove', '10': 'dez'}
def norm(s):
    s = unicodedata.normalize('NFD', s.lower()); s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = s.replace('britannia', 'britania')
    s = re.sub(r"[^a-z0-9 ]+", ' ', s)
    return [NUM.get(w, w) for w in s.split()]
def wer(a, b):
    if not a: return 0.0 if not b else 1.0
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        p, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (a[i - 1] != b[j - 1]))
    return d[len(b)] / len(a)
prob = collections.defaultdict(list)
# Voz: centroide por personagem e por voz do Gemini.
def unit(v): return v / (np.linalg.norm(v) + 1e-9)
por_pers, por_gem = collections.defaultdict(list), collections.defaultdict(list)
for f, m in mapa.items():
    if f in emb and m.get('voices') and len(m['voices']) == 1:
        por_pers[m['voices'][0]].append(f)
        for g in m.get('gemini_usado', []): por_gem[g].append(f)
cent_p = {p: unit(np.mean([unit(emb[f]) for f in fs], axis=0)) for p, fs in por_pers.items()}
cent_g = {g: unit(np.mean([unit(emb[f]) for f in fs], axis=0)) for g, fs in por_gem.items()}
sims = {}
for p, fs in por_pers.items():
    for f in fs: sims[f] = float(unit(emb[f]) @ cent_p[p])
vals = [sims[f] for p, fs in por_pers.items() if len(fs) >= 5 for f in fs]
q = np.percentile(vals, [1, 5, 50]) if vals else [0, 0, 0]
for f, m in mapa.items():
    a = aud.get(f)
    if not a:
        prob['sem_analise'].append((f, '')); continue
    esp = m.get('text', '')
    if a['lang'] != 'pt':
        prob['idioma_nao_pt'].append((f, f"{a['lang']}: {a['texto_ouvido'][:90]}"))
    if esp:
        we, he = norm(esp), norm(a['texto_ouvido'])
        w = wer(we, he); a['wer'] = w
        razao = len(he) / max(1, len(we))
        if razao > 1.5 and len(he) - len(we) >= 4:
            prob['fala_a_mais_repeticao'].append((f, f"esperado {len(we)} palavras, ouvido {len(he)}: {a['texto_ouvido'][:110]}"))
        elif razao < 0.6 and len(we) - len(he) >= 3 and a['dur'] < 29:
            prob['fala_cortada_ou_faltando'].append((f, f"esperado {len(we)}, ouvido {len(he)}: {a['texto_ouvido'][:110]}"))
        elif w > 0.4:
            prob['texto_diferente'].append((f, f"WER {w:.2f} | esperado: {esp[:80]} | ouvido: {a['texto_ouvido'][:80]}"))
        if re.search(r'portugu[eê]s do brasil|\[', a['texto_ouvido'], re.I):
            prob['instrucao_falada'].append((f, a['texto_ouvido'][:120]))
        cps = len(esp) / max(0.1, a['dur'] - a['sil_ini'] - a['sil_fim'])
        if cps > 24: prob['rapido_demais'].append((f, f'{cps:.0f} caracteres/s, {a["dur"]}s'))
        if cps < 6 and len(esp) > 15: prob['lento_ou_esticado'].append((f, f'{cps:.0f} caracteres/s, {a["dur"]}s'))
    if a['clip'] > 0.0005: prob['estourado_clipping'].append((f, f"{a['clip'] * 100:.2f}% amostras no limite"))
    if a['pico'] < 0.05 or a['voz_frac'] < 0.25: prob['quase_mudo'].append((f, f"pico {a['pico']}, voz {a['voz_frac']}"))
    if a['sil_meio'] > 2.0: prob['silencio_longo_no_meio'].append((f, f"{a['sil_meio']}s de {a['dur']}s"))
    if a['sil_ini'] > 1.0 or a['sil_fim'] > 1.5: prob['silencio_nas_pontas'].append((f, f"inicio {a['sil_ini']}s, fim {a['sil_fim']}s"))
    if f in sims and len(por_pers[m['voices'][0]]) >= 5:
        s = sims[f]
        gem = (m.get('gemini_usado') or [None])[0]
        melhor = max(cent_g, key=lambda g: float(unit(emb[f]) @ cent_g[g]))
        if s < q[0] or (gem and melhor != gem and float(unit(emb[f]) @ cent_g[melhor]) - float(unit(emb[f]) @ cent_g[gem]) > 0.08):
            prob['voz_diferente_do_personagem'].append((f, f"{cast.get(m['voices'][0], {}).get('name', m['voices'][0])} ({gem}): semelhanca {s:.2f}; parece mais {melhor}"))
srs = collections.Counter(a['sr'] for a in aud.values())
langs = collections.Counter(a['lang'] for a in aud.values())
wers = [a['wer'] for a in aud.values() if 'wer' in a]
res = dict(total=len(mapa), analisados=len(aud), taxas=dict(srs), idiomas=dict(langs), wer_mediana=statistics.median(wers) if wers else None,
           semelhanca_voz_percentis_1_5_50=[round(float(x), 3) for x in q], personagens=len(por_pers),
           contagem={k: len(v) for k, v in prob.items()}, problemas={k: v for k, v in prob.items()})
json.dump(res, open(os.path.join(D, 'relatorio.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: res[k] for k in ['total', 'analisados', 'taxas', 'idiomas', 'wer_mediana', 'semelhanca_voz_percentis_1_5_50', 'personagens', 'contagem']}, ensure_ascii=False, indent=1))
for k, v in prob.items():
    print('==', k, len(v))
    for f, d in v[:8]: print('  ', f, '|', d)
