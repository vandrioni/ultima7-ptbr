// Traduz o menu do Relit: (1) data/exultmsg.txt (mensagens do Exult/Relit), com as traducoes do Exult PtBr
// e de ptbr/msgs_novas_pt.txt, gravado em Latin-1 (as fontes da traducao tem os acentos nessas posicoes);
// (2) os textos fixos das janelas novas do Relit. Uso: node ptbr/traduzir_relit.mjs
import fs from 'node:fs';
const R = 'C:/Games/Ultima/relit_src/';
const B = 'C:/Games/Ultima/Ultima_7_-_Black_Gate_Plus_Addon-IND/traducao/exult/';
const rd = (f, enc) => { const m = new Map(); for (const l of fs.readFileSync(f, enc).split(/\r?\n/)) { const x = l.match(/^(0x[0-9a-fA-F]+):(.*)$/); if (x) m.set(parseInt(x[1], 16), x[2]); } return m; };

// (1) exultmsg.txt
const orig = R + 'data/exultmsg.txt', bak = R + 'ptbr/exultmsg_en.txt';
if (!fs.existsSync(bak)) fs.copyFileSync(orig, bak);
const en12 = rd(B + 'mensagens_en.txt', 'latin1'), pt12 = rd(B + 'mensagens_pt.txt', 'utf8');
const dic = new Map(); for (const [k, v] of en12) if (pt12.has(k)) dic.set(v, pt12.get(k));
for (const l of fs.readFileSync(B + 'opcoes_pt.txt', 'utf8').split(/\r?\n/)) { if (!l.trim() || l.startsWith('#')) continue; const p = l.split('|'); if (p.length >= 3 && p[1] !== p[2]) dic.set(p[1], p[2]); }
const dn = new Map([...dic].map(([a, b]) => [a.trim(), b]));
const novas = rd(R + 'ptbr/msgs_novas_pt.txt', 'utf8');
let trad = 0, ficou = 0;
const linhas = fs.readFileSync(bak, 'utf8').split(/\r?\n/).map(l => {
  const x = l.match(/^(0x[0-9a-fA-F]+):(.*)$/); if (!x) return l;
  const id = parseInt(x[1], 16), v = x[2]; let t;
  if (novas.has(id)) t = novas.get(id);
  else if (dic.has(v)) t = dic.get(v);
  else if (v.trim() && dn.has(v.trim())) t = v.match(/^\s*/)[0] + dn.get(v.trim()).trim() + v.match(/\s*$/)[0];
  if (t === undefined) { if (v.trim()) ficou++; return l; }
  trad++; return x[1] + ':' + t;
});
fs.writeFileSync(orig, Buffer.from(linhas.join('\n'), 'latin1'));
console.log(`exultmsg.txt: ${trad} traduzidas, ${ficou} em ingles (telas de trapaca e depuracao)`);

// (2) textos fixos
const lat = s => { let r = '"'; for (const ch of s) { const c = ch.codePointAt(0); r += c < 128 ? (ch === '"' ? '\\"' : ch) : '\\x' + c.toString(16) + '""'; } return (r + '"').replace(/"""$/, '"'); };
const FIXOS = {
  'gumps/LightingOptions_gump.cc': [['Lighting:', 'Iluminação:'], ['Quality:', 'Qualidade:'], ['Glow:', 'Brilho:'], ['Tilt-shift blur:', 'Miniatura:'],
    ['Vignette:', 'Vinheta:'], ['Ambient occlusion:', 'Oclusão ambiente:'], ['Water:', 'Mar e rios:'], ['3D glasses:', 'Visão 3D:'], ['Rain, snow, fog:', 'Chuva, neve, névoa:'],
    ['Hills (test):', 'Morros (teste):'], ['Look (LUT):', 'Visual (LUT):'], ['Look strength:', 'Força do visual:'], ['CRT screen:', 'Tela CRT:'],
    ['Effects...', 'Efeitos...'], ['Grass:', 'Grama:'], ['Wind and leaves:', 'Vento e folhas:'], ['Mist:', 'Neblina:'], ['Wildlife:', 'Animais:'],
    ['Smoke and fire:', 'Fumaça e fogo:'], ['Footsteps:', 'Pegadas:'], ['Wet ground:', 'Chão molhado:'], ['Indoor daylight:', 'Luz do dia dentro:'],
    ['Rim light:', 'Contorno de luz:'], ['Town, cave detail:', 'Detalhe de cidade:'], ['Moons:', 'Luas:'], ['Original', 'Original'], ['New', 'Nova'],
    ['Low', 'Baixa'], ['Normal', 'Normal'], ['High', 'Alta'], ['Medium', 'Média'], ['Custom', 'Própria'], ['Off', 'Desligado'], ['Strong', 'Forte'],
    ['Seasons', 'Estações'], ['Subtle', 'Sutil'], ['Bold', 'Marcado'], ['None', 'Nenhum'], ['Home TV', 'TV caseira'], ['Arcade', 'Fliperama'], ['Studio', 'Estúdio'],
    // 0.3
    ['CRT applies to:', 'CRT em:'], ['CRT glass:', 'Vidro da CRT:'], ['Creature motion:', 'Movimento suave:'], ['(after restart)', '(ao reiniciar)'],
    ['Help', 'Ajuda'], ['World', 'Jogo'], ['All', 'Tudo'], ['Curved', 'Curvo'], ['Flat', 'Plano'], ['Cinematic', 'Cinema']],
  'gumps/TacticalOptions_gump.cc': [['Combat mode:', 'Modo de combate:'], ['Hurt means below:', 'Ferido abaixo de:'], ['Slow motion runs at:', 'Câmera lenta a:'],
    ['Health and hit chance under the mouse:', 'Vida e chance de acerto no cursor:'], ['Action gauge on the portraits:', 'Barra de ação nos retratos:'],
    ['Damage as rising numbers:', 'Dano em números subindo:'], ['Heavy blows stop time a moment:', 'Golpes fortes param o tempo:'],
    ['Heavy blows knock back:', 'Golpes fortes empurram:'], ['Real time', 'Tempo real'], ['Space pauses', 'Espaço pausa'], ['Tactical', 'Tático'],
    ['Brief pause on heavy melee hits:', 'Pausa breve em golpes fortes:'], ['Help', 'Ajuda']],
  'tactical.cc': [['Pause: enemy sighted', 'Pausa: inimigo à vista:'], ['Pause: needs orders', 'Pausa: pede ordens:'], ['Pause: member hurt', 'Pausa: aliado ferido:'],
    ['Pause: member down', 'Pausa: aliado caído:'], ['Pause: no supplies', 'Pausa: sem suprimentos:'], ['Pause: spell cast', 'Pausa: magia lançada:'],
    ['Pause: target slain', 'Pausa: alvo morto:'], ['Somebody', 'Alguém'], ['Enemy sighted', 'Inimigo à vista'], ['needs orders', 'pede ordens'],
    [' is badly hurt', ' está em perigo'], ['is down', 'caiu'], ['is out of ammunition', 'está sem munição'], ["'s spell is cast", ' lançou a magia'],
    ["'s target has fallen", ' derrubou o alvo'], ['Paused', 'Pausado'], ['Slow motion', 'Câmera lenta'], ['Normal speed', 'Velocidade normal'],
    [' cannot act', ' não pode agir'], ['Nobody selected', 'Ninguém escolhido'], ['Click the enemy ', 'Clique no inimigo que '], [' should attack', ' deve atacar'],
    ['Click where ', 'Clique onde '], [' should go', ' deve ir'], [' keeps the current order', ' mantém a ordem atual'], ['No way there', 'Não há caminho'],
    [' will move there', ' vai até lá'], [' holds position', ' fica no lugar'], [' defends', ' defende'], [' retreats', ' recua'],
    [' acts on their own', ' age por conta própria'], ['Attack ', 'Atacar '], ['target', 'alvo'], ['Move', 'Mover'], ['Hold', 'Ficar'], ['Defend', 'Defender'],
    ['Retreat', 'Recuar'], [' has no spellbook in hand', ' está sem grimório na mão'], ['Throw', 'Arremesso'], ['Melee', 'Corpo a corpo'],
    ['Out of range', 'Fora de alcance'], ['Blocked', 'Bloqueado'], ['No ammo', 'Sem munição'], ['Cast spell', 'Lançar magia'], ['Fleeing', 'Fugindo'],
    ['  Fleeing', '  Fugindo'], ['SLOW MOTION  1/', 'CÂMERA LENTA  1/'], ['ready to act', 'pode agir'], ['gauge ', 'barra ']],
  'gumps/CombatOrder_gump.cc': [['Attack', 'Atacar'], ['Move', 'Mover'], ['Hold', 'Ficar'], ['Defend', 'Defender'], ['Item', 'Item'], ['Spell', 'Magia'],
    ['Retreat', 'Recuar'], ['Clear', 'Limpar'], ['Slow', 'Lento'], ['Resume', 'Seguir'], ['Select member', 'Escolha alguém'],
    ['Pick foe, Esc', 'Alvo ou Esc'], ['Pick spot, Esc', 'Local ou Esc']],
  'gumps/Gamemenu_gump.cc': [['Tactical Combat', 'Combate tático'], ['Relit Options', 'Opções do Relit'], ['World Manager', 'Mundos']],
  'gumps/GameEngineOptions_gump.cc': [['Conversation gestures:', 'Gestos na conversa:'], ['Combat mode:', 'Modo de combate:'], ['Slain monsters return:', 'Monstros voltam:'],
    ['Off', 'Desligado'], ['Subtle', 'Sutil'], ['Expressive', 'Expressivo'], ['Real time', 'Tempo real'], ['Space pauses', 'Espaço pausa'], ['Tactical', 'Tático'],
    ['As original', 'Como o original'], ['After 1 day', 'Após 1 dia'], ['After 3 days', 'Após 3 dias'], ['After a week', 'Após 1 semana'], ['Never', 'Nunca']],
  'gumps/VideoOptions_gump.cc': [['Framed', 'Emoldurado']],
  'gumps/AudioOptions_gump.cc': [['None', 'Nenhum']],
};
for (const [arq, pares] of Object.entries(FIXOS)) {
  let t = fs.readFileSync(R + arq, 'latin1'), n = 0;
  for (const [en, pt] of pares) { if (en === pt) continue; const a = '"' + en + '"'; const partes = t.split(a); n += partes.length - 1; t = partes.join(lat(pt)); }
  fs.writeFileSync(R + arq, t, 'latin1'); console.log(arq, n, 'trocas');
}
