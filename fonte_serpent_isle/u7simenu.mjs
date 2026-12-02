// Tela inicial do Serpent Isle em portugues: redesenha os botoes de MAINSHP.FLX ("VIEW INTRODUCTION", "START NEW
// GAME" etc.) com as letras recortadas dos proprios botoes originais, no mesmo estilo, e grava patch\mainshp.flx.
// Os acentos (Ã Õ É Ç) sao desenhados com as cores da letra e da sombra. Cada botao tem 2 quadros: normal e
// selecionado (as cores do selecionado sao trocadas pela mesma tabela dos botoes originais).
// Uso: node u7simenu.mjs        (na pasta traducao do Serpent Isle)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const ORIG = path.join(JOGO, 'STATIC', 'MAINSHP.FLX');
const SAIDA = path.join(JOGO, 'patch', 'mainshp.flx');
const PATCH_ATUAL = fs.existsSync(SAIDA) ? SAIDA : ORIG; // mantem outras mudancas ja feitas no patch

function lerFlex(arq) {
  const b = fs.readFileSync(arq), n = b.readUInt32LE(0x54), e = [];
  for (let i = 0; i < n; i++) { const o = b.readUInt32LE(0x80 + 8 * i), s = b.readUInt32LE(0x84 + 8 * i); e.push(Buffer.from(b.subarray(o, o + s))); }
  return { cab: b.subarray(0, 0x80), e };
}
function gravarFlex(arq, { cab, e }) {
  const tab = Buffer.alloc(8 * e.length); let p = 0x80 + 8 * e.length;
  e.forEach((d, i) => { tab.writeUInt32LE(d.length ? p : 0, 8 * i); tab.writeUInt32LE(d.length, 8 * i + 4); p += d.length; });
  fs.mkdirSync(path.dirname(arq), { recursive: true });
  fs.writeFileSync(arq, Buffer.concat([cab, tab, ...e]));
}

const K = (x, y) => x + ',' + y, XY = k => k.split(',').map(Number);
function lerForma(s) {
  const n = (s.readUInt32LE(4) - 4) / 4, r = [];
  for (let i = 0; i < n; i++) {
    const f = s.subarray(s.readUInt32LE(4 + 4 * i)), px = new Map();
    for (let q = 8; ;) {
      const L = f.readUInt16LE(q); q += 2; if (!L) break;
      let x = f.readInt16LE(q); const y = f.readInt16LE(q + 2); q += 4; let k = L >> 1;
      if (L & 1) while (k > 0) { const b = f[q++], c = b >> 1; if (b & 1) { const v = f[q++]; for (let j = 0; j < c; j++) px.set(K(x++, y), v); } else for (let j = 0; j < c; j++) px.set(K(x++, y), f[q++]); k -= c; }
      else for (let j = 0; j < k; j++) px.set(K(x++, y), f[q++]);
    }
    r.push(px);
  }
  return r;
}
function gravarQuadro(px) {
  const pts = [...px.keys()].map(XY);
  let xl = 0, xr = 0, ya = 0, yb = 0;
  for (const [x, y] of pts) { xl = Math.max(xl, -x); xr = Math.max(xr, x); ya = Math.max(ya, -y); yb = Math.max(yb, y); }
  const cab = Buffer.alloc(8); cab.writeInt16LE(xr, 0); cab.writeInt16LE(xl, 2); cab.writeInt16LE(ya, 4); cab.writeInt16LE(yb, 6);
  const partes = [cab], linhas = new Map();
  for (const [x, y] of pts) { if (!linhas.has(y)) linhas.set(y, []); linhas.get(y).push(x); }
  for (const y of [...linhas.keys()].sort((a, b) => a - b)) {
    const xs = linhas.get(y).sort((a, b) => a - b);
    for (let i = 0; i < xs.length;) {
      let j = i; while (j + 1 < xs.length && xs[j + 1] === xs[j] + 1) j++;
      const s = Buffer.alloc(6 + j - i + 1); s.writeUInt16LE((j - i + 1) << 1, 0); s.writeInt16LE(xs[i], 2); s.writeInt16LE(y, 4);
      for (let k = i; k <= j; k++) s[6 + k - i] = px.get(K(xs[k], y));
      partes.push(s); i = j + 1;
    }
  }
  partes.push(Buffer.alloc(2));
  return Buffer.concat(partes);
}
function gravarForma(quadros) {
  const dados = quadros.map(gravarQuadro), topo = Buffer.alloc(4 + 4 * dados.length);
  let p = topo.length; dados.forEach((d, i) => { topo.writeUInt32LE(p, 4 + 4 * i); p += d.length; }); topo.writeUInt32LE(p, 0);
  return Buffer.concat([topo, ...dados]);
}

const orig = lerFlex(ORIG), saida = lerFlex(PATCH_ATUAL);

// Alfabeto: cada letra dos botoes originais fica separada das vizinhas por colunas vazias.
const ORIGINAIS = [[4, 0, 'VIEWINTRODUCTION'], [5, 0, 'STARTNEWGAME'], [8, 0, 'JOURNEYONWARD'], [6, 0, 'VIEWCREDITS'],
  [17, 0, 'VIEWQUOTES'], [7, 0, 'RETURNTOMENU'], [18, 0, 'VIEWENDGAME'], [10, 0, 'SEX:'], [11, 1, 'FEMALE'],
  [12, 0, 'NAME:'], [25, 0, 'PORTRAIT:']];
const letras = {};
for (const [ent, q, txt] of ORIGINAIS) {
  const px = lerForma(orig.e[ent])[q];
  const cols = [...new Set([...px.keys()].map(k => XY(k)[0]))].sort((a, b) => a - b);
  let n = 0;
  for (let a = 0; a < cols.length;) {
    let b = a + 1; while (b < cols.length && cols[b] === cols[b - 1] + 1) b++;
    if (n >= txt.length) throw new Error('mais letras que o esperado no botao ' + ent);
    const esq = cols[a], dir = cols[b - 1], g = new Map();
    for (const [k, v] of px) { const [x, y] = XY(k); if (x >= esq && x <= dir) g.set(K(x - esq, y), v); }
    letras[txt[n++]] ??= { px: g, larg: dir - esq + 1 };
    a = b;
  }
  if (n !== txt.length) throw new Error(`botao ${ent}: ${n} letras, esperado ${txt.length}`);
}

// Cores: letra (degrade de cima para baixo), borda e sombra; e a troca para o botao selecionado.
const LETRA = 0xe9, SOMBRA = 0x84;
const SELECIONADO = new Map();
{
  const [q0, q1] = lerForma(orig.e[6]);
  for (const [k, v] of q0) SELECIONADO.set(v, q1.get(k));
}

function desenhar(texto, selecionado) {
  const alto = /[ÃÕÉÁÍÓÚÂÊÔ]/.test(texto) ? 2 : 0;
  const px = new Map();
  let x = 0;
  for (const ch of texto) {
    if (ch === ' ') { x += 5; continue; }
    const base = { 'Ã': 'A', 'Õ': 'O', 'É': 'E', 'Ç': 'C' }[ch] || ch;
    const L = letras[base]; if (!L) throw new Error('letra sem desenho: ' + ch);
    for (const [k, v] of L.px) { const [lx, ly] = XY(k); px.set(K(x + lx, alto + ly), v); }
    const c = x + Math.floor((L.larg - 1) / 2);
    if (ch === 'Ã' || ch === 'Õ') {
      px.set(K(c - 1, 0), LETRA); px.set(K(c, 0), LETRA); px.set(K(c + 2, 0), LETRA);
      px.set(K(c - 2, 1), LETRA); px.set(K(c + 1, 1), LETRA);
    } else if (ch === 'É') {
      px.set(K(c + 1, 0), LETRA); px.set(K(c, 1), LETRA);
    } else if (ch === 'Ç') {
      px.set(K(c, alto + 8), LETRA); px.set(K(c + 1, alto + 8), LETRA);
      px.set(K(c - 1, alto + 9), SOMBRA); px.set(K(c, alto + 9), LETRA);
    }
    x += L.larg + 1;
  }
  if (selecionado) for (const [k, v] of px) { const s = SELECIONADO.get(v); if (s === undefined) throw new Error('cor sem selecionado: ' + v); px.set(k, s); }
  return px;
}

const BOTOES = [[4, 'VER INTRODUÇÃO'], [5, 'NOVO JOGO'], [8, 'CONTINUAR'], [6, 'VER CRÉDITOS'], [7, 'VOLTAR AO MENU'],
  [17, 'VER CITAÇÕES'], [18, 'VER O FINAL'], [10, 'SEXO:'], [12, 'NOME:'], [25, 'RETRATO:'],
  [22, 'MASCULINO'], [23, 'FEMININO']];
for (const [ent, txt] of BOTOES) {
  // o 2o quadro original e o selecionado quando tem as cores de selecao; senao, repete o normal
  const q1 = lerForma(orig.e[ent])[1];
  const temSelecao = q1 && [...q1.values()].some(v => [...SELECIONADO.values()].includes(v) && !SELECIONADO.has(v));
  saida.e[ent] = gravarForma([desenhar(txt, false), desenhar(txt, temSelecao)]);
}
// entrada 11: dois quadros normais, MASCULINO e FEMININO
saida.e[11] = gravarForma([desenhar('MASCULINO', false), desenhar('FEMININO', false)]);

gravarFlex(SAIDA, saida);
console.log(`patch/mainshp.flx: ${BOTOES.length + 1} botoes em portugues (letras de ${Object.keys(letras).length} tipos)`);
