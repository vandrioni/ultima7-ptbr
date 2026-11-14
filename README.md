# Ultima VII: The Black Gate + Forge of Virtue em português (Exult PtBr)

Tradução completa para o português do Brasil de **Ultima VII: The Black Gate** e da expansão **Forge of Virtue**, para jogar no [Exult](https://exult.info) 1.12.1.

**Tradução: Vinoni** · versão 1.0 · contato: vinicius@andrioni.com.br

## O que está traduzido

- Todas as conversas, livros, pergaminhos e placas do jogo e do Forge of Virtue
- Nomes de itens, mensagens do jogo e avisos do cursor
- Introdução, final (com legendas das falas do Guardião) e menus
- Grimório, painel de atributos e telas do inventário
- Telas do próprio Exult: menu inicial, opções, créditos e frases (no **Exult PtBr**)

As letras acentuadas foram acrescentadas às fontes do jogo. As vozes continuam as originais, em inglês, com legendas em português.

## Requisitos

- **Ultima VII: The Black Gate** com **Forge of Virtue**, versão em inglês (o jogo não está incluído; use a sua cópia, por exemplo a do GOG).
- Windows 10 ou 11.
- O Exult não é necessário: o instalador já traz o Exult 1.12.1.

## Como instalar

1. Baixe o `Instalar_Exult_PtBr.exe` na página de [Releases](../../releases).
2. Abra e aceite a permissão de administrador.
3. Escolha uma das opções:
   - **Já tenho o Exult 1.12.1 instalado: só traduzir**
   - **Não tenho o Exult: instalação completa** (o Exult PtBr já vem incluído)
4. Confira a pasta do jogo (a que tem a pasta `STATIC`) e clique em **Instalar**.
5. Abra pelo atalho **Exult PtBr** e escolha **Forge of Virtue**.

O instalador:
- instala o Exult PtBr em `C:\Program Files\Exult PtBr` e cria os atalhos;
- copia a tradução para a pasta `patch` do jogo, guardando antes os arquivos que já existiam;
- liga voz + legenda no Exult.

Para remover, use **Configurações > Aplicativos > Aplicativos instalados > Exult PtBr > Desinstalar**. Os saves não são apagados.

Também há o `Ultima7_PTBR.zip`, para instalar à mão: copie a pasta `patch` para dentro da pasta do jogo.

## Dicas

- A senha de Trinsic continua **Blackbird**, em inglês.
- Para ver as legendas das falas do Guardião, deixe ligado **voz + legenda** nas opções de áudio do Exult (o instalador já liga).

## Sobre o Exult PtBr

O `Exult_pt.exe` é o Exult 1.12.1 com os textos das telas do Exult em português e uma correção no final do Black Gate (as legendas das falas do Guardião às vezes apareciam como lixo de memória). As alterações são feitas direto no executável original pelo script [`fonte/u7exe.mjs`](fonte/u7exe.mjs).

O Exult é software livre, sob a licença [GNU GPL versão 2](https://github.com/exult/exult/blob/master/COPYING). Código-fonte do Exult 1.12.1: <https://github.com/exult/exult/tree/v1.12.1>.

## Código desta tradução

A pasta [`fonte`](fonte) tem as ferramentas e os textos usados para gerar a tradução:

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
| `u7exe.mjs`, `exult/` | Gera o Exult PtBr (`Exult_pt.exe` e `data/ex_pt.flx`) |
| `u7instalador.ps1`, `instalador/Instalador.cs` | Gera o instalador |
| `u7pacote.ps1` | Gera o `.zip` |

Os scripts esperam ficar numa pasta `traducao` dentro da pasta do jogo.

## Créditos

- Tradução, ferramentas e instalador: **Vinoni**
- Exult: a equipe do Exult (<https://exult.info>)
- Ultima VII: Origin Systems. Ultima é marca da Electronic Arts. Este é um projeto de fãs, sem fins lucrativos e sem ligação com a Electronic Arts.

---

## English

Complete Brazilian Portuguese translation of **Ultima VII: The Black Gate** and **Forge of Virtue** for [Exult](https://exult.info) 1.12.1, by **Vinoni**.

- All dialogue, books, scrolls, signs, item names, intro, ending (with subtitles for the Guardian's spoken lines), menus, spellbook and Exult's own screens.
- Accented letters were added to the game fonts. Voices stay in English, with Portuguese subtitles.
- Requires your own copy of the English Black Gate with Forge of Virtue (not included).
- Download `Instalar_Exult_PtBr.exe` from [Releases](../../releases). It can either translate an existing Exult 1.12.1 install or install a bundled Exult (GPL v2).
- `Exult_pt.exe` is Exult 1.12.1 binary-patched by [`fonte/u7exe.mjs`](fonte/u7exe.mjs) (translated Exult screens and a fix for garbage subtitles in the Black Gate ending).
