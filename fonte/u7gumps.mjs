// Traduz os textos desenhados nas imagens de STATIC\GUMPS.VGA e grava patch\gumps.vga: os
// rotulos do painel de atributos (shape 47) e "CARRYING"/"STONES" das telas classicas de
// inventario. Os demais shapes sao copiados sem alteracao. O nome e os numeros sao escritos
// pelo Exult, com a fonte 2.
// Uso: node u7gumps.mjs [pasta para a previa PNG; sem ela, nao gera previa]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const JOGO = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SHAPE = 47, FUNDO = 216, TINTA = 0, FONTE = 2;
// Original, traducao. A linha de base e a posicao vem do proprio rotulo original.
const ROTULOS = [
  ['Strength:', 'Força:'], ['Dexterity:', 'Destreza:'], ['Intelligence:', 'Inteligência:'],
  ['Combat:', 'Combate:'], ['Magic:', 'Magia:'],
  ['Hits:', 'Vida:'], ['Mana:', 'Mana:'],
  ['Exp:', 'Exp:'], ['Level:', 'Nível:'], ['Training:', 'Treino:'],
];

const ACENTOS = {
  0xEA: [[2, -7], [3, -7], [1, -6], [4, -6]], // circunflexo
  0xED: [[2, -7], [1, -6]], // agudo
};

const entrada = (f, i) => [f.readUInt32LE(128 + i * 8), f.readUInt32LE(132 + i * 8)];
const shapeDe = (f, i) => { const [o, l] = entrada(f, i); return f.subarray(o, o + l); };
function lerQuadro(s, k) {
  const fo = s.readUInt32LE(4 + k * 4);
  const xr = s.readInt16LE(fo), xl = s.readInt16LE(fo + 2), yu = s.readInt16LE(fo + 4), yd = s.readInt16LE(fo + 6);
  const w = xl + xr + 1, h = yu + yd + 1, im = new Int16Array(w * h).fill(-1);
  let p = fo + 8;
  for (;;) {
    const sl = s.readUInt16LE(p); p += 2; if (!sl) break;
    const dx = s.readInt16LE(p), dy = s.readInt16LE(p + 2); p += 4;
    let x = xl + dx; const y = yu + dy, len = sl >> 1;
    if (!(sl & 1)) for (let i = 0; i < len; i++) im[y * w + x++] = s[p++];
    else for (let r = len; r > 0;) { const b = s[p++], c = b >> 1; if (b & 1) { const v = s[p++]; for (let i = 0; i < c; i++) im[y * w + x++] = v; } else for (let i = 0; i < c; i++) im[y * w + x++] = s[p++]; r -= c; }
  }
  return { w, h, xl, yu, xr, yd, im };
}
function gravarShape(q) {
  const partes = [];
  const c = Buffer.alloc(8); c.writeInt16LE(q.xr, 0); c.writeInt16LE(q.xl, 2); c.writeInt16LE(q.yu, 4); c.writeInt16LE(q.yd, 6); partes.push(c);
  for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w;) {
    if (q.im[y * q.w + x] < 0) { x++; continue; }
    const x0 = x; while (x < q.w && q.im[y * q.w + x] >= 0) x++;
    const b = Buffer.alloc(6 + x - x0); b.writeUInt16LE((x - x0) << 1, 0); b.writeInt16LE(x0 - q.xl, 2); b.writeInt16LE(y - q.yu, 4);
    for (let i = x0; i < x; i++) b[6 + i - x0] = q.im[y * q.w + i];
    partes.push(b);
  }
  partes.push(Buffer.alloc(2));
  const corpo = Buffer.concat(partes), cab = Buffer.alloc(8);
  cab.writeUInt32LE(8 + corpo.length, 0); cab.writeUInt32LE(8, 4);
  return Buffer.concat([cab, corpo]);
}

const orig = fs.readFileSync(path.join(JOGO, 'STATIC', 'GUMPS.VGA'));
const fontes = fs.readFileSync(path.join(JOGO, 'patch', 'fonts.vga'));
const fonte = shapeDe(fontes, FONTE);
const s47 = shapeDe(orig, SHAPE);
if (s47.readUInt32LE(4) !== 8) throw new Error('shape 47 com mais de um quadro');
const g = lerQuadro(s47, 0);

function celulas(txt) {
  let pen = 0; const cel = [];
  for (const ch of Buffer.from(txt, 'latin1')) {
    const q = lerQuadro(fonte, ch);
    // A fonte so tem uma linha acima das minusculas. O painel tem folga entre as linhas,
    // entao aqui o acento de e-circunflexo e i-agudo sobe um pixel e fica mais legivel.
    const acento = ACENTOS[ch];
    for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) if (q.im[y * q.w + x] >= 0 && !(acento && y - q.yu === -6)) cel.push([pen + x - q.xl, y - q.yu, q.im[y * q.w + x]]);
    if (acento) for (const [x, y] of acento) cel.push([pen + x, y, TINTA]);
    pen += q.w;
  }
  return { cel, av: pen };
}
// Regiao de texto: pixels de fundo ou tinta ligados por linha, a partir da margem do painel.
const dentro = (x, y) => x >= 0 && y >= 0 && x < g.w && y < g.h;
const original = Int16Array.from(g.im);
const posicoes = ROTULOS.map(([en]) => {
  const { cel, av } = celulas(en); let m = [-1];
  for (let oy = 0; oy < g.h; oy++) for (let ox = 26; ox < 60; ox++) {
    let n = 0, ruim = 0;
    for (const [x, y, v] of cel) { const X = x + ox, Y = y + oy; if (dentro(X, Y) && original[Y * g.w + X] === TINTA) n++; else ruim++; }
    if (n - ruim * 2 > m[0]) m = [n - ruim * 2, ox, oy, n / cel.length, av];
  }
  return { en, ox: m[1], oy: m[2], acerto: m[3], av: m[4] };
});
for (const p of posicoes) if (p.acerto < 0.6) throw new Error(`rotulo nao localizado: ${p.en} (${p.acerto})`);

// Apaga a tinta dos rotulos. A tinta da moldura nao encosta no fundo por dentro das linhas de texto.
let apagados = 0;
const anos = posicoes.map(p => p.oy).sort((a, b) => a - b);
const yMin = anos[0] - 14, yMax = anos[anos.length - 1] + 6;
for (let y = yMin; y <= yMax; y++) {
  let x0 = 0; while (x0 < g.w && g.im[y * g.w + x0] !== FUNDO) x0++;
  let x1 = g.w - 1; while (x1 >= 0 && g.im[y * g.w + x1] !== FUNDO) x1--;
  for (let x = x0; x <= x1; x++) if (g.im[y * g.w + x] === TINTA) { g.im[y * g.w + x] = FUNDO; apagados++; }
}
// Escreve as traducoes na mesma posicao dos originais.
ROTULOS.forEach(([en, pt], i) => {
  const { cel, av } = celulas(pt), p = posicoes[i];
  for (const [x, y, v] of cel) { const X = x + p.ox, Y = y + p.oy; if (!dentro(X, Y) || original[Y * g.w + X] < 0) throw new Error('fora do painel: ' + pt); g.im[Y * g.w + X] = v; }
  console.log(en.padEnd(14), '->', pt.padEnd(14), `x ${p.ox} a ${p.ox + av} (original ate ${p.ox + p.av}), base ${p.oy}, acerto ${(p.acerto * 100).toFixed(0)}%`);
});
console.log('pixels de tinta apagados:', apagados);

// Telas classicas de inventario: "CARRYING" e "STONES" sao desenhados a mao, com 4 pixels de
// altura, e o Exult escreve o peso entre as duas palavras. D e P foram desenhados no mesmo estilo.
const LETRAS = {
  C: ['.##', '#..', '#..', '.##'], A: ['.##.', '#..#', '####', '#..#'], R: ['###.', '#..#', '###.', '#..#'],
  Y: ['#...#', '.#.#.', '..#..', '..#..'], I: ['###', '.#.', '.#.', '###'], N: ['#..#', '##.#', '#.##', '#..#'],
  G: ['.###', '#...', '#..#', '.###'], S: ['.##', '##.', '..#', '##.'], T: ['###', '.#.', '.#.', '.#.'],
  O: ['.##.', '#..#', '#..#', '.##.'], E: ['###', '##.', '#..', '###'],
  D: ['###.', '#..#', '#..#', '###.'], P: ['###.', '#..#', '###.', '#...'],
};
const FUNDO_INV = 11, SUAVE = new Set([11, 12, 13]); // fundo e tons de suavizacao das letras
function desenho(p) {
  const l = ['', '', '', ''];
  [...p].forEach((c, i) => { for (let y = 0; y < 4; y++) l[y] += (i ? '.' : '') + LETRAS[c][y]; });
  return l;
}
function achar(q, d) {
  for (let y = 0; y + 4 <= q.h; y++) for (let x = 0; x + d[0].length <= q.w; x++) {
    let ok = true;
    for (let a = 0; a < 4 && ok; a++) for (let b = 0; b < d[0].length && ok; b++) {
      const v = q.im[(y + a) * q.w + x + b];
      if (d[a][b] === '#' ? v !== TINTA : !SUAVE.has(v)) ok = false;
    }
    if (ok) return { x, y };
  }
  return null;
}
function trocarPalavra(q, en, pt, nomeShape) {
  const de = desenho(en), para = desenho(pt), p = achar(q, de);
  if (!p) return false;
  // Apaga a palavra e a suavizacao em volta dela.
  for (let a = -1; a <= 4; a++) for (let b = -1; b <= de[0].length; b++) {
    const j = (p.y + a) * q.w + p.x + b;
    if (de[a]?.[b] === '#' || SUAVE.has(q.im[j])) q.im[j] = FUNDO_INV;
  }
  const x0 = p.x + Math.floor((de[0].length - para[0].length) / 2);
  const tinta = (a, b) => para[a]?.[b] === '#';
  for (let a = 0; a < 4; a++) for (let b = 0; b < para[0].length; b++) {
    const X = x0 + b, Y = p.y + a;
    if (X < 0 || X >= q.w || q.im[Y * q.w + X] !== FUNDO_INV) throw new Error(`sem espaco no shape ${nomeShape}: ${pt}`);
    if (tinta(a, b)) q.im[Y * q.w + X] = TINTA;
    // Canto arredondado, como nas letras originais.
    else if ((tinta(a, b - 1) || tinta(a, b + 1)) && (tinta(a - 1, b) || tinta(a + 1, b))) q.im[Y * q.w + X] = 12;
  }
  return true;
}

// Remonta o FLX com os shapes novos.
const n = orig.readUInt32LE(84), novos = new Map([[SHAPE, gravarShape(g)]]), inventarios = [];
for (let i = 0; i < n; i++) {
  const [, l] = entrada(orig, i); if (!l || i === SHAPE) continue;
  const s = shapeDe(orig, i), quadros = (s.readUInt32LE(4) - 4) / 4;
  for (let k = 0; k < quadros; k++) {
    let q; try { q = lerQuadro(s, k); } catch { continue; }
    if (!achar(q, desenho('CARRYING')) && !achar(q, desenho('STONES'))) continue;
    if (quadros !== 1) throw new Error('inventario com mais de um quadro: ' + i);
    if (!trocarPalavra(q, 'CARRYING', 'CARREGANDO', i) || !trocarPalavra(q, 'STONES', 'PESO', i)) throw new Error('palavra faltando no shape ' + i);
    const novo = gravarShape(q), rel = lerQuadro(novo, 0);
    if (rel.im.some((v, j) => v !== q.im[j])) throw new Error('releitura diferente: ' + i);
    novos.set(i, novo); inventarios.push(i);
  }
}
console.log('telas de inventario traduzidas:', inventarios.join(' '));

// Botoes YES e NO da caixa de confirmacao (shapes 70 e 71, quadro 1 = botao apertado, 1 pixel abaixo e a direita).
const LETRAS_BOTAO = {
  S: ['####', '#   ', '### ', '   #', '####'], I: ['###', ' # ', ' # ', ' # ', '###'], M: ['#   #', '## ##', '# # #', '#   #', '#   #'],
  N: ['#  #', '## #', '# ##', '#  #', '#  #'], A: [' # ', '# #', '###', '# #', '# #'], O: ['###', '# #', '# #', '# #', '###'],
};
function botao(i, palavra, inicio, til) {
  const s = shapeDe(orig, i), quadros = (s.readUInt32LE(4) - 4) / 4, corpos = [];
  if (quadros !== 2) throw new Error('botao com ' + quadros + ' quadros: ' + i);
  for (let k = 0; k < 2; k++) {
    const q = lerQuadro(s, k), fundo = q.im[1 * q.w + 2], dx = k, dy = k;
    for (let y = 2; y <= 6; y++) for (let x = 1; x < q.w - 3; x++) q.im[(y + dy) * q.w + x + dx] = fundo;
    let px = inicio + dx;
    for (const c of palavra) {
      LETRAS_BOTAO[c].forEach((l, y) => [...l].forEach((p, j) => { if (p === '#') q.im[(y + 2 + dy) * q.w + px + j] = 0; }));
      if (til !== undefined && c === 'A') { q.im[(1 + dy) * q.w + px] = 0; q.im[(1 + dy) * q.w + px + 2] = 0; }
      px += LETRAS_BOTAO[c][0].length + 1;
    }
    corpos.push(gravarShape(q).subarray(8));
  }
  const cab = Buffer.alloc(12); cab.writeUInt32LE(12 + corpos[0].length + corpos[1].length, 0); cab.writeUInt32LE(12, 4); cab.writeUInt32LE(12 + corpos[0].length, 8);
  novos.set(i, Buffer.concat([cab, ...corpos]));
}
botao(70, 'SIM', 2);
botao(71, 'NAO', 3, true);

// Nomes dos feiticos no grimorio (shapes 33 a 40; o quadro e o circulo). Cada imagem tem 44x16, e o nome
// ocupa as linhas 1 a 5. Runas e icones nao mudam. "|" divide o nome dos dois lados do icone.
const FEITICOS = [
  ['ACORDAR', 'CLIMA', 'APAGA', 'FOGOS', 'BRILHO', 'AJUDA', 'ACENDER', 'TROVÃO'],
  ['CRIAR COMIDA', 'ANTIVENENO', 'VER CILADA', 'APAGA +', 'ACENDER +', 'LUZ', 'LOCALIZAR', 'ACORDAR +'],
  ['ANULA CILADA', 'ENCANTO', 'JATO FOGO', 'LUZ +', 'ANTÍDOTO', 'PROTEÇÃO', 'TELECINESE', 'OLHO MAGO'],
  ['PRAGA', 'CURA', 'ENXAME', 'PROTEÇÃO +', 'PARALISA', 'OLHAR', 'VENENO', 'SONO'],
  ['CONJURO', 'RAIO', 'MARCA', 'PRAGA +', 'VOLTAR', 'REVELAR', 'ALMAS', 'ABRIR'],
  ['CHARME', 'DANÇA', 'ANULA ÁREA', 'EXPLOSÃO', 'CURA +', 'INVISÍVEL', 'ÁREA_FOGO', 'SONO|+'],
  ['MEDO', 'CLONE', 'ANEL FOGO', 'GOLPE FOGO', 'TEMPESTADE', 'ÁREA VENENO', 'ÁREA SONO', 'TREMOR'],
  ['CRIAR OURO', 'RAIO_FATAL', 'BOMBA LENTA', 'ÁREA ENERGIA', 'NÉVOA ENERG.', 'CHARME +', 'FORÇA MASSA', 'RESTAURAR'],
  ['ARMAGEDOM', 'VÓRTICE', 'MORTE GERAL', 'INVISÍVEL +', 'REVIVER', 'INVOCAR', 'ESPADAS', 'CONGELAR'],
];
const LETRAS_FEITICO = {
  A: ['.#.', '#.#', '#.#', '###', '#.#'], B: ['##.', '#.#', '##.', '#.#', '##.'], C: ['.##', '#..', '#..', '#..', '.##'], D: ['##.', '#.#', '#.#', '#.#', '##.'],
  E: ['##', '#.', '##', '#.', '##'], F: ['##', '#.', '##', '#.', '#.'], G: ['.##', '#..', '#.#', '#.#', '.##'], H: ['#.#', '#.#', '###', '#.#', '#.#'],
  I: ['#', '#', '#', '#', '#'], J: ['..#', '..#', '..#', '#.#', '.#.'], K: ['#.#', '##.', '#..', '##.', '#.#'], L: ['#.', '#.', '#.', '#.', '##'],
  M: ['.#.#.', '#.#.#', '#.#.#', '#.#.#', '#...#'], N: ['#..#', '##.#', '#.##', '#..#', '#..#'], O: ['.#.', '#.#', '#.#', '#.#', '.#.'], P: ['##.', '#.#', '##.', '#..', '#..'],
  Q: ['.#.', '#.#', '#.#', '.#.', '..#'], R: ['##.', '#.#', '##.', '#.#', '#.#'], S: ['.##', '#..', '.#.', '..#', '##.'], T: ['###', '.#.', '.#.', '.#.', '.#.'],
  U: ['#.#', '#.#', '#.#', '#.#', '.##'], V: ['#.#', '#.#', '#.#', '#.#', '.#.'], X: ['#.#', '#.#', '.#.', '#.#', '#.#'], Y: ['#.#', '#.#', '.#.', '.#.', '.#.'], Z: ['###', '..#', '.#.', '#..', '###'],
  '.': ['.', '.', '.', '.', '#'], '+': ['...', '.#.', '###', '.#.', '...'],
};
const SEM_ACENTO = { Á: 'A', Â: 'A', Ã: 'A', É: 'E', Ê: 'E', Í: 'I', Ó: 'O', Õ: 'O', Ú: 'U', Ç: 'C' };
const larguraFeitico = t => [...t].reduce((n, c) => n + (c === ' ' ? 2 : c === '_' ? 1 : LETRAS_FEITICO[SEM_ACENTO[c] || c][0].length + 1), 0) - 1;
const PAGINA = new Set([209, 210, 211, 212, 213, 214]), semEspaco = [];
for (let col = 0; col < 8; col++) {
  const s = shapeDe(orig, 33 + col), corpos = [];
  if ((s.readUInt32LE(4) - 4) / 4 !== 9) throw new Error('shape de feitico inesperado: ' + (33 + col));
  for (let k = 0; k < 9; k++) {
    const q = lerQuadro(s, k), px = (x, y) => (x < 0 || y < 0 || x >= q.w || y >= q.h ? 210 : q.im[y * q.w + x]);
    // Apaga o nome: tinta preta nas linhas 1 a 5 que nao encosta em cor de icone. UNLOCK MAGIC tem uma segunda linha.
    const apagar = [];
    const visto = new Set();
    for (let y0 = 1; y0 <= 5; y0++) for (let x0 = 0; x0 < q.w; x0++) {
      if (px(x0, y0) !== 0 || visto.has(y0 * 100 + x0)) continue;
      // Grupo de tinta preta ligada: e letra se nao encostar em cor de icone nessas mesmas linhas.
      const grupo = [], pilha = [[x0, y0]]; let icone = false;
      visto.add(y0 * 100 + x0);
      while (pilha.length) {
        const [x, y] = pilha.pop(); grupo.push([x, y]);
        for (let v = -1; v <= 1; v++) for (let u = -1; u <= 1; u++) {
          const X = x + u, Y = y + v;
          if (Y < 1 || Y > 5) continue;
          const c = px(X, Y);
          if (c === 0) { if (!visto.has(Y * 100 + X)) { visto.add(Y * 100 + X); pilha.push([X, Y]); } } else if (!PAGINA.has(c)) icone = true;
        }
      }
      // PEER: as runas pretas ficam a direita do nome e nao podem sair.
      if (!icone && !(k === 3 && col === 5 && x0 >= 20)) apagar.push(...grupo);
    }
    // FIREWORKS, EXPLOSION, DEATH BOLT e MASS SLEEP: a ultima letra encosta no icone.
    if ((k === 5 && col === 7) || (k === 0 && col === 3) || (k === 5 && col === 3) || (k === 7 && col === 1)) for (let y = 1; y <= 5; y++) for (let x = 0; x < q.w; x++) if (px(x, y) === 0) apagar.push([x, y]);
    if (k === 4 && col === 7) for (let y = 1; y <= 5; y++) for (let x = 0; x < 28; x++) if (px(x, y) === 0) apagar.push([x, y]);
    if (k === 4 && col === 7) for (let y = 7; y <= 11; y++) for (let x = 0; x < 20; x++) if (px(x, y) === 0) apagar.push([x, y]);
    for (const [x, y] of apagar) q.im[y * q.w + x] = 210;
    // Colunas livres para o novo nome.
    const livre = x => { for (let y = 1; y <= 5; y++) if (!PAGINA.has(px(x, y))) return false; return true; };
    const trechos = []; for (let x = 0; x < q.w;) { if (!livre(x)) { x++; continue; } const i = x; while (x < q.w && livre(x)) x++; trechos.push([i, x - 1]); }
    const nome = FEITICOS[k][col], partes = nome.split('|');
    const usados = [];
    partes.forEach(p => {
      const w = larguraFeitico(p);
      const t = trechos.filter(r => !usados.includes(r)).find(r => (r[0] === 0 ? r[1] : r[1] - r[0] + 1) >= w);
      if (!t) { semEspaco.push(`${nome}: largura ${w}, livres ${trechos.map(r => r[0] + '-' + r[1]).join(' ')}`); return; }
      usados.push(t);
      const tam = t[1] - t[0] + 1, ini = t[0] === 0 ? 1 : tam > w ? t[0] + 1 : t[0], fim = t[1] === q.w - 1 || tam <= w + 1 ? t[1] : t[1] - 1;
      let x = ini + Math.max(0, Math.floor((fim - ini + 1 - w) / 2));
      for (const c of p) {
        if (c === ' ') { x += 2; continue; }
        if (c === '_') { x += 1; continue; }
        const base = SEM_ACENTO[c] || c, l = LETRAS_FEITICO[base];
        l.forEach((linha, y) => [...linha].forEach((v, i) => { if (v === '#') q.im[(y + 1) * q.w + x + i] = 0; }));
        const lg = l[0].length, marca = (a, b) => { if (PAGINA.has(px(a, b))) q.im[b * q.w + a] = 0; };
        if ('ÁÉÍÓÚ'.includes(c)) marca(x + lg - 1, 0);
        if ('ÃÕ'.includes(c)) { marca(x, 0); marca(x + 2, 0); }
        if ('ÂÊ'.includes(c)) marca(x + 1, 0);
        if (c === 'Ç') marca(x + 1, 6);
        x += lg + 1;
      }
    });
    corpos.push(gravarShape(q).subarray(8));
  }
  const cab = Buffer.alloc(4 + 36); let pos = cab.length;
  corpos.forEach((c, k) => { cab.writeUInt32LE(pos, 4 + k * 4); pos += c.length; });
  cab.writeUInt32LE(pos, 0);
  novos.set(33 + col, Buffer.concat([cab, ...corpos]));
}
if (semEspaco.length) { semEspaco.forEach(l => console.log(l)); throw new Error(semEspaco.length + ' nomes nao cabem'); }
console.log('feiticos traduzidos: 72');
const inicio = Math.min(...Array.from({ length: n }, (_, i) => entrada(orig, i)).filter(e => e[1]).map(e => e[0]));
const blocos = [orig.subarray(0, inicio)]; let pos = inicio; const tab = Buffer.from(orig.subarray(128, 128 + n * 8));
for (let i = 0; i < n; i++) {
  const [o, l] = entrada(orig, i); if (!l) continue;
  const d = novos.get(i) || orig.subarray(o, o + l);
  tab.writeUInt32LE(pos, i * 8); tab.writeUInt32LE(d.length, i * 8 + 4); blocos.push(d); pos += d.length;
}
const saida = Buffer.concat(blocos); tab.copy(saida, 128);
// Confere a releitura e que nenhum outro shape mudou.
for (let i = 0; i < n; i++) if (!novos.has(i) && !shapeDe(orig, i).equals(shapeDe(saida, i))) throw new Error('shape alterado: ' + i);
const rel = lerQuadro(shapeDe(saida, SHAPE), 0);
if (rel.w !== g.w || rel.h !== g.h || rel.im.some((v, i) => v !== g.im[i])) throw new Error('releitura diferente');
fs.writeFileSync(path.join(JOGO, 'patch', 'gumps.vga'), saida);
console.log('patch/gumps.vga:', saida.length, 'bytes; original', orig.length, 'bytes');

const pasta = process.argv[2];
if (pasta) {
  const pal = fs.readFileSync(path.join(JOGO, 'STATIC', 'PALETTES.FLX')), po = pal.readUInt32LE(128);
  const cor = v => [0, 1, 2].map(c => Math.min(255, pal[po + v * 3 + c] * 4));
  const im = Int16Array.from(g.im), W = g.w;
  // Numeros de exemplo, a direita, como o Exult faz (alinhados em x = 123 neste painel).
  const num = (t, y) => { const { cel, av } = celulas(t); for (const [cx, cy, v] of cel) { const X = cx + 123 - av, Y = cy + y; if (dentro(X, Y)) im[Y * W + X] = v; } };
  posicoes.forEach((p, i) => num(['18', '18', '18', '14', '10', '18', '10', '200', '3', '3'][i], p.oy));
  const E = 4, Wp = W * E * 2 + 20, Hp = g.h * E, raw = Buffer.alloc((Wp * 3 + 1) * Hp, 40);
  for (let y = 0; y < Hp; y++) { const l = y * (Wp * 3 + 1); raw[l] = 0; const pinta = (fonteIm, x0) => { for (let x = 0; x < W * E; x++) { const v = fonteIm[Math.floor(y / E) * W + Math.floor(x / E)]; if (v >= 0) { const [r, gg, b] = cor(v); raw[l + 1 + (x0 + x) * 3] = r; raw[l + 2 + (x0 + x) * 3] = gg; raw[l + 3 + (x0 + x) * 3] = b; } } }; pinta(original, 0); pinta(im, W * E + 20); }
  const crc = b => { let r = -1; for (const x of b) { let c = (r ^ x) & 255; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; r = (r >>> 8) ^ c; } return (r ^ -1) >>> 0; };
  const ch = (t, d) => { const b = Buffer.alloc(12 + d.length); b.writeUInt32BE(d.length, 0); b.write(t, 4); d.copy(b, 8); b.writeUInt32BE(crc(b.subarray(4, 8 + d.length)), 8 + d.length); return b; };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(Wp, 0); ih.writeUInt32BE(Hp, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(path.join(pasta, 'painel_atributos.png'), Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), ch('IHDR', ih), ch('IDAT', zlib.deflateSync(raw)), ch('IEND', Buffer.alloc(0))]));
}
