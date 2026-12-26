// Pergaminhos de magia do Serpent Isle (GUMPS.VGA, shapes 66 a 74, 9 circulos x 8 feiticos):
// apaga o nome em ingles desenhado na imagem e escreve o nome em portugues (os do grimorio,
// por extenso onde cabe) numa fonte de 4 linhas tirada dos proprios pergaminhos. Usado por u7sigumps.mjs.
export const EN = [
 ['CREATE FOOD','CURE','DETECT TRAP','GREAT DOUSE','GREAT IGNITE','LIGHT','LOCATE','TELEKINESIS'],
 ['AWAKEN','DESTROY TRAP','FALSE COIN','COLD BLAST','GREAT LIGHT','HEAL','MASS CURE','PROTECTION'],
 ['CHILL','CURSE','ENCHANT|MISSILES',"COLUMNA'S|INTUITION",'PROTECT ALL','PARALYZE','SLEEP','TRANSLATION'],
 ['BLINK','DETER','FLASH','CREATE SOUL|PRISM','MASS CURSE','REVEAL','TRANSCRIBE','UNLOCK MAGIC'],
 ['CONJURE','DISPEL FIELD','EXPLOSION','GREAT HEAL','INVISIBILITY','MASS SLEEP','SUMMON|SHADE',"ERSTAM'S|SURPRISE"],
 ['BETRAY','DISPEL|ILLUSION','CAUSE FEAR','FIRE FIELD','FIRE RING','COLD STRIKE','CREATE|AMMO','CREATE|AUTOMATON'],
 ['ENERGY FIELD','ENERGY MIST','MASS|AWAKEN','MASS MIGHT','POISON MIST','RESTORATION','VIBRATE','LIGHTNING'],
 ['CREATE ICE','MIND BLAST','DELAYED|BLAST','FETCH','INVOKE|SNOW SERPENT','SERPENT|BOND','FIRE SNAKE','SWORDSTRIKE'],
 ['DEATH|VORTEX','MASS DEATH','INVISIBILITY|ALL','SPIRAL MISSLE','STOP STORM','SUMMON','TIME STOP','IMBALANCE'],
];
export const PT = [
  ['CRIAR COMIDA', 'ANTIVENENO', 'VER CILADA', 'APAGA +', 'ACENDER +', 'LUZ', 'LOCALIZAR', 'TELECINESE'],
  ['ACORDAR', 'ANULA CILADA', 'MOEDA FALSA', 'JATO GELO', 'LUZ +', 'CURA', 'ANTÍDOTO', 'PROTEÇÃO'],
  ['FRIO', 'PRAGA', 'ENCANTA|SETAS', 'INTUIÇÃO|COLUMNA', 'PROTEÇÃO +', 'PARALISA', 'SONO', 'TRADUÇÃO'],
  ['PISCAR', 'AFASTA', 'BRILHO', 'PRISMA|ALMA', 'PRAGA +', 'REVELAR', 'COPIAR', 'ABRIR|MAGIA'],
  ['CONJURO', 'ANULA CAMPO', 'EXPLOSÃO', 'CURA +', 'INVISÍVEL', 'SONO +', 'INVOCAR|SOMBRA', 'SURPRESA|ERSTAM'],
  ['TRAIÇÃO', 'ANULAR|ILUSÃO', 'MEDO', 'CAMPO FOGO', 'ANEL FOGO', 'GOLPE GELO', 'CRIAR|SETAS', 'CRIAR|AUTÔMATO'],
  ['CAMPO|ENERGIA', 'NÉVOA|ENERGIA', 'ACORDAR|GERAL', 'FORÇA +', 'NÉVOA|VENENO', 'RESTAURAR', 'VIBRAR', 'RAIO'],
  ['CRIAR GELO', 'GOLPE MENTE', 'BOMBA LENTA', 'PEGAR', 'SERPENTE|NEVE', 'ELO|OFÍDIO', 'FOGO|COBRA', 'ESPADAS'],
  ['VÓRTICE', 'MORTE GERAL', 'INVISÍVEL +', 'SETA|ESPIRAL', 'PARAR CHUVA', 'INVOCAR', 'PARA TEMPO', 'DESEQUILÍBRIO'],
];
// Fonte de 4 linhas tirada dos proprios pergaminhos.
const F = {
  A: '.#./#.#/###/#.#', B: '##./###/#.#/###', C: '##/#./#./##', D: '##./#.#/#.#/##.', E: '###/##./#../###', F: '###/##./#../#..',
  G: '##./#../#.#/###', H: '#.#/###/#.#/#.#', I: '#/#/#/#', J: '.#/.#/.#/##', K: '#.#/##./#.#/#.#', L: '#./#./#./##',
  M: '.#.#./#.#.#/#...#/#...#', N: '#..#/##.#/#.##/#..#', O: '###/#.#/#.#/###', P: '##./#.#/##./#..', Q: '###/#.#/##./.##',
  R: '##./#.#/##./#.#', S: '##./###/..#/###', T: '###/.#./.#./.#.', U: '#.#/#.#/#.#/.##', V: '#.#/#.#/#.#/.#.',
  X: '#.#/.#./#.#/#.#', Z: '###/..#/.#./###', '.': './././#', '+': '.../.#./###/.#.',
};
const BASE = { Á: 'A', Â: 'A', Ã: 'A', É: 'E', Ê: 'E', Í: 'I', Ó: 'O', Ô: 'O', Õ: 'O', Ú: 'U', Ç: 'C' };
const larg = ch => F[BASE[ch] || ch].split('/')[0].length;
export const largura = t => [...t].reduce((n, c) => n + (c === ' ' ? 3 : larg(c) + 1), 0) - 1;
const PAGINA = new Set([209, 210, 211, 212, 213, 214]);
function fundo(im, w, h, x, y) {
  const cont = new Map();
  for (let dy = -2; dy <= 2; dy++) for (let dx = -3; dx <= 3; dx++) { const X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; const c = im[Y * w + X]; if (c > 0) cont.set(c, (cont.get(c) || 0) + (PAGINA.has(c) ? 3 : 1)); }
  return cont.size ? [...cont].sort((a, b) => b[1] - a[1])[0][0] : 210;
}
// Componentes de tinta pequenos (letras, ou duas letras grudadas).
function letras(q) {
  const { w, h, im } = q, visto = new Uint8Array(w * h), comps = [];
  for (let i = 0; i < w * h; i++) {
    if (im[i] !== 0 || visto[i]) continue;
    const pilha = [i], px = []; visto[i] = 1;
    while (pilha.length) { const j = pilha.pop(); px.push(j); const x = j % w, y = (j / w) | 0;
      for (let v = -1; v <= 1; v++) for (let u = -1; u <= 1; u++) { const X = x + u, Y = y + v; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; const k = Y * w + X; if (!visto[k] && im[k] === 0) { visto[k] = 1; pilha.push(k); } } }
    const xs = px.map(j => j % w), ys = px.map(j => (j / w) | 0);
    const c = { px, x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
    if (c.y1 - c.y0 === 3 && c.x1 - c.x0 <= 10 && px.length <= 30) comps.push(c);
  }
  return comps;
}
// Faixas do nome: linhas (y0) com 2+ letras, a direita do desenho.
export function faixas(q, nLinhas) {
  const cs = letras(q); const por = new Map();
  for (const g of cs) { if (!por.has(g.y0)) por.set(g.y0, []); por.get(g.y0).push(g); }
  let bs = [...por].filter(e => e[1].length >= 2).map(([y, gs]) => ({ y, gs: gs.sort((a, b) => a.x0 - b.x0) }));
  bs.sort((a, b) => b.gs.length - a.gs.length); bs = bs.slice(0, nLinhas).sort((a, b) => a.y - b.y);
  return bs.map(b => {
    // Junta as letras seguidas (espaco de ate 4 colunas) a partir da maior sequencia.
    let x0 = b.gs[0].x0, x1 = b.gs[0].x1; const usados = [b.gs[0]];
    for (const g of b.gs.slice(1)) { if (g.x0 - x1 <= 8) { x1 = Math.max(x1, g.x1); usados.push(g); } }
    return { y: b.y, x0, x1, gs: usados };
  });
}
export function traduzir(q, en, pt, avisos, rotulo) {
  const { w, h, im } = q; const orig = Int16Array.from(im);
  const nEn = en.split('|').length; const bs = faixas(q, nEn);
  if (bs.length !== nEn) { avisos.push(`${rotulo} ${en}: achei ${bs.length} linha(s)`); return; }
  // Apaga o nome em ingles: toda tinta preta nas faixas, entre o comeco e o fim do nome.
  for (const b of bs) for (let y = b.y; y <= b.y + 3; y++) for (let x = b.x0; x <= b.x1; x++) if (orig[y * w + x] === 0) im[y * w + x] = fundo(orig, w, h, x, y);
  for (const b of bs) { const vis = new Set(); for (let y = Math.max(0, b.y - 1); y <= Math.min(h - 1, b.y + 4); y++) for (let x = b.x0; x <= Math.min(w - 1, b.x1 + 3); x++) { const i = y * w + x; if (im[i] !== 0 || vis.has(i)) continue; const grupo = [i], pilha = [i]; vis.add(i); while (pilha.length) { const j = pilha.pop(); const X = j % w, Y = (j / w) | 0; for (let v = -1; v <= 1; v++) for (let u = -1; u <= 1; u++) { const XX = X + u, YY = Y + v; if (XX < 0 || YY < 0 || XX >= w || YY >= h) continue; const k = YY * w + XX; if (im[k] === 0 && !vis.has(k)) { vis.add(k); grupo.push(k); pilha.push(k); } } } if (grupo.length <= 3) for (const j of grupo) im[j] = fundo(orig, w, h, j % w, (j / w) | 0); } }
  const xIni = Math.min(...bs.map(b => b.x0)); const xFim = w - 3;
  const cabe = t => largura(t) <= xFim - xIni + 1;
  let linhas = [pt.replace('|', ' ')];
  if (!cabe(linhas[0])) linhas = pt.includes('|') ? pt.split('|') : pt.replace(/ (?!\+)/, '|').split('|');
  if (linhas.some(l => !cabe(l))) { avisos.push(`${rotulo} "${pt}" nao cabe em ${xFim - xIni + 1}px`); return; }
  const y1 = bs[0].y;
  linhas.forEach((l, i) => {
    const yb = i === 0 ? y1 : (bs[1] ? bs[1].y : y1 + 5);
    if (!bs[i]) for (let y = yb; y <= yb + 3; y++) for (let x = xIni; x <= xFim; x++) { const c = im[y * w + x]; if (c >= 0 && !PAGINA.has(c)) im[y * w + x] = fundo(orig, w, h, x, Math.max(0, yb - 2)); }
    let x = xIni;
    for (const ch of l) {
      if (ch === ' ') { x += 3; continue; }
      const g = F[BASE[ch] || ch].split('/'), lg = g[0].length;
      g.forEach((row, y) => [...row].forEach((v, k) => { if (v === '#') im[(yb + y) * w + x + k] = 0; }));
      const marca = (ax, ay) => { if (ax >= 0 && ay >= 0 && ax < w && ay < h) im[ay * w + ax] = 0; };
      if ('ÁÉÍÓÚ'.includes(ch)) marca(x + lg - 1, yb - 1);
      if ('ÃÕ'.includes(ch)) { marca(x, yb - 1); marca(x + 2, yb - 1); }
      if ('ÂÊÔ'.includes(ch)) marca(x + 1, yb - 1);
      if (ch === 'Ç') marca(x + 1, yb + 4);
      x += lg + 1;
    }
  });
}
