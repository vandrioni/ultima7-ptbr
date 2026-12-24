// Gera patch\fonts_original.vga para o Britannia Relit a partir do nosso patch\fonts.vga.
//   node u7fonte_relit.mjs <pasta do jogo>
// O Relit, na opcao de fonte "original", le fonts_original.vga e aproxima as linhas das fontes 0 e 7 em 5 pixels
// (as fontes dele sao mais altas). Com a nossa fonte, as linhas se sobrepunham. Aqui o quadro 0 (caractere nulo,
// nunca desenhado) dessas fontes vira um quadro vazio mais alto, que aumenta a altura da linha em 5 pixels.
// O Exult PtBr (1.12.1) ignora esse arquivo.
import fs from 'node:fs'; import path from 'node:path';
const jogo = process.argv[2];
if (!jogo) { console.log('uso: node u7fonte_relit.mjs <pasta do jogo>'); process.exit(1); }
const flx = fs.readFileSync(path.join(jogo, 'patch', 'fonts.vga'));
let n = flx.readUInt32LE(0x54);
const ent = []; for (let i = 0; i < n; i++) { const o = flx.readUInt32LE(0x80 + 8 * i), s = flx.readUInt32LE(0x84 + 8 * i); ent.push(s ? flx.subarray(o, o + s) : null); }
function ajustar(sh, mais = 5) {
  const nf = (sh.readUInt32LE(4) - 4) / 4;
  const quadros = [];
  for (let f = 0; f < nf; f++) { const o = sh.readUInt32LE(4 + 4 * f), fim = f + 1 < nf ? sh.readUInt32LE(8 + 4 * f) : sh.length; quadros.push(sh.subarray(o, fim)); }
  let hi = 0, lo = 0;
  for (const q of quadros) { hi = Math.max(hi, q.readInt16LE(4)); lo = Math.max(lo, q.readInt16LE(6)); }
  const vazio = Buffer.alloc(10); vazio.writeInt16LE(0, 0); vazio.writeInt16LE(0, 2); vazio.writeInt16LE(hi + mais - 2, 4); vazio.writeInt16LE(lo + 2, 6); vazio.writeUInt16LE(0, 8);
  quadros[0] = vazio;
  const cab = 4 + 4 * nf; const offs = []; let pos = cab; for (const q of quadros) { offs.push(pos); pos += q.length; }
  const out = Buffer.alloc(pos); out.writeUInt32LE(pos, 0); offs.forEach((o, i) => out.writeUInt32LE(o, 4 + 4 * i));
  quadros.forEach((q, i) => q.copy(out, offs[i]));
  console.log(`fonte: altura da linha ${hi + lo + 1} -> ${hi + lo + 1 + mais}`);
  return out;
}
const fonte0 = ent[0];
for (const i of [0, 7]) ent[i] = ajustar(ent[i]);

// As fontes do menu, do Guardiao e das telas finais o Relit tambem procura neste arquivo (11 a 17); sem elas usa
// as dele, que nao tem acentos. Aqui entram as nossas, ja acentuadas, dos outros arquivos do patch.
function doFlx(arq, i) {
  const d = fs.readFileSync(path.join(jogo, 'patch', arq)); const o = d.readUInt32LE(0x80 + 8 * i), t = d.readUInt32LE(0x84 + 8 * i);
  return semCab(d.subarray(o, o + t));
}
function doIff(arq, i) {
  const d = fs.readFileSync(path.join(jogo, 'patch', arq)); let k = 0;
  for (let p = 12; p < d.length; k++) { const t = d.readUInt32BE(p + 4); if (k === i) return semCab(d.subarray(p + 16, p + 8 + t)); p += 8 + t + (t & 1); }
  throw new Error(arq + ': sem o item ' + i);
}
function semCab(e) { return e.toString('latin1', 0, 4) === 'font' ? e.subarray(8) : e; }
const SI = fs.existsSync(path.join(jogo, 'patch', 'intro.dat'));
if (SI) {
  ent[14] = ajustar(fonte0, 5);                     // telas finais do Exult
  ent[15] = doIff('intro.dat', 14);                 // legendas da introducao e do final
  ent[17] = doFlx('mainshp.flx', 9);                // menu
} else {
  ent[11] = doFlx('mainshp.flx', 3);                // Guardiao na introducao
  ent[12] = doIff('endgame.dat', 4);                // final: falas do Guardiao
  ent[13] = ajustar(doIff('endgame.dat', 5), 5);
  ent[14] = ajustar(fonte0, 5);                     // telas finais
  ent[16] = doFlx('mainshp.flx', 9);                // menu e final pelo Portal Negro
}
// Nas fontes do jogo o "@" e desenhado como aspas; nas telas finais ("@RichardGarriott") usa o do Relit.
const RELIT = 'C:/Games/Ultima/relit_src/data/fonts_original.vga';
if (fs.existsSync(RELIT)) {
  const d = fs.readFileSync(RELIT), o = d.readUInt32LE(0x80 + 8 * 14), r = semCab(d.subarray(o, o + d.readUInt32LE(0x84 + 8 * 14)));
  ent[14] = trocarQuadro(ent[14], 64, r.subarray(r.readUInt32LE(4 + 4 * 64), r.readUInt32LE(8 + 4 * 64)));
}
function trocarQuadro(sh, qual, novo) {
  const nf = (sh.readUInt32LE(4) - 4) / 4, q = [];
  for (let f = 0; f < nf; f++) q.push(f === qual ? novo : sh.subarray(sh.readUInt32LE(4 + 4 * f), f + 1 < nf ? sh.readUInt32LE(8 + 4 * f) : sh.length));
  const cab = Buffer.alloc(4 + 4 * nf); let p = cab.length; q.forEach((b, i) => { cab.writeUInt32LE(p, 4 + 4 * i); p += b.length; }); cab.writeUInt32LE(p, 0);
  return Buffer.concat([cab, ...q]);
}
n = ent.length;
for (let i = 0; i < n; i++) if (ent[i] && ent[i].readUInt32LE(0) !== ent[i].length) console.log('aviso: fonte', i, 'tamanho', ent[i].readUInt32LE(0), ent[i].length);
const cab = Buffer.from(flx.subarray(0, 0x80)); cab.writeUInt32LE(n, 0x54); const tab = Buffer.alloc(8 * n); let pos = 0x80 + 8 * n;
const corpo = [];
Array.from(ent).forEach((e, i) => { if (e) { tab.writeUInt32LE(pos, 8 * i); tab.writeUInt32LE(e.length, 8 * i + 4); corpo.push(e); pos += e.length; } });
const saida = path.join(jogo, 'patch', 'fonts_original.vga');
fs.writeFileSync(saida, Buffer.concat([cab, tab, ...corpo]));
console.log('gravado', saida);
