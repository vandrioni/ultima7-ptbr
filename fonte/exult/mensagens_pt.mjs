// Gera mensagens_pt.txt (mensagens do proprio Exult, exult.flx entrada 35) a partir do ingles.
// Traduz as mensagens do Black Gate e do Serpent Isle (introducao e final de cada jogo, cadeira, cama, mixer).
import fs from 'node:fs';
// 0x515, 0x516 e 0x519-0x520 usam as fontes do ENDGAME.DAT; os acentos delas vem do patch/endgame.dat (u7endfont.mjs).
const T = {
  0x500: 'Põe essa cadeira de volta!', 0x501: 'Ladrão!!', 0x502: 'Seu patife!!', 0x503: 'Não tem graça!',
  0x504: 'Quem mexeu na minha cadeira??', 0x505: 'Parece que estás bem servido.', 0x506: 'Tudo bem por aqui?',
  0x507: 'Pronto para a sobremesa?', 0x508: 'Bom proveito!', 0x509: 'Especialidade da casa!',
  0x50a: 'Avatar! Por favor, contém-te!', 0x50b: 'Notaste que esta cama está ocupada?',
  0x50c: 'Quem dorme nesta cama talvez não queira companhia agora.', 0x50d: 'Não vais te livrar de mim tão fácil!',
  0x50e: 'Ah, aí estás!', 0x50f: 'Achei-te!',
  0x510: 'com a ajuda de', 0x511: 'a equipe do Exult', 0x512: 'Movido pelo Exult',
  0x513: 'O FIM DE ULTIMA VII', 0x514: 'O FIM DA BRITANNIA QUE CONHECES...',
  0x515: 'Não! Não podes fazer isso! Não deves!', 0x516: 'Maldito sejas, Avatar! Maldito sejas!',
  0x517: 'O Portal Negro foi destruído.', 0x518: 'O Guardião foi detido.',
  0x519: 'Avatar! Achas que venceste?', 0x51A: 'Pensa de novo! Tu estás incapaz de', 0x51B: 'deixar Britannia, enquanto eu sou',
  0x51C: 'livre para entrar em outros mundos!', 0x51D: 'Talvez a tua insignificante Terra', 0x51E: 'seja o meu PRÓXIMO alvo!',
  0x521: 'Nos meses seguintes à batalha', 0x522: 'decisiva no Portal Negro, Britannia', 0x523: 'segue o longo caminho para se',
  0x524: 'recuperar de seus muitos males.', 0x526: 'Quando voltaste a Britain,', 0x527: 'Lord British decretou que',
  0x528: 'a Irmandade fosse proibida', 0x529: 'e todas as filiais foram', 0x52A: 'logo destruídas.',
  0x52C: 'A frustração de estares preso', 0x52D: 'em Britannia é um pouco', 0x52E: 'aliviada pela satisfação de teres',
  0x52F: 'resolvido os terríveis assassinatos', 0x530: 'cometidos pela Irmandade e até vingado',
  0x531: 'a morte do pai de Spark.',
  0x535: 'E embora estejas, por ora,', 0x536: 'sem poder fazer nada quanto', 0x537: 'à ameaça final do Guardião,',
  0x538: 'outro pensamento te incomoda...', 0x539: 'o que foi feito de Batlin, o canalha', 0x53A: 'que escapou?',
  0x53D: 'Essa é outra história...', 0x53E: 'uma que te levará', 0x53F: 'a um lugar chamado', 0x540: 'a Serpent Isle...',
  0x542: 'Parabéns!', 0x543: 'Terminaste Ultima VII em',
  0x544: ' e |apenas |exatamente | ano| anos| mês| meses| dia| dias| hora| horas|tempo negativo!',
  0x545: 'Por favor, escreve a Lord British,', 0x546: '@RichardGarriott no Twitter,', 0x547: 'contando a ele sobre o teu',
  0x548: 'feito!',
  // Serpent Isle: introducao (as frases de brincadeira sao da introducao alternativa do Exult)
  0x54B: 'Castelo de Lord British', 0x54C: 'Castelo de Dick British',
  0x54D: 'Dezoito meses depois da destruição', 0x54E: 'do Portal Negro e do', 0x54F: 'desmantelamento da Irmandade',
  0x550: 'Meu senhor', 0x551: 'E aí, mano',
  0x552: 'Entre os pertences de Batlin', 0x553: 'só achamos este pergaminho mágico...',
  0x554: 'e um mapa mostrando o caminho para', 0x555: 'um lugar chamado Serpent Isle.',
  0x556: 'De fato.', 0x557: 'Põe sobre a mesa.', 0x558: 'Beleza. Joga aí!',
  0x559: 'Afastai-vos!', 0x55A: 'Pula pra trás!',
  0x55B: 'Batlin! Caso o', 0x55C: 'Avatar destrua o Portal Negro,', 0x55D: 'seguirás a ingênua',
  0x55E: 'humana Gwenno até a Serpent Isle.', 0x55F: 'Lá revelarei meu plano', 0x560: 'para destruir Britannia!',
  0x561: 'Batlin! Sabe que meu rosto', 0x562: 'parece muito com um muppet!',
  0x563: 'Precisas ir à Serpent Isle', 0x564: 'descobrir o remédio para espinhas',
  0x565: 'Logo eu e minha horda de muppets', 0x566: 'destruiremos Britannia!',
  0x567: 'É o meu pior temor!', 0x568: 'Preciso mandar o Avatar pelos', 0x569: 'pilares até a Serpent Isle!',
  // Serpent Isle: final
  0x56A: 'Pronto, terminamos.', 0x56B: 'O equilíbrio foi restaurado.',
  0x56C: 'Serpent Isle, Britannia, tua Terra,', 0x56D: 'o universo inteiro, tudo está salvo.',
  0x56E: 'Não te preocupes com Dupre.', 0x56F: 'Ele é um conosco, e está contente.',
  0x570: 'Adeus, Avatar.', 0x571: 'Nós te agradecemos.',
  0x572: 'Ora, ora, ora, Avatar. Conseguiste', 0x573: 'me frustrar mais uma vez.',
  0x574: 'Ao restaurar o equilíbrio onde', 0x575: 'antes reinava o caos,', 0x576: 'salvaste teu mundo maldito.',
  0x577: 'Mas agora aqui estás, parado', 0x578: 'à beira da Eternidade.', 0x579: 'Para onde irias?',
  0x57A: 'De volta a Britannia?', 0x57B: 'Para a Terra?', 0x57C: 'Talvez te juntes a mim',
  0x57D: 'em um mundo completamente diferente?', 0x57E: 'Temos contas a acertar!',
  0x57F: 'Restauraste o equilíbrio da', 0x580: 'Serpent Isle em',
  0x581: ' e |apenas |exatamente | ano| anos| mês| meses| dia| dias| hora| horas|tempo negativo!',
  0x582: 'Infelizmente, o Guardião te sequestrou!',
  0x583: 'Por favor, escreve a Lord British,', 0x584: '@RichardGarriott no Twitter,', 0x585: 'contando a ele sobre o teu destino!',
  0x588: ' Falha ao tocar a faixa de teste MIDI', 0x589: ' Falha ao tocar a faixa de teste OGG',
};
const en = fs.readFileSync(new URL('mensagens_en.txt', import.meta.url), 'latin1').split('\n');
let n = 0;
const pt = en.map(l => {
  const m = l.match(/^0x([0-9a-fA-F]+):/); if (!m) return l;
  const id = parseInt(m[1], 16); if (!(id in T)) return l;
  n++; return l.slice(0, m[0].length) + T[id];
});
if (en.find(l => /^0x544:/.test(l)).split('|').length !== T[0x544].split('|').length) throw new Error('0x544 com partes diferentes');
if (en.find(l => /^0x581:/.test(l)).split('|').length !== T[0x581].split('|').length) throw new Error('0x581 com partes diferentes');
fs.writeFileSync(new URL('mensagens_pt.txt', import.meta.url), pt.join('\n'), 'utf8');
console.log('mensagens_pt.txt:', n, 'mensagens traduzidas');
