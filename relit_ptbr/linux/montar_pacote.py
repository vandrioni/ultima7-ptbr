#!/usr/bin/env python3
"""Monta o RelitPtBr-Linux-x86_64.tar.gz e preenche o instalador para Linux.

Uso: montar_pacote.py <Instalar_Relit_PtBr.exe> <pasta bin+lib do Linux> <codigo do Relit> <dublagens.json> <saida>

Os dados (telas, mapas do F3, musica) e a traducao dos jogos sao os mesmos do instalador do Windows: saem do
pacote.zip que esta dentro dele. So o programa e as bibliotecas vem da compilacao para Linux.
dublagens.json tem o tamanho e o SHA-256 de cada arquivo da release (gh api .../releases/tags/relit-2.1).
"""
import hashlib, io, json, mmap, os, shutil, struct, sys, tarfile, zipfile

exe, linux, codigo, dublagens, saida = sys.argv[1:6]
aqui = os.path.dirname(os.path.abspath(__file__))
NOME = 'RelitPtBr-Linux-x86_64.tar.gz'
raiz = os.path.join(saida, 'relit-ptbr')
if os.path.exists(raiz):
    raise SystemExit('a pasta ja existe: ' + raiz)
os.makedirs(raiz)

# 1. pacote.zip de dentro do instalador do Windows (recurso do .NET: tamanho em 4 bytes e o .zip)
with open(exe, 'rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
    o = m.find(b'PK\x03\x04')
    n = struct.unpack('<I', m[o - 4:o])[0]
    z = zipfile.ZipFile(io.BytesIO(m[o:o + n]))
SOLTOS = {'AUTHORS.txt', 'COPYING.txt'}
contados = {}
for i in z.infolist():
    nome = i.filename
    if i.is_dir():
        continue
    if nome.startswith('relit/'):
        nome = nome[len('relit/'):]
        if not (nome.startswith('data/') or nome.startswith('codigo_das_alteracoes/') or nome in SOLTOS):
            continue
    elif not nome.startswith(('patch_bg/', 'patch_si/')):
        continue
    alvo = os.path.join(raiz, nome)
    if not os.path.abspath(alvo).startswith(os.path.abspath(raiz) + os.sep):
        raise SystemExit('caminho estranho no pacote: ' + nome)
    os.makedirs(os.path.dirname(alvo), exist_ok=True)
    with z.open(i) as e, open(alvo, 'wb') as s:
        if nome.endswith(('.txt', '.cube')):    # no Linux o "\r" do Windows viraria parte do texto
            s.write(e.read().replace(b'\r\n', b'\n'))
        else:
            shutil.copyfileobj(e, s)
    contados[nome.split('/')[0]] = contados.get(nome.split('/')[0], 0) + 1
print('do pacote do Windows:', contados)

# 2. programa e bibliotecas do Linux
for d in ('bin', 'lib'):
    shutil.copytree(os.path.join(linux, d), os.path.join(raiz, d), symlinks=True)
os.symlink('../data', os.path.join(raiz, 'bin', 'data'))    # o Exult procura "data" ao lado do programa

# 3. icone: o quadro de 256 px do .ico e um PNG
b = open(os.path.join(codigo, 'win32', 'exult.ico'), 'rb').read()
for k in range(struct.unpack('<H', b[4:6])[0]):
    d = 6 + 16 * k
    if b[d] == 0:
        tam, pos = struct.unpack('<II', b[d + 8:d + 16])
        open(os.path.join(raiz, 'relit-ptbr.png'), 'wb').write(b[pos:pos + tam])
assert open(os.path.join(raiz, 'relit-ptbr.png'), 'rb').read(4) == b'\x89PNG'
shutil.copy(os.path.join(aqui, 'LEIA-ME.txt'), raiz)

# 4. .tar.gz (imagens, sons e musica ja sao comprimidos: nivel 6 basta)
def dono(t):
    t.uid = t.gid = 0
    t.uname = t.gname = ''
    t.mode = 0o755 if t.isdir() or t.name.endswith('/bin/exult') else 0o644
    return t
pacote = os.path.join(saida, NOME)
with tarfile.open(pacote, 'w:gz', compresslevel=6) as t:
    t.add(raiz, 'relit-ptbr', filter=dono)

# 5. instalador com tamanho e SHA-256 de cada arquivo
def sha(arq):
    h = hashlib.sha256()
    with open(arq, 'rb') as f:
        for p in iter(lambda: f.read(1 << 20), b''):
            h.update(p)
    return h.hexdigest()
dub = json.load(open(dublagens))
s = open(os.path.join(aqui, 'instalar_relit_ptbr.sh'), encoding='utf-8').read()
troca = {'@TAM_PACOTE@': str(os.path.getsize(pacote)), '@SHA_PACOTE@': sha(pacote)}
for jogo in ('BG', 'SI'):
    d = dub['Dublagem_%s.zip' % jogo]
    troca['@TAM_%s@' % jogo], troca['@SHA_%s@' % jogo] = str(d['size']), d['digest'].replace('sha256:', '')
for a, v in troca.items():
    assert a in s and v, a
    s = s.replace(a, v)
assert '@TAM_' not in s and '@SHA_' not in s
inst = os.path.join(saida, 'instalar_relit_ptbr.sh')
open(inst, 'w', encoding='utf-8', newline='\n').write(s)
os.chmod(inst, 0o755)
print(NOME, os.path.getsize(pacote), troca['@SHA_PACOTE@'])
