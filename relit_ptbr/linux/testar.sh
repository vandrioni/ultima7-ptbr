#!/usr/bin/env bash
# Testa o instalador para Linux: jogos de mentira (os originais nao podem ir para o GitHub), dublagem de verdade.
# Uso: testar.sh <pasta com o .tar.gz e o instalador> <pasta das fotos>
set -euo pipefail
S="$(cd "$1" && pwd)"; mkdir -p "$2"; FOTOS="$(cd "$2" && pwd)"
export HOME="$(mktemp -d)" RELIT_PTBR_ROOT=1; unset XDG_DATA_HOME
falha() { echo "FALHOU: $*"; exit 1; }
BG="$HOME/GOG Games/Ultima VII/Black Gate & Forge"; SI="$HOME/GOG Games/Ultima VII/Serpent Isle"; D="$HOME/.local/share/relit-ptbr"
mkdir -p "$BG/STATIC" "$SI/static" "$BG/patch"
touch "$BG/STATIC/USECODE" "$BG/STATIC/ENDGAME.DAT" "$SI/static/usecode" "$SI/static/sispeech.spc" "$SI/static/endgame.dat"
echo antigo > "$BG/patch/USECODE"
printf '<config>\n  <audio>\n    <enabled>yes</enabled>\n  </audio>\n  <video>\n    <game>\n      <width>0</width>\n    </game>\n  </video>\n</config>\n' > "$HOME/.exult.cfg"

echo "== 1. instalar achando os jogos sozinho, com a dublagem"
bash "$S/instalar_relit_ptbr.sh" --sim > "$FOTOS/instalacao.txt" 2>&1 || { tail -n 30 "$FOTOS/instalacao.txt"; falha "o instalador deu erro"; }
tr '\r' '\n' < "$FOTOS/instalacao.txt" | grep -v '^#\|^ *$\|%'
[ -x "$D/bin/exult" ] || falha "programa"
[ "$(find "$D/data/voice/blackgate" -name '*.ogg' | wc -l)" -gt 10000 ] || falha "falas do BG"
[ "$(find "$D/data/voice/serpentisle" -name '*.ogg' | wc -l)" -gt 20000 ] || falha "falas do SI"
for f in usecode fonts.vga magias.txt u7speech.spc introsnd.dat; do [ -s "$BG/patch/$f" ] || falha "patch do BG: $f"; done
for f in usecode text.flx intro.dat magias.txt sispeech.spc; do [ -s "$SI/patch/$f" ] || falha "patch do SI: $f"; done
[ ! -e "$BG/patch/USECODE" ] || falha "sobrou o USECODE antigo"
grep -qx antigo "$BG"/patch/_antes_relit_ptbr_*/USECODE || falha "backup do patch"
python3 - "$HOME/.exult.cfg" "$BG" "$SI" "$D" <<'P'
import sys, xml.etree.ElementTree as E
r = E.parse(sys.argv[1]).getroot(); bg, si, d = sys.argv[2:]
q = {'disk/game/blackgate/path': bg, 'disk/game/serpentisle/path': si, 'audio/speech/enabled': 'yes', 'audio/speech/with_subs': 'yes',
     'audio/speech/voiceover': 'yes', 'audio/speech/voiceover_path': d + '/data/voice/blackgate',
     'disk/game/serpentisle/voiceover_path': d + '/data/voice/serpentisle', 'audio/enabled': 'yes', 'video/game/width': '0'}
for k, v in q.items():
    assert r.findtext(k) == v, (k, r.findtext(k), v)
print('configuracao ok')
P

[ -z "$(find "$D/data" "$BG/patch" "$SI/patch" -maxdepth 2 \( -name '*.txt' -o -name '*.cube' \) -exec grep -l $'\r' {} +)" ] || falha "texto com quebra de linha do Windows"

echo "== 2. instalar de novo por cima, respondendo as perguntas, nao duplica nada"
cp "$HOME/.exult.cfg" "$HOME/cfg1"; cp "$D/instalado.txt" "$HOME/reg1"
printf '\n\nn\n' | bash "$S/instalar_relit_ptbr.sh" > "$FOTOS/perguntas.txt" 2>&1 || { tail -n 20 "$FOTOS/perguntas.txt"; falha "a segunda instalacao deu erro"; }
grep -q "Baixando Dublagem" "$FOTOS/perguntas.txt" && falha "baixou a dublagem recusada"
cmp "$HOME/cfg1" "$HOME/.exult.cfg" && cmp "$HOME/reg1" "$D/instalado.txt" || falha "a segunda instalacao mudou o registro ou a configuracao"
[ "$(ls -d "$BG"/patch/_antes_relit_ptbr_* | wc -l)" = 1 ] || falha "backup repetido"
[ "$(find "$D/data/voice/blackgate" -name '*.ogg' | wc -l)" -gt 10000 ] || falha "perdeu as falas"

echo "== 3. abrir o programa"
"$D/relit-ptbr" --version
mv "$HOME/.exult.cfg" "$HOME/cfg2"    # sem configuracao ele abre na tela inicial, que nao precisa dos jogos
export VK_ICD_FILENAMES="$(ls /usr/share/vulkan/icd.d/lvp_icd*.json | head -n1)" SDL_AUDIODRIVER=dummy
xvfb-run -a -s "-screen 0 1280x800x24" bash -c '
	"$1/relit-ptbr" > "$2/saida.txt" 2>&1 & p=$!
	sleep 20; import -window root "$2/abertura.png" || true
	if kill -0 $p 2>/dev/null; then echo "aberto depois de 20 s"; kill $p; else wait $p; echo "fechou sozinho, codigo $?"; fi' _ "$D" "$FOTOS" | tee "$FOTOS/resultado.txt"
tail -n 30 "$FOTOS/saida.txt"
grep -q "aberto depois" "$FOTOS/resultado.txt" || falha "o programa nao ficou aberto"

echo "== 4. desinstalar"
bash "$D/desinstalar.sh" --sim
[ ! -e "$D" ] || falha "sobrou a pasta do programa: $(ls -A "$D")"
[ "$(cat "$BG/patch/USECODE")" = antigo ] || falha "o arquivo anterior do patch nao voltou"
[ "$(ls -A "$BG/patch")" = USECODE ] && [ -z "$(ls -A "$SI/patch")" ] || falha "sobraram arquivos no patch"
echo "TUDO CERTO"
