# Ultima VII em português (Exult PtBr)

Tradução completa para o português do Brasil de **Ultima VII: The Black Gate** com a expansão **Forge of Virtue** e de **Ultima VII Parte 2: Serpent Isle** com a expansão **The Silver Seed**, para jogar no [Exult](https://exult.info) 1.12.1.

**Tradução: Vinoni** · versão 2.0 · contato: vinicius@andrioni.com.br

## O que está traduzido

Nos dois jogos:

- Todas as conversas, livros, pergaminhos, placas e lápides
- Nomes de itens, mensagens do jogo e avisos do cursor
- Introdução, menus, créditos e final
- Grimório, painel de atributos e telas do inventário
- Legendas em português nas falas com voz (Guardião, serpentes); a voz continua a original, em inglês
- Telas do próprio Exult: menu inicial, opções, salvar e abrir, créditos e frases (no **Exult PtBr**)

As letras acentuadas foram acrescentadas às fontes dos jogos.

## Requisitos

- O jogo original em inglês (por exemplo, a versão do GOG): **The Black Gate** com **Forge of Virtue** e/ou **Serpent Isle** com **The Silver Seed**. Os jogos não estão incluídos.
- Windows 10 ou 11.
- Não é preciso ter o Exult: o instalador já traz o Exult PtBr.

## Como instalar

1. Baixe o `Instalar_Exult_PtBr.exe` na página de [Releases](../../releases).
2. Abra e aceite a permissão de administrador.
3. Confira a pasta do Black Gate e a do Serpent Isle (a que tem a pasta `STATIC`). Deixe em branco a do jogo que você não tem.
4. Clique em **Instalar**.
5. Abra pelo atalho **Exult PtBr** e escolha **Forge of Virtue** ou **Serpent Isle**.

O instalador:
- instala o Exult PtBr em `C:\Program Files\Exult PtBr` e cria os atalhos;
- copia a tradução para a pasta `patch` de cada jogo, guardando antes os arquivos que já existiam;
- configura as pastas dos jogos no Exult e liga voz + legenda.

Quem já usa outro Exult pode desmarcar **Instalar também o Exult PtBr**: aí só a tradução dos jogos é instalada. Nesse caso as telas do Exult ficam em inglês e a legenda das serpentes só aparece depois de um clique.

Para remover, use **Configurações > Aplicativos > Aplicativos instalados > Exult PtBr > Desinstalar**. Os saves não são apagados.

Também há o `Ultima7_PTBR.zip`, para instalar à mão (instruções no `LEIA-ME.txt` dentro dele).

## Dicas

- A senha de Trinsic continua **Blackbird**, em inglês.
- Para ver as legendas das falas com voz, deixe ligado **voz + legenda** nas opções de áudio do Exult (o instalador já liga).

## Sobre o Exult PtBr

O `Exult_pt.exe` é o Exult 1.12.1 compilado do código-fonte com as alterações de [`exult_ptbr/exult_ptbr.patch`](exult_ptbr/exult_ptbr.patch):

- telas do próprio Exult em português;
- lê `data\ex_pt.flx` (créditos, frases e mensagens do Exult em português) no lugar de `data\exult.flx`;
- com voz + legenda, a fala das serpentes mostra o texto junto com a voz, sem esperar um clique;
- no final do Black Gate, os textos são copiados antes da animação (antes às vezes aparecia lixo no lugar das legendas).

O Exult é software livre, sob a licença [GNU GPL versão 2](https://github.com/exult/exult/blob/master/COPYING). Código-fonte do Exult 1.12.1: <https://github.com/exult/exult/tree/v1.12.1>. Para refazer: `git checkout v1.12.1`, `git apply exult_ptbr.patch` e compile como no `README.windows` do Exult (MSYS2, ambiente UCRT64: `make -f Makefile.mingw Exult.exe`).

## Código desta tradução

| Pasta | Conteúdo |
|---|---|
| [`fonte`](fonte) | Black Gate: textos traduzidos e ferramentas (o `u7trad` monta o usecode e serve também ao Serpent Isle), instalador e pacote |
| [`fonte_serpent_isle`](fonte_serpent_isle) | Serpent Isle: textos traduzidos e scripts próprios |
| [`exult_ptbr`](exult_ptbr) | Alterações no código do Exult e scripts para aplicar as traduções e compilar |

Black Gate (`fonte`):

| Arquivo | O que faz |
|---|---|
| `pt/*.txt` | Textos traduzidos, no formato `FUNÇÃO\|linha\|texto` |
| `pt/nomes.dic` | Nomes de itens e mensagens |
| `pt_runas.txt` | Placas e inscrições |
| `u7trad.cs` | Monta o `patch/usecode` (conversas e textos) e o `patch/textmsg.txt` |
| `u7fonte.cs` | Acrescenta letras acentuadas às fontes do jogo (`patch/fonts.vga`) |
| `u7intro.cs`, `u7endshape.cs`, `u7creditos.mjs` | Introdução, menus, telas e créditos |
| `u7gumps.mjs`, `u7ponteiros.mjs`, `u7runas.mjs` | Painéis e grimório, avisos do cursor, placas |
| `u7legendas.mjs`, `u7endfont.mjs` | Legendas das falas do Guardião e fontes do final |
| `exult/` | Textos do Exult em português (opções, mensagens, créditos e frases) |
| `u7exultptbr.mjs` | Monta a pasta do Exult PtBr (executável compilado, DLLs, dados) |
| `u7instalador.ps1`, `instalador/Instalador.cs` | Gera o instalador |
| `u7pacote.ps1` | Gera o `.zip` |

Serpent Isle (`fonte_serpent_isle`):

| Arquivo | O que faz |
|---|---|
| `pt/*.txt`, `glossario.txt` | Textos traduzidos (mesmo formato do Black Gate) e glossário |
| `nomes_si.txt`, `u7sitext.mjs` | Nomes de itens e frases do Serpent Isle (`patch/text.flx`) |
| `pt_runas.txt`, `u7runas.mjs` | Placas e lápides |
| `u7simenu.mjs`, `u7logo.mjs`, `u7creditos.mjs`, `creditos/` | Tela inicial, logo "Parte 2", créditos, citações e final |
| `u7sigumps.mjs`, `u7ponteiros.mjs` | Painéis e grimório, avisos do cursor |
| `u7legendas.mjs` | Legenda nas falas com voz (serpentes etc.) |
| `u7lista.mjs`, `u7npcs.mjs`, `u7largura.mjs` | Auxiliares (listas de funções e largura das legendas) |

Os scripts esperam ficar numa pasta `traducao` dentro da pasta de cada jogo.

## Créditos

- Tradução, ferramentas e instalador: **Vinoni**
- Exult: a equipe do Exult (<https://exult.info>)
- Ultima VII: Origin Systems. Ultima é marca da Electronic Arts. Este é um projeto de fãs, sem fins lucrativos e sem ligação com a Electronic Arts.
