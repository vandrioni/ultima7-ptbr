// Creditos, frases e rotulos da tela inicial do Exult no Relit PtBr, com acentos.
//   node u7frases_relit.mjs            (grava em C:\Games\Ultima\relit_src\data; depois compilar)
// Textos: exult\creditos_relit.txt e exult\frases_relit.txt (UTF-8). A fonte da tela inicial (font.shp e fonton.shp)
// tem acentos nos quadros 1 a 31, mas as maiusculas sao espremidas e faltam "a" e "o" com til: sao desenhados aqui.
// O Exult.exe confere a soma do exult.flx: depois de compilar, instalar os dois juntos.
import fs from 'node:fs';
const D = 'C:/Games/Ultima/relit_src/data/', T = new URL('exult/', import.meta.url);
const Q = { 'Ç': 1, 'ü': 2, 'é': 3, 'â': 4, 'à': 6, 'ç': 7, 'ê': 8, 'Ê': 9, 'É': 0x12, 'ô': 0x13, 'á': 0x19, 'Á': 0x1A, 'í': 0x1D, 'ó': 0x1E, 'ú': 0x1F,
  'Ó': 0x83, 'Ú': 0x84, 'ã': 0x87, 'õ': 0x88, 'Ã': 0x89, 'Õ': 0x8A };
const cod = s => Buffer.from([...s].map(c => { const v = Q[c] ?? c.charCodeAt(0); if (v > 126 && !Q[c]) throw new Error('sem letra: ' + c); return v; }));
const bin = f => fs.readFileSync(D + f);
for (const [de, para] of [['creditos_relit.txt', 'credits.txt'], ['frases_relit.txt', 'quotes.txt']])
  fs.writeFileSync(D + para, cod(fs.readFileSync(new URL(de, T), 'utf8').replace(/\r?\n/g, '\r\n')));

function quadro(s, f) {
  const o = s.readUInt32LE(4 + 4 * f); const [xr, xl, ya, yb] = [0, 2, 4, 6].map(k => s.readInt16LE(o + k)); let p = o + 8; const px = new Map();
  for (;;) {
    const l = s.readUInt16LE(p); p += 2; if (!l) break; let x = s.readInt16LE(p); const y = s.readInt16LE(p + 2), fim = x + (l >> 1); p += 4;
    const por = v => px.set(x++ + ',' + y, v);
    if (!(l & 1)) while (x < fim) por(s[p++]);
    else while (x < fim) { const b = s[p++]; if (b & 1) { const v = s[p++]; for (let i = b >> 1; i--;) por(v); } else for (let i = b >> 1; i--;) por(s[p++]); }
  }
  return { xr, xl, ya, yb, px };
}
function gravar({ xr, xl, ya, yb, px }) {
  const b = []; const w = v => b.push(v & 255, (v >> 8) & 255); [xr, xl, ya, yb].forEach(w);
  for (let y = -ya; y <= yb; y++) for (let x = -xl; x <= xr; x++) { if (!px.has(x + ',' + y)) continue; const r = []; const x0 = x; while (px.has(x + ',' + y)) r.push(px.get(x++ + ',' + y)); w(r.length << 1); w(x0); w(y); b.push(...r); }
  w(0); return Buffer.from(b);
}
for (const arq of ['fonts/font.shp', 'fonts/fonton.shp']) {
  const s = bin(arq), nf = (s.readUInt32LE(4) - 4) / 4, q = [];
  for (let f = 0; f < nf; f++) q.push(s.subarray(s.readUInt32LE(4 + 4 * f), f + 1 < nf ? s.readUInt32LE(8 + 4 * f) : s.length));
  const til = quadro(s, 130), agudo = quadro(s, 0x1E), circ = quadro(s, 8);    // n~, o' e e^ (quadros que nao mudam): as linhas -7 e -6 sao o acento
  // Letra com o acento em cima. As minusculas deixam as linhas -7 e -6 livres; nas maiusculas ele sobe duas linhas.
  const novo = (letra, ac) => {
    const L = quadro(s, letra.charCodeAt(0)), px = new Map(L.px), sobe = letra < 'a' ? 2 : 0;
    for (const [k, v] of ac.px) { const [x, y] = k.split(',').map(Number); if (y <= -6) px.set(x + ',' + (y - sobe), v); }
    return gravar({ xr: L.xr, xl: L.xl, ya: 7 + sobe, yb: L.yb, px });
  };
  q[0x87] = novo('a', til); q[0x88] = novo('o', til); q[0x89] = novo('A', til); q[0x8A] = novo('O', til);
  q[0x12] = novo('E', agudo); q[0x1A] = novo('A', agudo); q[0x83] = novo('O', agudo); q[0x84] = novo('U', agudo); q[9] = novo('E', circ);
  const C = quadro(s, 67), cor = C.px.get('2,-7'); C.px.set('3,1', cor); C.px.set('2,2', cor); q[1] = gravar({ ...C, yb: 2 });    // C com cedilha
  const I = quadro(s, 105), topo = I.px.get('0,-7'); ['0,-7', '1,-7', '0,-6', '1,-6'].forEach(k => I.px.delete(k));    // i estreito, com acento no lugar do pingo
  I.px.set('1,-7', topo); I.px.set('0,-6', topo); q[0x1D] = gravar(I);
  const cab = Buffer.alloc(4 + 4 * nf); let p = cab.length; q.forEach((b, i) => { cab.writeUInt32LE(p, 4 + 4 * i); p += b.length; }); cab.writeUInt32LE(p, 0);
  fs.writeFileSync(D + arq, Buffer.concat([cab, ...q]));
}
// Rotulos da tela inicial (so ela usa estas mensagens).
let m = bin('exultmsg.txt').toString('latin1');
for (const [id, t] of [['0x6B2', 'PRÓXIMA'], ['0x6B3', 'ÚLTIMA'], ['0x6B5', 'OPÇÕES'], ['0x6B6', 'CRÉDITOS']]) { const r = new RegExp('^' + id + ':[^\\r\\n]*', 'm'); if (!r.test(m)) throw new Error(id); m = m.replace(r, () => id + ':' + cod(t).toString('latin1')); }
fs.writeFileSync(D + 'exultmsg.txt', m, 'latin1');
console.log('gravado em', D);
