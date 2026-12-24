# Verificacao 1: cada arquivo do pacote -> personagem (voz do elenco) -> voz do Gemini usada na geracao.
import json, os, re, glob, collections
V = r'C:\Games\Ultima\voz_pt'
job = json.load(open(os.path.join(V, 'work', 'job.json'), encoding='utf-8'))
cast = json.load(open(os.path.join(V, 'gemini', 'cast_gemini_map.json'), encoding='utf-8'))
built = json.load(open(os.path.join(V, 'pacote_blackgate', 'built.json'), encoding='utf-8'))
parte = {}
for c in job['clips']:
    for p in c['parts']:
        parte[p['id']] = dict(file=c['file'], voice=p['voice'], kind=p['kind'], text=p['text'])
# Pedidos ao Gemini, em ordem (os de correcao por ultimo: valem os ultimos).
arqs = [os.path.join(V, 'gemini', 'trinsic_batch_input.jsonl')]
arqs += sorted(glob.glob(os.path.join(V, 'gemini', 'bg_batch_*.jsonl')), key=lambda s: int(re.findall(r'(\d+)\.jsonl$', s)[0]))
arqs += sorted(glob.glob(os.path.join(V, 'gemini', 'bg_fix_*.jsonl')))
pedido = {}
for a in arqs:
    if not os.path.exists(a):
        continue
    for linha in open(a, encoding='utf-8'):
        linha = linha.strip()
        if not linha:
            continue
        j = json.loads(linha)
        k = j.get('key')
        req = j.get('request', {})
        try:
            vn = req['generationConfig']['speechConfig']['voiceConfig']['prebuiltVoiceConfig']['voiceName']
        except Exception:
            vn = None
        txt = ''.join(p.get('text', '') for c in req.get('contents', []) for p in c.get('parts', []))
        pedido[k] = (vn, txt, os.path.basename(a))
oggs = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(V, 'pacote_blackgate')) if f.endswith('.ogg')}
saida, prob = [], collections.Counter()
for f, wavs in built.items():
    if f.startswith('_'):
        continue
    for w in wavs:
        pid = os.path.splitext(w)[0]
        p = parte.get(pid)
        if not p:
            prob['parte_desconhecida'] += 1
            saida.append(dict(file=f, pid=pid, problema='parte_desconhecida'))
            continue
        esperado = cast.get(p['voice'], [None])[0]
        chaves = [pid] if pid in pedido else sorted(k for k in pedido if k.startswith(pid + '__'))
        usados = {pedido[k][0] for k in chaves}
        reg = dict(file=f, pid=pid, voice=p['voice'], text=p['text'], gemini_esperado=esperado, gemini_usado=sorted(v for v in usados if v),
                   lote=sorted({pedido[k][2] for k in chaves}))
        if not chaves:
            reg['problema'] = 'sem_pedido_registrado'
        elif esperado and usados != {esperado}:
            reg['problema'] = 'voz_diferente_do_elenco'
        prob[reg.get('problema', 'ok')] += 1
        saida.append(reg)
semogg = [f for f in built if not f.startswith('_') and f not in oggs]
sobra = sorted(oggs - set(built))
json.dump(dict(registros=saida, sem_ogg=semogg, ogg_sem_registro=sobra), open(os.path.join(V, 'verificacao', 'metadados.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('arquivos no built:', sum(1 for f in built if not f.startswith('_')), '| ogg:', len(oggs))
print('situacao:', dict(prob))
print('built sem ogg:', len(semogg), '| ogg fora do built:', len(sobra), sobra[:5])
vozes = collections.Counter(r['voice'] for r in saida if 'voice' in r)
print('personagens com fala:', len(vozes), '| vozes Gemini usadas:', len({v for r in saida for v in r.get('gemini_usado', [])}))
semmapa = sorted({r['voice'] for r in saida if 'voice' in r and r['voice'] not in cast})
print('vozes do elenco sem mapa Gemini:', semmapa[:20])
for r in [r for r in saida if r.get('problema') == 'voz_diferente_do_elenco'][:10]:
    print('  DIF', r['file'], r['voice'], r['gemini_esperado'], r['gemini_usado'], r['lote'])
