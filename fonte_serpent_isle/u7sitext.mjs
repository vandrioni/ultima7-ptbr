// Gera patch\text.flx para o Serpent Isle preservando todas as 2700 entradas de STATIC\TEXT.FLX
// (sem truncar em 0x600 como o u7trad.exe nomes faria no BG), aplicando o dicionario
// base do Black Gate (nomes.dic) + traducoes especificas do Serpent Isle (ex.: Ninth = Nono).
// Uso: node u7sitext.mjs   (na pasta traducao do Serpent Isle)
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const JOGO = path.resolve(AQUI, '..');
const ORIG = path.join(JOGO, 'STATIC', 'TEXT.FLX');
const SAIDA = path.join(JOGO, 'patch', 'text.flx');
const BG_DIC = path.resolve(JOGO, '..', 'Ultima_7_-_Black_Gate_Plus_Addon-IND', 'traducao', 'pt', 'nomes.dic');

const dic = new Map();
if (fs.existsSync(BG_DIC)) {
  for (const linha of fs.readFileSync(BG_DIC, 'utf8').split(/\r?\n/)) {
    if (!linha) continue;
    const bar = linha.indexOf('|');
    if (bar < 0) continue;
    dic.set(linha.slice(0, bar), linha.slice(bar + 1));
  }
}

// Acrescimos/sobrescritas proprios do Serpent Isle (ex.: Nono Circulo no grimorio)
const SI_EXTRAS = {
  Ninth: 'Nono',
  Circle: 'Círculo',
  First: 'Primeiro',
  Second: 'Segundo',
  Third: 'Terceiro',
  Fourth: 'Quarto',
  Fifth: 'Quinto',
  Sixth: 'Sexto',
  Seventh: 'Sétimo',
  Eighth: 'Oitavo',
};
for (const [en, pt] of Object.entries(SI_EXTRAS)) dic.set(en, pt);

// Traducoes por indice (nomes_si.txt): itens e frases que so existem no Serpent Isle. Vencem o dicionario.
const porIndice = new Map();
for (const linha of fs.readFileSync(path.join(AQUI, 'nomes_si.txt'), 'utf8').replace(/^﻿/, '').split(/\r?\n/)) {
  if (!linha || linha[0] === '#') continue;
  const bar = linha.indexOf('|');
  const i = parseInt(linha.slice(0, bar), 16);
  if (porIndice.has(i)) throw new Error('indice repetido em nomes_si.txt: ' + linha);
  porIndice.set(i, linha.slice(bar + 1));
}

const orig = fs.readFileSync(ORIG);
const n = orig.readUInt32LE(0x54);
const cab = Buffer.from(orig.subarray(0, 0x80));
const tab = Buffer.alloc(8 * n);
const blocos = [];
let pos = 0x80 + 8 * n;
let traduzidas = 0, naoVazias = 0;

for (let i = 0; i < n; i++) {
  const off = orig.readUInt32LE(0x80 + 8 * i);
  const len = orig.readUInt32LE(0x84 + 8 * i);
  let dado;
  if (!len || !off) {
    dado = Buffer.alloc(0);
  } else {
    const s = orig.subarray(off, off + len).toString('latin1').replace(/\0+$/, '');
    if (s.length) naoVazias++;
    const chave = s.trim();
    const tr = porIndice.has(i) ? porIndice.get(i) : dic.get(chave);
    if (tr !== undefined) {
      traduzidas++;
      dado = Buffer.from(tr + '\0', 'latin1');
    } else {
      dado = Buffer.from(orig.subarray(off, off + len));
    }
  }
  tab.writeUInt32LE(dado.length ? pos : 0, 8 * i);
  tab.writeUInt32LE(dado.length, 8 * i + 4);
  blocos.push(dado);
  pos += dado.length;
}

fs.mkdirSync(path.dirname(SAIDA), { recursive: true });
fs.writeFileSync(SAIDA, Buffer.concat([cab, tab, ...blocos]));
console.log(`patch/text.flx: ${n} entradas (${naoVazias} nao vazias), ${traduzidas} traduzidas, ${pos} bytes`);
