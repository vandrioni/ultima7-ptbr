// Plano da troca completa do BG: ninguem com a mesma voz de outro na mesma cidade ou conversa,
// nem com a de um companheiro; vozes com efeito ficam. Escolhe vozes brasileiras (genero e idade),
// sem repetir na cidade/conversa. Saida: verificacao/trocar_vozes_bg2/plano.json
import fs from 'node:fs';
const VP = 'C:/Games/Ultima/voz_pt/', G = 'C:/Games/Ultima/Ultima_7_-_Black_Gate_Plus_Addon-IND/STATIC/';
const OUT = VP + 'verificacao/trocar_vozes_bg2/'; fs.mkdirSync(OUT, { recursive: true });
const J = JSON.parse(fs.readFileSync(VP + 'work/job.json')).clips, cast = JSON.parse(fs.readFileSync(VP + 'work/cast.json')), gm = JSON.parse(fs.readFileSync(VP + 'gemini/cast_gemini_map.json'));
const V = JSON.parse(fs.readFileSync(VP + 'verificacao/trocar_vozes_bg/vozes_gemini.json')); const VV = {}; for (const x of V) VV[x.id] = x;
const gv = s => (gm[s] || [])[0] || '?', nome = s => (cast[s] || {}).name || ('voz ' + s);
const b = fs.readFileSync(G + 'SCHEDULE.DAT'), n = b.readUInt32LE(0), idx = []; for (let i = 0; i < n; i++) idx.push(b.readUInt16LE(4 + 2 * i));
const base = 4 + 2 * n, pos = {};
for (let i = 0; i < n; i++) { const a = idx[i], z = i + 1 < n ? idx[i + 1] : (b.length - base) / 4; const xs = [], ys = []; for (let k = a; k < z; k++) { const e = base + 4 * k, sc = b[e + 3]; xs.push((sc % 12) * 256 + b[e + 1]); ys.push(Math.floor(sc / 12) * 256 + b[e + 2]); } if (xs.length) { xs.sort((p, q) => p - q); ys.sort((p, q) => p - q); pos[i] = [xs[xs.length >> 1], ys[ys.length >> 1]]; } }
const TOWNS = [['Britain', 858, 1364], ['Britain', 935, 1189], ['Cove', 1586, 1307], ['Jhelom', 443, 2548], ['Minoc', 1520, 394], ['Moonglow', 2785, 1544], ['Moonglow', 2693, 1558], ['New Magincia', 2090, 2210], ['Paws', 868, 1737], ['Terfin', 2120, 2871], ['Trinsic', 1016, 2227], ['Vesper', 2114, 1136], ['Yew', 478, 649], ['Yew', 336, 326], ["Buccaneer's Den", 1592, 1940], ["Serpent's Hold", 1469, 2760], ['Skara Brae', 233, 1639], ['Spektran', 1836, 2509], ['Ambrosia', 2809, 339], ['Castelo do Fogo', 2192, 1528], ['Vila dos Emps', 1025, 549], ['Retiro', 1783, 2903]];
const regiao = s => { const id = Number(s); if (!(id in pos)) return null; const [x, y] = pos[id]; let md = 1e9, r = null; for (const [t, tx, ty] of TOWNS) { const d = Math.hypot(x - tx, y - ty); if (d < md) { md = d; r = d < 230 ? t : null; } } return r; };
const fns = {}, nfalas = {};
for (const c of J) { if (c.file.startsWith('bark')) continue; const fn = c.file.slice(0, 4); for (const p of c.parts) if (p.kind === 'speech') { (fns[p.voice] = fns[p.voice] || new Set()).add(fn); nfalas[p.voice] = (nfalas[p.voice] || 0) + 1; } }
const COMPS = ['1', '2', '3', '4', '5', '7', '8', '9', '10'];
const EFEITO = /Erethian|Dracothraxus|Horance|Xorinia|Wisp|Keepers|Arcadion|Guardian/i;
const slots = Object.keys(nfalas).filter(s => !/^[mf]\d$/.test(s));
const fixo = s => COMPS.includes(s) || EFEITO.test(nome(s));
const generoDe = s => { const t = ((cast[s] || {}).instruct || '') + ' ' + ((gm[s] || [])[1] || ''); const f = (t.match(/\b(female|woman|girl|lady|mother|wife|daughter|she|her|mulher|moça|garota|senhora)\b/gi) || []).length, m = (t.match(/\b(male|man|boy|father|husband|son|he|his|him|homem|garoto|senhor|rapaz)\b/gi) || []).length; if (f || m) return f > m ? 'female' : 'male'; return (VV[gv(s).toLowerCase()] || {}).gender === 'female' ? 'female' : 'male'; };
const idadeDe = s => { const t = ((cast[s] || {}).instruct || '').toLowerCase(); const d = { teen: 15, 'twenties': 25, 'thirties': 35, 'forties': 45, 'fifties': 55, 'sixties': 65, 'seventies': 72, 'eighties': 82 }; let m = t.match(/(early|mid|late)?[- ]?(teen|twenties|thirties|forties|fifties|sixties|seventies|eighties)/); if (m) { let a = d[m[2]]; if (m[1] === 'early') a -= 3; if (m[1] === 'late') a += 3; return a; } m = t.match(/(\d+)-year/); if (m) return +m[1]; if (/elderly|very old|ancient|aged/.test(t)) return 68; if (/\bold\b|older/.test(t)) return 60; if (/young|youth/.test(t)) return 26; if (/child|boy|girl/.test(t)) return 14; return 42; };
// conflitos com as vozes atuais
const conflita = (s, voz, atual) => { const r = regiao(s); for (const o of slots) { if (o === s) continue; const vo = atual[o]; if (vo !== voz) continue; if (COMPS.includes(o)) return true; if (r && regiao(o) === r) return true; for (const fn of fns[s] || []) if ((fns[o] || new Set()).has(fn)) return true; } return false; };
const atual = Object.fromEntries(slots.map(s => [s, gv(s)]));
const trocar = [];
// ordem: quem fala menos troca primeiro (fica quem fala mais)
for (const s of slots.slice().sort((a, c) => nfalas[a] - nfalas[c])) { if (fixo(s)) continue; if (conflita(s, atual[s], atual)) { trocar.push(s); atual[s] = '__trocar__' + s; } }
// vozes brasileiras por genero, com idade
const pool = g => V.filter(x => x.language_code === 'pt-BR' && x.gender === g).map(x => ({ id: x.id, idade: +((x.description.match(/(\d+)-year/) || [])[1] || 40) }));
const uso = {}; for (const v of Object.values(atual)) uso[v] = (uso[v] || 0) + 1;
const plano = {};
for (const s of trocar.slice().sort((a, c) => Math.abs(idadeDe(c) - 42) - Math.abs(idadeDe(a) - 42))) {
  const g = generoDe(s), ida = idadeDe(s);
  const cands = pool(g).filter(v => !conflita(s, v.id, atual)).sort((a, c) => (Math.abs(a.idade - ida) + 6 * (uso[a.id] || 0)) - (Math.abs(c.idade - ida) + 6 * (uso[c.id] || 0)));
  if (!cands.length) { console.log('SEM VOZ LIVRE', s, nome(s)); continue; }
  const v = cands[0]; atual[s] = v.id; uso[v.id] = (uso[v.id] || 0) + 1;
  plano[s] = { nome: nome(s), antes: gv(s), voz: v.id, genero: g, idade: ida, regiao: regiao(s), falas: nfalas[s], estilo: (gm[s] || [])[1] || (g === 'female' ? 'mulher' : 'homem') };
}
fs.writeFileSync(OUT + 'plano.json', JSON.stringify(plano, null, 1));
const tot = Object.values(plano).reduce((t, p) => t + p.falas, 0);
console.log('trocar', Object.keys(plano).length, 'personagens,', tot, 'falas; mulheres', Object.values(plano).filter(p => p.genero === 'female').length, '; vozes brasileiras usadas', new Set(Object.values(plano).map(p => p.voz)).size);
// conferencia final: sobra conflito?
let sobra = 0; for (const s of slots) if (!fixo(s) && conflita(s, atual[s], atual)) { sobra++; console.log('  ainda conflita:', s, nome(s), atual[s]); }
console.log('conflitos que sobram:', sobra);
for (const [s, p] of Object.entries(plano).slice(0, 12)) console.log(`  ${p.nome} [${p.regiao}] ${p.antes} -> ${p.voz} (${p.genero}, ~${p.idade}) ${p.falas}`);
