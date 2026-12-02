// Leva as traducoes do Exult PtBr (antes aplicadas no executavel pelo u7exe.mjs) para o codigo-fonte.
// Le os pares ingles -> portugues de traducao\exult\opcoes_pt.txt e da lista TEXTOS abaixo (tela de salvar,
// menu inicial) e troca o literal C++ "ingles" por "portugues" (em Latin-1, com escapes \xNN) nos arquivos
// de interface. Uso: node traduzir_fonte.mjs [--gravar]   (sem --gravar so mostra onde cada texto aparece)
import fs from 'node:fs';
import path from 'node:path';

const FONTE = 'C:/Games/Ultima/exult_src/exult';
const BG = 'C:/Games/Ultima/Ultima_7_-_Black_Gate_Plus_Addon-IND/traducao';
const GRAVAR = process.argv.includes('--gravar');

// Mesmas trocas do u7exe.mjs (tela de salvar e menu inicial do Exult).
const TEXTOS = [
  ['Quick Save', 'Rápido'], ['Empty Slot', 'Vazio'], ['\\nFile: ', '\\nArq.: '], ['Unreadable', 'Ilegível'],
  ['Savegame', 'Salvo'], ['No Info', 'Sem dados'], ['SAVE', 'SALVAR'], ['LOAD', 'ABRIR'], ['DELETE', 'APAGAR'],
  ['Okay to write over existing saved game?', 'Gravar por cima do jogo salvo?'],
  ['Okay to delete saved game?', 'Apagar o jogo salvo?'], ['CANCEL', 'CANCELAR'],
  ['Feb', 'Fev'], ['March', 'Mar'], ['April', 'Abr'], ['May', 'Mai'], ['June', 'Jun'], ['July', 'Jul'],
  ['Aug', 'Ago'], ['Sept', 'Set'], ['Oct', 'Out'], ['Dec', 'Dez'],
  ['SHOW MODS', 'VER MODS'], ['SETUP', 'OPCOES'], ['CREDITS', 'CREDITOS'], ['QUOTES', 'FRASES'], ['EXIT', 'SAIR'],
  ['You must start a new game first.', 'Comece um jogo novo primeiro.'], ['Press ESC to return.', 'Tecle ESC para voltar.'],
];
const opcoes = fs.readFileSync(path.join(BG, 'exult', 'opcoes_pt.txt'), 'utf8').split(/\r?\n/)
  .filter(l => l.trim() && !l.startsWith('#')).map(l => { const [, en, pt] = l.split('|'); return [en, pt]; })
  .filter(([en, pt]) => en !== pt);
const pares = new Map();
for (const [en, pt] of [...TEXTOS, ...opcoes]) pares.set(en, pt);

// Literal C++: aspas, com \n como escrito no arquivo de opcoes (ja vem como "\n" literal de 2 caracteres).
const literal = s => '"' + s.replace(/"/g, '\\"') + '"';
const latin1 = s => {
  // Caracteres fora de ASCII viram "\xNN" seguidos de "" para o proximo caractere nao entrar no escape.
  let r = '"';
  for (const ch of s) {
    const c = ch.codePointAt(0);
    if (c < 128) r += ch === '"' ? '\\"' : ch;
    else r += '\\x' + c.toString(16) + '""';
  }
  return (r + '"').replace(/""$/, '"').replace(/"""$/, '"');
};

const ARQS = ['exultmenu.cc', 'game.cc', 'gumps', 'gamemgr/bggame.cc', 'gamemgr/sigame.cc', 'keyactions.cc', 'menulist.cc', 'exult.cc'];
const lista = [];
for (const a of ARQS) {
  const p = path.join(FONTE, a);
  if (fs.statSync(p).isDirectory()) for (const f of fs.readdirSync(p)) { if (f.endsWith('.cc') || f.endsWith('.h')) lista.push(path.join(p, f)); }
  else lista.push(p);
}
const conteudo = new Map(lista.map(f => [f, fs.readFileSync(f, 'latin1')]));
let total = 0;
const faltam = [];
for (const [en, pt] of pares) {
  const lit = literal(en);
  const onde = [];
  for (const [f, t] of conteudo) {
    let n = 0, i = -1;
    while ((i = t.indexOf(lit, i + 1)) >= 0) n++;
    if (n) onde.push(`${path.relative(FONTE, f)}x${n}`);
  }
  if (!onde.length) { faltam.push(en); continue; }
  total += onde.length;
  if (!GRAVAR) console.log(`${JSON.stringify(en)} -> ${JSON.stringify(pt)}: ${onde.join(', ')}`);
  if (GRAVAR) for (const [f, t] of conteudo) conteudo.set(f, t.split(lit).join(latin1(pt)));
}
console.log(`${pares.size} textos; ${pares.size - faltam.length} achados; nao achados: ${faltam.length}`);
for (const f of faltam) console.log('  FALTA', JSON.stringify(f));
if (GRAVAR) for (const [f, t] of conteudo) { const o = fs.readFileSync(f, 'latin1'); if (o !== t) fs.writeFileSync(f, t, 'latin1'); }
