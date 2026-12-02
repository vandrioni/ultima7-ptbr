// Legendas para as falas com voz do Serpent Isle (SISPEECH.SPC): serpentes, Batlin, Dupre, Gwenno...
// Todas passam pela funcao 0922, que toca a voz (intrinseco 0x8a) e, so quando a voz falha, chama a 0614,
// que mostra o texto da fala (ja traduzido em pt\gerais_05_07.txt). Aqui a 0922 passa a chamar a 0614
// sempre: a voz em ingles toca e o texto em portugues aparece junto. Mesma ideia do u7legendas do BG.
// Rode depois do "u7trad build" (que regrava o patch\usecode); pode rodar antes ou depois do u7runas.
// Uso: node u7legendas.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), JOGO = path.resolve(AQUI, '..');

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
  const c = Buffer.alloc(6);
  c.writeUInt16LE(f.id, 0); c.writeUInt16LE(2 + f.data.length + f.rest.length, 2); c.writeUInt16LE(f.data.length, 4);
  return Buffer.concat([c, f.data, f.rest]);
}

const estatico = lerFuncoes(fs.readFileSync(path.join(JOGO, 'STATIC', 'USECODE')));
// Codigo original da 0922:
//   08 PUSH arg; 0b INTR 0x8a (voz); 0f NOT; 10 JNE +9 (voz ok: pula o texto)
//   13 PUSHI 0; 16 CALL 0614 (texto); 19 JMP +4 (pula close_gumps); 1c INTRV 0x98 close_gumps; 20 RET
const orig = estatico.find(f => f.id === 0x922);
const esperado = '210000388a000110050900' + '1f0000471406060400' + '3998000025';
if (!orig || orig.rest.subarray(8).toString('hex') !== esperado) throw new Error('0922 diferente do esperado');
const rest = Buffer.from(orig.rest);
rest.writeInt16LE(0, 0x11); // o texto aparece sempre, com ou sem voz
rest.writeInt16LE(0, 0x1a); // e depois fecha as janelas abertas, como o original fazia apos a voz
const nova = { id: 0x922, data: orig.data, rest };

const arq = path.join(JOGO, 'patch', 'usecode');
const lista = lerFuncoes(fs.readFileSync(arq)).filter(f => f.id !== 0x922);
lista.push(nova); lista.sort((a, b) => a.id - b.id);
fs.writeFileSync(arq, Buffer.concat(lista.map(gravarFuncao)));
console.log('0922: falas com voz com legenda; patch/usecode com', lista.length, 'funcoes');
