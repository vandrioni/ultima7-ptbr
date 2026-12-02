// Gera patch\pointers.shp do Serpent Isle com os avisos do cursor em portugues (copia do u7ponteiros do BG).
// No SI o quadro 49 e "CAN'T GET THERE" (no BG era BLOCKED): dele so sai o C, e o aviso vira SEM / CAMINHO.
// As letras sao tiradas dos proprios quadros do jogo; as que faltam sao desenhadas no mesmo estilo:
// 5x5, "#" e a cor principal, "o" a cor de canto, e a sombra preta cai em (x-1, y+1).
// Antes de gravar, o script remonta os avisos em ingles e confere com os originais.
// Para voltar ao ingles, apague patch\pointers.shp. Uso: node u7ponteiros.mjs [saida_previa.png]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const orig = fs.readFileSync(path.join(JOGO, 'STATIC', 'POINTERS.SHP'));
const NQ = (orig.readUInt32LE(4) - 4) / 4;

function ler(k) {
  const fo = orig.readUInt32LE(4 + k * 4), xr = orig.readInt16LE(fo), xl = orig.readInt16LE(fo + 2), yu = orig.readInt16LE(fo + 4), yd = orig.readInt16LE(fo + 6);
  const w = xl + xr + 1, h = yu + yd + 1, im = new Int16Array(w * h).fill(-1);
  let p = fo + 8;
  for (;;) {
    const sl = orig.readUInt16LE(p); p += 2;
    if (!sl) break;
    const dx = orig.readInt16LE(p), dy = orig.readInt16LE(p + 2); p += 4;
    let x = xl + dx; const y = yu + dy, len = sl >> 1;
    if (!(sl & 1)) for (let i = 0; i < len; i++) im[y * w + x++] = orig[p++];
    else for (let r = len; r > 0;) { const b = orig[p++], c = b >> 1; if (b & 1) { const v = orig[p++]; for (let i = 0; i < c; i++) im[y * w + x++] = v; } else for (let i = 0; i < c; i++) im[y * w + x++] = orig[p++]; r -= c; }
  }
  return { w, h, xl, yu, im, fim: p };
}

// Letras do jogo: [quadro, coluna, linha, largura]. Largura util, sem a sombra.
const FONTE = {
  T: [3, 6, 0, 5], O: [3, 12, 0, 5], H: [3, 1, 7, 5], E: [3, 7, 7, 5], A: [3, 13, 7, 5], V: [3, 19, 7, 5], Y: [3, 25, 7, 5],
  U: [4, 7, 0, 5], F: [4, 26, 0, 5], R: [4, 1, 7, 5], N: [4, 13, 7, 5], G: [4, 19, 7, 5],
  M: [5, 10, 7, 5], W: [6, 1, 1, 5], I: [6, 11, 8, 3],
  C: [49, 4, 0, 4],
};
const COR_PRINCIPAL = { 3: 50, 4: 50, 5: 22, 6: 22, 49: 22 };
const GLIFOS = {};
for (const [c, [q, x0, y0, l]] of Object.entries(FONTE)) {
  const f = ler(q), linhas = [];
  for (let y = 0; y < 5; y++) { let s = ''; for (let x = 0; x < l; x++) { const v = f.im[(y0 + y) * f.w + x0 + x]; s += v <= 0 ? ' ' : v === COR_PRINCIPAL[q] ? '#' : 'o'; } linhas.push(s); }
  GLIFOS[c] = linhas;
}
// Letras novas. Linhas com indice negativo ficam acima da letra, e a ultima pode descer abaixo dela.
GLIFOS.D = ['#### ', '#  o#', '#   #', '#   #', '#### ']; // B, D e L iguais aos do BLOCKED do Black Gate
GLIFOS.B = ['#### ', '#  o#', '#### ', '#  o#', '#### '];
GLIFOS.L = ['#   ', '#   ', '#   ', '#   ', '####'];
GLIFOS.P = ['#### ', '#  o#', '#   #', '#### ', '#    '];
GLIFOS.S = [' ####', '#    ', 'o### ', '    #', '#### '];
GLIFOS.Q = [' ### ', '#  o#', '#   #', '#  ##', 'o####'];
const CEDILHA = { 5: '  # ' }, TIL = { [-2]: ' ## #' };

function montarTexto(linhasTexto, principal, canto, ajuste = [], espaco = 1, recuoLinha = 7) {
  const px = new Map();
  const larguraDe = t => [...t].reduce((n, c, i) => n + (c === ' ' ? espaco : base(c)[0].length + (i < t.length - 1 ? 1 : 0)), 0);
  const maxL = Math.max(...linhasTexto.map(larguraDe));
  const pinta = (x, y, ch) => { if (ch === ' ') return; px.set(x + ',' + y, ch === '#' ? principal : canto); };
  linhasTexto.forEach((t, li) => {
    let x = 1 + Math.floor((maxL - larguraDe(t)) / 2) + (ajuste[li] || 0);
    const y0 = li * recuoLinha;
    for (const c of t) {
      if (c === ' ') { x += espaco; continue; }
      const g = base(c);
      g.forEach((l, y) => [...l].forEach((ch, i) => pinta(x + i, y0 + y, ch)));
      const extra = c === 'Ã' ? TIL : c === 'Ç' ? CEDILHA : {};
      for (const [y, l] of Object.entries(extra)) [...l].forEach((ch, i) => pinta(x + i, y0 + +y, ch));
      x += g[0].length + 1;
    }
  });
  // So a cor principal faz sombra; os pixels de canto nao.
  for (const [k, v] of [...px]) { if (v !== principal) continue; const [x, y] = k.split(',').map(Number), s = (x - 1) + ',' + (y + 1); if (!px.has(s)) px.set(s, 0); }
  return px;
}
function base(c) { const b = { Ã: 'A', Ç: 'C' }[c] || c; if (!GLIFOS[b]) throw new Error('sem letra: ' + c); return GLIFOS[b]; }

function emQuadro(px) {
  const xs = [...px.keys()].map(k => +k.split(',')[0]), ys = [...px.keys()].map(k => +k.split(',')[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), w = x1 - x0 + 1, h = y1 - y0 + 1;
  const im = new Int16Array(w * h).fill(-1);
  for (const [k, v] of px) { const [x, y] = k.split(',').map(Number); im[(y - y0) * w + x - x0] = v; }
  return { w, h, xl: Math.floor(w / 2), yu: Math.floor(h / 2), im };
}
function gravarQuadro(f) {
  const partes = [], c = Buffer.alloc(8);
  c.writeInt16LE(f.w - f.xl - 1, 0); c.writeInt16LE(f.xl, 2); c.writeInt16LE(f.yu, 4); c.writeInt16LE(f.h - f.yu - 1, 6);
  partes.push(c);
  for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w;) {
    if (f.im[y * f.w + x] < 0) { x++; continue; }
    let e = x; while (e < f.w && f.im[y * f.w + e] >= 0) e++;
    const s = Buffer.alloc(6 + e - x);
    s.writeUInt16LE((e - x) << 1, 0); s.writeInt16LE(x - f.xl, 2); s.writeInt16LE(y - f.yu, 4);
    for (let i = x; i < e; i++) s[6 + i - x] = f.im[y * f.w + i];
    partes.push(s); x = e;
  }
  partes.push(Buffer.alloc(2));
  return Buffer.concat(partes);
}

// Conferencia: os avisos em ingles remontados com estas letras tem de bater com o original.
// O TOO do original esta uma coluna a esquerda do centro; por isso o ajuste.
const INGLES = [[3, ['TOO', 'HEAVY'], 50, 55, [-1]], [4, ['OUT OF', 'RANGE'], 50, 55], [5, ['OUT OF', 'AMMO'], 22, 25]];
for (const [q, t, a, b, aj] of INGLES) {
  const n = emQuadro(montarTexto(t, a, b, aj)), o = ler(q);
  let dif = 0;
  for (let y = 0; y < Math.max(n.h, o.h); y++) for (let x = 0; x < Math.max(n.w, o.w); x++) {
    const A = x < n.w && y < n.h ? n.im[y * n.w + x] : -1, B = x < o.w && y < o.h ? o.im[y * o.w + x] : -1;
    if (A !== B) dif++;
  }
  console.log(`remontagem de ${t.join(' ')}: ${n.w}x${n.h} contra ${o.w}x${o.h}, ${dif} pixels diferentes`);
}

const NOVOS = {
  3: [['MUITO', 'PESADO'], 50, 55],
  4: [['FORA DE', 'ALCANCE'], 50, 55],
  5: [['SEM', 'MUNIÇÃO'], 22, 25],
  6: [['NÃO', 'CABE'], 22, 25],
  49: [['SEM', 'CAMINHO'], 22, 25],
};
// Em portugues o espaco entre palavras e maior, para FORA DE nao parecer uma palavra so.
const quadros = [], novos = {};
for (let k = 0; k < NQ; k++) {
  if (NOVOS[k]) { const [t, a, b] = NOVOS[k]; novos[k] = emQuadro(montarTexto(t, a, b, [], 3)); quadros.push(gravarQuadro(novos[k])); continue; }
  const ini = orig.readUInt32LE(4 + k * 4), fim = ler(k).fim;
  quadros.push(Buffer.from(orig.subarray(ini, fim)));
}
const cab = Buffer.alloc(4 + 4 * NQ); let pos = cab.length;
quadros.forEach((q, k) => { cab.writeUInt32LE(pos, 4 + k * 4); pos += q.length; });
cab.writeUInt32LE(pos, 0);
const saida = Buffer.concat([cab, ...quadros]);
fs.writeFileSync(path.join(JOGO, 'patch', 'pointers.shp'), saida);
console.log('patch/pointers.shp:', saida.length, 'bytes,', NQ, 'quadros');

// Previa opcional.
const png = process.argv[2];
if (png) {
  const pal = fs.readFileSync(path.join(JOGO, 'STATIC', 'PALETTES.FLX')), po = pal.readUInt32LE(128);
  const E = 5, itens = Object.keys(novos), W = 70 * E, H = itens.length * 24 * E, raw = Buffer.alloc((W * 3 + 1) * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const o = y * (W * 3 + 1) + 1 + x * 3; raw[o] = 90; raw[o + 1] = 70; raw[o + 2] = 50; }
  itens.forEach((k, i) => {
    const f = novos[k];
    for (let y = 0; y < f.h * E; y++) for (let x = 0; x < f.w * E; x++) {
      const v = f.im[Math.floor(y / E) * f.w + Math.floor(x / E)]; if (v < 0) continue;
      const o = (y + (i * 24 + 3) * E) * (W * 3 + 1) + 1 + (x + 4 * E) * 3;
      for (let c = 0; c < 3; c++) raw[o + c] = Math.min(255, pal[po + v * 3 + c] * 4);
    }
  });
  const crc = b => { let r = -1; for (const x of b) { let c = (r ^ x) & 255; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; r = (r >>> 8) ^ c; } return (r ^ -1) >>> 0; };
  const ch = (t, d) => { const b = Buffer.alloc(12 + d.length); b.writeUInt32BE(d.length, 0); b.write(t, 4); d.copy(b, 8); b.writeUInt32BE(crc(b.subarray(4, 8 + d.length)), 8 + d.length); return b; };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(W, 0); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(png, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), ch('IHDR', ih), ch('IDAT', zlib.deflateSync(raw)), ch('IEND', Buffer.alloc(0))]));
}
