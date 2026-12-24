// Monta jogo/STATIC/USECODE: o USECODE original do Black Gate com as funcoes traduzidas do patch\usecode no
// lugar das originais (o mesmo que o Exult/Relit carrega em jogo). O Voice Studio le daqui o texto em portugues.
import fs from 'node:fs';
const BG = 'C:/Games/Ultima/Ultima_7_-_Black_Gate_Plus_Addon-IND';
function ler(b) { const m = new Map(), ordem = []; for (let p = 0; p < b.length;) { const id = b.readUInt16LE(p), len = b.readUInt16LE(p + 2); m.set(id, b.subarray(p, p + 4 + len)); ordem.push(id); p += 4 + len; } return { m, ordem }; }
const est = ler(fs.readFileSync(BG + '/STATIC/USECODE')), pat = ler(fs.readFileSync(BG + '/patch/usecode'));
let trocadas = 0; const partes = est.ordem.map(id => { if (pat.m.has(id)) { trocadas++; return pat.m.get(id); } return est.m.get(id); });
for (const id of pat.ordem) if (!est.m.has(id)) partes.push(pat.m.get(id));
fs.writeFileSync('jogo/STATIC/USECODE', Buffer.concat(partes));
for (const f of ['INITGAME.DAT', 'TEXT.FLX']) fs.copyFileSync(`${BG}/STATIC/${f}`, `jogo/STATIC/${f}`);
console.log(`USECODE: ${est.ordem.length} funcoes, ${trocadas} traduzidas`);
