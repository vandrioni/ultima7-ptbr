// Cria C:\Games\Ultima\Exult_pt: copia do Exult 1.12.1 com a tela de salvar em portugues.
// O Exult original nao e tocado. Os textos ficam no executavel, entao aqui so mudam textos,
// ponteiros para textos e os numeros gravados junto deles (tamanho do texto e coluna do botao).
// Toda alteracao confere antes o byte original e para com erro se o executavel for outro.
// Uso: node u7exe.mjs
import fs from 'node:fs';
import path from 'node:path';

const ORIGEM = 'C:/Program Files/Exult', DESTINO = 'C:/Games/Ultima/Exult_pt';
const exe = fs.readFileSync(path.join(ORIGEM, 'Exult.exe'));
const pe = exe.readUInt32LE(0x3c), nsec = exe.readUInt16LE(pe + 6), optsz = exe.readUInt16LE(pe + 20);
const secs = [];
for (let i = 0; i < nsec; i++) { const s = pe + 24 + optsz + 40 * i; secs.push({ name: exe.subarray(s, s + 8).toString().replace(/\0.*/, ''), va: exe.readUInt32LE(s + 12), rs: exe.readUInt32LE(s + 16), raw: exe.readUInt32LE(s + 20) }); }
const off = r => { for (const s of secs) if (r >= s.va && r < s.va + s.rs) return s.raw + r - s.va; throw new Error('endereco ' + r.toString(16)); };
const texto = secs.find(s => s.name === '.text');
const original = rva => { const o = off(rva); return exe.subarray(o, exe.indexOf(0, o)).toString('latin1'); };

// Textos: endereco, original, novo e os LEA que o usam (so importam se o novo for maior que o original).
const TEXTOS = [
  [0x48a980, 'Quick Save', 'Rápido', [0x150b4d]],
  [0x48a98b, 'Empty Slot', 'Vazio', [0x150ce0]],
  [0x48a996, 'st', '', []], [0x48a999, 'nd', '', []], [0x48a99c, 'th', '', []], [0x48a99f, 'rd', '', []],
  [0x48a9a2, '\nFile: ', '\nArq.: ', []],
  [0x48a9aa, 'Unreadable', 'Ilegível', [0x15156e, 0x151597]],
  [0x48a9b5, 'Savegame', 'Salvo', [0x1515bc, 0x1515e4]],
  [0x48a9be, 'No Info', 'Sem dados', [0x1514ee, 0x15151a]],
  [0x48a9c6, 'SAVE', 'SALVAR', [0x151d1b, 0x15235f, 0x152d3c]],
  [0x48a9cb, 'LOAD', 'ABRIR', [0x152468]],
  [0x48a9d0, 'DELETE', 'APAGAR', [0x152546]],
  [0x4897c0, 'Okay to write over existing saved game?', 'Gravar por cima do jogo salvo?', [0x13d30a]],
  [0x48aa48, 'Okay to write over existing saved game?', 'Gravar por cima do jogo salvo?', [0x153db4]],
  [0x48aa8c, 'Okay to delete saved game?', 'Apagar o jogo salvo?', [0x153fe9]],
  [0x48aace, 'CANCEL', 'CANCELAR', [0x154494]],
  [0x48aad5, 'Jan', 'Jan', []], [0x48aad9, 'Feb', 'Fev', []], [0x48aadd, 'March', 'Mar', []], [0x48aae3, 'April', 'Abr', []],
  [0x48aae9, 'May', 'Mai', []], [0x48aaed, 'June', 'Jun', []], [0x48aaf2, 'July', 'Jul', []], [0x48aaf7, 'Aug', 'Ago', []],
  [0x48aafb, 'Sept', 'Set', []], [0x48ab00, 'Oct', 'Out', []], [0x48ab04, 'Nov', 'Nov', []], [0x48ab08, 'Dec', 'Dez', []],
  [0x472855, 'SHOW MODS', 'VER MODS', []], // tela inicial do Exult (a fonte dela nao tem acentos)
  [0x48ab20, 'Avatar: %s\nExp: %i  Hp: %i\nStr: %i  Dxt: %i\nInt: %i  Trn: %i\n\nGame Day: %i\nGame Time: %02i:%02i\n\nSave Count: %i\nDate: %i%s %s %04i\nTime: %02i:%02i',
    'Avatar: %s\nExp: %i  Vida: %i\nFor: %i  Des: %i\nInt: %i  Tre: %i\n\nDia: %i\nHora: %02i:%02i\n\nSalvos: %i\nData: %i%s %s %04i\nHora: %02i:%02i', [0x15119d]],
];
// Textos vizinhos regravados juntos, em sequencia, a partir do endereco do primeiro:
// o espaco dos dois somados comporta as frases em portugues mesmo quando uma fica maior.
// [endereco, original, novo, LEA que o usa]
const SEQUENCIA = [
  [0x472a70, 'You must start a new game first.', 'Comece um jogo novo primeiro.', 0x57290], // menu: "Continuar" sem jogo
  [0x472a91, 'Press ESC to return.', 'Tecle ESC para voltar.', 0x572be],
];
// Botoes de baixo da tela inicial do Exult: os textos sao vizinhos e o codigo os acha por uma tabela de
// ponteiros (8 bytes, endereco absoluto). Regravados em sequencia; os bytes zerados depois de EXIT, ate a
// tabela, sao alinhamento e entram no espaco. Sem acentos: a fonte dessa tela nao tem.
const IMAGEM = exe.readBigUInt64LE(pe + 24 + 24);
const MENU = { inicio: 0x47293c, fim: 0x472960, tabela: 0x472960, textos: [
  ['SETUP', 'OPCOES'], ['CREDITS', 'CREDITOS'], ['QUOTES', 'FRASES'], ['EXIT', 'SAIR'],
] };
// Numeros junto de cada botao. O texto do botao e passado com tamanho fixo no codigo.
// [LEA do texto, tamanho antigo, tamanho novo, coluna antiga, coluna nova]
const BOTOES = [
  [0x151d1b, 4, 6, 2, 1], [0x15235f, 4, 6, 2, 1], [0x152d3c, 4, 6, 2, 1], // SALVAR ganha 1 coluna a esquerda
  [0x152468, 4, 5, 46, 48], // ABRIR anda 2 colunas para dar lugar a SALVAR
  [0x154494, 6, 8, null, null],
];

const novo = Buffer.from(exe);
// Nenhum codigo pode apontar para o meio de um texto que vai mudar.
const faixas = [...TEXTOS, ...SEQUENCIA].map(([a, en]) => [a, a + en.length + 1]);
for (let f = texto.raw; f < texto.raw + texto.rs - 7; f++) {
  if (exe[f + 1] !== 0x8d || (exe[f + 2] & 0xc7) !== 5) continue;
  const alvo = texto.va + f - texto.raw + 7 + exe.readInt32LE(f + 3);
  for (const [a, b] of faixas) if (alvo > a && alvo < b) throw new Error('referencia ao meio do texto em ' + (texto.va + f - texto.raw).toString(16));
}

// Grava primeiro o que cabe; a sobra vira espaco para os textos maiores.
// Os 19 bytes zerados entre "Dec" e o texto do painel sao so alinhamento.
for (let i = 0x48ab0c; i < 0x48ab20; i++) if (exe[off(i)]) throw new Error('alinhamento nao zerado');
const sobras = [{ rva: 0x48ab0d, livre: 19 }], maiores = [];
for (const [rva, en, pt, leas] of TEXTOS) {
  if (original(rva) !== en) throw new Error(`texto inesperado em ${rva.toString(16)}: ${original(rva)}`);
  const o = off(rva), cap = en.length + 1, b = Buffer.from(pt + '\0', 'latin1');
  if (b.length > cap) { maiores.push([rva, pt, leas]); continue; }
  novo.fill(0, o, o + cap); b.copy(novo, o);
  if (cap - b.length >= 2) sobras.push({ rva: rva + b.length + 1, livre: cap - b.length - 1 });
}
for (const [rva, pt, leas] of maiores) {
  const b = Buffer.from(pt + '\0', 'latin1'), s = sobras.find(x => x.livre >= b.length);
  if (!s) throw new Error('sem espaco para ' + pt);
  b.copy(novo, off(s.rva));
  for (const lea of leas) {
    const lo = off(lea);
    if (lea + 7 + exe.readInt32LE(lo + 3) !== rva) throw new Error('LEA inesperado em ' + lea.toString(16));
    novo.writeInt32LE(s.rva - (lea + 7), lo + 3);
  }
  s.rva += b.length; s.livre -= b.length;
}
{
  let pos = SEQUENCIA[0][0];
  const fim = SEQUENCIA.at(-1)[0] + SEQUENCIA.at(-1)[1].length + 1;
  for (const [rva, en, pt, lea] of SEQUENCIA) {
    if (original(rva) !== en) throw new Error(`texto inesperado em ${rva.toString(16)}: ${original(rva)}`);
    const lo = off(lea);
    if (lea + 7 + exe.readInt32LE(lo + 3) !== rva) throw new Error('LEA inesperado em ' + lea.toString(16));
  }
  for (let i = 1; i < SEQUENCIA.length; i++) // os textos precisam ser vizinhos
    if (SEQUENCIA[i][0] !== SEQUENCIA[i - 1][0] + SEQUENCIA[i - 1][1].length + 1) throw new Error('textos nao vizinhos');
  novo.fill(0, off(pos), off(fim));
  for (const [, , pt, lea] of SEQUENCIA) {
    const b = Buffer.from(pt + '\0', 'latin1');
    if (pos + b.length > fim) throw new Error('sem espaco para ' + pt);
    b.copy(novo, off(pos));
    novo.writeInt32LE(pos - (lea + 7), off(lea) + 3);
    pos += b.length;
  }
}
{
  const { inicio, fim, tabela, textos } = MENU;
  let a = inicio;
  textos.forEach(([en], i) => {
    if (original(a) !== en) throw new Error('texto inesperado no menu: ' + original(a));
    if (exe.readBigUInt64LE(off(tabela) + 8 * i) !== IMAGEM + BigInt(a)) throw new Error('tabela do menu inesperada');
    a += en.length + 1;
  });
  for (let i = a; i < fim; i++) if (exe[off(i)]) throw new Error('fim do menu nao zerado');
  novo.fill(0, off(inicio), off(fim));
  let pos = inicio;
  textos.forEach(([, pt], i) => {
    const b = Buffer.from(pt + '\0', 'latin1');
    if (pos + b.length > fim) throw new Error('sem espaco para ' + pt);
    b.copy(novo, off(pos));
    novo.writeBigUInt64LE(IMAGEM + BigInt(pos), off(tabela) + 8 * i);
    pos += b.length;
  });
}
// "Quick Save" e "File: " tambem existem como numeros de 8 bytes dentro do codigo.
const imediato = (rva, en, pt) => {
  const o = off(rva), a = Buffer.alloc(8), b = Buffer.alloc(8);
  a.write(en, 'latin1'); b.write(pt, 'latin1');
  if (!exe.subarray(o, o + 8).equals(a)) throw new Error('imediato inesperado: ' + en);
  b.copy(novo, o);
};
imediato(0x1522e5, 'Quick Sa', 'Rápido');
imediato(0x1513a2, 'File: ', 'Arq.: ');

for (const [lea, t0, t1, c0, c1] of BOTOES) {
  const lo = off(lea);
  const achar = (padrao, de, ate) => { const r = []; for (let i = lo + de; i < lo + ate; i++) if (exe.subarray(i, i + padrao.length).equals(padrao)) r.push(i); return r; };
  const tam = []; for (let i = lo; i < lo + 90; i++) if (exe[i] === 0x48 && exe[i + 1] === 0xc7 && exe[i + 2] === 0x44 && exe[i + 3] === 0x24 && exe.readUInt32LE(i + 5) === t0) tam.push(i + 5);
  if (tam.length !== 1) throw new Error('tamanho do botao em ' + lea.toString(16) + ': ' + tam.length);
  novo.writeUInt32LE(t1, tam[0]);
  if (c0 === null) continue;
  const p = Buffer.from([0x41, 0xb9, c0, 0, 0, 0]), col = achar(p, -40, 40);
  if (col.length !== 1) throw new Error('coluna do botao em ' + lea.toString(16) + ': ' + col.length);
  novo[col[0] + 2] = c1;
}

// Creditos e frases do Exult (tela inicial): ficam em data/exult.flx, entradas 1 e 0. O Exult confere o
// checksum desse arquivo ao abrir; como a copia traduzida muda o arquivo, a conferencia do exult.flx
// (cmp eax, 9ea4d6cc / je) vira salto direto. As de exult_bg.flx e exult_si.flx continuam valendo.
{
  const crc = 0x4e187, o = off(crc), esperado = Buffer.from('3dccd6a49e0f84', 'hex');
  if (!exe.subarray(o, o + 7).equals(esperado)) throw new Error('conferencia do exult.flx diferente do esperado');
  novo[o + 5] = 0x90; novo[o + 6] = 0xe9; // je rel32 (6 bytes) -> nop + jmp rel32, mesmo destino
}
// O Exult_pt le data/ex_pt.flx no lugar de data/exult.flx (nome de mesmo tamanho: o codigo guarda o fim
// do texto). Assim o exult.flx original fica intacto e o Exult normal, na mesma pasta, continua valendo.
const ARQ_FLX = 'ex_pt.flx';
{
  const de = Buffer.from('<DATA>/exult.flx\0', 'latin1'), para = Buffer.from('<DATA>/' + ARQ_FLX + '\0', 'latin1');
  if (de.length !== para.length) throw new Error('nome do flx com tamanho diferente');
  let i = -1, n = 0;
  while ((i = exe.indexOf(de, i + 1)) >= 0) { if (exe[i - 1] === 0) { para.copy(novo, i); n++; } }
  if (n !== 9) throw new Error('esperava 9 caminhos <DATA>/exult.flx, achei ' + n);
}

// Telas de opcoes (traducao\exult\opcoes_pt.txt). Os textos traduzidos vao para uma secao nova, ".ptbr",
// no fim do executavel; cada referencia ao texto original passa a apontar para ela:
// - LEA reg,[rip+x] no codigo (rotulos e botoes, passados como const char*);
// - ponteiros absolutos de 8 bytes nas tabelas das listas de escolhas (std::vector<std::string> {"No","Yes"}).
// Os ponteiros absolutos ja tem entrada no .reloc; como a relocacao so soma o deslocamento da imagem,
// trocar o valor continua valendo. Referencia ao meio do texto, ou texto sem referencia, para com erro.
let saida = novo;
{
  const AQUI2 = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'));
  const linhas = fs.readFileSync(path.join(AQUI2, 'exult', 'opcoes_pt.txt'), 'utf8').split(/\r?\n/)
    .filter(l => l.trim() && !l.startsWith('#'))
    .map(l => { const [a, en, pt, tipo] = l.split('|'); return [parseInt(a, 16), en.replace(/\\n/g, '\n'), pt.replace(/\\n/g, '\n'), tipo === 'B']; });
  // Botao: o tamanho do texto vai junto, num "mov qword [rsp+x], tamanho" (48 c7 84 24 disp32 imm32 ou
  // 48 c7 44 24 disp8 imm32) logo depois da referencia. Exige exatamente um por referencia.
  const tamanhoBotao = (f, de, para) => {
    const achados = [];
    for (let i = f + 7; i < f + 7 + 120; i++) {
      if (exe[i] === 0x48 && exe[i + 1] === 0xc7 && exe[i + 2] === 0x84 && exe[i + 3] === 0x24 && exe.readUInt32LE(i + 8) === de) achados.push(i + 8);
      if (exe[i] === 0x48 && exe[i + 1] === 0xc7 && exe[i + 2] === 0x44 && exe[i + 3] === 0x24 && exe.readUInt32LE(i + 5) === de) achados.push(i + 5);
    }
    if (achados.length !== 1) throw new Error(`tamanho do botao perto de ${(texto.va + f - texto.raw).toString(16)}: ${achados.length} candidatos`);
    return achados[0];
  };
  // indice de LEAs rip-relativos e de ponteiros absolutos
  const leas = new Map(), ptrs = new Map();
  for (let f = texto.raw; f < texto.raw + texto.rs - 7; f++) {
    if ((exe[f] === 0x48 || exe[f] === 0x4c) && exe[f + 1] === 0x8d && (exe[f + 2] & 0xc7) === 5) {
      const v = texto.va + f - texto.raw, a = v + 7 + exe.readInt32LE(f + 3);
      if (!leas.has(a)) leas.set(a, []); leas.get(a).push(f);
    }
  }
  for (const s of secs.filter(x => x.name === '.data' || x.name === '.rdata'))
    for (let i = s.raw; i + 8 <= s.raw + s.rs; i += 8) {
      const q = exe.readBigUInt64LE(i) - IMAGEM;
      if (q > 0n && q < 0x600000n) { const a = Number(q); if (!ptrs.has(a)) ptrs.set(a, []); ptrs.get(a).push(i); }
    }
  const opt = pe + 24, secAlign = exe.readUInt32LE(opt + 32), fileAlign = exe.readUInt32LE(opt + 36);
  const alinhar = (v, a) => Math.ceil(v / a) * a;
  const ultima = secs.reduce((m, s) => Math.max(m, s.va + exe.readUInt32LE(pe + 24 + optsz + 40 * secs.indexOf(s) + 8)), 0);
  const novaVA = alinhar(ultima, secAlign), novaRaw = alinhar(exe.length, fileAlign);
  const dados = []; let tam = 0, trocas = 0;
  for (const [rva, en, pt, botao] of linhas) {
    if (original(rva) !== en) throw new Error(`opcoes: texto inesperado em ${rva.toString(16)}: ${JSON.stringify(original(rva))}`);
    if (en === pt) continue;
    for (let k = 1; k <= en.length; k++) if (leas.has(rva + k) || ptrs.has(rva + k)) throw new Error('opcoes: referencia ao meio de ' + JSON.stringify(en));
    // Texto colado no fim de uma tabela de ponteiros: o LEA para esse endereco e o "fim da tabela"
    // (laco sobre a lista de escolhas), nao o texto. Nesses casos so os ponteiros sao trocados.
    const antes = exe.readBigUInt64LE(off(rva) - 8) - IMAGEM, fimDeTabela = antes > 0n && antes < 0x600000n;
    const l = fimDeTabela ? [] : (leas.get(rva) || []), p = ptrs.get(rva) || [];
    if (!l.length && !p.length) throw new Error('opcoes: sem referencia a ' + JSON.stringify(en) + ' em ' + rva.toString(16));
    const destino = novaVA + tam, b = Buffer.from(pt + '\0', 'latin1');
    dados.push(b); tam += b.length;
    if (botao && p.length) throw new Error('botao com ponteiro em tabela: ' + en);
    for (const f of l) {
      const v = texto.va + f - texto.raw; saida.writeInt32LE(destino - (v + 7), f + 3); trocas++;
      if (botao) saida.writeUInt32LE(Buffer.byteLength(pt, 'latin1'), tamanhoBotao(f, Buffer.byteLength(en, 'latin1'), pt));
    }
    for (const i of p) { saida.writeBigUInt64LE(IMAGEM + BigInt(destino), i); trocas++; }
  }
  // Final do Black Gate: as falas "You cannot do that" e "Damn you Avatar" e as telas "The Black Gate is destroyed"
  // e "The Guardian has been stopped" (mensagens 0x515 a 0x518 do Exult, indices 0x115 a 0x118 da lista de mensagens do Exult) sao lidas uma vez antes do laco da animacao, como
  // ponteiro para dentro da lista; durante a animacao esse texto as vezes ja foi liberado e aparece lixo
  // ("audio/midi/chorus/enabled") ou nada. Aqui "mov ecx, id; call get_exult_msg" vira "lea rax, [texto fixo]".
  {
    const msgs = new Map(fs.readFileSync(path.join(AQUI2, 'exult', 'mensagens_pt.txt'), 'utf8').split(/\r?\n/)
      .map(l => l.match(/^0x([0-9a-fA-F]+):(.*)$/)).filter(Boolean).map(m => [parseInt(m[1], 16), m[2]]));
    for (const [rva, id] of [[0x10efc3, 0x115], [0x10f13e, 0x116], [0x10f2f6, 0x117], [0x10f3ea, 0x118]]) {
      const f = off(rva);
      if (exe[f] !== 0xb9 || exe.readUInt32LE(f + 1) !== id || exe[f + 5] !== 0xe8 || rva + 10 + exe.readInt32LE(f + 6) !== 0x1a3d70)
        throw new Error('final: chamada inesperada em ' + rva.toString(16));
      const txt = msgs.get(0x400 + id); if (!txt) throw new Error('final: sem mensagem ' + (0x400 + id).toString(16));
      const destino = novaVA + tam, b = Buffer.from(txt + '\0', 'latin1'); dados.push(b); tam += b.length;
      Buffer.from([0x48, 0x8d, 0x05, 0, 0, 0, 0, 0x0f, 0x1f, 0x00]).copy(saida, f);
      saida.writeInt32LE(destino - (rva + 7), f + 3); trocas++;
    }
  }
  // O defeito acima nao e so do ponteiro guardado: no final, a lista de mensagens do Exult inteira as vezes ja
  // foi liberada (a ultima fala do Guardiao, lida a cada quadro, tambem saia como lixo). Entao a funcao que le
  // essas mensagens (0x1a3d70: mov ecx,ecx; shl rcx,5; add rcx,[lista]; mov rax,[rcx]; ret) passa a pular para
  // um codigo na .ptbr que devolve uma copia fixa das mensagens 0x500-0x5FF (indices 0x100-0x1FF) e, para as
  // outras, faz o mesmo que a original. A tabela guarda distancias relativas (o Exult usa ASLR).
  {
    const F0 = 0x1a3d70, fo = off(F0);
    if (exe.subarray(fo, fo + 17).toString('hex') !== '89c948c1e10548030d03393500488b01c3') throw new Error('funcao de mensagens inesperada');
    const lista = F0 + 13 + exe.readInt32LE(fo + 9);
    const msgs = fs.readFileSync(path.join(AQUI2, 'exult', 'mensagens_pt.txt'), 'utf8').split(/\r?\n/)
      .map(l => l.match(/^0x([0-9a-fA-F]+):(.*)$/)).filter(Boolean).map(m => [parseInt(m[1], 16), m[2]])
      .filter(([id]) => id >= 0x500 && id < 0x600);
    const pos = new Map();
    for (const [id, t] of msgs) { pos.set(id, novaVA + tam); const b = Buffer.from(t + '\0', 'latin1'); dados.push(b); tam += b.length; }
    const pad = (4 - tam % 4) % 4; if (pad) { dados.push(Buffer.alloc(pad)); tam += pad; }
    const T = novaVA + tam, tabela = Buffer.alloc(256 * 4);
    for (const [id, va] of pos) tabela.writeInt32LE(va - T, (id - 0x500) * 4);
    dados.push(tabela); tam += tabela.length;
    const C = novaVA + tam, cod = [];
    const emit = (...b) => cod.push(...b), i32 = v => { const x = Buffer.alloc(4); x.writeInt32LE(v); return [...x]; };
    emit(0x89, 0xc9);                                   // mov ecx, ecx
    emit(0x81, 0xf9, ...i32(0x100)); emit(0x72, 0);     // cmp ecx, 0x100 ; jb original
    const j1 = cod.length - 1;
    emit(0x81, 0xf9, ...i32(0x1ff)); emit(0x77, 0);     // cmp ecx, 0x1ff ; ja original
    const j2 = cod.length - 1;
    emit(0x48, 0x8d, 0x15); const lp = cod.length; emit(0, 0, 0, 0); // lea rdx, [rip+tabela]
    emit(0x48, 0x63, 0x84, 0x8a, ...i32(-0x400));        // movsxd rax, dword [rdx+rcx*4-0x400]
    emit(0x48, 0x85, 0xc0); emit(0x74, 0);              // test rax, rax ; jz original
    const j3 = cod.length - 1;
    emit(0x48, 0x01, 0xd0, 0xc3);                        // add rax, rdx ; ret
    const orig = cod.length;
    emit(0x48, 0xc1, 0xe1, 0x05);                        // shl rcx, 5
    emit(0x48, 0x03, 0x0d); const vp = cod.length; emit(0, 0, 0, 0); // add rcx, [rip+lista]
    emit(0x48, 0x8b, 0x01, 0xc3);                        // mov rax, [rcx] ; ret
    for (const j of [j1, j2, j3]) cod[j] = orig - (j + 1);
    const cb = Buffer.from(cod);
    cb.writeInt32LE(T - (C + lp + 4), lp); cb.writeInt32LE(lista - (C + vp + 4), vp);
    dados.push(cb); tam += cb.length;
    saida[fo] = 0xe9; saida.writeInt32LE(C - (F0 + 5), fo + 1); trocas++;
    console.log(`mensagens do Exult: ${pos.size} copias fixas na .ptbr`);
  }
  // cabecalho da secao nova
  const cab = pe + 24 + optsz + 40 * nsec;
  if (cab + 40 > exe.readUInt32LE(opt + 60)) throw new Error('sem espaco para mais uma secao');
  for (let i = cab; i < cab + 40; i++) if (exe[i]) throw new Error('espaco do cabecalho nao zerado');
  const corpo = Buffer.alloc(alinhar(tam, fileAlign)); let p0 = 0; for (const b of dados) { b.copy(corpo, p0); p0 += b.length; }
  saida = Buffer.concat([saida, Buffer.alloc(novaRaw - saida.length), corpo]);
  saida.write('.ptbr\0\0\0', cab, 'latin1');
  saida.writeUInt32LE(tam, cab + 8); saida.writeUInt32LE(novaVA, cab + 12);
  saida.writeUInt32LE(corpo.length, cab + 16); saida.writeUInt32LE(novaRaw, cab + 20);
  saida.writeUInt32LE(0x60000060, cab + 36); // codigo e dados inicializados, leitura e execucao (sem escrita)
  saida.writeUInt16LE(nsec + 1, pe + 6);
  saida.writeUInt32LE(alinhar(novaVA + tam, secAlign), opt + 56); // SizeOfImage
  saida.writeUInt32LE(exe.readUInt32LE(opt + 8) + corpo.length, opt + 8); // SizeOfInitializedData
  console.log(`opcoes: ${dados.length} textos na secao .ptbr (${tam} bytes), ${trocas} referencias trocadas`);
}

fs.mkdirSync(DESTINO, { recursive: true });
fs.cpSync(ORIGEM, DESTINO, { recursive: true, filter: f => !/[\\/]Exult\.exe$/i.test(f) });
fs.writeFileSync(path.join(DESTINO, 'Exult_pt.exe'), saida);
{
  const AQUI = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'));
  const flx = fs.readFileSync(path.join(ORIGEM, 'data', 'exult.flx'));
  const n = flx.readUInt32LE(0x54), e = [];
  for (let i = 0; i < n; i++) { const a = flx.readUInt32LE(0x80 + i * 8), s = flx.readUInt32LE(0x84 + i * 8); e.push(flx.subarray(a, a + s)); }
  if (!e[0].toString('latin1').startsWith('\\CEXULT QUOTES') || !e[1].toString('latin1').startsWith('\\CEXULT ACKNOWLEDGEMENTS')) throw new Error('exult.flx diferente do esperado');
  const ler = nome => Buffer.from(fs.readFileSync(path.join(AQUI, 'exult', nome), 'utf8').replace(/\r\n/g, '\n'), 'latin1');
  e[0] = ler('frases_pt.txt'); e[1] = ler('creditos_pt.txt');
  // entrada 2: imagem da tela inicial (ankh + EXULT, 2 quadros). O ankh (pixels cinza acima da linha 98)
  // ganha as cores do Brasil como o icone: alca azul, braco amarelo, haste verde, mantendo o brilho.
  // Cada cor vem da paleta do Exult (entrada 3), so entre cores que nao sao cinza.
  {
    const forma = e[2], tot = forma.readUInt32LE(0), nq = (forma.readUInt32LE(4) - 4) / 4;
    const pal = e[3], P = [...Array(256)].map((_, c) => [0, 1, 2].map(k => Math.min(255, pal[(c * 3 + k) * 2] * 4)));
    const perto = (r, g, b) => { let m = 1e9, q = 0; for (let i = 0; i < 256; i++) { const [R, G, B] = P[i]; if (R === G && G === B) continue; const d = (R - r) ** 2 + (G - g) ** 2 + (B - b) ** 2; if (d < m) { m = d; q = i; } } return q; };
    const quadros = [];
    for (let n = 0; n < nq; n++) {
      const a = forma.readUInt32LE(4 + n * 4), fim = n + 1 < nq ? forma.readUInt32LE(8 + n * 4) : tot, f = forma.subarray(a, fim);
      const xr = f.readInt16LE(0), xl = f.readInt16LE(2), yu = f.readInt16LE(4), yd = f.readInt16LE(6), w = xl + xr + 1, h = yu + yd + 1;
      const px = new Int16Array(w * h).fill(-1);
      for (let p = 8; ;) {
        const L = f.readUInt16LE(p); p += 2; if (!L) break;
        let cx = f.readInt16LE(p) + xl; const cy = f.readInt16LE(p + 2) + yu; p += 4; let k = L >> 1;
        if (L & 1) while (k > 0) { const b = f[p++], c = b >> 1; if (b & 1) { const cor = f[p++]; for (let j = 0; j < c; j++) px[cy * w + cx++] = cor; } else for (let j = 0; j < c; j++) px[cy * w + cx++] = f[p++]; k -= c; }
        else for (let j = 0; j < k; j++) px[cy * w + cx++] = f[p++];
      }
      if (w !== 320 || h !== 200) throw new Error('imagem da tela inicial diferente do esperado');
      const Y0 = 38, Y1 = 89, base = fy => fy < 0.40 ? [0, 39, 118] : fy < 0.535 ? [255, 210, 0] : [0, 156, 59];
      let pintados = 0;
      for (let y = Y0; y <= Y1; y++) for (let x = 140; x < 181; x++) {
        const c = px[y * w + x]; if (c < 0) continue; const [r, g, b] = P[c]; if (!(r === g && g === b && r >= 52)) continue;
        const lum = r / 255, kk = 0.35 + 0.9 * lum, br = Math.max(0, lum - 0.8) * 2.5;
        const t = base((y - Y0) / (Y1 - Y0)).map(v => { const q = v * kk; return Math.max(0, Math.min(255, q + (255 - q) * br)); });
        px[y * w + x] = perto(...t); pintados++;
      }
      if (pintados < 300) throw new Error('ankh nao encontrado na tela inicial');
      const partes = [Buffer.from(f.subarray(0, 8))];
      for (let y = 0; y < h; y++) for (let x = 0; x < w;) {
        if (px[y * w + x] < 0) { x++; continue; }
        let x2 = x; while (x2 < w && px[y * w + x2] >= 0) x2++;
        const s = Buffer.alloc(6 + x2 - x); s.writeUInt16LE((x2 - x) << 1, 0); s.writeInt16LE(x - xl, 2); s.writeInt16LE(y - yu, 4);
        for (let k = x; k < x2; k++) s[6 + k - x] = px[y * w + k];
        partes.push(s); x = x2;
      }
      partes.push(Buffer.alloc(2)); quadros.push(Buffer.concat(partes));
    }
    const topo = Buffer.alloc(4 + 4 * nq); let pos = topo.length;
    quadros.forEach((q, n) => { topo.writeUInt32LE(pos, 4 + 4 * n); pos += q.length; });
    topo.writeUInt32LE(pos, 0);
    e[2] = Buffer.concat([topo, ...quadros]);
  }
  // entrada 35: mensagens do proprio Exult em ingles (cadeira, cama, introducao, final do Black Gate)
  if (!e[35].toString('latin1').includes('0x500:Put that chair back!')) throw new Error('exult.flx 35 diferente do esperado');
  e[35] = ler('mensagens_pt.txt');
  const tab = Buffer.alloc(n * 8); let p = 0x80 + n * 8;
  e.forEach((x, i) => { tab.writeUInt32LE(x.length ? p : 0, i * 8); tab.writeUInt32LE(x.length, i * 8 + 4); p += x.length; });
  fs.writeFileSync(path.join(DESTINO, 'data', ARQ_FLX), Buffer.concat([flx.subarray(0, 0x80), tab, ...e]));
  console.log('data/' + ARQ_FLX + ': creditos e frases do Exult em portugues (exult.flx original intacto)');
}

let dif = 0; for (let i = 0; i < exe.length; i++) if (exe[i] !== novo[i]) dif++;
console.log(`${DESTINO}/Exult_pt.exe: ${novo.length} bytes, ${dif} bytes diferentes do original`);
const fora = []; for (let i = 0; i < exe.length; i++) if (exe[i] !== novo[i]) { const s = secs.find(x => i >= x.raw && i < x.raw + x.rs); if (!fora.includes(s.name)) fora.push(s.name); }
console.log('secoes alteradas:', fora.join(' '));
for (const [rva, en] of TEXTOS.filter(t => t[3].length && Buffer.from(t[2], 'latin1').length > t[1].length)) {
  const lea = TEXTOS.find(t => t[0] === rva)[3][0], lo = off(lea), alvo = lea + 7 + novo.readInt32LE(lo + 3), o = off(alvo);
  console.log(' ', en, '->', novo.subarray(o, novo.indexOf(0, o)).toString('latin1'), '@', alvo.toString(16));
}
