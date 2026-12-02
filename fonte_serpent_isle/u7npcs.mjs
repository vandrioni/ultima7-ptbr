// Lista as funcoes de usecode do Serpent Isle com o nome do personagem, a posicao inicial no mapa (superchunk) e a
// quantidade de textos; serve para dividir a traducao por regiao. Le STATIC\INITGAME.DAT (npc.dat) e si_todos.tsv.
// Uso: node u7npcs.mjs > npcs.txt
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const b = fs.readFileSync(path.join(JOGO, 'STATIC', 'INITGAME.DAT'));
const off = b.readUInt32LE(0x80), sz = b.readUInt32LE(0x84), d = b.subarray(off + 13, off + sz);
const s = d.toString('latin1'), re = /[A-Z][A-Za-z' .-]{1,15}\0/g, npcs = new Map();
for (let m; (m = re.exec(s));) {
  const p = m.index; if (p < 0x65) continue;
  const rs = p - 0x5d - 8, uf = d.readUInt16LE(p - 0x5d) & 0x0fff, sc = d[rs + 6];
  if (uf < 0x400) continue;
  const x = ((sc % 12) * 16 + (d[rs] >> 4)) * 16 + (d[rs] & 15), y = (Math.floor(sc / 12) * 16 + (d[rs + 1] >> 4)) * 16 + (d[rs + 1] & 15);
  if (!npcs.has(uf)) npcs.set(uf, { nome: m[0].slice(0, -1), sc, x, y });
}
const cont = new Map();
for (const l of fs.readFileSync(path.join(AQUI, 'si_todos.tsv'), 'utf8').split(/\r?\n/).slice(1)) {
  const id = parseInt(l.slice(0, 4), 16); if (!isNaN(id)) cont.set(id, (cont.get(id) || 0) + 1);
}
const linhas = [];
for (const [id, n] of [...cont].sort((a, b) => a[0] - b[0])) {
  const p = npcs.get(id);
  linhas.push(`${id.toString(16).toUpperCase().padStart(4, '0')}\t${n}\t${p ? p.nome : ''}\t${p ? `sc ${p.sc} (${p.x},${p.y})` : ''}`);
}
console.log(linhas.join('\n'));
