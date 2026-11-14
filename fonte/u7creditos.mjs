// Credito da traducao na tela "Lord British Presents" (ENDSHAPE.FLX, entrada 17, imagem 320x200).
// Linha 1: fonte da legenda do Guardiao (patch\mainshp.flx, entrada 3, com acentos).
// Linha 2: o e-mail, na mesma fonte; o @ (que a fonte nao tem) e desenhado aqui no mesmo estilo.
// As duas sao recoloridas em dourado como a assinatura. Parte sempre da imagem original do STATIC.
// Rode depois do u7endshape (que regrava o patch\endshape.flx) e do u7intro (que gera a fonte).
// Uso: node u7creditos.mjs [previa.png]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const DIREITA = 300, ESQUERDA = 20; // margens: linhas alinhadas a direita, ou a esquerda se tiverem esquerda: true
// base = linha de base das letras; cores: cor da fonte -> dourado da paleta da tela (INTROPAL 3), 0 = preto
const LINHAS = [
  { texto: 'Tradução: Vinoni V1.0',fonte: 3, base: 181, junta: 2, sombra: false, cores: { 166: 209, 134: 148, 176: 189, 241: 234, 0: 0 } },
  { texto: 'vinicius@andrioni.com.br', fonte: 3, base: 195, junta: 2, sombra: false, cores: { 166: 209, 134: 148, 176: 189, 241: 234, 0: 0 } },
];

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');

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
  for (let i = 0; i < nf; i++) { const o = sh.readUInt32LE(4 + i * 4), fim = i + 1 < nf ? sh.readUInt32LE(8 + i * 4) : tot; r.push(lerQuadro(sh.subarray(o, fim))); }
  return r;
}
function gravarForma(q) { // um quadro, linhas sem compressao (so trechos opacos)
  const cab = Buffer.alloc(8); cab.writeInt16LE(q.xr, 0); cab.writeInt16LE(q.xl, 2); cab.writeInt16LE(q.yu, 4); cab.writeInt16LE(q.yd, 6);
  const partes = [cab];
  for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w;) {
    if (q.px[y * q.w + x] < 0) { x++; continue; }
    let x2 = x; while (x2 < q.w && q.px[y * q.w + x2] >= 0) x2++;
    const s = Buffer.alloc(6 + x2 - x); s.writeUInt16LE((x2 - x) << 1, 0); s.writeInt16LE(x - q.xl, 2); s.writeInt16LE(y - q.yu, 4);
    for (let k = x; k < x2; k++) s[6 + k - x] = q.px[y * q.w + k];
    partes.push(s); x = x2;
  }
  partes.push(Buffer.alloc(2));
  const corpo = Buffer.concat(partes), topo = Buffer.alloc(8);
  topo.writeUInt32LE(8 + corpo.length, 0); topo.writeUInt32LE(8, 4);
  return Buffer.concat([topo, corpo]);
}

const tela = quadros(lerFlex(path.join(JOGO, 'STATIC', 'ENDSHAPE.FLX')).e[17]);
if (tela.length !== 1 || tela[0].w !== 320 || tela[0].h !== 200) throw new Error('ENDSHAPE 17 diferente do esperado');
const q = tela[0];
// @ no estilo da fonte 3: traco dourado de 1 pixel (cor 166), contorno preto em volta (4 vizinhos)
// e o mesmo contorno deslocado 1 pixel para baixo e para a direita, como sombra; mesma altura do "o".
function arroba() {
  const TRACO = [
    '..#####..',
    '.#.....#.',
    '#..###..#',
    '#.#..#..#',
    '#.#..#..#',
    '#..####.#',
    '.#.......',
    '..#####..',
  ];
  const w = 12, h = 14, px = new Int16Array(w * h).fill(-1), ox = 1, oy = 2;
  const ouro = new Set();
  TRACO.forEach((l, y) => [...l].forEach((c, x) => { if (c === '#') ouro.add((y + oy) * w + x + ox); }));
  for (const p of ouro) {
    const x = p % w, y = (p - x) / w;
    for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) for (const s of [0, 1]) {
      const nx = x + dx + s, ny = y + dy + s;
      if (nx >= 0 && nx < w && ny >= 0 && ny < h) px[ny * w + nx] = 0;
    }
  }
  for (const p of ouro) px[p] = 166;
  return { xr: w - 1, xl: 0, yu: 10, yd: h - 11, w, h, px };
}

const mainshp = lerFlex(path.join(JOGO, 'patch', 'mainshp.flx'));
const pintar = (x, y, cor) => { if (x >= 0 && x < 320 && y >= 0 && y < 200) q.px[y * 320 + x] = cor; };
for (const L of LINHAS) {
  const fonte = quadros(mainshp.e[L.fonte]);
  if (L.fonte === 3 && fonte[64].w <= 1) fonte[64] = arroba(); // a fonte gotica nao tem @
  const glifos = [...Buffer.from(L.texto, 'latin1')].map(c => fonte[c]);
  if (glifos.some(g => !g || g.w <= 1)) throw new Error('fonte ' + L.fonte + ' sem alguma letra de: ' + L.texto);
  const passo = g => g.w - L.junta; // na fonte 3 os contornos das letras se encostam
  const x0 = L.esquerda ? ESQUERDA : DIREITA - (glifos.reduce((s, g) => s + passo(g), 0) + L.junta);
  for (const camada of L.sombra ? ['sombra', 'letra'] : ['letra']) {
    let x1 = x0;
    for (const g of glifos) {
      for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
        const c = g.px[y * g.w + x]; if (c < 0) continue;
        if (!(c in L.cores)) throw new Error('cor inesperada na fonte ' + L.fonte + ': ' + c);
        const tx = x1 + x - g.xl, ty = L.base + y - g.yu;
        if (camada === 'sombra') pintar(tx + 1, ty + 1, 0); else pintar(tx, ty, L.cores[c]);
      }
      x1 += passo(g);
    }
  }
}

const arq = path.join(JOGO, 'patch', 'endshape.flx');
const flex = lerFlex(arq);
flex.e[17] = gravarForma(q);
gravarFlex(arq, flex);
console.log('ENDSHAPE 17: credito "' + LINHAS.map(L => L.texto).join(' / ') + '" gravado em patch/endshape.flx');

// Creditos do menu ("Ver Creditos"): MAINSHP.FLX entrada 14, texto com \C = centralizado.
// Acrescenta um bloco logo depois do titulo, partindo sempre do texto original do STATIC.
{
  const ANCORA = '\\CACKNOWLEDGEMENTS\r\n';
  const BLOCO = '\r\n\r\n\\CTraduzido por\r\n\\CVINONI\r\n';
  const orig = lerFlex(path.join(JOGO, 'STATIC', 'MAINSHP.FLX')).e[14].toString('latin1');
  if (!orig.includes(ANCORA)) throw new Error('MAINSHP 14 diferente do esperado');
  const arqm = path.join(JOGO, 'patch', 'mainshp.flx'), m = lerFlex(arqm);
  m.e[14] = Buffer.from(orig.replace(ANCORA, ANCORA + BLOCO), 'latin1');
  gravarFlex(arqm, m);
  console.log('MAINSHP 14: "Traduzido por VINONI" gravado em patch/mainshp.flx');
}

const previa = process.argv[2];
if (previa) { // PNG com a paleta da tela, para conferir
  const pal = lerFlex(path.join(JOGO, 'STATIC', 'INTROPAL.DAT')).e[3];
  const linhas = Buffer.alloc((320 * 3 + 1) * 200);
  for (let y = 0; y < 200; y++) for (let x = 0; x < 320; x++) for (let k = 0; k < 3; k++)
    linhas[y * 961 + 1 + x * 3 + k] = Math.min(255, pal[(q.px[y * 320 + x] * 3 + k) * 2] * 4);
  const tabCrc = [...Array(256)].map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = b => { let r = -1; for (const x of b) r = tabCrc[(r ^ x) & 255] ^ (r >>> 8); return (r ^ -1) >>> 0; };
  const bloco = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(320, 0); ih.writeUInt32BE(200, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(previa, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), bloco('IHDR', ih), bloco('IDAT', zlib.deflateSync(linhas)), bloco('IEND', Buffer.alloc(0))]));
}
