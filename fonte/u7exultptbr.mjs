// Monta C:\Games\Ultima\Exult_PtBr: o Exult PtBr completo, pronto para o instalador e o zip.
// Desde 2026-12 o Exult PtBr e compilado do codigo-fonte do Exult 1.12.1 (ramo "ptbr" em
// C:\Games\Ultima\exult_src\exult; compilar com exult_src\compilar.sh no MSYS2 UCRT64), em vez de alterar o
// executavel oficial (o antigo u7exe.mjs). Vao para a pasta:
//   Exult_pt.exe e as DLLs que ele usa (lista pelo ntldd do MSYS2)
//   data\ex_pt.flx (creditos, frases e mensagens do Exult em portugues), exult_bg.flx, exult_si.flx,
//   musica digital e efeitos sonoros dos dois jogos
//   documentacao e licenca do Exult oficial (C:\Program Files\Exult), Exult_pt.ico
//   codigo_das_alteracoes\: patch com as mudancas no codigo do Exult (GPL) e LEIA-ME
// Uso: node u7exultptbr.mjs
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const SAIDA = 'C:/Games/Ultima/Exult_PtBr';
const FONTE = 'C:/Games/Ultima/exult_src/exult';
const OFICIAL = 'C:/Program Files/Exult';
const INSTALADO = path.join(process.env.LOCALAPPDATA, 'Programs', 'Exult PtBr'); // ex_pt.flx, musica e efeitos
const BASH = 'C:/msys64/usr/bin/bash.exe';

const bash = cmd => execFileSync(BASH, ['-lc', cmd], { env: { ...process.env, MSYSTEM: 'UCRT64', CHERE_INVOKING: '1' }, encoding: 'utf8' });

// O executavel precisa ser do ramo ptbr (sem a iluminacao de testes).
const ramo = bash(`cd ${FONTE} && git rev-parse --abbrev-ref HEAD`).trim();
if (ramo !== 'ptbr') throw new Error(`o codigo do Exult esta no ramo "${ramo}"; mude para "ptbr" e compile antes`);
const exe = path.join(FONTE, 'Exult.exe');
const ultimoCommit = new Date(bash(`cd ${FONTE} && git log -1 --format=%cI`).trim());
if (fs.statSync(exe).mtime < ultimoCommit) throw new Error('Exult.exe mais velho que o ultimo commit do ramo ptbr: compile antes');

if (fs.existsSync(SAIDA)) fs.rmSync(SAIDA, { recursive: true });
fs.mkdirSync(path.join(SAIDA, 'data'), { recursive: true });
const copiar = (de, para) => { fs.mkdirSync(path.dirname(para), { recursive: true }); fs.copyFileSync(de, para); };

// 1. executavel e DLLs
copiar(exe, path.join(SAIDA, 'Exult_pt.exe'));
const dlls = bash(`ntldd -R ${FONTE}/Exult.exe`).split(/\r?\n/)
  .map(l => l.match(/=>\s+(\S+ucrt64\S+\.dll)/i)).filter(Boolean).map(m => m[1].replace(/\\/g, '/'));
if (dlls.length < 10) throw new Error('lista de DLLs curta demais: ' + dlls.length);
for (const d of new Set(dlls)) copiar(d, path.join(SAIDA, path.basename(d)));

// 2. documentacao e licenca do Exult oficial (sem o Exult.exe, as DLLs dele e o desinstalador)
for (const f of fs.readdirSync(OFICIAL, { withFileTypes: true })) {
  const de = path.join(OFICIAL, f.name);
  if (f.isDirectory()) {
    if (f.name === 'images') fs.cpSync(de, path.join(SAIDA, 'images'), { recursive: true });
    continue;
  }
  if (/\.(dll|exe|dat)$/i.test(f.name) || /^unins/i.test(f.name)) continue;
  copiar(de, path.join(SAIDA, f.name));
}

// 3. dados: arquivos do Exult, traducao das telas, musica e efeitos dos dois jogos
const dados = path.join(INSTALADO, 'data');
for (const f of ['exult_bg.flx', 'exult_si.flx']) copiar(path.join(OFICIAL, 'data', f), path.join(SAIDA, 'data', f));
for (const f of ['ex_pt.flx', 'sqsfxbg.flx', 'jmsfx.flx', 'sqsfxsi.flx', 'jmsisfx.flx', 'readme_sqsfxbg.txt', 'readme_jmsfx.txt',
  'readme_sqsfxsi.txt', 'readme_jmsisfx.txt', 'README_audiopack.txt']) copiar(path.join(dados, f), path.join(SAIDA, 'data', f));
fs.cpSync(path.join(dados, 'music'), path.join(SAIDA, 'data', 'music'), { recursive: true });
copiar(path.join(INSTALADO, 'Exult_pt.ico'), path.join(SAIDA, 'Exult_pt.ico'));

// 4. GPL: as mudancas no codigo do Exult e como refazer
const cod = path.join(SAIDA, 'codigo_das_alteracoes');
fs.mkdirSync(cod, { recursive: true });
fs.writeFileSync(path.join(cod, 'exult_ptbr.patch'), bash(`cd ${FONTE} && git diff v1.12.1 ptbr`));
fs.writeFileSync(path.join(cod, 'LEIA-ME.txt'), `Exult_pt.exe e o Exult 1.12.1 (https://exult.info), software livre sob a licenca GNU GPL
versao 2 (veja COPYING.txt), compilado com as alteracoes do arquivo exult_ptbr.patch:
- telas do proprio Exult em portugues (menu, opcoes, salvar/abrir);
- le data\\ex_pt.flx (creditos, frases e mensagens em portugues) no lugar de data\\exult.flx;
- com voz + legenda, a fala das serpentes (Serpent Isle) mostra o texto junto com a voz, sem esperar clique;
- final do Black Gate: os textos sao copiados antes da animacao (antes as vezes aparecia lixo).

Codigo-fonte do Exult 1.12.1: https://github.com/exult/exult (tag v1.12.1).
Para refazer: git checkout v1.12.1, git apply exult_ptbr.patch e compile como no README.windows
(MSYS2, ambiente UCRT64: make -f Makefile.mingw Exult.exe).

Traducao: Vinoni
`.replace(/\n/g, '\r\n'));

let total = 0, n = 0;
const somar = d => { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name); if (f.isDirectory()) somar(p); else { total += fs.statSync(p).size; n++; } } };
somar(SAIDA);
console.log(`${SAIDA}: ${n} arquivos, ${(total / 1048576).toFixed(1)} MB (${new Set(dlls).size} DLLs)`);
