// Aplica pt_runas.txt ao patch\usecode do Serpent Isle (funcoes 017B, 02C5 e 0334), placa a placa.
// Copia do u7runas.mjs do Black Gate: no SI o intrinseco da placa e 0x3E, e em 02C5 as linhas vao para a variavel 1.
// Rode depois do "u7trad build", que regrava o patch\usecode.
// Cada linha de placa tem o proprio ponteiro: o segmento de dados e remontado e o codigo
// muda so nos operandos. O numero de linhas de cada placa nao pode mudar.
// Uso: node u7runas.mjs [--verificar]   (--verificar nao grava nada)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');
const SO_VERIFICA = process.argv.includes('--verificar');
const OPS = { 0x02: 10, 0x04: 2, 0x05: 2, 0x06: 2, 0x07: 4, 0x09: 0, 0x0A: 0, 0x0B: 0, 0x0C: 0, 0x0D: 0, 0x0E: 0, 0x0F: 0, 0x10: 0, 0x12: 2, 0x13: 0, 0x14: 0, 0x16: 0, 0x17: 0, 0x18: 0, 0x19: 0, 0x1A: 0, 0x1C: 2, 0x1D: 2, 0x1E: 2, 0x1F: 2, 0x21: 2, 0x22: 0, 0x24: 2, 0x25: 0, 0x26: 2, 0x2C: 0, 0x2D: 0, 0x2E: 0, 0x2F: 2, 0x30: 0, 0x31: 4, 0x32: 0, 0x33: 0, 0x38: 3, 0x39: 3, 0x3E: 0, 0x3F: 0, 0x40: 0, 0x42: 2, 0x43: 2, 0x44: 1, 0x46: 2, 0x47: 2, 0x48: 0, 0x4A: 0, 0x4B: 0 };
const FUNCOES = [0x17B, 0x2C5, 0x334];
// Largura util de cada grupo. 49 e a placa de madeira, 50 a lapide, 51 a placa de metal. A fonte de
// cada forma e decidida pelo Exult; a conferencia vale para as duas fontes possiveis (1 e 6).
const LIMITE = { 0x17B: 175, 0x2C5: 165, 0x334: 160 };
const CARACTERES = /^[A-Za-z0-9|: .?!&-]*$/;

function lerFuncoes(b) {
  const lista = [];
  for (let p = 0; p < b.length;) {
    const id = b.readUInt16LE(p), len = b.readUInt16LE(p + 2), dl = b.readUInt16LE(p + 4);
    lista.push({ id, data: Buffer.from(b.subarray(p + 6, p + 6 + dl)), rest: Buffer.from(b.subarray(p + 6 + dl, p + 4 + len)) });
    p += 4 + len;
  }
  return lista;
}
function gravarFuncao(f) {
  const c = Buffer.alloc(6), len = 2 + f.data.length + f.rest.length;
  if (len > 65535) throw new Error('funcao grande demais: ' + f.id.toString(16));
  c.writeUInt16LE(f.id, 0); c.writeUInt16LE(len, 2); c.writeUInt16LE(f.data.length, 4);
  return Buffer.concat([c, f.data, f.rest]);
}
const texto = (f, o) => { let e = o; while (f.data[e]) e++; return f.data.subarray(o, e).toString('latin1'); };
// Nas fontes das placas, minusculas sao runas e maiusculas sao letras normais. Por isso tudo vai
// para maiusculas: "|" (ponto entre palavras) vira espaco e as ligaduras viram as letras delas.
const LIGADURAS = { '(': 'TH', ')': 'EE', '*': 'NG', '+': 'EA', ',': 'ST' };
const normal = s => s.replace(/[()*+,]/g, c => LIGADURAS[c]).replaceAll('|', ' ').replace(/\s+/g, ' ').trim().toUpperCase();

// Acha as placas: PUSHS seguidos, com ou sem ARRC, consumidos por I32 ou por um POP.
function placas(f) {
  const r = new Map(); let ip = 6 + 2 * f.rest.readUInt16LE(4), pend = [], grupo = null;
  const refs = [];
  while (ip < f.rest.length) {
    const op = f.rest[ip], n = OPS[op];
    if (n === undefined) throw new Error('opcode ' + op.toString(16));
    if (op === 0x1C || op === 0x1D) refs.push(ip + 1);
    if (op === 0x1D) pend.push(ip + 1);
    else if (op === 0x1E) { const c = f.rest.readUInt16LE(ip + 1); grupo = pend.length >= c ? pend.slice(pend.length - c).reverse() : null; pend = []; }
    else if (op === 0x1F) { /* forma da placa, argumento de I32 */ }
    else if (op === 0x38 || op === 0x39 || op === 0x12) {
      // Intrinseco 0x32 mostra a placa; em 0334 as linhas passam antes pela variavel 10.
      const ehPlaca = op === 0x12 ? (f.id === 0x334 && f.rest.readUInt16LE(ip + 1) === 10) || (f.id === 0x2C5 && f.rest.readUInt16LE(ip + 1) === 1) : f.rest.readUInt16LE(ip + 1) === 0x3E;
      if (ehPlaca && grupo) r.set(ip, grupo);
      else if (ehPlaca && pend.length === 1) r.set(ip, pend); // placa de uma linha (em 0334, via variavel 10)
      grupo = null; pend = [];
    } else { grupo = null; pend = []; }
    ip += 1 + n;
  }
  return { mapa: r, refs };
}
function trocar(f, novas) {
  const { mapa, refs } = placas(f), usados = new Set();
  const novoTexto = new Map();
  for (const [k, linhas] of novas) {
    const g = mapa.get(k);
    if (!g) throw new Error(`placa inexistente: ${f.id.toString(16)}|${k.toString(16)}`);
    if (g.length !== linhas.length) throw new Error(`${f.id.toString(16)}|${k.toString(16)}: ${g.length} linhas no original, ${linhas.length} na traducao`);
    g.forEach((pos, i) => novoTexto.set(pos, linhas[i]));
    usados.add(k);
  }
  // Toda placa, traduzida ou nao, sai em letras normais.
  for (const g of mapa.values()) for (const pos of g) novoTexto.set(pos, normal(novoTexto.has(pos) ? novoTexto.get(pos) : texto(f, f.rest.readUInt16LE(pos))));
  const blocos = [], offs = new Map(); let tam = 0, rest = Buffer.from(f.rest);
  for (const pos of refs) {
    const t = novoTexto.has(pos) ? novoTexto.get(pos) : texto(f, f.rest.readUInt16LE(pos));
    if (!offs.has(t)) { offs.set(t, tam); const b = Buffer.from(t + '\0', 'latin1'); blocos.push(b); tam += b.length; }
    rest.writeUInt16LE(offs.get(t), pos);
  }
  return { id: f.id, data: Buffer.concat(blocos), rest };
}

// Larguras.
const fontes = fs.readFileSync(path.join(JOGO, 'patch', 'fonts.vga'));
const largura = (fi, s) => { const o = fontes.readUInt32LE(128 + fi * 8), sh = fontes.subarray(o, o + fontes.readUInt32LE(132 + fi * 8)); let w = 0; for (const c of Buffer.from(s, 'latin1')) { const fo = sh.readUInt32LE(4 + c * 4); w += sh.readInt16LE(fo) + sh.readInt16LE(fo + 2) + 1; } return w; };
const largura2 = s => Math.max(largura(1, s), largura(6, s));

// Traducoes. "\|" marca o ponto rúnico das lápides, igual a "|".
const novas = new Map(FUNCOES.map(i => [i, new Map()]));
for (const l of fs.readFileSync(path.join(AQUI, 'pt_runas.txt'), 'utf8').split(/\r?\n/)) {
  if (!l.trim() || l[0] === '#') continue;
  const a = l.indexOf('|'), b = l.indexOf('|', a + 1);
  const id = parseInt(l.slice(0, a), 16), k = parseInt(l.slice(a + 1, b), 16);
  const linhas = l.slice(b + 1).replaceAll('\\|', '|').split('/').map(x => x.trim());
  if (novas.get(id).has(k)) throw new Error('placa repetida: ' + l);
  novas.get(id).set(k, linhas);
}

const patch = lerFuncoes(fs.readFileSync(path.join(JOGO, 'patch', 'usecode')));
const orig = lerFuncoes(fs.readFileSync(path.join(JOGO, 'STATIC', 'USECODE')));
let problemas = 0, total = 0, semTraducao = [];
const saida = patch.filter(f => !FUNCOES.includes(f.id));
for (const id of FUNCOES) {
  const f = patch.find(x => x.id === id) || orig.find(x => x.id === id);
  const fo = orig.find(x => x.id === id), { mapa } = placas(f);
  for (const [k, g] of mapa) if (!novas.get(id).has(k)) { const t = g.map(p => texto(f, f.rest.readUInt16LE(p))); if (t.join('').trim() && /^[a-z|(),+*: A-Z'?-]*$/.test(t.join(''))) semTraducao.push(id.toString(16) + '|' + k.toString(16) + ' ' + t.join(' / ')); }
  for (const [k, linhas] of novas.get(id)) {
    total++;
    const orOriginais = (placas(fo).mapa.get(k) || []).map(p => largura2(texto(fo, fo.rest.readUInt16LE(p))));
    const refLarg = Math.max(LIMITE[id], ...orOriginais.map(w => w + 5));
    for (const t of linhas) {
      if (!CARACTERES.test(t)) { problemas++; console.log('CARACTERE', id.toString(16), k.toString(16), t); }
      const w = largura2(normal(t));
      if (w > refLarg) { problemas++; console.log(`LARGO ${id.toString(16)}|${k.toString(16)} "${normal(t)}" ${w} > ${refLarg}`); }
    }
  }
  saida.push(trocar(f, novas.get(id)));
}
saida.sort((x, y) => x.id - y.id);
console.log(`placas traduzidas: ${total}; problemas: ${problemas}`);
console.log('sem traducao (de proposito ou nao):'); for (const s of semTraducao) console.log('  ' + s);
if (problemas) process.exit(1);
if (!SO_VERIFICA) {
  const bin = Buffer.concat(saida.map(gravarFuncao));
  // Confere: fora dos textos, o codigo das 3 funcoes fica igual ao do jogo original.
  for (const id of FUNCOES) {
    const n = lerFuncoes(bin).find(x => x.id === id), o = orig.find(x => x.id === id);
    if (n.rest.length !== o.rest.length) throw new Error('codigo mudou de tamanho');
    const { refs } = placas(o), oper = new Set(refs.flatMap(p => [p, p + 1]));
    for (let i = 0; i < n.rest.length; i++) if (n.rest[i] !== o.rest[i] && !oper.has(i)) throw new Error('codigo alterado em ' + id.toString(16));
  }
  fs.writeFileSync(path.join(JOGO, 'patch', 'usecode'), bin);
  console.log('patch/usecode:', bin.length, 'bytes');
}
