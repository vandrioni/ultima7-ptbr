# Verificacao 1b: liga cada .ogg do pacote a um clipe do job.json (pelo nome) e as falas dele.
import json, os, re, glob, collections
V = r'C:\Games\Ultima\voz_pt'
job = json.load(open(os.path.join(V, 'work', 'job.json'), encoding='utf-8'))
cast = json.load(open(os.path.join(V, 'gemini', 'cast_gemini_map.json'), encoding='utf-8'))
clip = {c['file']: c for c in job['clips']}
arqs = [os.path.join(V, 'gemini', 'trinsic_batch_input.jsonl')]
arqs += sorted(glob.glob(os.path.join(V, 'gemini', 'bg_batch_*.jsonl')), key=lambda s: int(re.findall(r'(\d+)\.jsonl$', s)[0]))
arqs += sorted(glob.glob(os.path.join(V, 'gemini', 'bg_fix_*.jsonl')))
pedido = {}
for a in arqs:
    for linha in open(a, encoding='utf-8'):
        if linha.strip():
            j = json.loads(linha)
            gc = j['request']['generationConfig']['speechConfig']['voiceConfig']['prebuiltVoiceConfig']['voiceName']
            pedido[j['key']] = (gc, os.path.basename(a))
oggs = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(V, 'pacote_blackgate')) if f.endswith('.ogg'))
regs, cont = [], collections.Counter()
for f in oggs:
    c = clip.get(f)
    if not c:
        cont['sem_clipe'] += 1
        regs.append(dict(file=f, problema='sem_clipe'))
        continue
    fala = [p for p in c['parts'] if p['kind'] == 'speech']
    vozes = sorted({p['voice'] for p in fala})
    usados, lotes, faltam = set(), set(), 0
    for p in fala:
        ks = [p['id']] if p['id'] in pedido else [k for k in pedido if k.startswith(p['id'] + '__')]
        if not ks:
            faltam += 1
        for k in ks:
            usados.add(pedido[k][0]); lotes.add(pedido[k][1])
    esperados = {cast.get(v, [None])[0] for v in vozes}
    r = dict(file=f, voices=vozes, text=' '.join(p['text'] for p in fala), gemini_usado=sorted(usados), gemini_esperado=sorted(e for e in esperados if e), lotes=sorted(lotes))
    if len(vozes) != 1:
        r['problema'] = 'varias_vozes_no_clipe'
    elif faltam:
        r['problema'] = 'sem_pedido_registrado'
    elif usados != esperados:
        r['problema'] = 'voz_diferente_do_elenco'
    cont[r.get('problema', 'ok')] += 1
    regs.append(r)
json.dump(regs, open(os.path.join(V, 'verificacao', 'mapa_pacote.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('ogg:', len(oggs), dict(cont))
por = collections.Counter(r['voices'][0] for r in regs if r.get('voices'))
print('personagens:', len(por), '| vozes Gemini distintas usadas:', len({v for r in regs for v in r.get('gemini_usado', [])}))
for tipo in ['voz_diferente_do_elenco', 'sem_pedido_registrado', 'varias_vozes_no_clipe', 'sem_clipe']:
    xs = [r for r in regs if r.get('problema') == tipo]
    if xs:
        print('==', tipo, len(xs))
        for r in xs[:6]:
            print('  ', r['file'], r.get('voices'), r.get('gemini_esperado'), r.get('gemini_usado'), r.get('lotes'))
