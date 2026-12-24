// Letrinha gotica do credito na tela "Lord British Presents" (Black Gate e Serpent Isle), usada pelos dois
// u7creditos.mjs. So tem as letras do credito; letra nova: desenhar aqui. '#' = traco.
// 8 linhas acima da base (as 2 primeiras sao do til) e 2 abaixo.
const G = {
  'T': ['', '######', '#.##.#', '..##..', '..##..', '..##..', '..##..', '.####.'],
  'V': ['', '##..##', '##..##', '##..##', '##..##', '##..#.', '.###..', '..#...'],
  'r': ['', '', '', '#.##', '##.#', '#...', '#...', '#...'],
  'a': ['', '', '', '.##.', '...#', '.###', '#..#', '.###'],
  'ã': ['.#.#', '#.#.', '', '.##.', '...#', '.###', '#..#', '.###'],
  'd': ['', '...#', '...#', '.###', '#..#', '#..#', '#..#', '.###'],
  'b': ['', '#...', '#...', '###.', '#..#', '#..#', '#..#', '###.'],
  'u': ['', '', '', '#..#', '#..#', '#..#', '#..#', '.###'],
  'ç': ['', '', '', '.##.', '#..#', '#...', '#..#', '.##.', '..#.', '.#..'],
  'c': ['', '', '', '.##.', '#..#', '#...', '#..#', '.##.'],
  'o': ['', '', '', '.##.', '#..#', '#..#', '#..#', '.##.'],
  'n': ['', '', '', '###.', '#..#', '#..#', '#..#', '#..#'],
  'm': ['', '', '', '####.', '#.#.#', '#.#.#', '#.#.#', '#.#.#'],
  'i': ['', '#', '', '#', '#', '#', '#', '#'],
  'v': ['', '', '', '#...#', '#...#', '#...#', '.#.#.', '..#..'],
  's': ['', '', '', '.###', '#...', '.##.', '...#', '###.'],
  '@': ['', '.#####.', '#.....#', '#..##.#', '#.#.#.#', '#..####', '#......', '.#####.'],
  ':': ['', '', '', '#', '', '', '', '#'],
  '.': ['', '', '', '', '', '', '', '#'],
  '0': ['', '.###.', '#...#', '#...#', '#...#', '#...#', '#...#', '.###.'],
  '1': ['', '.#.', '##.', '.#.', '.#.', '.#.', '.#.', '###'],
  '2': ['', '.###.', '#...#', '....#', '...#.', '..#..', '.#...', '#####'],
  ' ': ['...'],
};
const larg = c => { if (!G[c]) throw new Error('u7letrinha: falta desenhar "' + c + '"'); return Math.max(...G[c].map(l => l.length)); };
// linhas: [{texto, base}]; pintar(x, y, tom) recebe tom 'preto', 'claro', 'medio' ou 'escuro'.
export function escreverCredito(linhas, direita, pintar) {
  const cheio = new Map();
  for (const { texto, base } of linhas) {
    let x = direita - [...texto].reduce((s, c) => s + larg(c) + 1, -1);
    for (const c of texto) {
      G[c].forEach((l, i) => [...l].forEach((p, j) => { if (p === '#') cheio.set((base - 7 + i) * 320 + x + j, i <= 2 ? 'claro' : i >= 7 ? 'escuro' : 'medio'); }));
      x += larg(c) + 1;
    }
  }
  const preto = new Set(); // contorno em volta e sombra para baixo/direita
  for (const p of cheio.keys()) for (const d of [1, -1, 320, -320, 321, 319, -319, -321, 322, 642, 641]) if (!cheio.has(p + d)) preto.add(p + d);
  for (const p of preto) pintar(p % 320, Math.floor(p / 320), 'preto');
  for (const [p, t] of cheio) pintar(p % 320, Math.floor(p / 320), t);
}
