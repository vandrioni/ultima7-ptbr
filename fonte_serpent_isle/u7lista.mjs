// Lista os textos de funcoes do Serpent Isle numerados como o u7trad espera em pt\*.txt ("FUNCAO|linha|texto"):
// a linha conta os textos da funcao na ordem do si_todos.tsv. Mostra o tipo (fala, chave, outro) para ajudar.
// Uso: node u7lista.mjs 0401 0402 ...
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const pedidas = new Set(process.argv.slice(2).map(x => x.toUpperCase().padStart(4, '0')));
const cont = new Map();
for (const l of fs.readFileSync(path.join(AQUI, 'si_todos.tsv'), 'utf8').replace(/^﻿/, '').split(/\r?\n/).slice(1)) {
  if (!l) continue;
  const c = l.split('\t'), n = (cont.get(c[0]) || 0) + 1; cont.set(c[0], n);
  if (pedidas.has(c[0])) console.log(`${c[0]}|${n}|${c[1]}|${c[3]}`);
}
