// Traduz os textos desenhados nas imagens de STATIC\GUMPS.VGA do Serpent Isle e grava patch\gumps.vga:
// - Painel de atributos (shape 42, 6 quadros de estado)
// - Painel de combate (shapes 58 a 63, 1 a 6 membros do grupo)
// - Botoes SIM / NAO (shapes 52 e 53)
// - Grimorio (shapes 28 a 35, 9 circulos x 8 feiticos = 72 feiticos)
// - Pergaminhos de magia (shapes 66 a 74, os mesmos 72 feiticos): u7sipergaminhos.mjs
// Os demais shapes sao copiados sem alteracao.
// Uso: node u7sigumps.mjs [pasta para previas PNG]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { EN as PERG_EN, PT as PERG_PT, traduzir as traduzirPergaminho } from './u7sipergaminhos.mjs';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const JOGO = path.resolve(AQUI, '..');
const TINTA = 0;
const FONTE = 2;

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
    else for (let r = len; r > 0;) {
      const b = s[p++], c = b >> 1;
      if (b & 1) { const v = s[p++]; for (let i = 0; i < c; i++) im[y * w + x++] = v; }
      else for (let i = 0; i < c; i++) im[y * w + x++] = s[p++];
      r -= c;
    }
  }
  return { w, h, xl, yu, xr, yd, im };
}

function gravarCorpoQuadro(q) {
  const partes = [];
  const c = Buffer.alloc(8);
  c.writeInt16LE(q.xr, 0); c.writeInt16LE(q.xl, 2); c.writeInt16LE(q.yu, 4); c.writeInt16LE(q.yd, 6);
  partes.push(c);
  for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w;) {
    if (q.im[y * q.w + x] < 0) { x++; continue; }
    const x0 = x; while (x < q.w && q.im[y * q.w + x] >= 0) x++;
    const b = Buffer.alloc(6 + x - x0);
    b.writeUInt16LE((x - x0) << 1, 0); b.writeInt16LE(x0 - q.xl, 2); b.writeInt16LE(y - q.yu, 4);
    for (let i = x0; i < x; i++) b[6 + i - x0] = q.im[y * q.w + i];
    partes.push(b);
  }
  partes.push(Buffer.alloc(2));
  return Buffer.concat(partes);
}

function empacotarShape(corpos) {
  const cab = Buffer.alloc(4 + 4 * corpos.length);
  let pos = cab.length;
  corpos.forEach((c, k) => { cab.writeUInt32LE(pos, 4 + k * 4); pos += c.length; });
  cab.writeUInt32LE(pos, 0);
  return Buffer.concat([cab, ...corpos]);
}

const orig = fs.readFileSync(path.join(JOGO, 'STATIC', 'GUMPS.VGA'));
const fontes = fs.readFileSync(path.join(JOGO, 'patch', 'fonts.vga'));
const fonte = shapeDe(fontes, FONTE);
const novos = new Map();

// Sobe 1px o acento de e-circunflexo e i-agudo quando ha espaco vertical no painel.
const ACENTOS_ALTOS = {
  0xEA: [[2, -7], [3, -7], [1, -6], [4, -6]],
  0xED: [[2, -7], [1, -6]],
};

function celulas(txt, usarAcentosAltos = true) {
  let pen = 0; const cel = [];
  for (const ch of Buffer.from(txt, 'latin1')) {
    const q = lerQuadro(fonte, ch);
    const acento = usarAcentosAltos ? ACENTOS_ALTOS[ch] : null;
    for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) {
      if (q.im[y * q.w + x] >= 0 && !(acento && y - q.yu === -6)) {
        cel.push([pen + x - q.xl, y - q.yu, q.im[y * q.w + x]]);
      }
    }
    if (acento) for (const [x, y] of acento) cel.push([pen + x, y, TINTA]);
    pen += q.w;
  }
  return { cel, av: pen };
}

// ---------------------------------------------------------------------------
// 1. Painel de atributos (shape 42, 6 quadros)
// ---------------------------------------------------------------------------
const ROTULOS_STATUS = [
  ['Strength:', 'Força:'], ['Dexterity:', 'Destreza:'], ['Intelligence:', 'Inteligência:'],
  ['Combat:', 'Combate:'], ['Magic:', 'Magia:'],
  ['Hits:', 'Vida:'], ['Mana:', 'Mana:'],
  ['Exp:', 'Exp:'], ['Level:', 'Nível:'], ['Training:', 'Treino:'],
];
{
  const s42 = shapeDe(orig, 42);
  const nf = (s42.readUInt32LE(4) - 4) / 4;
  if (nf !== 6) throw new Error('shape 42 inesperado: ' + nf);
  const ref = lerQuadro(s42, 0);
  const origRef = Int16Array.from(ref.im);
  const posicoes = ROTULOS_STATUS.map(([en]) => {
    const { cel, av } = celulas(en);
    let m = [-1];
    for (let oy = 0; oy < ref.h; oy++) for (let ox = 28; ox < 60; ox++) {
      let n = 0, ruim = 0;
      for (const [x, y] of cel) {
        const X = x + ox, Y = y + oy;
        if (X >= 0 && Y >= 0 && X < ref.w && Y < ref.h && origRef[Y * ref.w + X] === TINTA) n++;
        else ruim++;
      }
      if (n - ruim * 2 > m[0]) m = [n - ruim * 2, ox, oy, n / cel.length, av];
    }
    if (m[3] < 0.6) throw new Error(`rotulo status nao localizado: ${en} (${m[3]})`);
    return { en, ox: m[1], oy: m[2], av: m[4] };
  });

  const corpos42 = [];
  for (let k = 0; k < 6; k++) {
    const g = lerQuadro(s42, k);
    const anos = posicoes.map(p => p.oy).sort((a, b) => a - b);
    for (let y = anos[0] - 12; y <= anos[anos.length - 1] + 5; y++) {
      let x0 = 0; while (x0 < g.w && g.im[y * g.w + x0] !== 216) x0++;
      let x1 = g.w - 1; while (x1 >= 0 && g.im[y * g.w + x1] !== 216) x1--;
      for (let x = x0; x <= x1; x++) if (g.im[y * g.w + x] === TINTA) g.im[y * g.w + x] = 216;
    }
    ROTULOS_STATUS.forEach(([, pt], i) => {
      const { cel } = celulas(pt), p = posicoes[i];
      for (const [x, y, v] of cel) {
        const X = x + p.ox, Y = y + p.oy;
        if (X < 30 || X > 124 || Y < 0 || Y >= g.h) throw new Error(`fora do status: ${pt} (${X},${Y})`);
        g.im[Y * g.w + X] = v;
      }
    });
    corpos42.push(gravarCorpoQuadro(g));
  }
  novos.set(42, empacotarShape(corpos42));
  console.log('painel de status traduzido: shape 42 (6 quadros)');
}

// ---------------------------------------------------------------------------
// 2. Painel de combate (shapes 58 a 63, 1 a 6 membros)
// ---------------------------------------------------------------------------
const ROTULOS_COMBATE = [
  ['Combat', 'Combate'],
  ['Hits', 'Vida'],
  ['Strategy', 'Tática'],
  ['Protect', 'Proteção'],
  ['Magic', 'Magia'],
  ['Mana', 'Mana'],
];
{
  const qRef = lerQuadro(shapeDe(orig, 58), 0);
  const posComb = ROTULOS_COMBATE.map(([en]) => {
    const { cel } = celulas(en, false);
    let m = [-1];
    for (let oy = 25; oy < 115; oy++) for (let ox = 29; ox < 70; ox++) {
      let n = 0, ruim = 0;
      for (const [x, y] of cel) {
        const X = x + ox, Y = y + oy;
        if (X >= 29 && X <= 85 && Y >= 27 && Y <= 114 && qRef.im[Y * qRef.w + X] === TINTA) n++;
        else ruim++;
      }
      if (n - ruim * 2 > m[0]) m = [n - ruim * 2, ox, oy, n / cel.length];
    }
    if (m[3] < 0.7) throw new Error(`rotulo combate nao localizado: ${en} (${m[3]})`);
    return { en, oy: m[2] };
  });

  for (let id = 58; id <= 63; id++) {
    const g = lerQuadro(shapeDe(orig, id), 0);
    // Apaga tinta preta na coluna de rotulos (x=29..85, y=27..114) onde o fundo e 214.
    for (let y = 27; y <= 114; y++) {
      for (let x = 29; x <= 85; x++) if (g.im[y * g.w + x] === TINTA) g.im[y * g.w + x] = 214;
    }
    ROTULOS_COMBATE.forEach(([, pt], i) => {
      const { cel, av } = celulas(pt, true);
      const ox = 29 + Math.floor((57 - av) / 2);
      const oy = posComb[i].oy;
      for (const [x, y, v] of cel) {
        const X = x + ox, Y = y + oy;
        if (X < 29 || X > 85 || Y < 27 || Y > 114) throw new Error(`fora do combate (${id}): ${pt}`);
        g.im[Y * g.w + X] = v;
      }
    });
    novos.set(id, empacotarShape([gravarCorpoQuadro(g)]));
  }
  console.log('painel de combate traduzido: shapes 58 a 63');
}

// ---------------------------------------------------------------------------
// 3. Botoes SIM / NAO (shapes 52 e 53)
// ---------------------------------------------------------------------------
const LETRAS_BOTAO = {
  S: ['####', '#   ', '### ', '   #', '####'],
  I: ['###', ' # ', ' # ', ' # ', '###'],
  M: ['#   #', '## ##', '# # #', '#   #', '#   #'],
  N: ['#  #', '## #', '# ##', '#  #', '#  #'],
  A: [' # ', '# #', '###', '# #', '# #'],
  O: ['###', '# #', '# #', '# #', '###'],
};
function traduzirBotao(id, palavra, inicio, til) {
  const s = shapeDe(orig, id);
  const quadros = (s.readUInt32LE(4) - 4) / 4;
  if (quadros !== 2) throw new Error('botao inesperado: ' + id);
  const corpos = [];
  for (let k = 0; k < 2; k++) {
    const q = lerQuadro(s, k), fundo = q.im[1 * q.w + 2], dx = k, dy = k;
    for (let y = 2; y <= 6; y++) for (let x = 1; x < q.w - 3; x++) q.im[(y + dy) * q.w + x + dx] = fundo;
    let px = inicio + dx;
    for (const c of palavra) {
      LETRAS_BOTAO[c].forEach((l, y) => [...l].forEach((p, j) => {
        if (p === '#') q.im[(y + 2 + dy) * q.w + px + j] = 0;
      }));
      if (til && c === 'A') { q.im[(1 + dy) * q.w + px] = 0; q.im[(1 + dy) * q.w + px + 2] = 0; }
      px += LETRAS_BOTAO[c][0].length + 1;
    }
    corpos.push(gravarCorpoQuadro(q));
  }
  novos.set(id, empacotarShape(corpos));
}
traduzirBotao(52, 'SIM', 2, false);
traduzirBotao(53, 'NAO', 1, true);
console.log('botoes SIM/NAO traduzidos: shapes 52 e 53');

// ---------------------------------------------------------------------------
// 4. Grimorio do Serpent Isle (shapes 28 a 35, 9 circulos x 8 feiticos = 72)
// ---------------------------------------------------------------------------
// Cada entrada: [nome_pt] ou { pt, caixa } onde caixa delimita [x0,y0,x1,y1] da tinta do nome original
// quando o icone encosta na faixa superior. "|" separa duas linhas; "_" = espaco curto de 1px.
const FEITICOS = [
  // 1o Circulo
  ['CRIAR COMIDA', 'ANTIVEN.', 'VER CILADA', 'APAGA +', 'ACENDER +', 'LUZ', 'LOCALIZAR', 'TELECINESE'],
  // 2o Circulo
  ['ACORDAR', 'ANULA CILADA', 'MOEDA FALSA', 'JATO GELO', 'LUZ +', 'CURA', 'ANTÍDOTO', 'PROTEÇÃO'],
  // 3o Circulo
  ['FRIO', 'PRAGA', 'ENCANTA|SETAS', 'INTUIÇÃO|COLUMNA', 'PROTEÇÃO +', 'PARALISA', 'SONO', 'TRADUÇÃO'],
  // 4o Circulo
  ['PISCAR', 'AFASTA', 'BRILHO', 'PRISMA|ALMA', 'PRAGA +', 'REVELAR', { pt: 'COPIAR', caixas: [[1, 1, 38, 5]] }, 'ABRIR|MAGIA'],
  // 5o Circulo
  ['CONJURO', 'ANULA CAMPO', 'EXPLOSÃO', 'CURA +', 'INVISÍVEL', 'SONO +', 'INVOCAR|SOMBRA', 'SURPRESA|ERSTAM'],
  // 6o Circulo
  ['TRAIÇÃO', 'ANULAR|ILUSÃO', 'MEDO', 'CAMPO FOGO', 'ANEL FOGO', 'GOLPE GELO', 'CRIAR|SETAS', 'CRIAR|AUTÔMATO'],
  // 7o Circulo
  ['CAMPO ENER.', 'NÉVOA ENERG.', 'ACORDAR|GERAL', 'FORÇA +', 'NÉVOA VEN.', 'RESTAURAR', 'VIBRAR', 'RAIO'],
  // 8o Circulo
  ['CRIAR GELO', 'GOLPE MENTE', 'BOMBA LENTA', 'PEGAR', 'SERPENTE|NEVE', 'ELO|OFÍDIO', 'FOGO|COBRA', 'ESPADAS'],
  // 9o Circulo
  ['VÓRTICE', 'MORTE GERAL', 'INVISÍVEL +', 'SETA|ESPIRAL', 'PARAR CHUVA', 'INVOCAR', 'PARA TEMPO', 'DESEQUIL.'],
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
const SEM_ACENTO = { À: 'A', Á: 'A', Â: 'A', Ã: 'A', É: 'E', Ê: 'E', Í: 'I', Ó: 'O', Ô: 'O', Õ: 'O', Ú: 'U', Ç: 'C' };
const larguraFeitico = t => [...t].reduce((n, c) => n + (c === ' ' ? 2 : c === '_' ? 1 : LETRAS_FEITICO[SEM_ACENTO[c] || c][0].length + 1), 0) - 1;
const PAGINA = new Set([209, 210, 211, 212, 213, 214]);
const semEspaco = [];

// Cor de preenchimento local ao apagar tinta preta (preserva paginas beges e fundos especiais).
function corFundoVizinha(origIm, w, h, x, y) {
  const cont = new Map();
  for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
    const X = x + dx, Y = y + dy;
    if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
    const c = origIm[Y * w + X];
    if (c > 0 && PAGINA.has(c)) cont.set(c, (cont.get(c) || 0) + 2);
    else if (c > 0) cont.set(c, (cont.get(c) || 0) + 1);
  }
  if (!cont.size) return 210;
  return [...cont.entries()].sort((a, b) => b[1] - a[1])[0][0];
}

// Coordenadas exatas das caixas dos nomes em ingles quando preciso restringir (ou automatico por componente):
const CAIXAS_ESPECIAIS = {
  // r,c -> lista de [x0, y0, x1, y1]
  '0,2': [[1, 1, 42, 5]],          // DETECT TRAP (icone escuro abaixo)
  '0,3': [[1, 1, 42, 5]],          // GREAT DOUSE (gota azul toca y=5)
  '0,4': [[1, 1, 43, 5]],          // GREAT IGNITE (chama toca y=5)
  '0,7': [[1, 1, 43, 5]],          // TELEKINESIS (fundo roxo)
  '1,2': [[1, 1, 41, 5]],          // FALSE COIN (moeda abaixo)
  '1,3': [[1, 1, 41, 5]],          // COLD BLAST
  '1,6': [[1, 1, 38, 5]],          // MASS CURE
  '2,2': [[1, 1, 30, 5], [1, 7, 30, 11]], // ENCHANT MISSILES
  '2,7': [[1, 1, 43, 5]],          // TRANSLATION (pergaminho abaixo)
  '3,6': [[1, 1, 25, 5]],          // TRANSCRIBE (pena em x>=26)
  '3,7': [[1, 1, 26, 5], [1, 7, 22, 11]], // UNLOCK MAGIC (chave abaixo)
  '4,2': [[1, 1, 34, 5]],          // EXPLOSION (chama embaixo)
  '4,5': [[1, 1, 43, 5]],          // MASS SLEEP (Z diagonal)
  '4,6': [[1, 1, 30, 5], [1, 7, 25, 11]], // SUMMON SHADE
  '4,7': [[1, 1, 33, 5], [1, 7, 32, 11]], // ERSTAM'S SURPRISE
  '5,0': [[1, 1, 28, 5]],          // BETRAY (runas vermelhas a direita)
  '5,1': [[1, 1, 29, 5], [1, 7, 33, 11]], // DISPELL ILLUSION
  '5,2': [[1, 1, 42, 5]],          // CAUSE FEAR
  '5,3': [[1, 1, 42, 5]],          // FIRE FIELD
  '5,4': [[1, 1, 34, 5]],          // FIRE RING
  '5,5': [[1, 1, 42, 5]],          // COLD STRIKE
  '5,6': [[1, 1, 23, 5], [1, 7, 23, 11]], // CREATE AMMO
  '5,7': [[1, 1, 25, 5], [1, 10, 40, 14]], // CREATE AUTOMATON (AUTOMATON fica em y=10..14!)
  '6,0': [[1, 1, 43, 5]],          // ENERGY FIELD
  '6,1': [[1, 1, 43, 5]],          // ENERGY MIST
  '6,2': [[1, 1, 28, 5], [1, 7, 27, 11]], // MASS AWAKEN
  '6,4': [[1, 1, 43, 5]],          // POISON MIST
  '6,6': [[1, 10, 29, 14]],        // VIBRATE (texto embaixo y=10..14)
  '7,0': [[1, 1, 43, 5]],          // CREATE ICE
  '7,1': [[1, 1, 43, 5]],          // MIND BLAST
  '7,2': [[1, 1, 43, 5]],          // DELAYED BLAST
  '7,4': [[1, 1, 43, 5], [1, 7, 43, 11]], // INVOKE SNOW SERPENT
  '7,5': [[1, 1, 28, 5], [1, 7, 20, 11]], // SERPENT BOND
  '7,6': [[1, 1, 15, 5], [1, 7, 22, 11]], // FIRE SNAKE
  '7,7': [[1, 1, 43, 5]],          // SWORDSTRIKE
  '8,4': [[1, 1, 43, 5]],          // STOP STORM
  '8,5': [[1, 1, 32, 5]],          // SUMMON
  '8,6': [[1, 1, 38, 5]],          // TIME STOP
  '8,7': [[1, 1, 38, 5]],          // IMBALANCE
};

for (let col = 0; col < 8; col++) {
  const s = shapeDe(orig, 28 + col), corpos = [];
  if ((s.readUInt32LE(4) - 4) / 4 !== 9) throw new Error('shape de feitico inesperado: ' + (28 + col));
  for (let k = 0; k < 9; k++) {
    const q = lerQuadro(s, k);
    const origIm = Int16Array.from(q.im);
    const px = (x, y) => (x < 0 || y < 0 || x >= q.w || y >= q.h ? 210 : origIm[y * q.w + x]);
    const esp = CAIXAS_ESPECIAIS[`${k},${col}`];

    if (esp) {
      for (const [x0, y0, x1, y1] of esp) {
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          if (origIm[y * q.w + x] === 0) q.im[y * q.w + x] = corFundoVizinha(origIm, q.w, q.h, x, y);
        }
      }
      // Para TRANSCRIBE (3,6), apagar tambem restos de "BE" acima da pena sem apagar a pena (y=1..2 em x=26..38)
      if (k === 3 && col === 6) {
        for (let y = 1; y <= 3; y++) for (let x = 26; x <= 38; x++) {
          if (origIm[y * q.w + x] === 0) q.im[y * q.w + x] = 210;
        }
      }
    } else {
      // Apaga componentes ligados de tinta preta nas bandas y=1..5 (e y=7..11 se houver duas linhas) que nao encostem em icone.
      const apagarBanda = (yIni, yFim) => {
        const visto = new Set();
        for (let y0 = yIni; y0 <= yFim; y0++) for (let x0 = 0; x0 < q.w; x0++) {
          if (px(x0, y0) !== 0 || visto.has(y0 * 100 + x0)) continue;
          const grupo = [], pilha = [[x0, y0]];
          let icone = false;
          visto.add(y0 * 100 + x0);
          while (pilha.length) {
            const [x, y] = pilha.pop(); grupo.push([x, y]);
            for (let v = -1; v <= 1; v++) for (let u = -1; u <= 1; u++) {
              const X = x + u, Y = y + v;
              if (X < 0 || X >= q.w || Y < yIni - 1 || Y > yFim + 1) continue;
              const c = px(X, Y);
              if (c === 0) { if (!visto.has(Y * 100 + X)) { visto.add(Y * 100 + X); pilha.push([X, Y]); } }
              else if (!PAGINA.has(c)) icone = true;
            }
          }
          if (!icone) {
            for (const [x, y] of grupo) q.im[y * q.w + x] = corFundoVizinha(origIm, q.w, q.h, x, y);
          }
        }
      };
      apagarBanda(1, 5);
      // Checa se ha segunda linha em 7..11 (ex.: CREATE SOUL PRISM, INVISIBLE ALL)
      const entry = FEITICOS[k][col];
      const nome = typeof entry === 'string' ? entry : entry.pt;
      if (nome.includes('|') || (k === 8 && col === 2)) apagarBanda(7, 11);
    }

    const entry = FEITICOS[k][col];
    const nome = typeof entry === 'string' ? entry : entry.pt;
    const partes = nome.split('|');

    // Desenha cada linha em y=1 (e y=7 se 2 linhas; para AUTOMATON usa y=1 e y=10)
    partes.forEach((p, linhaIdx) => {
      const w = larguraFeitico(p);
      let yBase = linhaIdx === 0 ? 1 : (k === 5 && col === 7 ? 10 : 7);
      if (k === 6 && col === 6) yBase = 10; // VIBRATE embaixo

      // Acha trechos livres de icone na banda yBase..yBase+4 usando a imagem limpa (aceita fundo de pagina ou fundo limpo)
      const temIcone = x => {
        for (let y = yBase; y <= yBase + 4; y++) {
          const c = q.im[y * q.w + x];
          if (c === 0 || (c >= 0 && !PAGINA.has(c))) return true;
        }
        return false;
      };
      // Para spells de fundo colorido especial ou desenho na banda, prioriza regiao esquerda/livre onde havia texto
      const livre = x => {
        if (k === 0 && col === 7) return true; // TELEKINESIS y=1..5 e totalmente livre
        if (esp) {
          const caixa = esp[linhaIdx] || esp[0];
          return x >= caixa[0] && x <= caixa[2];
        }
        return !temIcone(x);
      };

      const trechos = [];
      for (let x = 0; x < q.w;) {
        if (!livre(x)) { x++; continue; }
        const i = x; while (x < q.w && livre(x)) x++;
        trechos.push([i, x - 1]);
      }
      const t = trechos.find(r => (r[0] === 0 ? r[1] : r[1] - r[0] + 1) >= w)
        || trechos.sort((a, b) => (b[1] - b[0]) - (a[1] - a[0]))[0];
      if (!t || (t[1] - t[0] + 1) < w) {
        semEspaco.push(`c${col}r${k} "${nome}" parte "${p}": larg ${w}, trechos ${trechos.map(r => r[0] + '-' + r[1]).join(' ')}`);
        return;
      }

      const tam = t[1] - t[0] + 1;
      const ini = t[0] === 0 ? 1 : (tam > w ? t[0] + 1 : t[0]);
      const fim = (t[1] === q.w - 1 || tam <= w + 1) ? t[1] : t[1] - 1;
      let x = ini + Math.max(0, Math.floor((fim - ini + 1 - w) / 2));
      if (esp && !((k === 5 && col === 7 && linhaIdx === 1))) x = Math.max(1, ini);

      for (const ch of p) {
        if (ch === ' ') { x += 2; continue; }
        if (ch === '_') { x += 1; continue; }
        const base = SEM_ACENTO[ch] || ch, l = LETRAS_FEITICO[base];
        l.forEach((linha, y) => [...linha].forEach((v, i) => {
          if (v === '#') q.im[(y + yBase) * q.w + x + i] = 0;
        }));
        const lg = l[0].length;
        const marca = (ax, ay) => {
          if (ay >= 0 && ay < q.h && ax >= 0 && ax < q.w) q.im[ay * q.w + ax] = 0;
        };
        if ('ÁÉÍÓÚ'.includes(ch)) marca(x + lg - 1, yBase - 1);
        if ('ÃÕ'.includes(ch)) { marca(x, yBase - 1); marca(x + 2, yBase - 1); }
        if ('ÂÊÔ'.includes(ch)) marca(x + 1, yBase - 1);
        if (ch === 'Ç') marca(x + 1, yBase + 5);
        x += lg + 1;
      }
    });
    corpos.push(gravarCorpoQuadro(q));
  }
  novos.set(28 + col, empacotarShape(corpos));
}
if (semEspaco.length) {
  semEspaco.forEach(l => console.log('SEM ESPACO:', l));
  throw new Error(semEspaco.length + ' nomes nao couberam');
}
console.log('grimorio traduzido: 72 feiticos (shapes 28 a 35)');

// ---------------------------------------------------------------------------
// 5. Pergaminhos de magia (shapes 66 a 74): o nome do feitico desenhado na imagem
// ---------------------------------------------------------------------------
{
  const avisos = [];
  for (let c = 0; c < 9; c++) {
    const s = shapeDe(orig, 66 + c), corpos = [];
    if ((s.readUInt32LE(4) - 4) / 4 !== 8) throw new Error('pergaminho inesperado: ' + (66 + c));
    for (let k = 0; k < 8; k++) {
      const q = lerQuadro(s, k);
      traduzirPergaminho(q, PERG_EN[c][k], PERG_PT[c][k], avisos, `${66 + c}:${k}`);
      corpos.push(gravarCorpoQuadro(q));
    }
    novos.set(66 + c, empacotarShape(corpos));
  }
  if (avisos.length) { avisos.forEach(a => console.log('PERGAMINHO:', a)); throw new Error(avisos.length + ' pergaminhos com problema'); }
  console.log('pergaminhos de magia traduzidos: 72 (shapes 66 a 74)');
}

// ---------------------------------------------------------------------------
// Grava patch\gumps.vga
// ---------------------------------------------------------------------------
const n = orig.readUInt32LE(84);
const inicio = Math.min(...Array.from({ length: n }, (_, i) => entrada(orig, i)).filter(e => e[1]).map(e => e[0]));
const blocos = [orig.subarray(0, inicio)];
let pos = inicio;
const tab = Buffer.from(orig.subarray(128, 128 + n * 8));
for (let i = 0; i < n; i++) {
  const [o, l] = entrada(orig, i); if (!l) continue;
  const d = novos.get(i) || orig.subarray(o, o + l);
  tab.writeUInt32LE(pos, i * 8); tab.writeUInt32LE(d.length, i * 8 + 4);
  blocos.push(d); pos += d.length;
}
const saida = Buffer.concat(blocos);
tab.copy(saida, 128);
fs.mkdirSync(path.join(JOGO, 'patch'), { recursive: true });
fs.writeFileSync(path.join(JOGO, 'patch', 'gumps.vga'), saida);
console.log(`patch/gumps.vga: ${saida.length} bytes (original ${orig.length} bytes)`);

// ---------------------------------------------------------------------------
// Previas PNG opcionais
// ---------------------------------------------------------------------------
const pasta = process.argv[2];
if (pasta) {
  fs.mkdirSync(pasta, { recursive: true });
  const pal = fs.readFileSync(path.join(JOGO, 'STATIC', 'PALETTES.FLX')), po = pal.readUInt32LE(128);
  const cor = v => [0, 1, 2].map(c => Math.min(255, pal[po + v * 3 + c] * 4));
  const escreverPng = (arq, W, H, fn) => {
    const raw = Buffer.alloc((W * 3 + 1) * H, 40);
    for (let y = 0; y < H; y++) {
      const l = y * (W * 3 + 1); raw[l] = 0;
      for (let x = 0; x < W; x++) {
        const v = fn(x, y);
        if (v >= 0) { const [r, g, b] = cor(v); raw[l + 1 + x * 3] = r; raw[l + 2 + x * 3] = g; raw[l + 3 + x * 3] = b; }
      }
    }
    const crc = b => { let r = -1; for (const x of b) { let c = (r ^ x) & 255; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; r = (r >>> 8) ^ c; } return (r ^ -1) >>> 0; };
    const ch = (t, d) => { const b = Buffer.alloc(12 + d.length); b.writeUInt32BE(d.length, 0); b.write(t, 4); d.copy(b, 8); b.writeUInt32BE(crc(b.subarray(4, 8 + d.length)), 8 + d.length); return b; };
    const ih = Buffer.alloc(13); ih.writeUInt32BE(W, 0); ih.writeUInt32BE(H, 4); ih[8] = 8; ih[9] = 2;
    fs.writeFileSync(arq, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), ch('IHDR', ih), ch('IDAT', zlib.deflateSync(raw)), ch('IEND', Buffer.alloc(0))]));
  };

  // Previa Status + Combate + Botoes (2x escala)
  const q42o = lerQuadro(shapeDe(orig, 42), 0), q42n = lerQuadro(novos.get(42), 0);
  const q58o = lerQuadro(shapeDe(orig, 58), 0), q61n = lerQuadro(novos.get(61), 0);
  const q52n = lerQuadro(novos.get(52), 0), q53n = lerQuadro(novos.get(53), 0);
  const Wp = 560, Hp = 160;
  const pan = new Int16Array(Wp * Hp).fill(-1);
  const blit = (q, ox, oy) => { for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) pan[(oy + y) * Wp + ox + x] = q.im[y * q.w + x]; };
  blit(q42o, 5, 5); blit(q42n, 145, 5); blit(q61n, 285, 5); blit(q52n, 505, 10); blit(q53n, 530, 10);
  escreverPng(path.join(pasta, 'status_combate_pt.png'), Wp * 2, Hp * 2, (x, y) => pan[Math.floor(y / 2) * Wp + Math.floor(x / 2)]);

  // Previa Grimorio (2x escala)
  const gW = 8 * 48, gH = 9 * 20;
  const gr = new Int16Array(gW * gH).fill(-1);
  for (let c = 0; c < 8; c++) {
    const s = novos.get(28 + c);
    for (let r = 0; r < 9; r++) {
      const q = lerQuadro(s, r);
      for (let y = 0; y < q.h; y++) for (let x = 0; x < q.w; x++) gr[(r * 20 + y) * gW + c * 48 + x] = q.im[y * q.w + x];
    }
  }
  escreverPng(path.join(pasta, 'grimorio_pt.png'), gW * 2, gH * 2, (x, y) => gr[Math.floor(y / 2) * gW + Math.floor(x / 2)]);
}
