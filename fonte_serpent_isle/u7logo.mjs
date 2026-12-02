// Logo "Ultima VII Part Two" da introducao do Serpent Isle (INTRO.DAT 8, FLIC "u72_logo", um quadro so):
// troca a faixa "P A R T   T W O" por "P A R T E   2".
// As letras sao brancas com bordas suavizadas sobre um degrade azul (uma cor por linha). Cada letra vira uma
// mascara de opacidade (0 a 1); P, A, R e T sao recortadas da propria faixa, o E e o 2 sao montados com pedacos
// delas. Na hora de pintar, a mistura fundo da linha + branco vai para a cor mais proxima entre as cores que ja
// existem na faixa. Parte sempre do STATIC\INTRO.DAT e grava so essa entrada no patch\intro.dat.
// Uso: node u7logo.mjs [previa.png]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const TEXTO = 'PARTE 2';
const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const ENTRADA = 8, NOME = 'u72_logo';

function lerIff(p) {
  const b = fs.readFileSync(p), ch = [];
  for (let q = 12; q < b.length;) { const s = b.readUInt32BE(q + 4); ch.push({ id: b.subarray(q, q + 4), d: Buffer.from(b.subarray(q + 8, q + 8 + s)) }); q += 8 + s + (s & 1); }
  return { tipo: b.subarray(8, 12), ch };
}
function gravarIff(p, { tipo, ch }) {
  const partes = [];
  for (const c of ch) { const h = Buffer.alloc(8); c.id.copy(h, 0); h.writeUInt32BE(c.d.length, 4); partes.push(h, c.d); if (c.d.length & 1) partes.push(Buffer.alloc(1)); }
  const corpo = Buffer.concat([tipo, ...partes]), h = Buffer.from('FORM\0\0\0\0', 'latin1'); h.writeUInt32BE(corpo.length, 4);
  fs.writeFileSync(p, Buffer.concat([h, corpo]));
}

// ---------- ler o quadro ----------
const orig = lerIff(path.join(JOGO, 'STATIC', 'INTRO.DAT')).ch[ENTRADA].d; // nome (8 bytes) + FLIC
if (orig.subarray(0, 8).toString('latin1').replace(/\0.*/, '') !== NOME) throw new Error(`INTRO.DAT ${ENTRADA} nao e o ${NOME}`);
const fli = orig.subarray(8);
if (fli.readUInt16LE(4) !== 0xAF11 || fli.readUInt16LE(8) !== 320 || fli.readUInt16LE(10) !== 200) throw new Error(NOME + ' diferente do esperado');
const q0 = 128, tamQ0 = fli.readUInt32LE(q0), nsub = fli.readUInt16LE(q0 + 6);
const subs = [], pal = Buffer.alloc(768), px = Buffer.alloc(320 * 200);
for (let r = q0 + 16, k = 0; k < nsub; k++) {
  const ss = fli.readUInt32LE(r), st = fli.readUInt16LE(r + 4), c = fli.subarray(r + 6, r + ss);
  subs.push({ st, raw: fli.subarray(r, r + ss) });
  if (st === 11) { let o = 2, idx = 0; for (let pk = 0; pk < c.readUInt16LE(0); pk++) { idx += c[o++]; const cnt = c[o++] || 256; for (let j = 0; j < cnt; j++) { for (let x = 0; x < 3; x++) pal[idx * 3 + x] = c[o++]; idx++; } } }
  else if (st === 15) { let o = 0; for (let y = 0; y < 200; y++) { o++; let x = 0; while (x < 320) { const t = c.readInt8(o++); if (t < 0) { for (let j = 0; j < -t; j++) px[y * 320 + x++] = c[o++]; } else { const v = c[o++]; for (let j = 0; j < t; j++) px[y * 320 + x++] = v; } } } }
  else throw new Error('subbloco inesperado: ' + st);
  r += ss;
}

// ---------- faixa ----------
const Y0 = 94, Y1 = 109, X0 = 24, X1 = 272;    // area das letras dentro da faixa (x 22-274, y 89-113)
const BRANCO = 255, rgb = v => [pal[v * 3], pal[v * 3 + 1], pal[v * 3 + 2]], lum = v => rgb(v).reduce((a, b) => a + b);
const fundo = [];
for (let y = Y0; y <= Y1; y++) {
  const c = new Map(); for (let x = X0; x <= X1; x++) { const v = px[y * 320 + x]; c.set(v, (c.get(v) || 0) + 1); }
  fundo[y] = [...c].sort((a, b) => b[1] - a[1])[0][0];
}
const usadas = new Set(); for (let y = Y0; y <= Y1; y++) for (let x = X0; x <= X1; x++) usadas.add(px[y * 320 + x]);
const alfa = (x, y) => { const v = px[y * 320 + x], f = fundo[y]; return v === f ? 0 : Math.max(0, Math.min(1, (lum(v) - lum(f)) / (lum(BRANCO) - lum(f)))); };
// recorta a mascara de uma letra: colunas x..x+w-1, linhas Y0..Y1
const recorte = (x, w) => { const m = []; for (let y = Y0; y <= Y1; y++) { const l = []; for (let i = 0; i < w; i++) l.push(alfa(x + i, y)); m.push(l); } return m; };
const vazia = w => Array.from({ length: Y1 - Y0 + 1 }, () => new Array(w).fill(0));
const L = y => y - Y0;

// colunas das letras originais (com a borda suavizada)
const P = recorte(41, 15), A = recorte(69, 17), R = recorte(100, 16), T = recorte(130, 14), O = recorte(241, 17);

// E: haste do P + barras tiradas do topo do T
const E = vazia(14);
for (let y = 96; y <= 107; y++) for (let i = 0; i < 5; i++) E[L(y)][i] = P[L(y)][i];
const barra = (yDest, ySrc, ate) => { for (let i = 1; i < ate; i++) E[L(yDest)][i] = Math.max(E[L(yDest)][i], T[L(ySrc)][i]); };
barra(96, 96, 14); barra(97, 97, 14); barra(98, 98, 14);           // em cima
barra(101, 96, 12); barra(102, 98, 12);                            // no meio (mais curta)
barra(104, 96, 14); barra(105, 97, 14); barra(106, 97, 14);        // embaixo (linha 103 fica vazia)
for (let i = 1; i < 14; i++) E[L(107)][i] = Math.max(E[L(107)][i], 0.5 * Math.min(1, T[L(97)][i]));

// 2: topo do O, haste direita do O descendo um pouco, diagonal e base como a do E
const DOIS = vazia(16);
for (let y = 96; y <= 98; y++) for (let i = 0; i < 16; i++) DOIS[L(y)][i] = O[L(y)][i];
for (let y = 99; y <= 100; y++) for (let i = 10; i < 16; i++) DOIS[L(y)][i] = O[L(y)][i];
const seg = (ax, ay, bx, by, esp) => { // traco reto com borda suave
  for (let y = 96; y <= 107; y++) for (let i = 0; i < 16; i++) {
    const cx = i + 0.5, cy = y + 0.5, dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, ((cx - ax) * dx + (cy - ay) * dy) / (dx * dx + dy * dy)));
    const d = Math.hypot(cx - (ax + t * dx), cy - (ay + t * dy)), a = Math.max(0, Math.min(1, esp / 2 + 0.5 - d));
    DOIS[L(y)][i] = Math.max(DOIS[L(y)][i], a);
  }
};
seg(13.4, 100.2, 2.2, 105.2, 3.2);
for (let y = 104; y <= 107; y++) for (let i = 0; i < 14; i++) DOIS[L(y)][i] = Math.max(DOIS[L(y)][i], i === 0 ? E[L(y)][1] * 0.6 : E[L(y)][i]);

const GLIFOS = { P, A, R, T, E, '2': DOIS };
const ESPACO_LETRA = 14, ESPACO_PALAVRA = 34;

// ---------- pintar ----------
for (let y = Y0; y <= Y1; y++) for (let x = X0; x <= X1; x++) px[y * 320 + x] = fundo[y];
const largura = [...TEXTO].reduce((s, c, i) => s + (c === ' ' ? ESPACO_PALAVRA - ESPACO_LETRA : GLIFOS[c][0].length + (i < TEXTO.length - 1 ? ESPACO_LETRA : 0)), 0);
const CENTRO = 149; // centro das letras originais (x 41 a 257)
let x = Math.round(CENTRO - largura / 2);
const cache = new Map();
const corPara = (y, a) => {
  const k = y + ':' + Math.round(a * 32); if (cache.has(k)) return cache.get(k);
  const f = rgb(fundo[y]), w = rgb(BRANCO), alvo = f.map((c, i) => c + (w[i] - c) * a);
  let melhor = fundo[y], d0 = 1e9;
  for (const v of usadas) { const d = rgb(v).reduce((s, c, i) => s + (c - alvo[i]) ** 2, 0); if (d < d0) { d0 = d; melhor = v; } }
  cache.set(k, melhor); return melhor;
};
for (const c of TEXTO) {
  if (c === ' ') { x += ESPACO_PALAVRA - ESPACO_LETRA; continue; }
  const g = GLIFOS[c]; if (!g) throw new Error('sem letra: ' + c);
  for (let y = Y0; y <= Y1; y++) for (let i = 0; i < g[0].length; i++) { const a = g[L(y)][i]; if (a > 0.04) px[y * 320 + x + i] = corPara(y, a); }
  x += g[0].length + ESPACO_LETRA;
}

// ---------- regravar ----------
const linhas = [];
for (let y = 0; y < 200; y++) {
  const l = px.subarray(y * 320, y * 320 + 320), out = [0]; let pacotes = 0, xx = 0;
  while (xx < 320) {
    let run = 1; while (xx + run < 320 && run < 127 && l[xx + run] === l[xx]) run++;
    if (run >= 3) { out.push(run, l[xx]); xx += run; pacotes++; continue; }
    let lit = 0; while (xx + lit < 320 && lit < 127) { let r2 = 1; while (xx + lit + r2 < 320 && r2 < 3 && l[xx + lit + r2] === l[xx + lit]) r2++; if (r2 >= 3) break; lit++; }
    out.push(256 - lit, ...l.subarray(xx, xx + lit)); xx += lit; pacotes++;
  }
  out[0] = Math.min(pacotes, 255); linhas.push(Buffer.from(out));
}
let brun = Buffer.concat(linhas); if (brun.length & 1) brun = Buffer.concat([brun, Buffer.alloc(1)]);
const hBrun = Buffer.alloc(6); hBrun.writeUInt32LE(6 + brun.length, 0); hBrun.writeUInt16LE(15, 4);
const corpoQ = Buffer.concat(subs.map(s => s.st === 15 ? Buffer.concat([hBrun, brun]) : s.raw)), hQ = Buffer.from(fli.subarray(q0, q0 + 16)); hQ.writeUInt32LE(16 + corpoQ.length, 0);
const novoFli = Buffer.concat([Buffer.from(fli.subarray(0, 128)), hQ, corpoQ, fli.subarray(q0 + tamQ0)]); novoFli.writeUInt32LE(novoFli.length, 0);
const arqi = path.join(JOGO, 'patch', 'intro.dat'), intro = lerIff(arqi);
if (intro.ch[ENTRADA].d.subarray(0, 8).toString('latin1').replace(/\0.*/, '') !== NOME) throw new Error(`patch/intro.dat ${ENTRADA} nao e o ${NOME}`);
intro.ch[ENTRADA].d = Buffer.concat([orig.subarray(0, 8), novoFli]);
gravarIff(arqi, intro);
console.log(`INTRO.DAT ${ENTRADA} (${NOME}): faixa "${TEXTO}" gravada em patch/intro.dat`);

const previa = process.argv[2];
if (previa) {
  const lin = Buffer.alloc(961 * 200);
  for (let y = 0; y < 200; y++) for (let x2 = 0; x2 < 320; x2++) for (let k = 0; k < 3; k++) lin[y * 961 + 1 + x2 * 3 + k] = Math.min(255, pal[px[y * 320 + x2] * 3 + k] * 4);
  const TB = [...Array(256)].map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = b => { let r = -1; for (const v of b) r = TB[(r ^ v) & 255] ^ (r >>> 8); return (r ^ -1) >>> 0; };
  const bl = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(320, 0); ih.writeUInt32BE(200, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(previa, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), bl('IHDR', ih), bl('IDAT', zlib.deflateSync(lin)), bl('IEND', Buffer.alloc(0))]));
}
