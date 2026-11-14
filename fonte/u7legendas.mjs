// Legendas para as falas faladas do Guardiao (U7VOICE.FLX).
// As falas passam pelas funcoes 0940 (intrinseco 0x74) e 0941 (intrinseco 0x8f, usada so na cena do
// Portal Negro: "Stop the Avatar! I will come through..."). Elas tocam a voz e, so quando a voz falha,
// chamam a 0614, que mostra o rosto do Guardiao com o texto da fala (ja traduzido). Aqui as duas passam
// a chamar a 0614 sempre: primeiro a voz com o rosto, e depois de um clique o texto, com a voz tocando.
// Rode depois do "u7trad build" (que regrava o patch\usecode); pode rodar antes ou depois do u7runas.
// A 0941 passa a usar o intrinseco 0x74, que nao espera a voz acabar: a legenda aparece junto com a fala.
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
// Codigo original (igual nas duas, menos o intrinseco II):
//   08 PUSH arg; 0b INTR II (fala); 0f NOT; 10 JNE +9 (voz ok: pula o texto)
//   13 PUSHI 0; 16 CALL 0614 (texto); 19 JMP +4 (pula close_gumps); 1c INTRV close_gumps; 20 RET
const novas = [[0x940, '74'], [0x941, '8f']].map(([id, intr]) => {
  const orig = estatico.find(f => f.id === id);
  const esperado = '21000038' + intr + '000110050900' + '1f000047140606040039' + '7e000025';
  if (orig.rest.subarray(8).toString('hex') !== esperado) throw new Error(id.toString(16) + ' diferente do esperado');
  const rest = Buffer.from(orig.rest);
  rest.writeInt16LE(0, 0x11); // o texto aparece sempre, com ou sem voz
  rest.writeInt16LE(0, 0x1a); // e depois fecha as janelas abertas, como o original fazia apos a voz
  // 0x8f espera a voz acabar antes de seguir (legenda so depois da fala); 0x74 toca sem esperar.
  rest.writeUInt16LE(0x74, 0x0c);
  return { id, data: orig.data, rest };
});

const arq = path.join(JOGO, 'patch', 'usecode');
// 02D9 foi alterada por uma versao anterior deste script; volta ao original tirando-a do patch.
const ids = new Set([0x940, 0x941, 0x2d9]);
const lista = lerFuncoes(fs.readFileSync(arq)).filter(f => !ids.has(f.id));
lista.push(...novas); lista.sort((a, b) => a.id - b.id);
fs.writeFileSync(arq, Buffer.concat(lista.map(gravarFuncao)));
console.log('0940 e 0941: falas do Guardiao com legenda; patch/usecode com', lista.length, 'funcoes');
