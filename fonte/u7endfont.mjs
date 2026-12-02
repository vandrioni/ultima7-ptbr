// Letras acentuadas nas fontes do final do Black Gate (ENDGAME.DAT, FONT 4 = END2_FONT e FONT 5 = END3_FONT).
// Essas fontes tem 128 letras (ASCII); aqui ganham as 24 acentuadas do Latin-1 usadas no portugues, no mesmo
// estilo: letra de uma cor so, contorno escuro em volta e sombra de 1 pixel para a direita e para baixo.
// O acento vai acima do contorno da letra (o quadro cresce para cima); a cedilha, embaixo.
// Grava patch\endgame.dat: copia do ENDGAME.DAT com as duas fontes trocadas (o Exult le o patch no lugar).
// Serve tambem para outros arquivos IFF com fontes do mesmo desenho, como o INTRO.DAT do Serpent Isle (fonte 14,
// SIINTRO_FONT: legendas da introducao e do final):
// Uso: node u7endfont.mjs                                  (Black Gate: STATIC\ENDGAME.DAT, fontes 4 e 5)
//      node u7endfont.mjs <pasta do jogo> <ARQUIVO.DAT> <fontes separadas por virgula>
//      ex.: node u7endfont.mjs ..\..\Ultima_7_-_Serpent_Isle_Plus_Addon-IND INTRO.DAT 14
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const JOGO = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(AQUI, '..');
const ARQ = process.argv[3] || 'ENDGAME.DAT';
const FONTES = process.argv[4] ? process.argv[4].split(',').map(Number) : [4, 5];
const orig = fs.readFileSync(path.join(JOGO, 'STATIC', ARQ));
const TIPO = orig.toString('latin1', 8, 12);
if (orig.toString('latin1', 0, 4) !== 'FORM') throw new Error(ARQ + ' nao e um arquivo IFF');

// pedacos do IFF: id (4), tamanho (4, big-endian), dados (nome de 8 bytes + conteudo), alinhamento par
const pedacos = [];
for (let p = 12; p < orig.length;) {
  const sz = orig.readUInt32BE(p + 4);
  pedacos.push({ id: orig.toString('latin1', p, p + 4), dados: orig.subarray(p + 8, p + 8 + sz) });
  p += 8 + sz + (sz & 1);
}

const K = (x, y) => x + ',' + y, XY = k => k.split(',').map(Number);
function lerForma(s) {
  const n = (s.readUInt32LE(4) - 4) / 4, r = [];
  for (let i = 0; i < n; i++) {
    const f = s.subarray(s.readUInt32LE(4 + 4 * i));
    const g = { xr: f.readInt16LE(0), xl: f.readInt16LE(2), ya: f.readInt16LE(4), yb: f.readInt16LE(6), px: new Map() };
    for (let q = 8; ;) {
      const L = f.readUInt16LE(q); q += 2; if (!L) break;
      let x = f.readInt16LE(q); const y = f.readInt16LE(q + 2); q += 4; let k = L >> 1;
      if (L & 1) while (k > 0) { const b = f[q++], c = b >> 1; if (b & 1) { const v = f[q++]; for (let j = 0; j < c; j++) g.px.set(K(x++, y), v); } else for (let j = 0; j < c; j++) g.px.set(K(x++, y), f[q++]); k -= c; }
      else for (let j = 0; j < k; j++) g.px.set(K(x++, y), f[q++]);
    }
    r.push(g);
  }
  return r;
}
function gravarQuadro(g) {
  const pts = [...g.px.keys()].map(XY);
  // o quadro cobre todos os pixels (acentos podem passar dos limites antigos)
  for (const [x, y] of pts) { g.xl = Math.max(g.xl, -x); g.xr = Math.max(g.xr, x); g.ya = Math.max(g.ya, -y); g.yb = Math.max(g.yb, y); }
  const cab = Buffer.alloc(8); cab.writeInt16LE(g.xr, 0); cab.writeInt16LE(g.xl, 2); cab.writeInt16LE(g.ya, 4); cab.writeInt16LE(g.yb, 6);
  const partes = [cab];
  const linhas = new Map(); for (const [x, y] of pts) { if (!linhas.has(y)) linhas.set(y, []); linhas.get(y).push(x); }
  for (const y of [...linhas.keys()].sort((a, b) => a - b)) {
    const xs = linhas.get(y).sort((a, b) => a - b);
    for (let i = 0; i < xs.length;) {
      let j = i; while (j + 1 < xs.length && xs[j + 1] === xs[j] + 1) j++;
      const s = Buffer.alloc(6 + j - i + 1); s.writeUInt16LE((j - i + 1) << 1, 0); s.writeInt16LE(xs[i], 2); s.writeInt16LE(y, 4);
      for (let k = i; k <= j; k++) s[6 + k - i] = g.px.get(K(xs[k], y));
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

const TABELA = [
  [0xE1, 'a', 'agudo'], [0xE0, 'a', 'grave'], [0xE2, 'a', 'circ'], [0xE3, 'a', 'til'],
  [0xE9, 'e', 'agudo'], [0xEA, 'e', 'circ'], [0xED, 'i', 'agudo'],
  [0xF3, 'o', 'agudo'], [0xF4, 'o', 'circ'], [0xF5, 'o', 'til'], [0xFA, 'u', 'agudo'], [0xE7, 'c', 'cedilha'],
  [0xC1, 'A', 'agudo'], [0xC0, 'A', 'grave'], [0xC2, 'A', 'circ'], [0xC3, 'A', 'til'],
  [0xC9, 'E', 'agudo'], [0xCA, 'E', 'circ'], [0xCD, 'I', 'agudo'],
  [0xD3, 'O', 'agudo'], [0xD4, 'O', 'circ'], [0xD5, 'O', 'til'], [0xDA, 'U', 'agudo'], [0xC7, 'C', 'cedilha'],
];
const FORMAS = { agudo: ['..X', '.X.'], grave: ['X..', '.X.'], circ: ['.X.', 'X.X'], til: ['.X.X', 'X.X.'] };

// --manter-altura: nenhuma letra passa da altura original da fonte (o Exult calcula a altura da linha pelas
// letras; no Serpent Isle, legendas mais altas deixavam restos na tela). As maiusculas acentuadas perdem 2 linhas
// para o acento caber, e o que passar do limite (a borda de cima do acento, o pe da cedilha) e cortado.
const MANTER = process.argv.includes('--manter-altura');
function baixar(px, n) { // tira n linhas espalhadas da letra; o que esta acima de cada linha tirada desce
  const ys = [...px.keys()].map(k => XY(k)[1]), topo = Math.min(...ys), alt = Math.max(...ys) - topo + 1;
  const tirar = new Set(); for (let i = 1; i <= n; i++) tirar.add(topo + Math.floor(i * alt / (n + 1)));
  const r = new Map();
  for (const [k, v] of px) { const [x, y] = XY(k); if (tirar.has(y)) continue; r.set(K(x, y + [...tirar].filter(t => t > y).length), v); }
  return r;
}
function acentuar(fonte, baseCh, acento, contorno, cor) {
  const b = fonte[baseCh.charCodeAt(0)];
  const g = { xr: b.xr, xl: b.xl, ya: b.ya, yb: b.yb, px: new Map(b.px) };
  const topoMin = Math.min(...[...fonte[111].px.keys()].map(k => XY(k)[1]));
  if (MANTER && acento !== 'cedilha') {
    const topoLetra = Math.min(...[...g.px.keys()].map(k => XY(k)[1]));
    if (topoLetra < topoMin) g.px = baixar(g.px, topoMin - topoLetra);
  }
  if (baseCh === 'i') { // tira o pingo: tudo acima do topo do contorno do "o"
    const topoO = Math.min(...[...fonte[111].px.keys()].map(k => XY(k)[1]));
    for (const k of [...g.px.keys()]) if (XY(k)[1] < topoO + 1) g.px.delete(k);
    // fecha o topo da haste com o contorno
    const xs = [...g.px.keys()].map(XY).filter(([, y]) => y === topoO + 1).map(([x]) => x);
    for (const x of xs) g.px.set(K(x, topoO), contorno);
  }
  const corpo = [...g.px.entries()].filter(([, v]) => v === cor).map(([k]) => XY(k));
  const novos = [];
  if (acento === 'cedilha') {
    const xs = corpo.map(p => p[0]), cx = Math.round((Math.min(...xs) + Math.max(...xs)) / 2), yb = Math.max(...corpo.map(p => p[1]));
    novos.push([cx, yb + 1], [cx, yb + 2], [cx, yb + 3], [cx - 1, yb + 3]);
  } else {
    const xs = corpo.map(p => p[0]), c = Math.round((Math.min(...xs) + Math.max(...xs)) / 2);
    const topo = Math.min(...[...g.px.keys()].map(k => XY(k)[1])); // topo do contorno
    const f = FORMAS[acento], x0 = c - Math.floor((f[0].length - 1) / 2);
    f.forEach((linha, r) => [...linha].forEach((ch, x) => { if (ch === 'X') novos.push([x0 + x, topo - f.length + r]); }));
  }
  for (const [x, y] of novos) g.px.set(K(x, y), cor);
  // contorno: vizinhos (8 direcoes) mais a sombra para a direita e para baixo, sem cobrir a letra
  for (const [x, y] of novos) for (let dy = -1; dy <= 2; dy++) for (let dx = -1; dx <= 2; dx++) {
    if ((dx === 2 || dy === 2) && (dx < 0 || dy < 0)) continue;
    const k = K(x + dx, y + dy); if (!g.px.has(k)) g.px.set(k, contorno);
  }
  if (MANTER) {
    const A = Math.max(...fonte.map(f => f.ya)), B = Math.max(...fonte.map(f => f.yb));
    for (const k of [...g.px.keys()]) { const y = XY(k)[1]; if (y < -A || y > B) g.px.delete(k); }
    g.ya = Math.min(g.ya, A); g.yb = Math.min(g.yb, B);
  }
  return g;
}

let trocas = 0;
for (const indice of FONTES) {
  const pc = pedacos[indice];
  if (pc.id !== 'FONT') throw new Error('pedaco ' + indice + ' nao e fonte');
  const nome = pc.dados.subarray(0, 8), fonte = lerForma(pc.dados.subarray(8));
  if (fonte.length !== 128) throw new Error('fonte ' + indice + ' com ' + fonte.length + ' letras');
  const o = fonte[111], cont = new Map();
  for (const v of o.px.values()) cont.set(v, (cont.get(v) || 0) + 1);
  // contorno = cor da borda de cima do "o"; letra = cor mais comum que nao e o contorno
  const topoO = Math.min(...[...o.px.keys()].map(k => XY(k)[1]));
  const contorno = o.px.get([...o.px.keys()].find(k => XY(k)[1] === topoO));
  const cor = [...cont.entries()].filter(([v]) => v !== contorno).sort((a, b) => b[1] - a[1])[0][0];
  const vazio = fonte[32];
  const nova = [...fonte, ...Array.from({ length: 128 }, () => ({ ...vazio, px: new Map(vazio.px) }))];
  for (const [codigo, base, acento] of TABELA) nova[codigo] = acentuar(fonte, base, acento, contorno, cor);
  pc.dados = Buffer.concat([nome, gravarForma(nova)]); trocas++;
  console.log(`fonte ${indice}: letra ${cor.toString(16)}, contorno ${contorno.toString(16)}, ${TABELA.length} acentuadas`);
}

const corpo = [Buffer.from(TIPO, 'latin1')];
for (const pc of pedacos) {
  const c = Buffer.alloc(8); c.write(pc.id, 0, 'latin1'); c.writeUInt32BE(pc.dados.length, 4);
  corpo.push(c, pc.dados); if (pc.dados.length & 1) corpo.push(Buffer.alloc(1));
}
const resto = Buffer.concat(corpo), cab = Buffer.alloc(8); cab.write('FORM', 0, 'latin1'); cab.writeUInt32BE(resto.length, 4);
fs.mkdirSync(path.join(JOGO, 'patch'), { recursive: true });
const saida = path.join(JOGO, 'patch', ARQ.toLowerCase());
fs.writeFileSync(saida, Buffer.concat([cab, resto]));
console.log('patch/' + ARQ.toLowerCase() + ' gravado (' + trocas + ' fontes com acentos)');
