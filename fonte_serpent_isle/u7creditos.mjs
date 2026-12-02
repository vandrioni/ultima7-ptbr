// Creditos da traducao no Serpent Isle, como o u7creditos.mjs do Black Gate.
// 1. MAINSHP.FLX 14 (Ver Creditos), 16 (Ver Citacoes) e 21 (texto do final) com os textos de creditos\*.txt;
//    os creditos ja trazem o bloco "Traduzido por / VINONI" depois de AGRADECIMENTOS.
//    A fonte desses textos (MAINSHP 9) precisa dos acentos: u7intro fonte <mainshp> <saida> 9 (ferramenta do BG).
// 2. Tela "Lord British Presents" (INTRO.DAT, FLIC "lblogo", um quadro so): escreve "Traducao: Vinoni V1.0" e o
//    e-mail no canto de baixo, com a fonte gotica do Black Gate (patch\mainshp.flx 3 do BG) em dourado.
//    Parte sempre da imagem original do STATIC e grava so essa entrada no patch\intro.dat (que ja tem a fonte
//    acentuada do u7endfont).
// Uso: node u7creditos.mjs [previa.png]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const VERSAO = 'V1.0';
const DIREITA = 306; // linhas alinhadas a direita
const LINHAS = [
  { texto: 'Tradução: Vinoni ' + VERSAO, base: 177 },
  { texto: 'vinicius@andrioni.com.br', base: 191 },
];

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const BG = path.resolve(JOGO, '..', 'Ultima_7_-_Black_Gate_Plus_Addon-IND');

function lerFlex(p) {
  const b = fs.readFileSync(p), n = b.readUInt32LE(0x54), e = [];
  for (let i = 0; i < n; i++) { const o = b.readUInt32LE(0x80 + i * 8), s = b.readUInt32LE(0x84 + i * 8); e.push(Buffer.from(b.subarray(o, o + s))); }
  return { cab: Buffer.from(b.subarray(0, 0x80)), e };
}
function gravarFlex(p, { cab, e }) {
  const tab = Buffer.alloc(e.length * 8); let o = 0x80 + tab.length;
  e.forEach((x, i) => { tab.writeUInt32LE(x.length ? o : 0, i * 8); tab.writeUInt32LE(x.length, i * 8 + 4); o += x.length; });
  const c = Buffer.from(cab); c.writeUInt32LE(e.length, 0x54);
  fs.writeFileSync(p, Buffer.concat([c, tab, ...e]));
}
function lerQuadro(f) {
  const xr = f.readInt16LE(0), xl = f.readInt16LE(2), yu = f.readInt16LE(4), yd = f.readInt16LE(6);
  const w = xl + xr + 1, h = yu + yd + 1, px = new Int16Array(w * h).fill(-1);
  for (let p = 8; ;) {
    const L = f.readUInt16LE(p); p += 2; if (!L) break;
    let cx = f.readInt16LE(p) + xl; const cy = f.readInt16LE(p + 2) + yu; p += 4;
    let n = L >> 1;
    if (L & 1) while (n > 0) {
      const b = f[p++], c = b >> 1;
      if (b & 1) { const cor = f[p++]; for (let k = 0; k < c; k++) px[cy * w + cx++] = cor; }
      else for (let k = 0; k < c; k++) px[cy * w + cx++] = f[p++];
      n -= c;
    }
    else for (let k = 0; k < n; k++) px[cy * w + cx++] = f[p++];
  }
  return { xr, xl, yu, yd, w, h, px };
}
function quadros(sh) {
  const tot = sh.readUInt32LE(0), nf = (sh.readUInt32LE(4) - 4) / 4, r = [];
  for (let i = 0; i < nf; i++) { const o = sh.readUInt32LE(4 + i * 4), fim = i + 1 < nf ? sh.readUInt32LE(8 + i * 4) : tot; r.push(o === fim ? null : lerQuadro(sh.subarray(o, fim))); }
  return r;
}

// ---------- 1. Textos do menu ----------
const arqm = path.join(JOGO, 'patch', 'mainshp.flx'), m = lerFlex(arqm);
const fonte9 = quadros(m.e[9]);
if (!fonte9[0xE7]) throw new Error('MAINSHP 9 sem acentos: rode antes  u7intro fonte <mainshp> <saida> 9');
const largura = s => [...Buffer.from(s, 'latin1')].reduce((t, c) => t + (c === 32 ? (fonte9[110].w) : fonte9[c] ? fonte9[c].w : 0), 0);
let largos = 0;
for (const [i, nome] of [[14, 'creditos_pt.txt'], [16, 'citacoes_pt.txt'], [21, 'final_pt.txt']]) {
  const t = fs.readFileSync(path.join(AQUI, 'creditos', nome), 'utf8').replace(/^﻿/, '').replace(/\r?\n/g, '\r\n');
  for (const l of t.split('\r\n')) {
    const corpo = l.replace(/^\\[CLP]\d?/, '');
    for (const ch of corpo) if (ch.charCodeAt(0) > 255 || (ch.charCodeAt(0) > 32 && !fonte9[ch.charCodeAt(0)])) throw new Error(`${nome}: letra sem glifo "${ch}" em: ${l}`);
    const w = largura(corpo);
    if (w > 312) { largos++; console.log(`LARGO ${nome}: ${w}px  ${corpo}`); }
  }
  m.e[i] = Buffer.from(t, 'latin1');
  console.log(`MAINSHP ${i}: ${nome} (${m.e[i].length} bytes)`);
}
if (largos) process.exit(1);
gravarFlex(arqm, m);

// ---------- 2. Tela Lord British ----------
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
const orig = lerIff(path.join(JOGO, 'STATIC', 'INTRO.DAT')).ch[0].d; // nome (8 bytes) + FLIC
if (orig.subarray(0, 6).toString('latin1') !== 'lblogo') throw new Error('INTRO.DAT 0 nao e o lblogo');
const fli = orig.subarray(8);
if (fli.readUInt16LE(4) !== 0xAF11 || fli.readUInt16LE(8) !== 320 || fli.readUInt16LE(10) !== 200) throw new Error('lblogo diferente do esperado');
const q0 = 128, tamQ0 = fli.readUInt32LE(q0), nsub = fli.readUInt16LE(q0 + 6);
const subs = []; const pal = Buffer.alloc(768), px = Buffer.alloc(320 * 200);
for (let r = q0 + 16, k = 0; k < nsub; k++) {
  const ss = fli.readUInt32LE(r), st = fli.readUInt16LE(r + 4), c = fli.subarray(r + 6, r + ss);
  subs.push({ st, raw: fli.subarray(r, r + ss) });
  if (st === 11) { let o = 2, idx = 0; for (let pk = 0; pk < c.readUInt16LE(0); pk++) { idx += c[o++]; const cnt = c[o++] || 256; for (let j = 0; j < cnt; j++) { for (let x = 0; x < 3; x++) pal[idx * 3 + x] = c[o++]; idx++; } } }
  else if (st === 15) { let o = 0; for (let y = 0; y < 200; y++) { o++; let x = 0; while (x < 320) { const t = c.readInt8(o++); if (t < 0) { for (let j = 0; j < -t; j++) px[y * 320 + x++] = c[o++]; } else { const v = c[o++]; for (let j = 0; j < t; j++) px[y * 320 + x++] = v; } } } }
  else throw new Error('subbloco inesperado no lblogo: ' + st);
  r += ss;
}

// Fonte gotica do BG (com acentos) e o @ desenhado no mesmo estilo, como no u7creditos do BG.
function arroba() {
  const TRACO = ['..#####..', '.#.....#.', '#..###..#', '#.#..#..#', '#.#..#..#', '#..####.#', '.#.......', '..#####..'];
  const w = 12, h = 14, a = new Int16Array(w * h).fill(-1), ox = 1, oy = 2, ouro = new Set();
  TRACO.forEach((l, y) => [...l].forEach((c, x) => { if (c === '#') ouro.add((y + oy) * w + x + ox); }));
  for (const p of ouro) { const x = p % w, y = (p - x) / w; for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) for (const s of [0, 1]) { const nx = x + dx + s, ny = y + dy + s; if (nx >= 0 && nx < w && ny >= 0 && ny < h) a[ny * w + nx] = 0; } }
  for (const p of ouro) a[p] = 166;
  return { xr: w - 1, xl: 0, yu: 10, yd: h - 11, w, h, px: a };
}
const fonte3 = quadros(lerFlex(path.join(BG, 'patch', 'mainshp.flx')).e[3]);
if (!fonte3[64] || fonte3[64].w <= 1) fonte3[64] = arroba();
// Cores da fonte -> o dourado usado no BG (INTROPAL 3), levado para a cor mais proxima da paleta do lblogo.
const palBG = lerFlex(path.join(BG, 'STATIC', 'INTROPAL.DAT')).e[3];
const rgbBG = i => [0, 1, 2].map(k => palBG[(i * 3 + k) * 2]); // INTROPAL guarda 6 bits em 16 bits
const proxima = rgb => { let melhor = 0, d0 = 1e9; for (let i = 0; i < 256; i++) { const d = [0, 1, 2].reduce((s, k) => s + (pal[i * 3 + k] - rgb[k]) ** 2, 0); if (d < d0) { d0 = d; melhor = i; } } return melhor; };
const CORES = {}; for (const [de, para] of [[166, 209], [134, 148], [176, 189], [241, 234]]) CORES[de] = proxima(rgbBG(para));
CORES[0] = proxima([0, 0, 0]);
for (const L of LINHAS) {
  const glifos = [...Buffer.from(L.texto, 'latin1')].map(c => fonte3[c]);
  if (glifos.some(g => !g || g.w <= 1)) throw new Error('fonte 3 sem alguma letra de: ' + L.texto);
  const junta = 2, x0 = DIREITA - (glifos.reduce((s, g) => s + g.w - junta, 0) + junta);
  let x1 = x0;
  for (const g of glifos) {
    for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
      const c = g.px[y * g.w + x]; if (c < 0) continue;
      if (!(c in CORES)) throw new Error('cor inesperada na fonte 3: ' + c);
      const tx = x1 + x - g.xl, ty = L.base + y - g.yu;
      if (tx >= 0 && tx < 320 && ty >= 0 && ty < 200) px[ty * 320 + tx] = CORES[c];
    }
    x1 += g.w - junta;
  }
}
// BRUN de novo: repeticoes de 3+ bytes viram corrida, o resto vai literal.
const linhas = [];
for (let y = 0; y < 200; y++) {
  const l = px.subarray(y * 320, y * 320 + 320), out = [0]; let pacotes = 0, x = 0;
  while (x < 320) {
    let run = 1; while (x + run < 320 && run < 127 && l[x + run] === l[x]) run++;
    if (run >= 3) { out.push(run, l[x]); x += run; pacotes++; continue; }
    let lit = 0; while (x + lit < 320 && lit < 127) { let r2 = 1; while (x + lit + r2 < 320 && r2 < 3 && l[x + lit + r2] === l[x + lit]) r2++; if (r2 >= 3) break; lit++; }
    out.push(256 - lit, ...l.subarray(x, x + lit)); x += lit; pacotes++;
  }
  out[0] = Math.min(pacotes, 255); linhas.push(Buffer.from(out));
}
let brun = Buffer.concat(linhas); if (brun.length & 1) brun = Buffer.concat([brun, Buffer.alloc(1)]);
const hBrun = Buffer.alloc(6); hBrun.writeUInt32LE(6 + brun.length, 0); hBrun.writeUInt16LE(15, 4);
const novosSubs = subs.map(s => s.st === 15 ? Buffer.concat([hBrun, brun]) : s.raw);
const corpoQ = Buffer.concat(novosSubs), hQ = Buffer.from(fli.subarray(q0, q0 + 16)); hQ.writeUInt32LE(16 + corpoQ.length, 0);
const resto = fli.subarray(q0 + tamQ0);
const novoFli = Buffer.concat([Buffer.from(fli.subarray(0, 128)), hQ, corpoQ, resto]); novoFli.writeUInt32LE(novoFli.length, 0);
const arqi = path.join(JOGO, 'patch', 'intro.dat'), intro = lerIff(arqi);
if (intro.ch[0].d.subarray(0, 6).toString('latin1') !== 'lblogo') throw new Error('patch/intro.dat 0 nao e o lblogo');
intro.ch[0].d = Buffer.concat([orig.subarray(0, 8), novoFli]);
gravarIff(arqi, intro);
console.log(`INTRO.DAT 0 (lblogo): credito "${LINHAS.map(L => L.texto).join(' / ')}" gravado em patch/intro.dat`);

const previa = process.argv[2];
if (previa) {
  const lin = Buffer.alloc(961 * 200);
  for (let y = 0; y < 200; y++) for (let x = 0; x < 320; x++) for (let k = 0; k < 3; k++) lin[y * 961 + 1 + x * 3 + k] = Math.min(255, pal[px[y * 320 + x] * 3 + k] * 4);
  const T = [...Array(256)].map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = b => { let r = -1; for (const x of b) r = T[(r ^ x) & 255] ^ (r >>> 8); return (r ^ -1) >>> 0; };
  const bl = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(320, 0); ih.writeUInt32BE(200, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(previa, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), bl('IHDR', ih), bl('IDAT', zlib.deflateSync(lin)), bl('IEND', Buffer.alloc(0))]));
}
