# Ultima VII em português (Exult PtBr e Relit PtBr)

Tradução completa para o português do Brasil de **Ultima VII: The Black Gate** com a expansão **Forge of Virtue** e de **Ultima VII Parte 2: Serpent Isle** com a expansão **The Silver Seed**, em duas versões:

- **Relit PtBr 2.1**: o [Britannia Relit](https://britannia-relit.pages.dev) 0.3.2 em português, **com dublagem em português** nos dois jogos. Veja a seção [Relit PtBr](#relit-ptbr-com-dublagem).
- **Exult PtBr 2.1**: o [Exult](https://exult.info) 1.12.1 em português, com as vozes originais em inglês e legendas.

![Ultima VII em português: Exult + Britannia Relit + Brasil](fonte/arte/arte_relit_ptbr.png)

**Tradução e dublagem: Vinoni** · versão 2.1 · contato: vinicius@andrioni.com.br

## Relit PtBr (com dublagem)

Baixe o `Instalar_Relit_PtBr.exe` na release [relit-2.1](../../releases/tag/relit-2.1), abra, indique as pastas do Black Gate e do Serpent Isle e deixe marcada a dublagem: o instalador baixa sozinho os dois `.zip` de vozes da mesma release (ou usa os que estiverem na mesma pasta dele).

**No Linux (em teste):** baixe o `instalar_relit_ptbr.sh` da mesma release e rode `bash instalar_relit_ptbr.sh`. Ele procura os jogos, instala em `~/.local/share/relit-ptbr` sem pedir senha de administrador e baixa a dublagem. Precisa de um computador x86_64 e de uma placa de vídeo com Vulkan. Se algo não funcionar, conte em [Issues](../../issues).

O que o Relit PtBr traz, além do Britannia Relit (iluminação, clima, mar e céu, sons):

- **Dublagem em português dos dois jogos**: conversas, companheiros, Guardião, serpentes e introdução, com legenda. As vozes foram geradas por IA (Gemini TTS), uma voz para cada personagem, sem repetir voz na mesma cidade ou conversa.
- **Barra de magias rápidas** (teclas 1, 2 e 3), **chaveiro** (tecla 4), **botão de esperar** no rosto de cada companheiro e **mapa do F3 com zoom** e nomes em português nos dois jogos.
- Menus, opções e telas novas do Relit 0.3 (combate tático, tela CRT) em português.
- Correções enviadas ao Britannia Relit (issues #9 a #12 e #14 a #16), entre elas a chuva caindo dentro de casa.

O código das alterações no Britannia Relit está em [`relit_ptbr`](relit_ptbr) (a parte do Linux em [`relit_ptbr/linux`](relit_ptbr/linux)) e os scripts da dublagem em [`dublagem`](dublagem).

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
- Windows 10 ou 11. O Relit PtBr tem também uma versão para Linux, em teste.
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
| [`relit_ptbr`](relit_ptbr) | Alterações no código do Britannia Relit 0.3.2 (`relit_ptbr.patch`) e scripts de tradução e compilação |
| [`dublagem`](dublagem) | Scripts da dublagem (extração das falas, elenco, lotes do Gemini TTS, montagem do pacote e conferência pelo Whisper) |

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

- Tradução, dublagem, ferramentas e instaladores: **Vinoni**
- Britannia Relit: <https://britannia-relit.pages.dev> (GPL v2)
- Mapas do F3 do Relit PtBr: Black Gate por Kxmode (u7map, CC BY-NC-SA); Serpent Isle do SerpentMapper, de James Robert Haller, com autorização
- Exult: a equipe do Exult (<https://exult.info>)
- Ultima VII: Origin Systems. Ultima é marca da Electronic Arts. Este é um projeto de fãs, sem fins lucrativos e sem ligação com a Electronic Arts.
