// Mede a largura (em pixels) das legendas do Exult para o Serpent Isle (mensagens 0x54B a 0x585) com a fonte das
// legendas (INTRO.DAT, fonte 14), em ingles e em portugues, e aponta as que passam da maior largura original.
// Uso: node u7largura.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const BG = path.resolve(JOGO, '..', 'Ultima_7_-_Black_Gate_Plus_Addon-IND', 'traducao', 'exult');
const arq = fs.existsSync(path.join(JOGO, 'patch', 'intro.dat')) ? path.join(JOGO, 'patch', 'intro.dat') : path.join(JOGO, 'STATIC', 'INTRO.DAT');
const b = fs.readFileSync(arq);
let p = 12, fonte = null;
for (let i = 0; p < b.length; i++) {
  const sz = b.readUInt32BE(p + 4);
  if (i === 14) fonte = b.subarray(p + 16, p + 8 + sz);
  p += 8 + sz + (sz & 1);
}
const n = (fonte.readUInt32LE(4) - 4) / 4;
const larg = c => { if (c >= n) return 0; const f = fonte.subarray(fonte.readUInt32LE(4 + 4 * c)); return f.readInt16LE(0) + f.readInt16LE(2) + 1; };
const LEAD = +(process.argv[2] ?? -2); // espaco extra entre letras (o Exult junta as letras dessa fonte)
const medir = t => [...Buffer.from(t, "latin1")].reduce((s, c) => s + larg(c) + LEAD, 0);
const ler = f => new Map(fs.readFileSync(path.join(BG, f), 'utf8').split(/\r?\n/).map(l => l.match(/^0x([0-9a-fA-F]+):(.*)$/)).filter(Boolean).map(m => [parseInt(m[1], 16), m[2]]));
const en = ler('mensagens_en.txt'), pt = ler('mensagens_pt.txt');
const LIMITE = 310; // a tela tem 320 px; as legendas ficam centralizadas
let maxEn = 0;
for (let id = 0x54B; id <= 0x585; id++) if (id !== 0x581) maxEn = Math.max(maxEn, medir(en.get(id) || ''));
console.log('maior largura original:', maxEn, 'px');
for (let id = 0x54B; id <= 0x585; id++) {
  if (id === 0x581) continue;
  const we = medir(en.get(id) || ''), wp = medir(pt.get(id) || '');
  if (wp > LIMITE) console.log(`LARGA 0x${id.toString(16)} ${wp}px (ingles ${we}px): ${pt.get(id)}`);
}
if (process.argv[3]) for (const id of process.argv.slice(3).map(x => parseInt(x, 16))) console.log(`0x${id.toString(16)} pt ${medir(pt.get(id))}px "${pt.get(id)}" | en ${medir(en.get(id))}px "${en.get(id)}"`);
