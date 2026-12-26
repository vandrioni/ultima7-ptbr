#!/usr/bin/env bash
# Instala o Relit PtBr (Ultima VII em português, com dublagem) no Linux.
#
#   bash instalar_relit_ptbr.sh
#
# Pergunta onde estão os jogos, copia a tradução para a pasta "patch" de cada um, instala o Relit PtBr
# na sua pasta pessoal (não precisa de senha de administrador) e baixa a dublagem.
# Se RelitPtBr-Linux-x86_64.tar.gz, Dublagem_BG.zip ou Dublagem_SI.zip estiverem ao lado deste arquivo,
# são usados em vez de baixados.
#
# Sem perguntas:  --bg PASTA  --si PASTA  --destino PASTA  --sem-dublagem  --sim
set -uo pipefail
umask 022

NOME="Relit PtBr"; VERSAO="2.1"
URL="https://github.com/vandrioni/ultima7-ptbr/releases/download/relit-2.1"
PAGINA="https://github.com/vandrioni/ultima7-ptbr/releases/tag/relit-2.1"
PACOTE="RelitPtBr-Linux-x86_64.tar.gz"
# tamanho e SHA-256 de cada arquivo (preenchidos por montar_pacote.py)
declare -A TAM=( ["$PACOTE"]="@TAM_PACOTE@" [Dublagem_BG.zip]="@TAM_BG@" [Dublagem_SI.zip]="@TAM_SI@" )
declare -A SHA=( ["$PACOTE"]="@SHA_PACOTE@" [Dublagem_BG.zip]="@SHA_BG@" [Dublagem_SI.zip]="@SHA_SI@" )

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DADOS="${XDG_DATA_HOME:-$HOME/.local/share}"
DESTINO="$DADOS/relit-ptbr"
CFG="$HOME/.exult.cfg"
BG=""; SI=""; DUBLAGEM=sim; PERGUNTAR=sim; BG_DADO=nao; SI_DADO=nao
QUANDO="$(date +%Y%m%d_%H%M%S)"

diz()  { printf '%s\n' "$*"; }
erro() { printf 'ERRO: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
	case "$1" in
		--bg) BG="${2:?falta a pasta}"; BG_DADO=sim; shift 2 ;;
		--si) SI="${2:?falta a pasta}"; SI_DADO=sim; shift 2 ;;
		--destino) DESTINO="${2:?falta a pasta}"; shift 2 ;;
		--sem-dublagem) DUBLAGEM=nao; shift ;;
		--sim) PERGUNTAR=nao; shift ;;
		-h|--help|--ajuda) sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
		*) erro "opção desconhecida: $1" ;;
	esac
done

[ "$(id -u)" != 0 ] || [ -n "${RELIT_PTBR_ROOT:-}" ] || erro "não rode como root nem com sudo: a instalação fica na sua pasta pessoal."
[ "$(uname -m)" = x86_64 ] || erro "este pacote é só para computadores x86_64 (este é $(uname -m))."
for p in tar gzip sha256sum find sed; do command -v "$p" >/dev/null || erro "falta o programa \"$p\"."; done
command -v curl >/dev/null || command -v wget >/dev/null || erro "falta o curl ou o wget para baixar os arquivos."
if command -v unzip >/dev/null; then ZIP=unzip; elif command -v bsdtar >/dev/null; then ZIP=bsdtar; elif command -v python3 >/dev/null; then ZIP=python3
else [ "$DUBLAGEM" = nao ] || erro "falta um programa para abrir .zip: instale o unzip."; fi

# ---------- achar os jogos ----------
# Caminho de um item da pasta $1 com o nome $2, sem diferenciar maiúsculas (o GOG grava STATIC, outros gravam static).
item() { find "$1/" -mindepth 1 -maxdepth 1 -iname "$2" 2>/dev/null | sort | head -n1; }
# Diz se a pasta é do Black Gate (bg), do Serpent Isle (si) ou de nenhum.
qual_jogo() {
	local st; st="$(item "$1" static)"
	[ -n "$st" ] && [ -n "$(item "$st" usecode)" ] || return 0
	if [ -n "$(item "$st" sispeech.spc)" ]; then echo si; elif [ -n "$(item "$st" endgame.dat)" ]; then echo bg; fi
}
procurar() {
	local r d j prof raizes=("$AQUI" "$HOME/GOG Games" "$HOME/Games" "$HOME/Jogos" "$HOME/Downloads" "$HOME/Documents" "$HOME/Documentos"
		"$HOME/.wine/drive_c" "$HOME/.local/share/Steam/steamapps/common" "$HOME/Desktop" "/run/media/$(id -un)" "/media/$(id -un)" "$HOME")
	for r in "${raizes[@]}"; do
		[ -d "$r" ] || continue
		prof=6; [ "$r" = "$HOME" ] && prof=3
		while IFS= read -r d; do
			d="$(dirname "$(dirname "$d")")"; j="$(qual_jogo "$d")"
			[ "$j" = bg ] && [ -z "$BG" ] && BG="$d"
			[ "$j" = si ] && [ -z "$SI" ] && SI="$d"
		done < <(find "$r" -maxdepth "$prof" -ipath '*/static/usecode' 2>/dev/null)
		[ -n "$BG" ] && [ -n "$SI" ] && return
	done
}
# Pergunta a pasta de um jogo; Enter aceita a sugestão, "-" pula o jogo.
perguntar_pasta() {
	local nome="$1" tipo="$2" sugestao="$3" r
	while true; do
		if [ -n "$sugestao" ]; then printf '\nPasta do %s [%s]\n(Enter aceita, - não instala este jogo): ' "$nome" "$sugestao" >&2
		else printf '\nPasta do %s, a que tem a pasta STATIC (Enter não instala este jogo): ' "$nome" >&2; fi
		IFS= read -r r || r=""
		[ "$r" = "-" ] && return
		[ -n "$r" ] || r="$sugestao"
		[ -n "$r" ] || return
		r="${r#\'}"; r="${r%\'}"; r="${r#\"}"; r="${r%\"}"; r="${r/#\~/$HOME}"; r="${r#file://}"; r="${r%/}"
		if [ "$(qual_jogo "$r")" = "$tipo" ]; then printf '%s' "$(cd "$r" && pwd)"; return; fi
		printf 'Essa pasta não parece ser do %s (falta STATIC/USECODE).\n' "$nome" >&2
	done
}

diz "$NOME $VERSAO: Ultima VII em português, com dublagem"
diz "Feito com o Britannia Relit (https://britannia-relit.pages.dev) e o Exult (https://exult.info)."
diz "Você precisa ter o jogo original em inglês; ele não vem junto."
[ "$BG_DADO$SI_DADO" != naonao ] || { diz ""; diz "Procurando os jogos..."; procurar; }
if [ "$PERGUNTAR" = sim ]; then
	BG="$(perguntar_pasta "Black Gate" bg "$BG")"
	SI="$(perguntar_pasta "Serpent Isle" si "$SI")"
	if [ -n "$BG$SI" ] && [ "$DUBLAGEM" = sim ]; then
		printf '\nInstalar a dublagem em português? São cerca de 450 MB (Black Gate) e 740 MB (Serpent Isle). [S/n]: '
		IFS= read -r r || r=""; case "$r" in n|N|nao|não|Nao|Não) DUBLAGEM=nao ;; esac
	fi
else
	[ -z "$BG" ] || { [ "$(qual_jogo "$BG")" = bg ] || erro "a pasta $BG não parece ser do Black Gate."; BG="$(cd "$BG" && pwd)"; }
	[ -z "$SI" ] || { [ "$(qual_jogo "$SI")" = si ] || erro "a pasta $SI não parece ser do Serpent Isle."; SI="$(cd "$SI" && pwd)"; }
fi
[ -n "$BG$SI" ] || erro "nenhum jogo indicado. É preciso ter o Ultima VII original (por exemplo, o Ultima VII Complete da GOG)."

if [ -e "$DESTINO" ] && [ ! -f "$DESTINO/instalado.txt" ] && [ -n "$(ls -A "$DESTINO" 2>/dev/null)" ]; then
	erro "a pasta $DESTINO já existe e não é uma instalação do $NOME. Escolha outra com --destino."
fi
mkdir -p "$DESTINO" && cd "$DESTINO" || erro "não consegui criar $DESTINO."
DESTINO="$(pwd)"
# Daqui em diante a pasta atual é a da instalação, e só se apagam itens de nome fixo dentro dela.
echo "versao=$VERSAO" > ./novo_registro.txt
[ -f ./instalado.txt ] || cp ./novo_registro.txt ./instalado.txt
grep '^\(patch\|backup\)=' ./instalado.txt >> ./novo_registro.txt
cp ./novo_registro.txt ./registro_anterior.txt
mkdir -p ./baixando
trap 'rm -rf ./baixando ./novo_registro.txt ./registro_anterior.txt' EXIT

# ---------- arquivos ----------
confere() { [ -f "$1" ] && [ "$(stat -c %s "$1")" = "${TAM[$2]}" ] && [ "$(sha256sum "$1" | cut -d' ' -f1)" = "${SHA[$2]}" ]; }
# Deixa em ARQ o caminho de $1: ao lado deste arquivo ou baixado (sempre em baixando/arquivo, um por vez).
obter() {
	local a="$1" t
	if [ -f "$AQUI/$a" ]; then
		if confere "$AQUI/$a" "$a"; then ARQ="$AQUI/$a"; diz "Usando $a, que está ao lado do instalador."; return 0; fi
		diz "O $a ao lado do instalador é de outra versão ou está incompleto: baixando de novo."
	fi
	ARQ=./baixando/arquivo; rm -f ./baixando/arquivo
	diz "Baixando $a ($(( ${TAM[$a]} / 1048576 )) MB)..."
	for t in 1 2 3; do
		if command -v curl >/dev/null; then curl -fL --progress-bar -C - -o ./baixando/arquivo "$URL/$a"; else wget -q --show-progress -c -O ./baixando/arquivo "$URL/$a"; fi
		confere ./baixando/arquivo "$a" && return 0
		# completo mas errado: recomeça do zero; incompleto: continua de onde parou
		[ "$(stat -c %s ./baixando/arquivo 2>/dev/null || echo 0)" -lt "${TAM[$a]}" ] || rm -f ./baixando/arquivo
		diz "Não veio completo; tentando de novo ($t de 3)..."; sleep 2
	done
	rm -f ./baixando/arquivo; return 1
}
# Abre os arquivos do .zip $1 que começam com $2/ dentro da pasta $3.
abrir_zip() {
	case "$ZIP" in
		unzip) unzip -q -o "$1" "$2/*" -d "$3" ;;
		bsdtar) bsdtar -xf "$1" -C "$3" "$2" ;;
		python3) python3 -c 'import sys,zipfile
z=zipfile.ZipFile(sys.argv[1]); z.extractall(sys.argv[3],[n for n in z.namelist() if n.startswith(sys.argv[2]+"/")])' "$1" "$2" "$3" ;;
	esac
}
# Copia os arquivos da pasta $1 para a pasta patch do jogo $2, guardando os que já existiam e não são desta instalação.
copiar_patch() {
	local jogo="$2" nome="$3" patch f base velho guarda n=0 g=0
	patch="$(item "$jogo" patch)"; [ -n "$patch" ] || patch="$jogo/patch"
	patch="${patch//\/\//\/}"
	mkdir -p "$patch" || erro "não consegui gravar em $patch."
	guarda="$patch/_antes_relit_ptbr_$QUANDO"
	for f in "$1"/*; do
		base="$(basename "$f")"
		while IFS= read -r velho; do
			velho="$patch/$(basename "$velho")"
			grep -qxF "patch=$velho" ./registro_anterior.txt && continue
			mkdir -p "$guarda" && mv "$velho" "$guarda/" || erro "não consegui guardar $velho."
			g=$((g+1))
		done < <(find "$patch/" -mindepth 1 -maxdepth 1 -type f -iname "$base")
		cp "$f" "$patch/$base" || erro "não consegui gravar $patch/$base."
		grep -qxF "patch=$patch/$base" ./novo_registro.txt || echo "patch=$patch/$base" >> ./novo_registro.txt
		n=$((n+1))
	done
	[ "$g" = 0 ] || { echo "backup=$guarda" >> ./novo_registro.txt; diz "$nome: $g arquivo(s) que já existiam em patch foram guardados em $guarda"; }
	cp ./novo_registro.txt ./instalado.txt
	diz "$nome: $n arquivos copiados para $patch"
}

# ---------- instalar ----------
diz ""; obter "$PACOTE" || erro "não consegui baixar o $PACOTE. Baixe de $PAGINA e deixe ao lado deste instalador."
diz "Instalando o $NOME em $DESTINO..."
mkdir -p ./baixando/novo && tar -xzf "$ARQ" -C ./baixando/novo --strip-components=1 || erro "não consegui abrir o $PACOTE."
rm -f ./baixando/arquivo
[ -x ./baixando/novo/bin/exult ] || erro "o $PACOTE não tem o programa."
[ ! -d ./data/voice ] || mv ./data/voice ./baixando/voice    # a dublagem já instalada fica
rm -rf ./bin ./lib ./data ./codigo_das_alteracoes
mv ./baixando/novo/bin ./baixando/novo/lib ./baixando/novo/data ./baixando/novo/codigo_das_alteracoes ./ || erro "não consegui instalar em $DESTINO."
mv ./baixando/novo/*.txt ./baixando/novo/relit-ptbr.png ./
[ ! -d ./baixando/voice ] || mv ./baixando/voice ./data/voice
[ -z "$BG" ] || copiar_patch ./baixando/novo/patch_bg "$BG" "Black Gate"
[ -z "$SI" ] || copiar_patch ./baixando/novo/patch_si "$SI" "Serpent Isle"

FALHOU=""
# Dublagem de um jogo: falas para data/voice/<jogo>, falas do próprio jogo para <jogo>/patch.
dublar() {
	local zip="$1" titulo="$2" jogo="$3" nome="$4"
	if ! obter "$zip"; then
		diz "A dublagem do $nome não foi instalada: não consegui baixar. Rode este instalador de novo, ou baixe $zip de $PAGINA e deixe ao lado dele."
		FALHOU="$FALHOU $nome"; return 1
	fi
	diz "Instalando a dublagem do $nome..."
	rm -rf ./baixando/dub; mkdir -p ./baixando/dub ./data/voice
	abrir_zip "$ARQ" voice ./baixando/dub && abrir_zip "$ARQ" patch ./baixando/dub || { diz "Não consegui abrir o $zip."; FALHOU="$FALHOU $nome"; return 1; }
	case "$titulo" in blackgate) rm -rf ./data/voice/blackgate ;; serpentisle) rm -rf ./data/voice/serpentisle ;; esac
	mv ./baixando/dub/voice "./data/voice/$titulo"
	diz "$nome: $(find "./data/voice/$titulo" -name '*.ogg' | wc -l) falas dubladas"
	copiar_patch ./baixando/dub/patch "$jogo" "$nome (dublagem)"
	rm -rf ./baixando/dub ./baixando/arquivo
}
VOZ_BG=""; VOZ_SI=""
if [ "$DUBLAGEM" = sim ]; then
	[ -z "$BG" ] || { dublar Dublagem_BG.zip blackgate "$BG" "Black Gate" && VOZ_BG="$DESTINO/data/voice/blackgate"; }
	[ -z "$SI" ] || { dublar Dublagem_SI.zip serpentisle "$SI" "Serpent Isle" && VOZ_SI="$DESTINO/data/voice/serpentisle"; }
fi

# ---------- configuração (~/.exult.cfg, um XML simples) ----------
# Põe o valor $1 em config/<$2>/<$3>..., criando as marcas que faltarem, no texto da variável TEXTO.
definir() {
	local valor="$1" antes meio depois="" tag resto novo j; shift
	valor="$(printf '%s' "$valor" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')"
	local caminho=("$@") i n=$#
	[[ "$TEXTO" == *"<config>"*"</config>"* ]] || TEXTO=$'<config>\n</config>\n'
	antes="${TEXTO%%"<config>"*}<config>"; resto="${TEXTO#*"<config>"}"; meio="${resto%"</config>"*}"; depois="</config>${resto##*"</config>"}"
	for ((i = 0; i < n; i++)); do
		tag="${caminho[i]}"
		if [[ "$meio" == *"<$tag>"*"</$tag>"* ]]; then
			antes+="${meio%%"<$tag>"*}<$tag>"; resto="${meio#*"<$tag>"}"
			meio="${resto%%"</$tag>"*}"; depois="</$tag>${resto#*"</$tag>"}$depois"
		else
			novo="$valor"
			for ((j = n - 1; j >= i; j--)); do
				if [ "$j" = $((n - 1)) ]; then novo="<${caminho[j]}>$novo</${caminho[j]}>"; else novo="<${caminho[j]}>"$'\n'"$novo"$'\n'"</${caminho[j]}>"; fi
			done
			[[ "$meio" == *$'\n' ]] || meio+=$'\n'
			TEXTO="$antes$meio$novo"$'\n'"$depois"; return
		fi
	done
	TEXTO="$antes$valor$depois"
}
TEXTO=""; [ ! -f "$CFG" ] || { TEXTO="$(cat "$CFG"; printf x)"; TEXTO="${TEXTO%x}"; }
VELHO="$TEXTO"
[ -z "$BG" ] || definir "$BG" disk game blackgate path
[ -z "$SI" ] || definir "$SI" disk game serpentisle path
definir yes audio speech enabled; definir yes audio speech with_subs
[ -z "$VOZ_BG$VOZ_SI" ] || definir yes audio speech voiceover
[ -z "$VOZ_BG" ] || definir "$VOZ_BG" audio speech voiceover_path
[ -z "$VOZ_SI" ] || definir "$VOZ_SI" disk game serpentisle voiceover_path
if [ "$TEXTO" != "$VELHO" ]; then
	if [ -f "$CFG" ] && [ ! -f "$CFG.antes_relit_ptbr" ]; then cp "$CFG" "$CFG.antes_relit_ptbr"; diz "Cópia da configuração anterior em $CFG.antes_relit_ptbr"; fi
	printf '%s' "$TEXTO" > "$CFG" || erro "não consegui gravar $CFG."
fi

# ---------- atalho e desinstalador ----------
cat > ./relit-ptbr <<'FIM'
#!/bin/sh
# Abre o Relit PtBr. Os saves ficam em ~/.exult e a configuração em ~/.exult.cfg.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
exec ./bin/exult "$@"
FIM
cat > ./desinstalar.sh <<'FIM'
#!/usr/bin/env bash
# Remove o Relit PtBr e a tradução dos jogos. Os saves (~/.exult) e a configuração (~/.exult.cfg) ficam.
# Só apaga os arquivos que o instalador pôs, sempre pelo nome fixo de cada um.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
[ -f ./instalado.txt ] && [ -f ./bin/exult ] || { echo "Esta pasta não é uma instalação do Relit PtBr."; exit 1; }
if [ "${1:-}" != --sim ]; then
	printf 'Remover o Relit PtBr de %s e a tradução dos jogos? Os saves ficam. [s/N]: ' "$(pwd)"; read -r r
	case "$r" in s|S|sim|Sim) ;; *) echo "Nada foi removido."; exit 0 ;; esac
fi
while IFS= read -r l; do
	case "$l" in patch=*) ;; *) continue ;; esac
	l="${l#patch=}"
	( cd "$(dirname "$l")" 2>/dev/null || exit 0
	case "$(basename "$l")" in
		usecode) rm -f ./usecode ;; fonts.vga) rm -f ./fonts.vga ;; fonts_original.vga) rm -f ./fonts_original.vga ;;
		textmsg.txt) rm -f ./textmsg.txt ;; exultmsg.txt) rm -f ./exultmsg.txt ;; text.flx) rm -f ./text.flx ;;
		mainshp.flx) rm -f ./mainshp.flx ;; endshape.flx) rm -f ./endshape.flx ;; gumps.vga) rm -f ./gumps.vga ;;
		pointers.shp) rm -f ./pointers.shp ;; endgame.dat) rm -f ./endgame.dat ;; intro.dat) rm -f ./intro.dat ;;
		magias.txt) rm -f ./magias.txt ;; u7speech.spc) rm -f ./u7speech.spc ;; introsnd.dat) rm -f ./introsnd.dat ;;
		sispeech.spc) rm -f ./sispeech.spc ;;
	esac )
done < ./instalado.txt
while IFS= read -r l; do
	case "$l" in backup=*) ;; *) continue ;; esac
	b="${l#backup=}"; [ -d "$b" ] || continue
	for f in "$b"/*; do [ -f "$f" ] && mv "$f" "$(dirname "$b")/"; done
	rmdir "$b" 2>/dev/null
done < ./instalado.txt
( cd "${XDG_DATA_HOME:-$HOME/.local/share}/applications" 2>/dev/null && rm -f ./relit-ptbr.desktop )
rm -rf ./bin ./lib ./data ./codigo_das_alteracoes
rm -f ./relit-ptbr ./relit-ptbr.png ./LEIA-ME.txt ./COPYING.txt ./AUTHORS.txt ./instalado.txt ./desinstalar.sh
rmdir "$(pwd)" 2>/dev/null
echo "Relit PtBr removido. Os saves continuam em ~/.exult."
FIM
chmod +x ./relit-ptbr ./desinstalar.sh
mkdir -p "$DADOS/applications"
cat > "$DADOS/applications/relit-ptbr.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=Relit PtBr
Comment=Ultima VII em português, dublado (Britannia Relit)
Exec="$DESTINO/relit-ptbr"
Path=$DESTINO
Icon=$DESTINO/relit-ptbr.png
Terminal=false
Categories=Game;RolePlaying;
FIM
! command -v update-desktop-database >/dev/null || update-desktop-database "$DADOS/applications" 2>/dev/null

# bibliotecas que o Linux da pessoa deveria ter e não tem
FALTAM="$(ldd ./bin/exult 2>/dev/null | sed -n 's/^[[:space:]]*\([^ ]*\) => not found.*/\1/p' | tr '\n' ' ')"
[ -z "$FALTAM" ] || { diz ""; diz "ATENÇÃO: falta no seu sistema: $FALTAM"; diz "Instale pelo gerenciador de pacotes (libfreetype.so.6 está no pacote libfreetype6, freetype ou freetype2)."; }

diz ""
if [ -n "$FALHOU" ]; then diz "Instalado, mas faltou a dublagem:$FALHOU. Rode este instalador de novo para tentar outra vez."; else diz "Pronto!"; fi
diz "Para jogar: procure \"$NOME\" no menu de aplicativos, ou rode \"$DESTINO/relit-ptbr\"."
diz "Para remover: \"$DESTINO/desinstalar.sh\"."
[ -z "$FALHOU" ]
